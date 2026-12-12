"""Build a Windows technical preview from an exact, clean source revision."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.build_windows_ocr import describe, stage_ocr, write_json
from scripts.windows_build_inputs import INVENTORY, ROOT, acquire, extract_runtime, stage_wheels

SOURCE_PATHS = (
    "apps",
    "config",
    "core",
    "manage.py",
    "static",
    "templates",
    "scripts/portable_runtime_smoke.py",
    "scripts/windows_runtime_proof.py",
)


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage_app(python, source, output, *, application=False):
    app = output / "app"
    app.mkdir()
    archive_path = output / "source.tar"
    paths = (*SOURCE_PATHS, "scripts/windows_launcher.py") if application else SOURCE_PATHS
    git("archive", "--format=tar", f"--output={archive_path}", source, "--", *paths)
    with tarfile.open(archive_path) as archive:
        archive.extractall(app, filter="data")
    archive_path.unlink()
    with TemporaryDirectory(prefix="assets-", dir=output) as synthetic:
        environment = dict(os.environ)
        # Keep the application settings separate from inherited project settings.
        environment = {
            name: value
            for name, value in environment.items()
            if not name.startswith(("NOTENARCHIV_", "DJANGO_", "APP_", "PRINT_", "INBOX_"))
        }
        for key in ("SOURCE_DIR", "CURATED_DIR", "PROCESSED_DIR", "STATUS_DIR", "EXPORT_DIR", "DATABASE_PATH"):
            environment.pop(key, None)
        environment.update(NOTENARCHIV_PROFILE="local", NOTENARCHIV_LOCAL_ROOT=synthetic, DEBUG_MODE="FALSE")
        subprocess.run(
            [python, "-B", "manage.py", "collectstatic", "--noinput", "--verbosity", "0"],
            cwd=app,
            env=environment,
            check=True,
        )


def inventory_distribution(payload, artifacts, source):
    ship = ["app", "runtime"]
    if (payload / "ocr").exists():
        ship += ["ocr", "ocr-notices", "ocr-build-record.json"]
    ship += ["build-record.json", "components.json", "wheel-inventory.json"]
    installed = {}
    for name in ship:
        entry = payload / name
        files = [entry] if entry.is_file() else sorted(path for path in entry.rglob("*") if path.is_file())
        installed.update((path.relative_to(payload).as_posix(), describe(path)) for path in files)
    if not installed.keys() >= {
        "runtime/LICENSE.txt",
        "app/static/vendor/htmx/LICENSE",
        "app/static/vendor/pdfjs/LICENSE",
        "app/static/vendor/pdfjs/standard_fonts/LICENSE_FOXIT",
        "app/static/vendor/pdfjs/standard_fonts/LICENSE_LIBERATION",
    }:
        raise ValueError("The installed distribution is missing required notices")
    manifest = payload / "distribution.json"
    write_json(manifest, {"schema": 1, "source_sha": source, "files": installed})
    shutil.copyfile(manifest, artifacts / manifest.name)


def build(source, directory, cache, *, application=False, ocr=False):
    if not re.fullmatch(r"[0-9a-f]{40}", source) or git("rev-parse", "HEAD") != source:
        raise ValueError("Check out the exact requested source revision")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Tracked source contains local changes")
    directory.mkdir()
    cache.mkdir(parents=True, exist_ok=True)
    payload = directory / "payload"
    payload.mkdir()
    artifacts = directory / "artifacts"
    artifacts.mkdir()
    components = json.loads(INVENTORY.read_text(encoding="utf-8"))["components"]
    inputs = {component["name"]: acquire(component, cache) for component in components}
    extract_runtime(inputs["CPython"], payload)
    stage_wheels(payload, inputs["uv"])
    bundled = payload / "runtime" / "python.exe"
    stage_app(bundled, source, payload, application=application)
    if ocr:
        stage_ocr(payload, cache, directory / "native")
        shutil.copyfile(payload / "ocr-build-record.json", artifacts / "ocr-build-record.json")
        shutil.copyfile(payload / "ocr/manifest.json", artifacts / "ocr-manifest.json")
        shutil.copytree(payload / "ocr-notices", artifacts / "ocr-notices")

    record = {
        "schema": 1,
        "source_sha": source,
        "lock_sha256": sha256(ROOT / "uv.lock"),
        "build_scope": "windows_application" if application else "synthetic_windows_runtime_proof",
        "signing": "unsigned",
        "bundled_ocr": ocr,
    }
    for path in (payload, artifacts):
        (path / "build-record.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        shutil.copyfile(INVENTORY, path / "components.json")
    shutil.copyfile(payload / "wheel-inventory.json", artifacts / "wheel-inventory.json")
    if application:
        inventory_distribution(payload, artifacts, source)
    compiler = directory / "inno"
    subprocess.run(
        [
            inputs["Inno Setup"],
            "/PORTABLE=1",
            "/CURRENTUSER",
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            f"/DIR={compiler}",
        ],
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=True,
        timeout=120,
    )
    subprocess.run(
        [
            compiler / "ISCC.exe",
            f"/DStageDir={payload}",
            f"/DArtifactDir={artifacts}",
            *(["/DWindowsApplication"] if application else []),
            *(["/DBundledOCR"] if ocr else []),
            ROOT / "deploy/windows/runtime-proof.iss",
        ],
        check=True,
        timeout=360,
    )
    (executable,) = artifacts.glob("*.exe")
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Exact checked-out Git source SHA")
    parser.add_argument("--build", required=True, type=Path, help="New isolated build directory")
    parser.add_argument("--cache", required=True, type=Path, help="Windows component download cache")
    parser.add_argument("--application", action="store_true", help="Build the installed application candidate")
    parser.add_argument("--ocr", action="store_true", help="Build and bundle pinned native Windows OCR")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Build this candidate on Windows x64")
    if args.ocr and not args.application:
        parser.error("--ocr requires --application")
    build(args.source, args.build.absolute(), args.cache.absolute(), application=args.application, ocr=args.ocr)


if __name__ == "__main__":
    main()
