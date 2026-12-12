"""Verify an installed application using private synthetic Windows data."""

import argparse
import contextlib
import json
import os
import queue
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from config.desktop_paths import local_app_data
from core.windows_security import capabilities, current_process_token
from scripts.package_windows_runtime import sha256
from scripts.portable_runtime_smoke import check_http, require
from scripts.smoke_windows_runtime_setup import test_setup

USERNAME = "synthetic-installed-review"
ORIGIN = re.compile(r"Notenarchiv: (http://127\.0\.0\.1:[0-9]+)/")


def ready_url(process):
    observed = queue.Queue()

    def read_output():
        for line in process.stdout:
            if match := ORIGIN.fullmatch(line.strip()):
                observed.put(match[1])
        observed.put(None)

    threading.Thread(target=read_output, daemon=True).start()
    try:
        origin = observed.get(timeout=60)
    except queue.Empty:
        raise RuntimeError("The installed application did not become ready") from None
    require(origin is not None, "APPLICATION_EXITED")
    return origin


def run_application(command, root, password, *, duplicate):
    with subprocess.Popen(
        [*command, "--no-browser"],
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ) as process:
        try:
            origin = ready_url(process)
            check_http(origin, check_proxy_headers=True, username=USERNAME, password=password)
            if duplicate:
                refused = subprocess.run(
                    [*command, "--no-browser"],
                    capture_output=True,
                    timeout=15,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                require(refused.returncode == 1, "DUPLICATE_INSTALLATION_RUNNING")
            process.stdin.write("\n")
            process.stdin.flush()
            require(process.wait(timeout=40) == 0, "GRACEFUL_SHUTDOWN")
        finally:
            if process.poll() is None:
                process.kill()
    with contextlib.closing(sqlite3.connect(root / "data" / "archive.sqlite3")) as connection:
        require(
            connection.execute("SELECT owner FROM jobs_workerlease WHERE id=1").fetchone() == (None,), "WORKER_LEASE"
        )
    opener = build_opener(ProxyHandler({}))
    try:
        opener.open(origin + "/healthz", timeout=2).close()
    except URLError:
        pass
    else:
        raise RuntimeError("The installed application retained its listener after shutdown")


def command_for(install, root):
    python = install / "runtime" / "python.exe"
    script = install / "app" / "scripts" / "windows_launcher.py"
    return [python, "-I", "-B", script, "--data-root", root]


def create_account(command):
    result = subprocess.run(
        [*command, "--create-archivist", "--username", USERNAME, "--random-password"],
        text=True,
        capture_output=True,
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    require(result.returncode == 0, "ACCOUNT_BOOTSTRAP")
    password = re.search(r"random password \(shown once\): ([A-Za-z0-9]+)", result.stdout)
    require(password is not None, "RANDOM_PASSWORD")
    return password[1]


def maintenance(command, *arguments):
    observed = subprocess.run(
        [*command, *arguments],
        capture_output=True,
        text=True,
        timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    require(observed.returncode == 0, "DATABASE_MAINTENANCE")
    backup = re.search(r"Sicherung ([0-9a-f]{32}) aufbewahrt", observed.stdout)
    require(backup is not None, "RETAINED_BACKUP")
    return backup[1]


def verify_database_recovery(command, root):
    database = root / "data" / "archive.sqlite3"
    previous = sha256(database)
    backup = maintenance(command, "--update-database")
    require(sha256(root / "recovery" / backup / database.name) == previous, "BACKUP_BYTES")
    with contextlib.closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("UPDATE auth_user SET first_name = ? WHERE username = ?", ("Changed", USERNAME))
    changed = sha256(database)
    require(changed != previous, "SYNTHETIC_CHANGE")
    replaced = maintenance(command, "--restore-database", backup)
    require(sha256(database) == previous, "RESTORE_BYTES")
    require(sha256(root / "recovery" / replaced / database.name) == changed, "RETAINED_REPLACED_BYTES")


def verify(install, root):
    command = command_for(install, root)
    password = create_account(command)
    run_application(command, root, password, duplicate=True)
    verify_database_recovery(command, root)
    run_application(command, root, password, duplicate=False)


def verify_distribution(install):
    manifest = json.loads((install / "distribution.json").read_text(encoding="utf-8"))
    require(manifest["schema"] == 1, "DISTRIBUTION_SCHEMA")
    require(
        set(manifest["files"]) >= {"runtime/python.exe", "app/scripts/windows_launcher.py"}, "INSTALLED_APPLICATION"
    )
    known_generated = {"distribution.json", "unins000.dat", "unins000.exe"}
    files = {path.relative_to(install).as_posix() for path in install.rglob("*") if path.is_file()}
    require(files - known_generated == set(manifest["files"]), "INSTALLED_FILE_CLOSURE")
    for name, metadata in manifest["files"].items():
        path = install / name
        require(path.stat().st_size == metadata["size"] and sha256(path) == metadata["sha256"], "INSTALLED_FILE_BYTES")


def verify_setup(setup, scratch, root, *, hosted, bundled_ocr):
    password = None
    rejected_token = bool(capabilities(current_process_token()).token_policy_rejections)
    if rejected_token and not hosted:
        raise ValueError("Use an ordinary Windows account for installed application verification")

    def exercise(install):
        nonlocal password
        verify_distribution(install)
        command = command_for(install, root)
        result = {}
        if bundled_ocr:
            helper = Path(__file__).with_name("windows_installed_ocr_smoke.py").absolute()
            result["ocr"] = json.loads(
                subprocess.check_output(
                    [command[0], "-I", "-B", helper, install, root / "ocr-smoke"], text=True, timeout=100
                )
            )
            (root / "ocr-smoke").rmdir()
            verify_distribution(install)
        if rejected_token:
            refused = subprocess.run([*command, "--no-browser"], capture_output=True, timeout=15)
            require(refused.returncode == 1 and not (root / "data").exists(), "ADMINISTRATIVE_STARTUP_REFUSED")
            return {**result, "launcher": "administrative startup refused", "application_startup": "not exercised"}
        first = password is None
        if first:
            password = create_account(command)
        run_application(command, root, password, duplicate=first)
        if first:
            verify_database_recovery(command, root)
        return {**result, "result": "success", "server": "waitress", "existing_account": not first}

    observed = test_setup(setup, scratch, exercise=exercise)
    checksum = sha256(setup)
    result = {
        "sha256": checksum,
        "test": observed,
        "scope": "setup and administrative refusal" if rejected_token else "installed application and retained data",
        "network_isolation": "not exercised",
    }
    (setup.parent / "setup-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    sums = setup.parent / "SHA256SUMS.txt"
    files = sorted(path for path in setup.parent.rglob("*") if path.is_file() and path != sums)
    sums.write_text(
        "".join(f"{sha256(path)}  {path.relative_to(setup.parent).as_posix()}\n" for path in files), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--install", type=Path)
    mode.add_argument("--setup", type=Path)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument(
        "--hosted", action="store_true", help="Record expected launcher refusal on administrative runners"
    )
    parser.add_argument("--bundled-ocr", action="store_true", help="Verify actual installed OCR with synthetic music")
    args = parser.parse_args()
    if os.name != "nt" or (args.setup and not args.scratch):
        parser.error("Use Windows and provide a fresh scratch directory for setup verification")
    with tempfile.TemporaryDirectory(prefix="Notenarchiv-Softwaretest-", dir=local_app_data()) as temporary:
        root = Path(temporary)
        if args.setup:
            verify_setup(
                args.setup.absolute(), args.scratch.absolute(), root, hosted=args.hosted, bundled_ocr=args.bundled_ocr
            )
        else:
            verify(args.install.absolute(), root)
    sys.stdout.write(json.dumps({"result": "success", "scope": "installer verification"}) + "\n")


if __name__ == "__main__":
    main()
