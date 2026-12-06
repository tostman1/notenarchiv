"""Bounded explicit OCR batches reuse individual durable, provenance-gated jobs."""

from dataclasses import dataclass
from uuid import UUID

from django.core.exceptions import ValidationError
from django.http import Http404

from apps.archive import models as m
from apps.archive.ocr_runtime import Unavailable
from apps.archive.ocr_services import request

MAX_BATCH = 100


def _ordered_available_base_identifiers(*, using="default", **filters):
    """Deterministic bounded scan; the MAX_BATCH+1 sentinel marks an oversize selection."""
    return list(
        m.ArchiveFile.objects.using(using)
        .filter(kind="BASE", publication_state="AVAILABLE", **filters)
        .order_by("created_at", "pk")
        .values_list("pk", flat=True)[: MAX_BATCH + 1]
    )


def request_folder(folder_id, *, using="default"):
    """Explicit exact-folder selection; reject oversize rather than silently truncate."""
    try:
        identifier = UUID(str(folder_id))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Invalid OCR folder identity.") from None
    if not m.SourceFolder.objects.using(using).filter(pk=identifier).exists():
        raise Http404
    identifiers = _ordered_available_base_identifiers(source_version__source_file__folder_id=identifier, using=using)
    return request_batch(identifiers, using=using)


def request_archive(*, using="default"):
    """Explicit bounded whole-archive selection.

    Scans at most MAX_BATCH+1 available BASE publications in deterministic order.
    An empty or oversize selection is rejected before any queue write; larger
    archives require explicit bounded review-queue or exact-folder selections.
    """
    identifiers = _ordered_available_base_identifiers(using=using)
    if not 1 <= len(identifiers) <= MAX_BATCH:
        raise ValidationError("Invalid OCR batch size.")
    return request_batch(identifiers, using=using)


@dataclass(frozen=True)
class BatchResult:
    jobs: tuple
    unavailable: tuple
    runtime_error: str = ""


def request_batch(file_ids, *, using="default"):
    """Explicit partial result; never claim an unavailable source was queued.

    Each job retains existing input verification, caching, cancellation and worker
    ownership. No long transaction surrounds provenance checks or queue writes.
    All identifiers are validated before the first durable effect.
    """
    if not isinstance(file_ids, (list, tuple)) or not 1 <= len(file_ids) <= MAX_BATCH:
        raise ValidationError("Invalid OCR batch size.")
    try:
        identifiers = tuple(dict.fromkeys(UUID(str(value)) for value in file_ids))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Invalid OCR batch identity.") from None
    jobs, unavailable = [], []
    for identifier in identifiers:
        try:
            job = request(identifier, using=using)
        except Unavailable as failure:
            return BatchResult(tuple(jobs), tuple(unavailable), failure.code)
        except (Http404, ValidationError):
            unavailable.append(identifier)
        else:
            jobs.append(job.pk)
    return BatchResult(tuple(jobs), tuple(unavailable))
