"""Verify processed bytes and create unconfirmed ordered musical proposals."""

from contextlib import contextmanager
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.content_services import propose_content
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.processed_content_models import ProcessedPage, ProcessedSelection, receipt_fingerprint
from apps.archive.services import ArchiveConflict, _actor
from core.locking import ProcessLock
from core.page_geometry import DisplayTransform, PageGeometry
from core.pdf import Limits, Processor
from core.scan_geometry import checked_corners, project_point

MAX_PROCESSED_OCCURRENCES = Limits().max_pages


@contextmanager
def preview_processor():
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        yield Processor(scratch, limits=Limits(max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600)))


def _mapped_bounds(region, receipt, output):
    source = region.region.source_page
    geometry = PageGeometry(source.media_box, source.original_crop_box, source.rotation, source.user_unit)
    display = DisplayTransform(geometry, 1)
    width, height = geometry.display_points
    pixels_x, pixels_y = receipt["source_raster"]
    output_x, output_y = receipt["output_pixels"]
    frame = checked_corners(receipt["source_corners"])
    left, bottom, right, top = region.bounds_points
    points = []
    for location in ((left, bottom), (right, bottom), (right, top), (left, top)):
        x, y = display.to_pixels(location)
        x, y = x / width, y / height
        if any(
            (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) < -1e-10
            for a, b in zip(frame, frame[1:] + frame[:1], strict=True)
        ):
            raise ValidationError("The processed frame clips the original region.")
        u, v = project_point(receipt["source_to_output_raster"], (x * pixels_x, y * pixels_y))
        recovered = project_point((*receipt["output_to_source_raster"], 1), (u, v))
        if max(abs(recovered[0] - x * pixels_x), abs(recovered[1] - y * pixels_y)) > 1e-5:
            raise ValidationError("Processed page transform does not round trip.")
        if not -1e-8 <= u <= output_x + 1e-8 or not -1e-8 <= v <= output_y + 1e-8:
            raise ValidationError("The mapped region leaves the derivative page.")
        u, v = min(output_x, max(0, u)), min(output_y, max(0, v))
        points.append((u * output[2] / output_x, (1 - v / output_y) * output[3]))
    xs, ys = zip(*points, strict=True)
    return [min(xs), min(ys), max(xs), max(ys)]


def propose_processed(
    file_id,
    edition_id,
    *,
    selections,
    expected_number,
    expected_file_revision,
    source_version_id,
    actor,
    using="default",
):
    """Create fresh logical selections. Rectangles are derivative PDF points."""
    _actor(actor, using)
    if not isinstance(selections, list) or not 1 <= len(selections) <= MAX_PROCESSED_OCCURRENCES:
        raise ValidationError("Processed occurrences exceed the supported PDF page limit.")
    file = preview_file(file_id, using=using)
    if file.kind != "DERIVATIVE" or not hasattr(file, "enhancement_result"):
        raise ValidationError("An exact published enhancement is required.")
    if file.revision != expected_file_revision or str(file.source_version_id) != str(source_version_id):
        raise ArchiveConflict()
    result = file.enhancement_result
    data = preview_bytes(file)
    with preview_processor() as processor:
        document = processor.inspect(data)
    if document.sha256 != file.sha256 or len(document.pages) != len(result.pages):
        raise ArchiveConflict()
    sources = {page.page_index: page for page in file.source_version.pages.using(using)}
    prepared = []
    digests = {}
    for item in selections:
        if not isinstance(item, dict) or item.keys() - {"name"} not in (
            {"page"},
            {"page", "bounds"},
            {"page", "map_region"},
        ):
            raise ValidationError("Invalid processed selection.")
        name = item.get("name", "")
        if not isinstance(name, str) or len(name) > 80 or "\x00" in name:
            raise ValidationError("Invalid processed selection name.")
        name = name.strip() or None
        index = item["page"]
        if type(index) is not int or not 1 <= index <= len(document.pages):
            raise ValidationError("Invalid processed page number.")
        index -= 1
        info = document.pages[index]
        receipt = result.pages[index]
        if info.rotation != 0 or info.user_unit != 1 or info.media_box != info.crop_box:
            raise ValidationError("Unsupported processed PDF page geometry.")
        if receipt.get("source_page") != index + 1 or not receipt.get("geometry"):
            raise ValidationError("The page requires a versioned processing geometry receipt.")
        source = sources.get(index)
        if source is None:
            raise ValidationError("The original source page is unavailable.")
        bounds = item.get("bounds", list(info.crop_box))
        mapped = None
        if "map_region" in item:
            mapped = (
                m.PageRegionRevision.objects.using(using)
                .filter(
                    pk=item["map_region"],
                    region__source_page=source,
                )
                .first()
            )
            if mapped is None:
                raise ValidationError("Mapped region belongs to a different source page.")
            bounds = _mapped_bounds(mapped, receipt["geometry"], info.crop_box)
        geometry = PageGeometry(info.media_box, info.crop_box, info.rotation, info.user_unit)
        if index not in digests:
            digests[index] = receipt_fingerprint(result, index)
        prepared.append(
            (
                source,
                list(info.crop_box),
                list(geometry.region(bounds).bounds),
                digests[index],
                mapped,
                name,
            )
        )
    with transaction.atomic(using=using):
        if (
            not m.ArchiveFile.objects.using(using)
            .filter(pk=file.pk, revision=file.revision)
            .update(revision=F("revision"))
        ):
            raise ArchiveConflict()
        current = (
            m.ArchiveFile.objects.using(using)
            .filter(
                pk=file.pk,
                publication_state="AVAILABLE",
                publication_operation__state="APPLIED",
                publication_operation__intent__state="APPLIED",
            )
            .exclude(review_state__in=["REJECTED", "WITHDRAWN"])
            .first()
        )
        if current is None:
            raise ArchiveConflict()
        if (current.sha256, current.byte_size, current.relative_path, current.publication_operation_id) != (
            file.sha256,
            file.byte_size,
            file.relative_path,
            file.publication_operation_id,
        ):
            raise ArchiveConflict()
        inputs = []
        bindings, logicals = {}, {}
        for source, full, bounds, digest, mapped, name in prepared:
            key = (source.pk, tuple(bounds), mapped.pk if mapped else None, name)
            if key in logicals:
                inputs.append((logicals[key], file.pk))
                continue
            binding = bindings.get(source.pk)
            if binding is None:
                binding, _ = ProcessedPage.objects.using(using).get_or_create(
                    enhancement=result,
                    source_page=source,
                    publication=file.publication_operation,
                    defaults={
                        "bounds_points": full,
                        "derivative_sha256": file.sha256,
                        "receipt_sha256": digest,
                    },
                )
                if (binding.bounds_points, binding.derivative_sha256, binding.receipt_sha256) != (
                    full,
                    file.sha256,
                    digest,
                ):
                    raise ArchiveConflict()
                bindings[source.pk] = binding
            logical = m.LogicalPageRevision.objects.using(using).create(
                logical_page=m.LogicalPage.objects.using(using).create(),
                number=1,
                source_page=source if mapped is None else None,
                region_revision=mapped,
            )
            ProcessedSelection.objects.using(using).create(
                logical_revision=logical, page=binding, bounds_points=bounds, name=name
            )
            logicals[key] = logical.pk
            inputs.append((logical.pk, file.pk))
        return propose_content(edition_id, expected_number=expected_number, inputs=inputs, using=using)
