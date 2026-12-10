"""Foundation accepts only fresh, complete execution for the exact checkout."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import ci_shards


@pytest.fixture
def foundation_proofs(tmp_path):
    candidate = {"workspace": "w", "source": "s", "run": "1", "attempt": "2"}
    ids = [f"tests/test_{n}.py::test_example" for n in range(6)]
    assignment = ci_shards.partition(ids)
    browser = {"candidate": candidate, "browser_cases": 1}
    collection = {"candidate": candidate, "collection": ids}
    (tmp_path / "browser.json").write_text(json.dumps(browser), encoding="utf-8")
    (tmp_path / "collection.json").write_text(json.dumps(collection), encoding="utf-8")
    for shard in ci_shards.SHARDS:
        proof = {
            "shard": shard,
            "candidate": candidate,
            "collection": ci_shards.collection_digest(ids),
            "executed": [node_id for node_id in ids if assignment[node_id] == shard],
        }
        (tmp_path / f"shard-{shard}.json").write_text(json.dumps(proof), encoding="utf-8")
    return tmp_path, candidate


def test_complete_exact_attempt_is_accepted(foundation_proofs):
    ci_shards.verify_proofs(*foundation_proofs)


@pytest.mark.parametrize("missing", ["browser", "collection", "shard-1", "shard-2", "shard-3"])
def test_missing_foundation_job_cannot_pass(foundation_proofs, missing):
    root, candidate = foundation_proofs
    (root / f"{missing}.json").unlink()
    with pytest.raises(ValueError, match="Missing or ambiguous"):
        ci_shards.verify_proofs(root, candidate)


@pytest.mark.parametrize("proof_name", ["browser", "collection", "shard-1"])
@pytest.mark.parametrize("field", ["workspace", "source", "run", "attempt"])
def test_stale_evidence_cannot_pass(foundation_proofs, proof_name, field):
    root, candidate = foundation_proofs
    path = root / f"{proof_name}.json"
    proof = json.loads(path.read_text(encoding="utf-8"))
    proof["candidate"][field] = "stale"
    path.write_text(json.dumps(proof), encoding="utf-8")
    with pytest.raises(ValueError, match="wrong candidate"):
        ci_shards.verify_proofs(root, candidate)


def test_partial_shard_cannot_pass(foundation_proofs):
    root, candidate = foundation_proofs
    path = root / "shard-1.json"
    proof = json.loads(path.read_text(encoding="utf-8"))
    proof["executed"].pop()
    path.write_text(json.dumps(proof), encoding="utf-8")
    with pytest.raises(ValueError, match="did not run exactly once"):
        ci_shards.verify_proofs(root, candidate)


def test_inclusion_of_new_module_is_verified(foundation_proofs):
    root, candidate = foundation_proofs
    path = root / "collection.json"
    proof = json.loads(path.read_text(encoding="utf-8"))
    new_test = "tests/test_new.py::test_new"
    proof["collection"].append(new_test)
    assert new_test in ci_shards.partition(list(reversed(proof["collection"])))
    path.write_text(json.dumps(proof), encoding="utf-8")
    with pytest.raises(ValueError, match="ordinary pytest collection"):
        ci_shards.verify_proofs(root, candidate)


def test_pytest_setup_only_cannot_produce_execution_evidence(tmp_path):
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = --setup-only\n", encoding="utf-8")
    for number in range(3):
        (tmp_path / f"test_{number}.py").write_text("def test_case():\n    assert False\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from pathlib import Path; from scripts.ci_shards import run_suite; "
            "raise SystemExit(run_suite(1, Path('proof.json'), {}))",
        ],
        cwd=tmp_path,
        env={
            **os.environ,
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
            "PYTEST_ADDOPTS": "",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "did not execute its entire selection" in result.stderr
    assert not (tmp_path / "proof.json").exists()
