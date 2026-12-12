"""Additive native intent compatibility and fenced evidence history."""

from uuid import UUID, uuid4

import pytest
from django.db import connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from apps.jobs.models import Job, OperationIntent
from apps.jobs.services import lifecycle, native_evidence, queue, worker
from tests.test_queue import validate_synthetic
from tests.test_queue_sqlite import sqlite_queue as _sqlite_fixture

sqlite_queue = _sqlite_fixture
KEY = "archive:test"
PAYLOAD = {"operation_id": "unchanged", "path": "partitur.pdf"}
RESULT = {"path": "partitur.pdf"}
JOB_ID = UUID(int=0)


def _evidence(attempt, *, file_id=None, job_id=JOB_ID):
    return {
        "version": 1,
        "root": {"volume": "1" * 16, "file_id": "2" * 32},
        "stage": {
            "volume": "1" * 16,
            "file_id": file_id or f"{attempt:032x}",
            "path": f".staging/{job_id.hex}/attempt-{attempt}.pdf",
        },
        "target": "partitur.pdf",
        "sha256": "a" * 64,
        "size": 37,
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [("version", True), ("target", ".staging/proof.pdf"), ("sha256", "z" * 64), ("size", 2**63)],
)
def test_native_evidence_rejects_bad_fields(field, value):
    with pytest.raises(ValueError):
        native_evidence.validate({**_evidence(1), field: value}, 1, job_id=JOB_ID)


def test_native_evidence_binds_attempt_and_retains_bounded_history():
    with pytest.raises(ValueError, match="exact attempt"):
        native_evidence.for_attempt({}, 2, _evidence(1), job_id=JOB_ID)
    history = {}
    for attempt in range(1, 6):
        history = native_evidence.for_attempt(history, attempt, _evidence(attempt), job_id=JOB_ID)
    with pytest.raises(ValueError, match="attempt limit"):
        native_evidence.for_attempt(history, 6, _evidence(6), job_id=JOB_ID)
    with pytest.raises(ValueError, match="cannot change"):
        native_evidence.for_attempt(history, 1, _evidence(1, file_id="f" * 32), job_id=JOB_ID)
    assert history == {str(number): _evidence(number) for number in range(1, 6)}


def test_current_intents_keep_legacy_receipts_after_migration(sqlite_queue):
    alias, _second = sqlite_queue
    database = connections[alias]
    previous = ("jobs", "0004_alter_job_kind")
    current = ("jobs", "0005_operationintent_native_evidence")
    executor = MigrationExecutor(database)
    executor.migrate([previous])
    old = executor.loader.project_state([previous]).apps
    try:
        job = old.get_model("jobs", "Job").objects.using(alias).create(kind="INTEGRITY_CHECK")
        intent_id = uuid4()
        old.get_model("jobs", "OperationIntent").objects.using(alias).create(
            pk=intent_id,
            job=job,
            key=KEY,
            attempt=1,
            payload=PAYLOAD,
            result=RESULT,
            state="APPLIED",
        )
    finally:
        MigrationExecutor(database).migrate([current])
    migrated = OperationIntent.objects.using(alias).get(pk=intent_id)
    assert (migrated.key, migrated.payload, migrated.result, migrated.attempt, migrated.state) == (
        KEY,
        PAYLOAD,
        RESULT,
        1,
        "APPLIED",
    )
    assert migrated.native_evidence == {}


def test_native_intent_persists_each_attempt_without_mutating_meaning(sqlite_queue, tmp_path, monkeypatch):
    alias, _second = sqlite_queue
    job = queue.enqueue(Job.Kind.INTEGRITY_CHECK, {"value": 1}, using=alias)

    def evidence(number, **kwargs):
        return _evidence(number, job_id=job.pk, **kwargs)

    def run(ctx):
        number = ctx.attempt_number
        written = evidence(number)

        def apply():
            assert not connections[ctx.using].in_atomic_block
            row = OperationIntent.objects.using(ctx.using).get(job_id=ctx.job_id, key=KEY)
            assert row.state == OperationIntent.State.PENDING
            assert row.native_evidence == {str(n): evidence(n) for n in range(1, number + 1)}
            if number == 1:
                raise lifecycle.NoEffect("Synthetic pre-effect stop")
            return RESULT

        invalid = _evidence(number)
        with pytest.raises(ValueError, match="fenced job"):
            ctx.publish(KEY, PAYLOAD, lambda: pytest.fail("A foreign stage must not run"), native_evidence=invalid)
        if number == 1:
            with (
                transaction.atomic(using=ctx.using),
                pytest.raises(RuntimeError, match="independent transaction"),
            ):
                ctx.publish(KEY, PAYLOAD, apply, native_evidence=written)
            assert not OperationIntent.objects.using(ctx.using).filter(job_id=ctx.job_id).exists()
            with pytest.raises(lifecycle.NoEffect):
                ctx.publish(KEY, PAYLOAD, apply, native_evidence=written)
            with pytest.raises(ValueError, match="cannot change within an attempt"):
                ctx.publish(KEY, PAYLOAD, apply, native_evidence=evidence(1, file_id="f" * 32))
            raise lifecycle.RetryableFailure()
        for field, value in (("target", "andere.pdf"), ("sha256", "b" * 64), ("size", 38)):
            with pytest.raises(ValueError, match="cannot change target, digest or size"):
                ctx.publish(
                    KEY,
                    PAYLOAD,
                    lambda: pytest.fail("Changed publication meaning must not run"),
                    native_evidence={**written, field: value},
                )
        assert ctx.publish(KEY, PAYLOAD, apply, native_evidence=written) == RESULT
        with pytest.raises(ValueError, match="fenced job"):
            ctx.publish(
                KEY, PAYLOAD, lambda: pytest.fail("An APPLIED foreign stage must not run"), native_evidence=invalid
            )
        with pytest.raises(ValueError, match="exact attempt"):
            ctx.publish(KEY, PAYLOAD, apply, native_evidence=evidence(1))
        with pytest.raises(ValueError, match="acknowledged attempt"):
            ctx.publish(KEY, PAYLOAD, apply, native_evidence=evidence(2, file_id="f" * 32))
        with pytest.raises(ValueError, match="cannot change meaning"):
            ctx.publish(KEY, PAYLOAD, apply)

    monkeypatch.setitem(queue.HANDLERS, Job.Kind.INTEGRITY_CHECK, queue.Handler(validate_synthetic, run, True, 2))
    lock_path = tmp_path / "worker.lock"
    worker.run_worker(lock_path, once=True, using=alias)
    pending = job.operations.using(alias).get()
    assert pending.state == OperationIntent.State.ABANDONED
    assert pending.native_evidence == {"1": evidence(1)}
    Job.objects.using(alias).filter(pk=job.pk).update(available_at=timezone.now())
    worker.run_worker(lock_path, once=True, using=alias)
    pending.refresh_from_db(using=alias)
    job.refresh_from_db(using=alias)
    assert job.status == Job.Status.SUCCEEDED and job.attempt == 2
    assert (pending.key, pending.payload, pending.result, pending.state) == (KEY, PAYLOAD, RESULT, "APPLIED")
    assert pending.native_evidence == {"1": evidence(1), "2": evidence(2)}
