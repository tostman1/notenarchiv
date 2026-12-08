"""Optional, read-only-source assessment on the existing single worker."""

import os
import time
from io import BytesIO
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import F
from PIL import Image

from apps.archive import models as m
from apps.archive import preview_services, services
from apps.jobs.models import Job
from apps.jobs.services import lifecycle, queue
from core import files
from core.document_assessment import ALGORITHM, MAX_PAGES, WINDOW_PAGES, assess
from core.pdf import Limits, PdfError, Processor
from core.pdf.recovery import prune
from core.visual_similarity import aspect_bucket, vertical_bucket


def _validate(payload):
    if set(payload) != {"file", "source", "algorithm", "start"} or payload["algorithm"] != ALGORITHM:
        raise ValueError("Invalid assessment authorization")
    start = payload["start"]
    if type(start) is not int or not 0 <= start < MAX_PAGES or start % WINDOW_PAGES:
        raise ValueError("Invalid assessment window")
    return {
        "file": str(UUID(payload["file"])),
        "source": str(UUID(payload["source"])),
        "algorithm": ALGORITHM,
        "start": start,
    }


def _rows(file, using):
    return m.PageAssessment.objects.using(using).filter(source_version_id=file.source_version_id, algorithm=ALGORITHM)


def _source(file_id, using):
    file = preview_services.preview_file(file_id, using=using)
    if file.kind != "BASE":
        raise services.ArchiveConflict()
    return file


def enqueue(file_id, *, actor, start=0, using="default"):
    services._actor(actor, using)
    with transaction.atomic(using=using):
        if not m.ArchiveFile.objects.using(using).filter(pk=file_id).update(revision=F("revision")):
            raise services.ArchiveConflict()
        file = _source(file_id, using)
        end = min(start + WINDOW_PAGES, len(file.source_version.page_info), MAX_PAGES)
        if not 0 <= start < end or start % WINDOW_PAGES:
            raise services.ArchiveConflict()
        if _rows(file, using).filter(page__gte=start, page__lt=end).count() >= end - start:
            return None
        payload = {"file": str(file.pk), "source": str(file.source_version_id), "algorithm": ALGORITHM, "start": start}
        pending = (
            Job.objects.using(using)
            .filter(kind=Job.Kind.SCAN_ASSESS, status__in=[Job.Status.QUEUED, Job.Status.RUNNING], payload=payload)
            .first()
        )
        return pending or queue.enqueue(Job.Kind.SCAN_ASSESS, payload, using=using)


def _scratch():
    return Path(settings.DIAGNOSTIC_LOG_DIR).parent / "assessment-scratch"


def _processor(checkpoint):
    scratch = _scratch()
    scratch.mkdir(mode=0o700, exist_ok=True)
    if any(scratch.iterdir()):
        raise lifecycle.ReviewRequired("Assessment scratch requires process ownership review.")
    return Processor(
        scratch,
        checkpoint=checkpoint,
        limits=Limits(
            max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
            max_pixels=min(settings.PDF_MAX_RENDER_PIXELS, 1_000_000),
            max_output_bytes=4_000_000,
            memory_bytes=268_435_456,
            timeout_seconds=18,
            cpu_seconds=12,
        ),
    )


def measure_page(processor, data, index, info):
    raster, metadata = processor.assessment_raster(data, index)
    with Image.open(BytesIO(raster)) as image:
        assessment = assess(image, rotation=info.rotation, crop_box_differs=info.crop_box != info.media_box)
    measurements, warnings = assessment.measurements, list(assessment.warnings)
    measurements["size_mm"] = [round(value, 1) for value in info.size_mm]
    measurements["paper"] = info.paper
    if source := metadata.get("source_raster"):
        measurements["source_raster"] = source
        if min(source["dpi"]) < 150:
            warnings.append("LOW_SOURCE_DPI")
    return {
        "measurements": measurements,
        "warnings": warnings,
        "fingerprint": assessment.fingerprint,
        "aspect_bucket": aspect_bucket(measurements["ink_aspect"]) if assessment.fingerprint else None,
        "vertical_bucket": vertical_bucket(assessment.fingerprint) if assessment.fingerprint else None,
    }


def run(context):
    using = context.using
    file = _source(context.payload["file"], using)
    if str(file.source_version_id) != context.payload["source"]:
        raise services.ArchiveConflict()
    start = context.payload["start"]
    end = min(start + WINDOW_PAGES, len(file.source_version.page_info), MAX_PAGES)
    if start >= end:
        raise services.ArchiveConflict()
    rows = _rows(file, using)
    done = set(rows.filter(page__gte=start, page__lt=end).values_list("page", flat=True))
    missing = [index for index in range(start, end) if index not in done]
    if not missing:
        return

    data = preview_services.preview_bytes(file)
    processor = _processor(context.checkpoint)
    document = processor.inspect(data)
    if document.sha256 != file.sha256 or len(document.pages) != len(file.source_version.page_info):
        raise services.ArchiveConflict()
    identical = (
        m.PageAssessment.objects.using(using)
        .filter(algorithm=ALGORITHM, source_version__sha256=file.sha256, source_version__byte_size=file.byte_size)
        .exclude(source_version_id=file.source_version_id)
        .order_by("source_version_id", "page")
    )
    deadline = time.monotonic() + 360
    for index in missing:
        context.checkpoint(len(done) * 100 // (end - start))
        if time.monotonic() >= deadline:
            raise lifecycle.RetryableFailure("Assessment window expired")
        info = document.pages[index]
        values = (
            identical.filter(page=index)
            .values("measurements", "warnings", "fingerprint", "aspect_bucket", "vertical_bucket")
            .first()
        )
        if values is None or "UNASSESSED" in values["warnings"]:
            values = _measure_or_limit(processor, data, index, info)
        context.commit_metadata(
            lambda index=index, values=values: rows.get_or_create(
                page=index, source_version_id=file.source_version_id, algorithm=ALGORITHM, defaults=values
            )
        )
        done.add(index)


def _measure_or_limit(processor, data, index, info):
    try:
        return measure_page(processor, data, index, info)
    except PdfError as error:
        # A parser timeout is reported only after verified process termination.
        if error.code not in {"LIMIT_EXCEEDED", "TIMEOUT", "UNSUPPORTED_ANNOTATION", "INVALID_PDF"}:
            raise
        return {
            "measurements": {"size_mm": [round(value, 1) for value in info.size_mm], "paper": info.paper},
            "warnings": ["UNASSESSED"],
            "fingerprint": None,
            "aspect_bucket": None,
            "vertical_bucket": None,
        }


def recover_cleanup(context):
    context.checkpoint()
    scratch = _scratch()
    if not scratch.exists():
        return
    if os.name == "posix":
        with files.Root(scratch.parent, writable=True) as root:
            prune(root, scratch.name)
    if any(scratch.iterdir()):
        raise lifecycle.ReviewRequired("Assessment scratch requires process ownership review.")
    context.checkpoint()


def register():
    queue.HANDLERS[Job.Kind.SCAN_ASSESS] = queue.Handler(
        _validate, run, idempotent=True, max_attempts=3, recover_cleanup=recover_cleanup
    )
