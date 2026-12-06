"""Preview authorization/availability, separate from review and recognition."""

from pathlib import Path

from django.conf import settings
from django.db.models import Q
from django.http import Http404

from apps.archive.models import ArchiveAssignment, ArchiveFile
from core.locking import ProcessLock
from core.pdf.api import Processor
from core.pdf.types import Limits
from core.preview import snapshot


def preview_file(file_id, *, using="default"):
    derivative = (
        ArchiveFile.objects.using(using)
        .usable()
        .filter(
            pk=file_id,
            kind="DERIVATIVE",
            root_kind="PROCESSED",
            assignments__in=ArchiveAssignment.objects.using(using).usable(),
        )
        .select_related("source_version", "publication_operation__intent")
        .first()
    )
    if derivative is not None:
        from apps.archive.library_services import verify_file

        if not verify_file(derivative):
            raise Http404
        return derivative
    file = (
        ArchiveFile.objects.using(using)
        .select_related("source_version__source_file", "publication_operation__intent")
        .filter(
            Q(root_kind="CLEAN", kind="BASE")
            | Q(
                root_kind="PROCESSED",
                kind="DERIVATIVE",
                enhancement_result__isnull=False,
                review_state__in=["PENDING", "APPROVAL_REQUESTED"],
            ),
            pk=file_id,
            publication_state="AVAILABLE",
            source_version__pdf_state="VALID",
            publication_operation__state="APPLIED",
            publication_operation__intent__state="APPLIED",
            review_state__in=["PENDING", "APPROVAL_REQUESTED", "CONFIRMED"],
        )
        .first()
    )
    if file is None:
        raise Http404
    operation = file.publication_operation
    if (
        operation.archive_file_id != file.pk
        or operation.expected_receipt
        != {"root": file.root_kind, "path": file.relative_path, "sha256": file.sha256, "size": file.byte_size}
        or operation.intent.result != operation.expected_receipt
        or operation.intent.payload != operation.effect_payload
        or operation.intent.key != operation.effect_key
        or (
            file.kind == "BASE"
            and (file.sha256, file.byte_size) != (file.source_version.sha256, file.source_version.byte_size)
        )
    ):
        raise Http404
    return file


def preview_bytes(file):
    return snapshot(
        settings.CURATED_DIR if file.root_kind == "CLEAN" else settings.PROCESSED_DIR,
        file.relative_path,
        maximum=min(settings.PDF_MAX_BYTES, 104_857_600),
        sha256=file.sha256,
        size=file.byte_size,
    )


def thumbnail(file, page):
    if not 1 <= page <= min(len(file.source_version.page_info), 500):
        raise Http404
    # No persistent cache or unbounded scratch growth. A nonblocking shared OS
    # lock bounds native preview work to one request across web processes.
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_pixels=min(settings.PDF_MAX_RENDER_PIXELS, 262_144),
                max_output_bytes=1_048_576,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        return processor.thumbnail(preview_bytes(file), page=page - 1, max_edge=256)


def ocr_excerpt(file, evidence_id):
    """Render the exact OCR selection from authenticated, hash-verified source bytes."""
    from django.shortcuts import get_object_or_404

    from apps.archive.models import OcrPageEvidence

    evidence = get_object_or_404(OcrPageEvidence, pk=evidence_id, source_version_id=file.source_version_id)
    if file.kind != "BASE" or evidence.evidence.get("sha256") != file.sha256:
        raise Http404
    selection = evidence.evidence
    if "bounds" not in selection or "orientation" not in selection:
        raise Http404
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_pixels=min(settings.PDF_MAX_RENDER_PIXELS, 4_000_000),
                max_output_bytes=4_194_304,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        logical = processor.logical_pages(
            [preview_bytes(file)],
            [
                {
                    "input": 0,
                    "page": evidence.page,
                    "bounds": selection["bounds"],
                    "orientation": selection["orientation"],
                }
            ],
        )
        return processor.render(logical, 0, dpi=100)


def region_excerpt(file, revision_id):
    """Preview an exact saved revision without making unconfirmed music usable."""
    from django.shortcuts import get_object_or_404

    from apps.archive.models import PageRegionRevision

    if file.kind != "BASE":
        raise Http404
    revision = get_object_or_404(
        PageRegionRevision.objects.select_related("region__source_page"),
        pk=revision_id,
        region__source_page__source_version_id=file.source_version_id,
    )
    page = revision.region.source_page
    if page.original_crop_box is None or revision.page_fingerprint != page.geometry_fingerprint:
        raise Http404
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_pixels=min(settings.PDF_MAX_RENDER_PIXELS, 4_000_000),
                max_output_bytes=4_194_304,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        logical = processor.logical_pages(
            [preview_bytes(file)],
            [{"input": 0, "page": page.page_index, "bounds": revision.bounds_points, "orientation": 0}],
        )
        return processor.render(logical, 0, dpi=100)


def region_sequence(file, revision_ids, *, orientations=None):
    """Build a temporary ordered inspection preview, not an approved export."""
    from uuid import UUID

    from apps.archive.models import PageRegionRevision

    if file.kind != "BASE" or not isinstance(revision_ids, list) or not 1 <= len(revision_ids) <= 16:
        raise Http404
    try:
        identifiers = [UUID(str(value)) for value in revision_ids]
    except (ValueError, TypeError, AttributeError):
        raise Http404 from None
    if orientations is None:
        orientations = [0] * len(identifiers)
    if (
        not isinstance(orientations, (list, tuple))
        or len(orientations) != len(identifiers)
        or any(type(value) is not int or value not in (0, 90, 180, 270) for value in orientations)
    ):
        raise Http404
    revisions = {
        item.pk: item
        for item in PageRegionRevision.objects.select_related("region__source_page").filter(
            pk__in=identifiers,
            region__source_page__source_version_id=file.source_version_id,
        )
    }
    selections = []
    for identifier, orientation in zip(identifiers, orientations, strict=True):
        revision = revisions.get(identifier)
        if revision is None:
            raise Http404
        page = revision.region.source_page
        if page.original_crop_box is None or revision.page_fingerprint != page.geometry_fingerprint:
            raise Http404
        selections.append(
            {"input": 0, "page": page.page_index, "bounds": revision.bounds_points, "orientation": orientation}
        )
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_output_bytes=16_777_216,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        return processor.logical_pages([preview_bytes(file)], selections)


def whole_page_sequence(file, page_indices, *, orientations=None):
    """Inspect explicit intact source pages without regions or approval writes."""
    from apps.archive.models import SourcePage
    from core.page_geometry import PageGeometry

    if (
        file.kind != "BASE"
        or not isinstance(page_indices, list)
        or not 1 <= len(page_indices) <= 500
        or any(type(index) is not int or not 0 <= index < 500 for index in page_indices)
    ):
        raise Http404
    if orientations is None:
        orientations = [0] * len(page_indices)
    if (
        not isinstance(orientations, (list, tuple))
        or len(orientations) != len(page_indices)
        or any(type(value) is not int or value not in (0, 90, 180, 270) for value in orientations)
    ):
        raise Http404
    pages = {
        page.page_index: page
        for page in SourcePage.objects.filter(source_version_id=file.source_version_id, page_index__in=page_indices)
    }
    selections = []
    for index, orientation in zip(page_indices, orientations, strict=True):
        page = pages.get(index)
        if page is None or page.original_crop_box is None:
            raise Http404
        geometry = PageGeometry(page.media_box, page.original_crop_box, page.rotation, page.user_unit)
        selections.append(
            {"input": 0, "page": index, "bounds": list(geometry.effective_points), "orientation": orientation}
        )
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_output_bytes=16_777_216,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        return processor.logical_pages([preview_bytes(file)], selections)


def mixed_logical_sequence(file, logical_revisions):
    """Render at most 16 pinned whole-page/region occurrences from one source."""
    from core.page_geometry import PageGeometry

    if file.kind != "BASE" or not isinstance(logical_revisions, list) or not 1 <= len(logical_revisions) <= 16:
        raise Http404
    selections = []
    for logical in logical_revisions:
        if logical.region_revision_id:
            region = logical.region_revision
            page = region.region.source_page
            bounds = region.bounds_points
            if region.page_fingerprint != page.geometry_fingerprint:
                raise Http404
        elif logical.source_page_id:
            page = logical.source_page
            if page.original_crop_box is None:
                raise Http404
            bounds = list(
                PageGeometry(page.media_box, page.original_crop_box, page.rotation, page.user_unit).effective_points
            )
        else:
            raise Http404
        if (
            page.source_version_id != file.source_version_id
            or page.original_crop_box is None
            or logical.content_bounds_points != bounds
            or type(logical.orientation) is not int
            or logical.orientation not in (0, 90, 180, 270)
        ):
            raise Http404
        selections.append({"input": 0, "page": page.page_index, "bounds": bounds, "orientation": logical.orientation})
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(
            scratch,
            limits=Limits(
                max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600),
                max_output_bytes=16_777_216,
                timeout_seconds=15,
                cpu_seconds=10,
            ),
        )
        return processor.logical_pages([preview_bytes(file)], selections)
