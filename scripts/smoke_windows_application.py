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


def verify_setup(setup, scratch, root):
    password = None

    def exercise(install):
        nonlocal password
        command = command_for(install, root)
        first = password is None
        if first:
            password = create_account(command)
        run_application(command, root, password, duplicate=first)
        if first:
            verify_database_recovery(command, root)
        return {"result": "success", "server": "waitress", "existing_account": not first}

    observed = test_setup(setup, scratch, exercise=exercise)
    checksum = sha256(setup)
    result = {"sha256": checksum, "test": observed, "scope": "installed application and retained data"}
    (setup.parent / "setup-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (setup.parent / "SHA256SUMS.txt").write_text(f"{checksum}  {setup.name}\n", encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--install", type=Path)
    mode.add_argument("--setup", type=Path)
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    if os.name != "nt" or (args.setup and not args.scratch):
        parser.error("Use Windows and provide a fresh scratch directory for setup verification")
    with tempfile.TemporaryDirectory(prefix="Notenarchiv-Softwaretest-", dir=local_app_data()) as temporary:
        root = Path(temporary)
        if args.setup:
            verify_setup(args.setup.absolute(), args.scratch.absolute(), root)
        else:
            verify(args.install.absolute(), root)
    sys.stdout.write(json.dumps({"result": "success", "scope": "installed application startup and shutdown"}) + "\n")


if __name__ == "__main__":
    main()
