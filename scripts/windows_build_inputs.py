"""Acquire hash-pinned Windows build inputs without installing build tools."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import time
import tomllib
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "deploy" / "windows" / "components.json"
CHUNK = 1024**2
MAX_DOWNLOAD = 128 * CHUNK


def verify(path, expected):
    with path.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size > MAX_DOWNLOAD:
            raise ValueError(f"Component exceeds the download limit: {path.name}")
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {path.name}")


def acquire(component, directory):
    name, expected, url = (component[key] for key in ("filename", "sha256", "url"))
    origin = urlsplit(url)
    release_asset = origin.netloc == "github.com" and "/releases/download/" in origin.path
    ocr_source = origin.netloc == "raw.githubusercontent.com" and re.fullmatch(
        r"/tesseract-ocr/(?:tesseract|tessdata)/[0-9a-f]{40}/(?:deu\.traineddata|eng\.traineddata|LICENSE|tessdata/configs/tsv)",
        origin.path,
    )
    if (
        not re.fullmatch(r"[A-Za-z0-9._+-]+", name)
        or name in {".", ".."}
        or not re.fullmatch(r"[0-9a-f]{64}", expected)
        or origin.scheme != "https"
        or not (release_asset or ocr_source)
    ):
        raise ValueError("Invalid pinned component")
    target = directory / name
    if target.exists():
        verify(target, expected)
        return target
    with NamedTemporaryFile(dir=directory, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with urlopen(url, timeout=30) as response, temporary.open("wb") as stream:
            if urlsplit(response.geturl()).scheme != "https":
                raise ValueError("Component download must use HTTPS")
            for block in iter(lambda: response.read(CHUNK), b""):
                if stream.tell() + len(block) > MAX_DOWNLOAD:
                    raise ValueError("Component exceeds the download limit")
                stream.write(block)
        verify(temporary, expected)
        # A concurrent build can supply the same pinned bytes.
        try:
            os.link(temporary, target)
        except FileExistsError:
            verify(target, expected)
        return target
    finally:
        temporary.unlink()


def extract_runtime(path, directory):
    runtime = directory / "runtime"
    if runtime.exists() or runtime.is_symlink():
        raise ValueError("Runtime staging directory already exists")
    with TemporaryDirectory(dir=directory, prefix="runtime-") as work, tarfile.open(path, "r:gz") as archive:
        remaining = 512 * CHUNK

        def filter_member(member, destination):
            nonlocal remaining
            if not (member.isfile() or member.isdir()):
                raise ValueError("Unexpected link or device in Python runtime")
            remaining -= member.size
            if remaining < 0:
                raise ValueError("Python runtime exceeds the extraction limit")
            return tarfile.data_filter(member, destination)

        archive.extractall(work, filter=filter_member)
        candidate = Path(work) / "python"
        if not (candidate / "python.exe").is_file() or not (candidate / "LICENSE.txt").is_file():
            raise ValueError("Private Python executable or license is missing")
        # A Windows scanner can briefly hold a handle on the newly extracted
        # directory. Retry only the two Windows sharing/access errors.
        for attempt in range(8):
            try:
                candidate.rename(runtime)
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in {5, 32} or attempt == 7:
                    raise
                time.sleep(0.25)
            else:
                break


def stage_wheels(directory, uv_archive):
    with TemporaryDirectory(dir=directory, prefix="uv-") as work, ZipFile(uv_archive) as source:
        executable = next(entry for entry in source.infolist() if Path(entry.filename).name == "uv.exe")
        if executable.file_size > MAX_DOWNLOAD:
            raise ValueError("uv executable exceeds the extraction limit")
        uv = Path(work) / "uv.exe"
        with source.open(executable) as binary, uv.open("xb") as target:
            shutil.copyfileobj(binary, target, CHUNK)
        _stage_wheels(directory, uv)


def _stage_wheels(directory, uv):
    python = directory / "runtime" / "python.exe"
    identity = subprocess.check_output(
        [python, "-I", "-c", "import platform; print(platform.python_version(), platform.machine())"], text=True
    ).strip()
    if identity != "3.12.16 AMD64":
        raise ValueError("Expected the pinned Windows x64 Python interpreter")
    wheels = directory / "wheels"
    wheels.mkdir()
    requirements = directory / "requirements.txt"
    subprocess.run(
        [
            uv,
            "export",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--no-python-downloads",
            "--group",
            "windows",
            "--python",
            python,
            "--quiet",
            "--output-file",
            requirements,
        ],
        cwd=ROOT,
        check=True,
    )
    pip = [python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    locked = ["--only-binary=:all:", "--require-hashes", "-r", requirements]
    subprocess.run([*pip, "download", "--index-url", "https://pypi.org/simple", "--dest", wheels, *locked], check=True)
    with (ROOT / "uv.lock").open("rb") as stream:
        packages = tomllib.load(stream)["package"]
    applicable = {
        unquote(urlsplit(wheel["url"]).path.rsplit("/", 1)[-1]): (pkg, wheel)
        for pkg in packages
        for wheel in pkg.get("wheels", [])
    }
    inventory = []
    for path in sorted(wheels.iterdir()):
        pkg, wheel = applicable[path.name]
        sha256 = wheel["hash"].removeprefix("sha256:")
        verify(path, sha256)
        inventory.append(
            {
                "name": pkg["name"],
                "version": pkg["version"],
                "filename": path.name,
                "url": wheel["url"],
                "sha256": sha256,
            }
        )
    subprocess.run([*pip, "install", "--no-index", "--find-links", wheels, "--no-compile", *locked], check=True)
    subprocess.run([*pip, "check"], check=True)
    (directory / "wheel-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Local build workspace for downloads and runtime staging")
    parser.add_argument("--extract-runtime", action="store_true")
    parser.add_argument("--stage-wheels", action="store_true")
    args = parser.parse_args()
    directory = args.directory.absolute()
    directory.mkdir(parents=True, exist_ok=True)
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    if inventory["schema"] != 1:
        raise ValueError("Unsupported Windows component inventory schema")
    paths = {component["name"]: acquire(component, directory) for component in inventory["components"]}
    if args.extract_runtime:
        extract_runtime(paths["CPython"], directory)
    if args.stage_wheels:
        stage_wheels(directory, paths["uv"])


if __name__ == "__main__":
    main()
