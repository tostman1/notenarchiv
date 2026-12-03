"""Durable, read-only full-byte verification of published archive files."""

from django.conf import settings
from django.db import transaction
from django.db.models import F, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from apps.archive import models as m
from apps.jobs.models import Job, OperationIntent
from apps.jobs.services import queue
from core import preview
from core.files import FileError
from core.paths import relative_path

MAX_FILES = 10000


def latest_results(job, *, using="default"):
    """One latest completed check per file; retain all historical receipts.

    The selection limit bounds files, not revision receipts accumulated across
    attempts. Let SQLite select the newest receipt per file before streaming;
    never slice the historical receipt set and silently hide later failures.
    """
    return (
        OperationIntent.objects.using(using)
        .filter(job_id=job.pk, state="APPLIED", key__startswith="integrity:")
        .annotate(
            latest=Window(
                expression=RowNumber(),
                partition_by=[F("payload__file_id")],
                order_by=[F("created_at").desc(), F("pk").desc()],
            )
        )
        .filter(latest=1)
        .order_by()
        .values_list("result", flat=True)
        .iterator(chunk_size=1)
    )


def validate_payload(payload):
    if not isinstance(payload, dict) or set(payload) != {"folder"}:
        raise ValueError("Invalid integrity selection")
    return {"folder": relative_path(payload["folder"], allow_root=True)}


def _files(folder, using):
    files = m.ArchiveFile.objects.using(using).exclude(publication_state="UNPUBLISHED")
    if folder:
        files = files.filter(source_version__source_file__folder__relative_path=folder)
    return files.order_by("pk")


def request(folder="", *, using="default"):
    """Queue an explicit whole-archive or exact-source-folder check, never repair."""
    payload = validate_payload({"folder": folder})
    with transaction.atomic(using=using):
        if _files(payload["folder"], using).count() > MAX_FILES:
            raise ValueError("Integrity selection exceeds limit")
        existing = (
            Job.objects.using(using)
            .filter(kind=Job.Kind.INTEGRITY_CHECK, status__in=["QUEUED", "RUNNING"], payload=payload)
            .first()
        )
        return existing or queue.enqueue(Job.Kind.INTEGRITY_CHECK, payload, using=using)


class _Discard:
    def write(self, data):
        return len(data)


def _verify(file, checkpoint):
    """Hash every byte through the existing handle-validated bounded reader."""
    try:
        preview.copy_snapshot(
            settings.CURATED_DIR if file.root_kind == "CLEAN" else settings.PROCESSED_DIR,
            file.relative_path,
            _Discard(),
            maximum=min(settings.PDF_MAX_BYTES, 104_857_600),
            sha256=file.sha256,
            size=file.byte_size,
            checkpoint=checkpoint,
        )
    except FileNotFoundError:
        return "MISSING"
    except FileError as error:
        return "CHANGED" if error.code == "CONTENT_CHANGED" else "UNSAFE_OR_UNREADABLE"
    except (OSError, ValueError):
        return "UNSAFE_OR_UNREADABLE"
    return "VERIFIED"


def run(context):
    job = Job.objects.using(context.using).get(pk=context.job_id)
    files = _files(context.payload["folder"], context.using).filter(created_at__lte=job.created_at)
    count = files.count()
    if count > MAX_FILES:
        raise ValueError("Integrity selection exceeds limit")
    for number, file in enumerate(files.iterator(chunk_size=1), 1):
        context.checkpoint(int((number - 1) * 95 / max(count, 1)))
        key = f"integrity:{file.pk}:{file.revision}"
        if job.operations.using(context.using).filter(key=key, state="APPLIED").exists():
            continue
        state = _verify(file, context.checkpoint)

        def record(file=file, key=key, state=state):
            # A stale check must never describe changed metadata as verified.
            current = (
                m.ArchiveFile.objects.using(context.using)
                .filter(
                    pk=file.pk,
                    revision=file.revision,
                    sha256=file.sha256,
                    byte_size=file.byte_size,
                    relative_path=file.relative_path,
                    root_kind=file.root_kind,
                    publication_state=file.publication_state,
                )
                .exists()
            )
            OperationIntent.objects.using(context.using).get_or_create(
                job_id=context.job_id,
                key=key,
                defaults={
                    "attempt": context.attempt_number,
                    "state": "APPLIED",
                    "payload": {"file_id": str(file.pk), "revision": file.revision},
                    "result": {"state": state if current else "STALE", "checked_at": timezone.now().isoformat()},
                },
            )

        context.commit_metadata(record)


def register():
    queue.HANDLERS[Job.Kind.INTEGRITY_CHECK] = queue.Handler(validate_payload, run, idempotent=True, max_attempts=3)
