"""Desktop OCR package checks use synthetic stand-ins, never installed OCR."""

import hashlib
import json
import os
from types import SimpleNamespace

import pytest

from apps.archive import ocr_runtime
from core.ocr_windows import EXECUTABLE, FIXED_FILES


@pytest.fixture
def desktop(monkeypatch, settings, tmp_path):
    settings.BASE_DIR = tmp_path / "app"
    settings.DESKTOP_PROFILE = True
    settings.OCR_LANGUAGES = "deu+eng"
    monkeypatch.setattr(ocr_runtime, "os", SimpleNamespace(name="nt"))
    root = tmp_path / "ocr"
    files = {}
    for reference in sorted(FIXED_FILES | {"bin/companion.dll"}):
        file = root / reference
        file.parent.mkdir(parents=True, exist_ok=True)
        data = reference.encode()
        file.write_bytes(data)
        files[reference] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {"version": 1, "platform": "windows-x64", "files": files}
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root, manifest


def test_desktop_resolves_only_verified_installation(desktop, settings):
    root, _ = desktop
    assert ocr_runtime.problem() is None
    with ocr_runtime.active_runtime(checkpoint=lambda: None) as paths:
        assert paths == (root / EXECUTABLE, root / "tessdata", root / "manifest.json")
        if os.name == "nt":
            with pytest.raises(OSError):
                (root / EXECUTABLE).write_bytes(b"refuse write during verification")
    settings.DESKTOP_PROFILE = False
    assert ocr_runtime.problem() == "OCR_PLATFORM_UNSUPPORTED"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ("remove exe", "OCR_EXECUTABLE_MISSING"),
        ("remove language", "OCR_LANGUAGE_DATA_MISSING"),
        ("remove tsv", "OCR_RUNTIME_UNAVAILABLE"),
        ("change dll", "OCR_RUNTIME_UNAVAILABLE"),
        ("extra dll", "OCR_RUNTIME_UNAVAILABLE"),
        ("hard link", "OCR_RUNTIME_UNAVAILABLE"),
        ("unsafe entry", "OCR_RUNTIME_UNAVAILABLE"),
        ("duplicate key", "OCR_RUNTIME_UNAVAILABLE"),
    ],
)
def test_desktop_rejects_incomplete_or_modified_package(desktop, change, code):
    root, manifest = desktop
    match change:
        case "remove exe":
            (root / EXECUTABLE).unlink()
        case "remove language":
            (root / "tessdata/deu.traineddata").unlink()
        case "remove tsv":
            (root / "tessdata/configs/tsv").unlink()
        case "change dll":
            path = root / "bin/companion.dll"
            path.write_bytes(b"x" * path.stat().st_size)
        case "extra dll":
            (root / "bin/unlisted.dll").write_bytes(b"foreign")
        case "hard link":
            os.link(root / EXECUTABLE, root.parent / "outside")
        case "unsafe entry":
            manifest["files"]["bin/../outside.dll"] = manifest["files"][EXECUTABLE]
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        case "duplicate key":
            data = (root / "manifest.json").read_text(encoding="utf-8")
            (root / "manifest.json").write_text('{"version": 1, ' + data[1:], encoding="utf-8")
    assert ocr_runtime.problem() == code
    with pytest.raises(ocr_runtime.Unavailable, match=code), ocr_runtime.active_runtime(checkpoint=lambda: None):
        pytest.fail("Unverified OCR runtime supplied to worker")


def test_desktop_rejects_unbundled_language(desktop, settings):
    settings.OCR_LANGUAGES = "fra"
    assert ocr_runtime.problem() == "OCR_LANGUAGE_DATA_MISSING"
