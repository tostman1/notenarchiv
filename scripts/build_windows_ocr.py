"""Build and inventory a private x64 Windows Tesseract distribution."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from scripts.windows_build_inputs import ROOT, acquire, verify

PINS = ROOT / "deploy/windows/ocr-components.json"
TRIPLET = "x64-windows-static"
VCPKG_SOURCE = "https://github.com/microsoft/vcpkg.git"
WINDOWS_DLLS = frozenset(
    [
        "advapi32",
        "bcrypt",
        "comdlg32",
        "crypt32",
        "gdi32",
        "kernel32",
        "ntdll",
        "ole32",
        "oleaut32",
        "psapi",
        "secur32",
        "shell32",
        "shlwapi",
        "user32",
        "version",
        "winmm",
        "ws2_32",
    ]
)


def run(*arguments, **kwargs):
    subprocess.run(arguments, check=True, **kwargs)


def snapshot(work, executable, commit):
    source = work / "vcpkg"
    source.mkdir()
    run("git", "init", "--quiet", cwd=source)
    run("git", "fetch", "--quiet", "--depth=1", VCPKG_SOURCE, commit, cwd=source, timeout=300)
    run("git", "checkout", "--quiet", "--detach", "FETCH_HEAD", cwd=source)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    if head != commit:
        raise ValueError("The vcpkg port tree did not match the reviewed commit")
    shutil.copyfile(executable, source / "vcpkg.exe")
    return source


def native_imports(executable):
    program_files = Path(os.environ["PROGRAMFILES(X86)"])
    vswhere = program_files / "Microsoft Visual Studio/Installer/vswhere.exe"
    location = subprocess.check_output(
        [
            vswhere,
            "-latest",
            "-products",
            "*",
            "-requires",
            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property",
            "installationPath",
        ],
        text=True,
    ).strip()
    if not location:
        raise ValueError("Visual Studio's x64 C++ toolchain is required")
    visual_studio = Path(location)
    version = (visual_studio / "VC/Auxiliary/Build/Microsoft.VCToolsVersion.default.txt").read_text().strip()
    dumpbin = visual_studio / "VC/Tools/MSVC" / version / "bin/Hostx64/x64/dumpbin.exe"
    inspected = subprocess.check_output([dumpbin, "/HEADERS", "/DEPENDENTS", executable], text=True, timeout=30)
    if not re.search(r"^\s*8664 machine \(x64\)\s*$", inspected, re.MULTILINE):
        raise ValueError("Expected an x64 Tesseract executable")
    imports = sorted({name.lower() for name in re.findall(r"^\s*([\w.-]+)\.dll\s*$", inspected, re.MULTILINE | re.I)})
    if "kernel32" not in imports or set(imports) - WINDOWS_DLLS:
        raise ValueError(f"Tesseract imports unexpected libraries: {', '.join(imports)}")
    return version, [f"{name}.dll" for name in imports]


def static_components(installed, notices):
    rows = (installed / "vcpkg/status").read_text(encoding="utf-8").split("\n\n")
    collected = []
    for row in rows:
        fields = dict(line.split(": ", 1) for line in row.splitlines() if ": " in line)
        if fields.get("Architecture") != TRIPLET or "Feature" in fields:
            continue
        name, version = fields["Package"], fields["Version"]
        copyright_path = installed / TRIPLET / "share" / name / "copyright"
        notice = notices / f"{name}.txt"
        shutil.copyfile(copyright_path, notice)
        collected.append({"name": name, "version": version, "notice": notice.name})
    if not collected:
        raise ValueError("No inventory found for the static OCR dependencies")
    return sorted(collected, key=lambda item: item["name"])


def describe(path):
    with path.open("rb") as stream:
        return {"size": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def stage_ocr(payload, cache, work):
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    commits = ("vcpkg_commit", "tesseract_commit", "tessdata_commit")
    if pins["schema"] != 1 or any(not re.fullmatch(r"[a-f0-9]{40}", pins[name]) for name in commits):
        raise ValueError("Invalid OCR build input definitions")
    inputs = {record["filename"]: acquire(record, cache) for record in pins["components"]}
    work.mkdir()
    source = snapshot(work, inputs["vcpkg.exe"], pins["vcpkg_commit"])
    environment = {
        key: value for key, value in os.environ.items() if not key.upper().startswith(("VCPKG_", "X_VCPKG_"))
    }
    environment.update(VCPKG_BINARY_SOURCES="clear", VCPKG_DISABLE_METRICS="1")
    run(
        source / "vcpkg.exe",
        "install",
        "tesseract[core]",
        "--classic",
        f"--triplet={TRIPLET}",
        cwd=source,
        env=environment,
        timeout=3600,
    )
    installed = source / "installed"
    executable = installed / TRIPLET / "tools/tesseract/tesseract.exe"
    identity = subprocess.check_output([executable, "--version"], text=True, timeout=30).splitlines()[0]
    if identity.strip() != f"tesseract {pins['tesseract_version']}":
        raise ValueError("Unexpected Tesseract version")
    msvc, imports = native_imports(executable)
    native = payload / "ocr"
    notices = payload / "ocr-notices"
    (native / "bin").mkdir(parents=True)
    notices.mkdir()
    payload_exe = native / "bin/tesseract.exe"
    shutil.copyfile(executable, payload_exe)
    for record in pins["components"]:
        destination = record.get("destination")
        if destination is None:
            continue
        path = notices / Path(destination).name if destination.startswith("notices/") else native / destination
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inputs[record["filename"]], path)
        verify(path, record["sha256"])
    write_json(
        native / "manifest.json",
        {
            "version": 1,
            "platform": "windows-x64",
            "files": {
                path.relative_to(native).as_posix(): describe(path) for path in native.rglob("*") if path.is_file()
            },
        },
    )
    libraries = static_components(installed, notices)
    write_json(
        payload / "ocr-build-record.json",
        {
            "schema": 1,
            "inputs": pins,
            "components": libraries,
            "dumpbin_toolset": msvc,
            "hosted_image": {"name": os.environ.get("IMAGEOS"), "version": os.environ.get("IMAGEVERSION")},
            "system_imports": imports,
            "notices": {path.name: describe(path) for path in notices.iterdir()},
            "triplet": TRIPLET,
        },
    )
