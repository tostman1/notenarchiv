"""Verify the installed desktop OCR reader and retain its NTFS read pins."""

import hashlib
import json
import os
import re
import stat
import time
from contextlib import ExitStack, contextmanager
from pathlib import PurePosixPath

from core.files import CHUNK, source_root

MANIFEST = "manifest.json"
EXECUTABLE = "bin/tesseract.exe"
LANGUAGES = frozenset({"deu", "eng"})
FIXED_FILES = frozenset({EXECUTABLE, "tessdata/configs/tsv", *(f"tessdata/{lang}.traineddata" for lang in LANGUAGES)})
MAX_MANIFEST = 32_768
MAX_FILES = 32
MAX_FILE = 64 * 1024**2
MAX_TOTAL = 128 * 1024**2


class InstalledRuntimeError(ValueError):
    def __init__(self, code="OCR_RUNTIME_UNAVAILABLE"):
        self.code = code
        super().__init__(code)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _inventory(data):
    manifest = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_pairs)
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"version", "platform", "files"}
        or type(manifest["version"]) is not int
        or manifest["version"] != 1
        or manifest["platform"] != "windows-x64"
    ):
        raise ValueError("Invalid OCR manifest")
    files = manifest["files"]
    if not isinstance(files, dict) or not files.keys() >= FIXED_FILES or len(files) > MAX_FILES:
        raise ValueError("Incomplete OCR inventory")
    for path, entry in files.items():
        if path not in FIXED_FILES and not re.fullmatch(r"bin/[a-z0-9][a-z0-9._+-]{0,95}\.dll", path):
            raise ValueError("Unexpected OCR payload path")
        if (
            not isinstance(entry, dict)
            or set(entry) != {"size", "sha256"}
            or type(entry["size"]) is not int
            or not 1 <= entry["size"] <= MAX_FILE
            or not isinstance(entry["sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"])
        ):
            raise ValueError("Invalid OCR payload entry")
    if sum(entry["size"] for entry in files.values()) > MAX_TOTAL:
        raise ValueError("OCR payload exceeds total byte limit")
    return files


def _check_entries(source, files):
    expected_files = {"": {MANIFEST}, "bin": set(), "tessdata": set(), "tessdata/configs": set()}
    expected_dirs = {"": {"bin", "tessdata"}, "bin": set(), "tessdata": {"configs"}, "tessdata/configs": set()}
    for path in files:
        item = PurePosixPath(path)
        expected_files[item.parent.as_posix()].add(item.name)
    for folder, expected in expected_files.items():
        directories = expected_dirs[folder]
        with source.directory_entries(folder) as (_, entries):
            seen = set()
            for name, info in entries:
                if name in seen:
                    raise ValueError("Duplicate OCR payload path")
                if name in directories:
                    acceptable = stat.S_ISDIR(info.st_mode)
                else:
                    acceptable = name in expected and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                if not acceptable:
                    raise ValueError("Unexpected OCR payload entry")
                seen.add(name)
            missing = (expected | directories) - seen
        if folder == "bin" and "tesseract.exe" in missing:
            raise InstalledRuntimeError("OCR_EXECUTABLE_MISSING")
        if folder == "tessdata" and any(name.endswith(".traineddata") for name in missing):
            raise InstalledRuntimeError("OCR_LANGUAGE_DATA_MISSING")
        if missing:
            raise ValueError("Incomplete OCR payload")


def _hash_file(handle, size, checkpoint):
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        checkpoint()
        chunk = os.read(handle, min(remaining, CHUNK))
        if not chunk:
            raise ValueError("Truncated OCR payload file")
        remaining -= len(chunk)
        digest.update(chunk)
    if os.read(handle, 1):
        raise ValueError("Oversized OCR payload file")
    return digest.hexdigest()


@contextmanager
def verified_runtime(root, languages, *, checkpoint):
    if not set(languages.split("+")) <= LANGUAGES:
        raise InstalledRuntimeError("OCR_LANGUAGE_DATA_MISSING")

    deadline = time.monotonic() + 15

    def validation_checkpoint():
        checkpoint()
        if time.monotonic() > deadline:
            raise ValueError("OCR validation deadline exceeded")

    with ExitStack() as stack:
        try:
            source = stack.enter_context(source_root(root))
            handle, info = stack.enter_context(source.reader(MANIFEST))
            if not 0 < info.st_size <= MAX_MANIFEST:
                raise ValueError("Invalid OCR manifest size")
            # Bound the manifest read before exposing any executable path.
            with os.fdopen(os.dup(handle), "rb") as stream:
                data = stream.read(MAX_MANIFEST + 1)
            if len(data) != info.st_size:
                raise ValueError("OCR manifest size changed")
            files = _inventory(data)
            _check_entries(source, files)
            for path, entry in files.items():
                validation_checkpoint()
                handle, info = stack.enter_context(source.reader(path))
                if info.st_size != entry["size"]:
                    raise ValueError("OCR payload size differs from manifest")
                if _hash_file(handle, info.st_size, validation_checkpoint) != entry["sha256"]:
                    raise ValueError("OCR payload failed checksum verification")
            _check_entries(source, files)
            validation_checkpoint()
        except InstalledRuntimeError:
            raise
        except (OSError, ValueError, RecursionError):
            raise InstalledRuntimeError from None
        yield root / EXECUTABLE, root / "tessdata", root / MANIFEST
