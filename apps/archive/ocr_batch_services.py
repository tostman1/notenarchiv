"""Bounded explicit OCR batches reuse individual durable, provenance-gated jobs."""

from dataclasses import dataclass
from uuid import UUID

from django.core.exceptions import ValidationError
from django.http import Http404

from apps.archive.ocr_services import request

MAX_BATCH = 100


@dataclass(frozen=True)
class BatchResult:
    jobs: tuple
    unavailable: tuple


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
        except (Http404, ValidationError):
            unavailable.append(identifier)
        else:
            jobs.append(job.pk)
    return BatchResult(tuple(jobs), tuple(unavailable))
