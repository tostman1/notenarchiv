import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "cli.py"


def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, check=False)


def demo_license(tmp_path):
    demo = run("demo")
    assert demo.returncode == 0
    output = json.loads(demo.stdout)
    assert output["result"]["usable"] and output["result"]["code"] == "valid"
    assert output["license"]["payload"]["schema_version"] == 2
    assert output["license"]["payload"]["deployment_type"] == "desktop"
    license_file = tmp_path / "synthetic.json"
    license_file.write_text(json.dumps(output["license"]), encoding="utf-8")
    return output, license_file


def test_demo_and_verify(tmp_path):
    output, license_file = demo_license(tmp_path)
    verified = run(
        "verify",
        str(license_file),
        "--key-id",
        "demo",
        "--public-key-hex",
        output["public_key_hex"],
        "--today",
        "2026-12-11",
        "--installation-id",
        "desktop-1",
        "--expected-major",
        "2",
        "--expected-deployment",
        "desktop",
    )
    assert verified.returncode == 0 and json.loads(verified.stdout)["usable"]
    license_file.write_bytes(b"{")
    rejected = run(
        "verify",
        str(license_file),
        "--key-id",
        "demo",
        "--public-key-hex",
        output["public_key_hex"],
        "--today",
        "2026-12-11",
    )
    assert rejected.returncode == 1 and json.loads(rejected.stdout)["code"] == "invalid_json"


def test_v2_caller_context_required(tmp_path):
    output, license_file = demo_license(tmp_path)
    missing_context = run(
        "verify",
        str(license_file),
        "--key-id",
        "demo",
        "--public-key-hex",
        output["public_key_hex"],
        "--today",
        "2026-12-11",
        "--installation-id",
        "desktop-1",
    )
    assert missing_context.returncode == 1
    assert json.loads(missing_context.stdout)["code"] == "missing_context"
    wrong_major = run(
        "verify",
        str(license_file),
        "--key-id",
        "demo",
        "--public-key-hex",
        output["public_key_hex"],
        "--today",
        "2026-12-11",
        "--installation-id",
        "desktop-1",
        "--expected-major",
        "3",
        "--expected-deployment",
        "desktop",
    )
    assert wrong_major.returncode == 1
    assert json.loads(wrong_major.stdout)["code"] == "major_mismatch"


def test_cli_read_and_key_error(tmp_path):
    result = run(
        "verify", str(tmp_path / "missing.json"), "--key-id", "demo", "--public-key-hex", "00", "--today", "2026-12-11"
    )
    assert result.returncode == 2 and json.loads(result.stdout)["code"] == "invalid_cli_input"
