import hashlib
import os
from types import SimpleNamespace

import pytest

from core.files import FileError, identity, source_root, stage_copy
from core.windows_managed_stage import WindowsManagedStage

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Native local NTFS staging")
JOB = "0" * 32
STAGE = f".staging/{JOB}/attempt-1.pdf"
PAYLOAD = b"synthetic bytes for storage verification"


@pytest.fixture
def roots(tmp_path):
    raw = tmp_path / "source"
    raw.mkdir()
    (raw / "source.pdf").write_bytes(PAYLOAD)
    managed = tmp_path / "managed"
    (managed / ".staging" / JOB).mkdir(parents=True)
    return raw, managed


def test_independent_verified_copy_and_identity_bound_cleanup(roots):
    raw, managed = roots
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    processor = SimpleNamespace(
        limits=SimpleNamespace(max_bytes=1024),
        inspect=lambda data: SimpleNamespace(sha256=hashlib.sha256(data).hexdigest()),
    )
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        result = stage_copy(
            source,
            "source.pdf",
            destination,
            STAGE,
            sha256=digest,
            size=len(PAYLOAD),
            processor=processor,
        )
        assert identity(result.info) != identity(source.metadata("source.pdf"))
        assert result.info.st_nlink == 1
        assert (managed / STAGE).read_bytes() == PAYLOAD
        with pytest.raises(FileError, match="STAGING_CHANGED"):
            destination.discard_stage(STAGE, identity(source.metadata("source.pdf")))
        assert (managed / STAGE).is_file()
        destination.discard_stage(STAGE, identity(result.info))
    assert not (managed / STAGE).exists()
    assert (raw / "source.pdf").read_bytes() == PAYLOAD


def test_exclusive_create_preserves_case_variant(roots):
    _, managed = roots
    existing = (managed / STAGE).with_name("ATTEMPT-1.PDF")
    existing.write_bytes(PAYLOAD)
    with WindowsManagedStage(managed) as destination, pytest.raises(FileError, match="DESTINATION_EXISTS"):
        destination.write_stage(STAGE, [b"overwrite"], maximum=100)
    assert existing.read_bytes() == PAYLOAD


def test_partial_stage_bound_and_cancel(roots):
    _, managed = roots

    def cancelled_chunks():
        yield b"partial"
        raise InterruptedError

    with WindowsManagedStage(managed) as destination:
        with pytest.raises(InterruptedError):
            destination.write_stage(STAGE, cancelled_chunks(), maximum=100)
        assert not (managed / STAGE).exists()
        with pytest.raises(FileError, match="LIMIT_EXCEEDED"):
            destination.write_stage(STAGE, [b"first", b"second"], maximum=5)
        assert not (managed / STAGE).exists()
        with pytest.raises(FileError, match="UNSAFE_STAGING"):
            destination.write_stage("direct.pdf", [b"outside stage"], maximum=100)
    assert not (managed / "direct.pdf").exists()


def test_link_and_replacement_preserve_witnesses(roots):
    _, managed = roots
    path = managed / STAGE
    other = managed / "retained.pdf"
    with WindowsManagedStage(managed) as destination:
        written = destination.write_stage(STAGE, [PAYLOAD], maximum=len(PAYLOAD))
        os.link(path, other)
        with pytest.raises(FileError, match="UNSAFE_STAGING"):
            destination.read(STAGE, maximum=len(PAYLOAD))
        with pytest.raises(FileError, match="UNSAFE_STAGING"):
            destination.discard_stage(STAGE, identity(written))
        path.unlink()
        path.write_bytes(PAYLOAD)
        with pytest.raises(FileError, match="STAGING_CHANGED"):
            destination.read(STAGE, maximum=len(PAYLOAD))
        with pytest.raises(FileError, match="STAGING_CHANGED"):
            destination.discard_stage(STAGE, identity(written))
    assert path.read_bytes() == other.read_bytes() == PAYLOAD


def test_reparse_job_directory_is_rejected(roots):
    _, managed = roots
    job_dir = managed / ".staging" / JOB
    job_dir.rmdir()
    outside = managed.parent / "outside"
    outside.mkdir()
    try:
        job_dir.symlink_to(outside, target_is_directory=True)
    except OSError as error:
        if error.winerror != 1314:
            raise
        pytest.skip("Synthetic symlink requires local developer mode or privilege")
    with WindowsManagedStage(managed) as destination, pytest.raises(FileError, match="UNSAFE_STAGING"):
        destination.write_stage(STAGE, [PAYLOAD], maximum=len(PAYLOAD))
    assert not list(outside.iterdir())


def test_exclusive_handle_pins_current_stage_and_parent(roots):
    _, managed = roots
    path = managed / STAGE
    displaced_file = path.with_name("displaced.pdf")
    displaced_parent = path.parent.with_name("displaced")

    def chunks():
        with pytest.raises(PermissionError):
            path.rename(displaced_file)
        with pytest.raises(PermissionError):
            path.parent.rename(displaced_parent)
        yield PAYLOAD

    with WindowsManagedStage(managed) as destination:
        destination.write_stage(STAGE, chunks(), maximum=len(PAYLOAD))
    assert path.read_bytes() == PAYLOAD
