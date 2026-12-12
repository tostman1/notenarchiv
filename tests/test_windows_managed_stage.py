import hashlib
import os
from types import SimpleNamespace

import pytest

from core import windows_managed_stage
from core.files import FileError, identity, source_root, stage_copy
from core.windows_managed_stage import WindowsManagedStage, WindowsPublication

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


def _intent(source, destination, target="Partitur.pdf"):
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    processor = SimpleNamespace(
        limits=SimpleNamespace(max_bytes=1024),
        inspect=lambda data: SimpleNamespace(sha256=hashlib.sha256(data).hexdigest()),
    )
    staged = stage_copy(
        source,
        "source.pdf",
        destination,
        STAGE,
        sha256=digest,
        size=len(PAYLOAD),
        processor=processor,
    )
    return WindowsPublication(staged, target)


def test_publish_verify_and_release_across_adapter_reopen(roots):
    raw, managed = roots
    (managed / "Werke").mkdir()
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination, "Werke/St\u00fcck \U0001f4ef.pdf")
        destination.publish_final(intent)
        with pytest.raises(FileError, match="DESTINATION_EXISTS"):
            destination.publish_final(intent)
    final = managed / intent.target
    assert (managed / STAGE).stat().st_nlink == final.stat().st_nlink == 2
    with WindowsManagedStage(managed) as restarted:
        restarted.verify_final(intent)
        restarted.release_final_stage(intent)
    assert final.read_bytes() == PAYLOAD
    assert final.stat().st_nlink == 1
    assert not (managed / STAGE).exists()
    assert (raw / "source.pdf").read_bytes() == PAYLOAD
    with WindowsManagedStage(managed) as restarted:
        restarted.verify_released_final(intent)
        restarted.verify_released_final(intent)


@pytest.mark.parametrize("existing", ["partitur.pdf", "\uff30artitur.pdf"])
def test_publish_rejects_case_and_normalized_collisions(roots, existing):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        path = managed / existing
        path.write_bytes(b"existing file")
        with pytest.raises(FileError, match="DESTINATION_EXISTS"):
            destination.publish_final(intent)
        assert path.read_bytes() == b"existing file"
        assert (managed / STAGE).read_bytes() == PAYLOAD
        assert (managed / STAGE).stat().st_nlink == 1


def test_publish_cancellation_and_changed_stage_do_not_create_final(roots):
    raw, managed = roots

    def stop():
        raise InterruptedError

    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        with pytest.raises(InterruptedError):
            destination.publish_final(intent, checkpoint=stop)
        assert not (managed / intent.target).exists()
        assert (managed / STAGE).stat().st_nlink == 1
        (managed / STAGE).write_bytes(b"edited")
        with pytest.raises(FileError, match="STAGING_CHANGED"):
            destination.publish_final(intent)
        assert not (managed / intent.target).exists()


@pytest.mark.parametrize("replace_both", [False, True])
def test_release_rejects_unexpected_link_or_matching_byte_replacement(roots, replace_both):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
    final = managed / intent.target
    staged = managed / STAGE
    other = managed / "third.pdf"
    os.link(final, other)
    if replace_both:
        final.unlink()
        staged.unlink()
        final.write_bytes(PAYLOAD)
        os.link(final, staged)
    with WindowsManagedStage(managed) as restarted:
        with pytest.raises(FileError, match="PUBLICATION_CONFLICT|UNSAFE_STAGING"):
            restarted.verify_final(intent)
        with pytest.raises(FileError, match="PUBLICATION_CONFLICT|UNSAFE_STAGING"):
            restarted.release_final_stage(intent)
    assert final.read_bytes() == staged.read_bytes() == other.read_bytes() == PAYLOAD


def test_release_preserves_pair_on_cancellation_or_missing_final(roots):
    raw, managed = roots

    def stop():
        raise InterruptedError

    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
        with pytest.raises(InterruptedError):
            destination.release_final_stage(intent, checkpoint=stop)
        final = managed / intent.target
        assert (managed / STAGE).stat().st_nlink == final.stat().st_nlink == 2
        final.unlink()
        with pytest.raises(FileNotFoundError):
            destination.release_final_stage(intent)
        assert (managed / STAGE).read_bytes() == PAYLOAD


@pytest.mark.parametrize(
    ("arriving", "code", "published"),
    [
        ("Partitur.pdf", "DESTINATION_EXISTS", False),
        ("\uff30artitur.pdf", "PUBLICATION_CONFLICT", True),
    ],
)
def test_collision_during_native_link_keeps_existing_and_stage(roots, monkeypatch, arriving, code, published):
    raw, managed = roots
    native_link = windows_managed_stage._link

    def link_after_collision(source, parent, name):
        (managed / arriving).write_bytes(b"arriving file")
        native_link(source, parent, name)

    monkeypatch.setattr(windows_managed_stage, "_link", link_after_collision)
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        with pytest.raises(FileError, match=code):
            destination.publish_final(intent)
        assert (managed / arriving).read_bytes() == b"arriving file"
        assert (managed / STAGE).read_bytes() == PAYLOAD
        assert (managed / STAGE).stat().st_nlink == (2 if published else 1)
        if published:
            assert (managed / intent.target).read_bytes() == PAYLOAD
            with pytest.raises(FileError, match="PUBLICATION_CONFLICT"):
                destination.release_final_stage(intent)
            assert (managed / STAGE).exists()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ("contents", "COPY_MISMATCH"),
        ("size", "COPY_MISMATCH"),
        ("identity", "PUBLICATION_CONFLICT"),
        ("stage", "PUBLICATION_CONFLICT"),
        ("stage_alias", "PUBLICATION_CONFLICT"),
        ("final_alias", "PUBLICATION_CONFLICT"),
        ("stage_parent_alias", "PUBLICATION_CONFLICT"),
        ("case_only", "UNSAFE_STAGING"),
        ("hardlink", "UNSAFE_STAGING"),
    ],
)
def test_released_final_rejects_changed_or_ambiguous_evidence(roots, change, code):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
        destination.release_final_stage(intent)
    final = managed / intent.target
    staged = managed / STAGE
    retained = managed / "retained.pdf"
    if change == "size":
        final.write_bytes(b"short")
    elif change == "contents":
        final.write_bytes(b"X" * len(PAYLOAD))
    elif change == "identity":
        final.rename(retained)
        final.write_bytes(PAYLOAD)
    elif change == "hardlink":
        os.link(final, retained)
    elif change == "stage_parent_alias":
        staged.parent.with_name("\uff10" + JOB[1:]).mkdir()
    elif change == "case_only":
        final.rename(final.with_name("PARTITUR.pdf"))
    else:
        competing = {
            "stage": staged,
            "stage_alias": staged.with_name("\uff41ttempt-1.pdf"),
            "final_alias": final.with_name("\uff30artitur.pdf"),
        }[change]
        competing.write_bytes(b"unrelated file")

    before = {path: path.read_bytes() for path in managed.rglob("*.pdf")}
    with WindowsManagedStage(managed) as reopened, pytest.raises(FileError, match=code):
        reopened.verify_released_final(intent)
    assert {path: path.read_bytes() for path in managed.rglob("*.pdf")} == before


def test_released_final_pins_target_and_detects_stage_arriving_during_read(roots):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
        destination.release_final_stage(intent)
    final = managed / intent.target
    staged = managed / STAGE

    def checkpoint():
        with pytest.raises(PermissionError):
            final.rename(managed / "displaced.pdf")
        with pytest.raises(PermissionError):
            staged.parent.rename(staged.parent.with_name("displaced"))
        if not staged.exists():
            staged.write_bytes(b"new unrelated stage")

    with WindowsManagedStage(managed) as reopened, pytest.raises(FileError, match="PUBLICATION_CONFLICT"):
        reopened.verify_released_final(intent, checkpoint=checkpoint)
    assert final.read_bytes() == PAYLOAD
    assert staged.read_bytes() == b"new unrelated stage"


def test_released_final_rejects_preexisting_stage_before_hashing(roots):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
        destination.release_final_stage(intent)
    staged = managed / STAGE
    staged.write_bytes(b"unrelated stage")
    checkpoints = []

    def erase_stage():
        checkpoints.append(True)
        staged.unlink(missing_ok=True)

    with WindowsManagedStage(managed) as reopened, pytest.raises(FileError, match="PUBLICATION_CONFLICT"):
        reopened.verify_released_final(intent, checkpoint=erase_stage)
    assert not checkpoints
    assert staged.read_bytes() == b"unrelated stage"


def test_released_final_rechecks_exact_stage_parent_after_hashing(roots):
    raw, managed = roots
    with source_root(raw) as source, WindowsManagedStage(managed) as destination:
        intent = _intent(source, destination)
        destination.publish_final(intent)
        destination.release_final_stage(intent)
    alias = (managed / STAGE).parent.with_name("\uff10" + JOB[1:])

    with WindowsManagedStage(managed) as reopened, pytest.raises(FileError, match="PUBLICATION_CONFLICT"):
        reopened.verify_released_final(intent, checkpoint=lambda: alias.mkdir(exist_ok=True))
    assert alias.is_dir()
    assert not (managed / STAGE).exists()
    assert (managed / intent.target).read_bytes() == PAYLOAD
