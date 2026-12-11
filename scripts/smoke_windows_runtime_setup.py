"""Install and exercise the built runtime preview in isolated Windows paths."""

import argparse
import json
import subprocess
import time
from pathlib import Path

from scripts.package_windows_runtime import sha256

EXPECTED_CHECKS = {
    "initialization",
    "single_instance",
    "loopback",
    "auth_csrf",
    "worker_shutdown",
    "sqlite_restore",
}


def install(setup, target, logfile, *, expected_exit=0):
    process = subprocess.run(
        [setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOICONS", f"/DIR={target}", f"/LOG={logfile}"],
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=120,
        check=False,
    )
    if process.returncode != expected_exit:
        raise RuntimeError(f"Setup exited with {process.returncode}, expected {expected_exit}")


def proof(target):
    python = target / "runtime" / "python.exe"
    script = target / "app" / "scripts" / "windows_runtime_proof.py"
    version = subprocess.check_output([python, "--version"], text=True).strip()
    result = json.loads(subprocess.check_output([python, "-I", "-B", script], text=True, timeout=100))
    if (
        version != "Python 3.12.16"
        or result.get("result") != "success"
        or set(result.get("checks", [])) != EXPECTED_CHECKS
        or result.get("server") != "waitress"
        or result.get("occupied_port") != "rejected"
        or result.get("untrusted_forwarded_proto") != "ignored"
    ):
        raise ValueError("The installed runtime did not satisfy the technical preview contract")
    return result


def uninstall(target):
    subprocess.run(
        [target / "unins000.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=120,
        check=True,
    )
    # Inno's detached cleanup helper removes the uninstaller after the
    # command process returns. Wait for its own cleanup before reinstalling.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            if not any(target.iterdir()):
                return
        except FileNotFoundError:
            return
        time.sleep(0.1)
    raise ValueError("The uninstaller left content in the preview's dedicated code directory")


def test_setup(setup, scratch, *, exercise=None):
    exercise = exercise or proof
    scratch.mkdir()
    target = scratch / "Notenarchiv Übung"
    data = scratch / "Synthetische Daten"
    data.mkdir()
    sentinel = data / "retained.txt"
    contents = b"Synthetic independent storage marker\n"
    sentinel.write_bytes(contents)
    occupied = scratch / "Belegter Ordner"
    occupied.mkdir()
    existing = occupied / "user-owned.txt"
    existing.write_bytes(contents)
    install(setup, occupied, scratch / "setup-refused.log", expected_exit=7)
    if list(occupied.iterdir()) != [existing] or existing.read_bytes() != contents:
        raise ValueError("Setup modified an occupied target directory")
    observed = []
    duplicate = scratch / "Zweite Vorschau"
    for action in ("fresh", "reinstall"):
        install(setup, target, scratch / f"setup-{action}.log")
        if action == "fresh":
            install(setup, duplicate, scratch / "setup-duplicate.log", expected_exit=7)
            if duplicate.exists():
                raise ValueError("Setup created another installation while the preview was registered")
        try:
            observed.append({"action": action, "runtime": exercise(target)})
        finally:
            uninstall(target)
        if sentinel.read_bytes() != contents:
            raise ValueError("Uninstall changed the isolated data marker")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    args = parser.parse_args()
    setup = args.setup.absolute()
    evidence = test_setup(setup, args.scratch.absolute())
    checksum = sha256(setup)
    report = {
        "schema": 1,
        "sha256": checksum,
        "test": evidence,
        "occupied_target_rejected": True,
        "existing_registration_rejected": True,
        "independent_data_marker_retained": True,
        "network_isolation": "not exercised",
    }
    (setup.parent / "setup-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (setup.parent / "SHA256SUMS.txt").write_text(f"{checksum}  {setup.name}\n", encoding="ascii")


if __name__ == "__main__":
    main()
