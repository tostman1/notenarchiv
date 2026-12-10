"""Install and exercise the built runtime preview in isolated Windows paths."""

import argparse
import json
import subprocess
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


def install(setup, target, logfile):
    subprocess.run(
        [setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOICONS", f"/DIR={target}", f"/LOG={logfile}"],
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=120,
        check=True,
    )


def proof(target):
    python = target / "runtime" / "python.exe"
    script = target / "app" / "scripts" / "windows_runtime_proof.py"
    version = subprocess.check_output([python, "--version"], text=True).strip()
    result = json.loads(subprocess.check_output([python, "-I", script], text=True, timeout=100))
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
    if (target / "runtime" / "python.exe").exists() or (target / "app" / "manage.py").exists():
        raise ValueError("The uninstaller left the preview application or private runtime")


def test_setup(setup, scratch):
    scratch.mkdir()
    target = scratch / "Notenarchiv Übung"
    data = scratch / "Synthetische Daten"
    data.mkdir()
    sentinel = data / "retained.txt"
    contents = b"Synthetic independent storage marker\n"
    sentinel.write_bytes(contents)
    observed = []
    for action in ("fresh", "reinstall"):
        install(setup, target, scratch / f"setup-{action}.log")
        observed.append({"action": action, "runtime": proof(target)})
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
        "independent_data_marker_retained": True,
        "network_isolation": "not exercised",
    }
    (setup.parent / "setup-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (setup.parent / "SHA256SUMS.txt").write_text(f"{checksum}  {setup.name}\n", encoding="ascii")


if __name__ == "__main__":
    main()
