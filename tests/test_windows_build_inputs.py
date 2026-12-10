import hashlib
import io
import tarfile

import pytest

from scripts.windows_build_inputs import acquire, extract_runtime


def test_cached_component_is_reverified_without_overwriting_bad_bytes(tmp_path):
    name = "synthetic-runtime.tar.gz"
    data = b"synthetic component"
    component = {
        "filename": name,
        "url": f"https://github.com/example/components/releases/download/v1/{name}",
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    cached = tmp_path / name
    cached.write_bytes(data)
    assert acquire(component, tmp_path) == cached
    cached.write_bytes(b"synthetic corruption")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        acquire(component, tmp_path)
    assert cached.read_bytes() == b"synthetic corruption"


def test_runtime_staging_rejects_archive_links(tmp_path):
    archive_path = tmp_path / "synthetic-python.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        for name in ("python/python.exe", "python/LICENSE.txt"):
            member = tarfile.TarInfo(name)
            member.size = 4
            archive.addfile(member, io.BytesIO(b"test"))
        member = tarfile.TarInfo("python/redirect")
        member.type = tarfile.SYMTYPE
        member.linkname = "python.exe"
        archive.addfile(member)
    with pytest.raises(ValueError, match="link or device"):
        extract_runtime(archive_path, tmp_path)
    assert not (tmp_path / "runtime").exists()
