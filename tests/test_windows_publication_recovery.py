"""Exercise native retained-stage recovery through the existing SQLite intent."""

import hashlib
import os
import subprocess
import sys
import threading
from pathlib import Path
from queue import Queue
from types import SimpleNamespace

import pytest
from django.db import connections
from django.utils import timezone

from apps.jobs.models import Job, OperationIntent
from apps.jobs.services import native_evidence, queue, worker
from core.files import Stage, identity, source_root
from core.windows_managed_stage import WindowsManagedStage, WindowsPublication
from tests.test_queue import validate_synthetic
from tests.test_queue_sqlite import sqlite_queue as _sqlite_fixture

sqlite_queue = _sqlite_fixture
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Native local NTFS process recovery")
KEY = "synthetic-ntfs-publish"
TARGET = "proof.pdf"
DATA = b"synthetic immutable music bytes"
DIGEST = hashlib.sha256(DATA).hexdigest()
MILESTONE = "publication-crash-point"
LOGICAL_PAYLOAD = {"path": TARGET, "sha256": DIGEST, "size": len(DATA)}
RELEASED = ("after_release", "released_corrupt", "released_replacement")
ACKNOWLEDGED = ("after_ack", *RELEASED)


def _identity_fields(info):
    volume, file_id = identity(info)
    return {"volume": f"{volume:016x}", "file_id": f"{file_id:032x}"}


def _pre_effect_payload(root, staged):
    with source_root(root) as source:
        root_id = _identity_fields(source.root_metadata())
    return {
        "version": 1,
        "root": root_id,
        "stage": {"path": staged.path, **_identity_fields(staged.info)},
        "target": TARGET,
        "size": len(DATA),
        "sha256": DIGEST,
    }


def _reopen_intent(root, operation):
    payload = native_evidence.validate(
        operation.native_evidence[str(operation.attempt)], operation.attempt, job_id=operation.job_id
    )
    with source_root(root) as source:
        assert payload["root"] == _identity_fields(source.root_metadata())
    assert payload["version"] == 1
    assert (payload["target"], payload["size"], payload["sha256"]) == (TARGET, len(DATA), DIGEST)
    expected_path = f".staging/{operation.job_id.hex}/attempt-{operation.attempt}.pdf"
    assert payload["stage"]["path"] == expected_path
    stage_id = payload["stage"]
    info = SimpleNamespace(st_dev=int(stage_id["volume"], 16), st_ino=int(stage_id["file_id"], 16))
    return WindowsPublication(Stage(expected_path, info, payload["sha256"], payload["size"]), payload["target"])


def _pause_for_parent():
    sys.stdout.write(MILESTONE + "\n")
    sys.stdout.flush()
    threading.Event().wait()


def crash_child(root, phase):
    """Run only as the test's subprocess, using the normal singleton worker."""
    root = Path(root)

    def publish(ctx):
        staged_path = f".staging/{ctx.job_id.hex}/attempt-{ctx.attempt_number}.pdf"
        (root / staged_path).parent.mkdir(parents=True)
        with WindowsManagedStage(root) as destination:
            info = destination.write_stage(staged_path, [DATA], maximum=len(DATA))
            staged = Stage(staged_path, info, DIGEST, len(DATA))
            receipt = _pre_effect_payload(root, staged)

            def effect():
                assert not connections[ctx.using].in_atomic_block
                if phase == "before_link":
                    _pause_for_parent()
                destination.publish_final(WindowsPublication(staged, TARGET))
                if phase not in ACKNOWLEDGED:
                    _pause_for_parent()
                return {"sha256": DIGEST, "path": TARGET}

            ctx.publish(KEY, LOGICAL_PAYLOAD, effect, native_evidence=receipt)
            if phase in RELEASED:
                destination.release_final_stage(WindowsPublication(staged, TARGET))
            _pause_for_parent()

    queue.HANDLERS[Job.Kind.INTEGRITY_CHECK] = queue.Handler(validate_synthetic, publish, True, 2)
    worker.run_worker(root.parent / "worker.lock", once=True)


def _kill_at_milestone(root, phase, tmp_path, alias):
    env = os.environ.copy()
    env.update(
        DJANGO_SETTINGS_MODULE="config.settings",
        NOTENARCHIV_PROFILE="local",
        NOTENARCHIV_SERVICE="worker",
        DEBUG_MODE="FALSE",
        NOTENARCHIV_LOCAL_ROOT=str(tmp_path / "synthetic-runtime"),
        DATABASE_PATH=connections[alias].settings_dict["NAME"],
    )
    script = (
        "import django,sys; django.setup(); "
        "from tests.test_windows_publication_recovery import crash_child; crash_child(*sys.argv[1:])"
    )
    with subprocess.Popen(
        [sys.executable, "-c", script, str(root), phase],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as child:
        milestone = Queue()

        def watch():
            for line in child.stdout:
                if line.rstrip() == MILESTONE:
                    milestone.put(True)
                    return
            milestone.put(False)

        thread = threading.Thread(target=watch, daemon=True)
        thread.start()
        try:
            reached = milestone.get(timeout=20)
        finally:
            child.kill()
            thread.join(timeout=10)
            _, stderr = child.communicate(timeout=10)
        assert not thread.is_alive()
        assert reached, stderr
        assert child.returncode != 0


@pytest.mark.parametrize("phase", ["before_link", "pending_link", "after_ack", "changed_pair", *RELEASED])
def test_worker_recovers_native_publication_without_replaying_link(sqlite_queue, tmp_path, monkeypatch, phase):
    alias, _second = sqlite_queue
    managed = tmp_path / "synthetic-ntfs"
    managed.mkdir()
    job = queue.enqueue(Job.Kind.INTEGRITY_CHECK, {"value": 1}, using=alias)
    _kill_at_milestone(managed, phase, tmp_path, alias)
    job.refresh_from_db(using=alias)
    pending = job.operations.using(alias).get(key=KEY)
    receipt = pending.native_evidence
    assert pending.payload == LOGICAL_PAYLOAD
    intent = _reopen_intent(managed, pending)
    assert job.status == Job.Status.RUNNING
    assert pending.state == ("APPLIED" if phase in ACKNOWLEDGED else "PENDING")
    staged = managed / intent.stage.path
    final = managed / intent.target
    if phase in RELEASED:
        assert not staged.exists()
        assert final.read_bytes() == DATA and final.stat().st_nlink == 1
    else:
        assert staged.read_bytes() == DATA
        if phase == "before_link":
            assert not final.exists() and staged.stat().st_nlink == 1
        else:
            assert final.read_bytes() == DATA and staged.stat().st_nlink == 2

    if phase == "changed_pair":
        original = managed / "original.pdf"
        os.link(staged, original)
        staged.unlink()
        final.unlink()
        final.write_bytes(DATA)
        os.link(final, staged)

    if phase == "released_corrupt":
        final.write_bytes(b"X" * len(DATA))
    elif phase == "released_replacement":
        final.rename(managed / "original.pdf")
        final.write_bytes(DATA)

    def reconcile(ctx, pending):
        assert not connections[ctx.using].in_atomic_block
        assert pending.key == KEY
        recovered = _reopen_intent(managed, pending)
        if not (managed / recovered.target).exists():
            with source_root(managed) as source:
                data, info = source.read(recovered.stage.path, maximum=len(DATA), checkpoint=ctx.checkpoint)
            assert identity(info) == identity(recovered.stage.info)
            assert hashlib.sha256(data).hexdigest() == recovered.stage.sha256
            return "ABANDONED", {}
        with WindowsManagedStage(managed) as destination:
            destination.verify_final(recovered, checkpoint=ctx.checkpoint)
        return "APPLIED", {"sha256": recovered.stage.sha256, "path": recovered.target}

    def cleanup(ctx):
        assert not connections[ctx.using].in_atomic_block
        applied = OperationIntent.objects.using(ctx.using).filter(job_id=ctx.job_id, key=KEY, state="APPLIED").first()
        if applied is not None:
            recovered = _reopen_intent(managed, applied)
            with WindowsManagedStage(managed) as destination:
                try:
                    destination.release_final_stage(recovered, checkpoint=ctx.checkpoint)
                except FileNotFoundError:
                    destination.verify_released_final(recovered, checkpoint=ctx.checkpoint)

    def resume(ctx):
        assert ctx.publish(
            KEY,
            LOGICAL_PAYLOAD,
            lambda: pytest.fail("A verified link must not replay"),
            native_evidence=receipt[str(pending.attempt)],
        ) == {"sha256": DIGEST, "path": TARGET}

    monkeypatch.setitem(
        queue.HANDLERS,
        Job.Kind.INTEGRITY_CHECK,
        queue.Handler(
            validate_synthetic,
            resume,
            idempotent=phase != "before_link",
            max_attempts=1 if phase == "before_link" else 2,
            reconcile=reconcile,
            recover_cleanup=cleanup,
        ),
    )
    worker.run_worker(tmp_path / "worker.lock", once=True, using=alias)
    pending.refresh_from_db(using=alias)
    job.refresh_from_db(using=alias)
    assert pending.payload == LOGICAL_PAYLOAD
    assert pending.native_evidence == receipt
    if phase == "before_link":
        assert pending.state == "ABANDONED" and job.status == Job.Status.FAILED
        assert staged.read_bytes() == DATA and not final.exists()
    elif phase == "changed_pair":
        assert pending.state == "REVIEW_REQUIRED" and job.status == Job.Status.REVIEW_REQUIRED
        assert staged.read_bytes() == final.read_bytes() == original.read_bytes() == DATA
    elif phase in {"released_corrupt", "released_replacement"}:
        assert pending.state == "APPLIED" and job.status == Job.Status.REVIEW_REQUIRED
        assert not staged.exists()
        if phase == "released_corrupt":
            assert final.read_bytes() == b"X" * len(DATA)
        else:
            assert final.read_bytes() == (managed / "original.pdf").read_bytes() == DATA
    else:
        assert pending.state == "APPLIED" and job.status == Job.Status.QUEUED
        assert not staged.exists() and final.read_bytes() == DATA and final.stat().st_nlink == 1
        Job.objects.using(alias).filter(pk=job.pk).update(available_at=timezone.now())
        worker.run_worker(tmp_path / "worker.lock", once=True, using=alias)
        job.refresh_from_db(using=alias)
        assert job.status == Job.Status.SUCCEEDED and job.attempt == 2
        assert job.operations.using(alias).count() == 1
