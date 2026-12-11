import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "cli.py"


def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, check=False)


def test_demo_and_verify(tmp_path):
    demo = run("demo")
    assert demo.returncode == 0
    output = json.loads(demo.stdout)
    assert output["result"]["usable"]
    license_file = tmp_path / "synthetic.json"
    license_file.write_text(json.dumps(output["license"]), encoding="utf-8")
    verified = run(
        "verify",
        str(license_file),
        "--key-id",
        "demo",
        "--public-key-hex",
        output["public_key_hex"],
        "--today",
        "2026-12-11",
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


def test_cli_read_and_key_error(tmp_path):
    result = run(
        "verify", str(tmp_path / "missing.json"), "--key-id", "demo", "--public-key-hex", "00", "--today", "2026-12-11"
    )
    assert result.returncode == 2 and json.loads(result.stdout)["code"] == "invalid_cli_input"
