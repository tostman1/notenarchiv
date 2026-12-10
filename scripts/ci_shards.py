"""Partition Linux pytest collection and verify same-candidate shard evidence."""

import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

SHARDS = (1, 2, 3)
# Rounded module times in seconds from consolidated PR CI run 48476196485.
# Every collected module is assigned, including modules without a timing yet.
SLOW_MODULE_SECONDS = {
    "test_archive_publication.py": 190,
    "test_backup.py": 330,
    "test_clean_restoration.py": 96,
    "test_conductor_publication.py": 35,
    "test_enhancement_workflow.py": 47,
    "test_excerpt_publication.py": 155,
    "test_export_library_publication.py": 73,
    "test_full_booklet_publication.py": 52,
    "test_generation_publication.py": 306,
    "test_inbox_assessment_migrations.py": 71,
    "test_inbox_publication.py": 63,
    "test_indexing.py": 217,
    "test_job_recovery_sqlite.py": 33,
    "test_mixed_role_preflight.py": 42,
    "test_numbered_import_migrations.py": 56,
    "test_print_publication.py": 222,
    "test_processed_content.py": 85,
    "test_project_content_publication.py": 39,
    "test_queue_sqlite.py": 88,
    "test_review_publication.py": 29,
}


def collection_digest(ids):
    return hashlib.sha256(json.dumps(sorted(ids)).encode()).hexdigest()


def partition(ids):
    counts = Counter(node_id.split("::", 1)[0] for node_id in ids)
    weights = {
        module: SLOW_MODULE_SECONDS.get(module.removeprefix("tests/"), max(1, round(count / 4)))
        for module, count in counts.items()
    }
    loads = dict.fromkeys(SHARDS, 0)
    assignments = {}
    for module in sorted(weights, key=lambda name: (-weights[name], name)):
        shard = min(SHARDS, key=loads.__getitem__)
        assignments[module] = shard
        loads[shard] += weights[module]
    return {node_id: assignments[node_id.split("::", 1)[0]] for node_id in ids}


def verify_proofs(directory, candidate):
    paths = sorted(directory.rglob("*.json"))
    expected_names = {"browser.json", "collection.json", *(f"shard-{shard}.json" for shard in SHARDS)}
    if len(paths) != len(expected_names) or {path.name for path in paths} != expected_names:
        raise ValueError("Missing or ambiguous Foundation artifacts")
    records = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in paths}
    browser = records["browser.json"]
    if set(browser) != {"candidate", "browser_cases"} or browser["candidate"] != candidate:
        raise ValueError("Browser evidence is bound to the wrong candidate")
    if type(browser["browser_cases"]) is not int or browser["browser_cases"] < 1:
        raise ValueError("Browser execution evidence is empty or invalid")
    collection = records["collection.json"]
    if set(collection) != {"candidate", "collection"} or collection["candidate"] != candidate:
        raise ValueError("Ordinary collection evidence is bound to the wrong candidate")
    full_collection = require_ids(collection["collection"])
    assignment = partition(full_collection)
    digest = collection_digest(full_collection)
    collected = []
    for shard in SHARDS:
        proof = records[f"shard-{shard}.json"]
        if (
            set(proof) != {"shard", "candidate", "collection", "executed"}
            or type(proof["shard"]) is not int
            or proof["shard"] != shard
            or proof["candidate"] != candidate
        ):
            raise ValueError(f"Shard {shard} is bound to the wrong candidate or shard")
        ids = require_ids(proof["executed"])
        if proof["collection"] != digest or any(assignment.get(item) != shard for item in ids):
            raise ValueError(f"Shard {shard} does not match the ordinary pytest collection")
        collected.extend(ids)
    if Counter(collected) != Counter(full_collection):
        raise ValueError("The complete pytest collection did not run exactly once")
    sys.stdout.write(
        f"Verified {len(collected)} pytest cases across {len(SHARDS)} shards and "
        f"{browser['browser_cases']} browser cases for {candidate['source']}\n"
    )


def require_ids(ids):
    if not isinstance(ids, list) or not ids or not all(isinstance(item, str) and item for item in ids):
        raise ValueError("Invalid or empty pytest collection evidence")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate pytest IDs in collection evidence")
    return ids


def candidate_from_checkout():
    checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if checkout != os.environ["GITHUB_SHA"]:
        raise ValueError("Checkout differs from the workflow commit")
    source = os.environ["CI_SOURCE_SHA"]
    if os.environ["GITHUB_EVENT_NAME"] == "pull_request":
        details = subprocess.check_output(["git", "cat-file", "-p", "HEAD"], text=True)
        parents = [
            line.removeprefix("parent ")
            for line in details.split("\n\n", 1)[0].splitlines()
            if line.startswith("parent ")
        ]
        if len(parents) != 2 or parents[1] != source:
            raise ValueError("PR checkout does not merge the expected head")
    elif source != checkout:
        raise ValueError("Workflow checkout differs from the expected source")
    return {
        "workspace": checkout,
        "source": source,
        "run": os.environ["GITHUB_RUN_ID"],
        "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
    }


def run_suite(target, result_path, candidate):
    import pytest

    result_path.unlink(missing_ok=True)
    if os.environ.get("PYTEST_ADDOPTS"):
        raise ValueError("Foundation requires the repository's ordinary pytest options")

    class Evidence:
        def __init__(self):
            self.collection = []
            self.selected = []
            self.setup = Counter()
            self.ready = Counter()
            self.calls = Counter()
            self.teardown = Counter()

        @pytest.hookimpl(wrapper=True, tryfirst=True)
        def pytest_collection_modifyitems(self, config, items):
            yield
            self.collection = require_ids([item.nodeid for item in items])
            if target in SHARDS:
                assignment = partition(self.collection)
                selected = [item for item in items if assignment[item.nodeid] == target]
                if not selected:
                    raise pytest.UsageError(f"Shard {target} is empty")
                config.hook.pytest_deselected(items=[item for item in items if assignment[item.nodeid] != target])
                items[:] = selected
            self.selected = [item.nodeid for item in items]

        def pytest_runtest_logreport(self, report):
            if report.when == "setup":
                self.setup[report.nodeid] += 1
                if report.passed:
                    self.ready[report.nodeid] += 1
            elif report.when == "call":
                self.calls[report.nodeid] += 1
            elif report.when == "teardown":
                self.teardown[report.nodeid] += 1

    evidence = Evidence()
    args = ["--durations=12"]
    if target == "browser":
        args.append("browser/")
    elif target == "collection":
        args.extend(["--collect-only", "-q"])
    status = pytest.main(args, plugins=[evidence])
    if status:
        return int(status)
    proof = {"candidate": candidate}
    if target == "collection":
        proof["collection"] = require_ids(evidence.collection)
    else:
        expected = Counter(require_ids(evidence.selected))
        if evidence.setup != expected or evidence.teardown != expected or evidence.calls != evidence.ready:
            raise ValueError(f"{target} did not execute its entire selection")
        if target == "browser":
            proof["browser_cases"] = evidence.calls.total()
        else:
            proof.update(shard=target, collection=collection_digest(evidence.collection), executed=evidence.selected)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(proof), encoding="utf-8")
    return 0


def main(args):
    if len(args) == 1:
        verify_proofs(Path(args[0]), candidate_from_checkout())
        return 0
    if len(args) == 2:
        target = int(args[0]) if args[0].isdigit() else args[0]
        if target in (*SHARDS, "browser", "collection"):
            return run_suite(target, Path(args[1]), candidate_from_checkout())
    raise SystemExit("Usage: ci_shards [SHARD|browser|collection] PROOF_PATH")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
