"""Immutable coordinate bindings to verified enhancement result pages."""

import hashlib
import json

from django.core.exceptions import ValidationError
from django.db import models

from apps.archive.content_models import ImmutableRecord
from apps.archive.validation import reference
from core.page_geometry import GeometryError, PageGeometry
from core.scan_enhancement import MAX_PIXELS
from core.scan_geometry import checked_corners, project_point

SUPPORTED_PAGE_ALGORITHMS = frozenset({"reviewed-scan-pages-v1"})


def receipt_fingerprint(result, index):
    request = result.request
    try:
        encoded = json.dumps(
            [request.source_hash, request.algorithm, request.configuration, result.pages[index]],
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    except (ValueError, TypeError, IndexError) as exc:
        raise ValidationError("Invalid processed page receipt.") from exc
    return hashlib.sha256(encoded).hexdigest()


def _validate_projection(receipt):
    """Verify both maps against the saved source and destination frame."""
    for dimensions in (receipt["source_raster"], receipt["output_pixels"]):
        x, y = dimensions
        if type(x) is not int or type(y) is not int or min(x, y) < 1 or x * y > MAX_PIXELS:
            raise ValueError("Invalid raster dimensions")
    width, height = receipt["source_raster"]
    out_width, out_height = receipt["output_pixels"]
    forward = receipt["source_to_output_raster"]
    reverse = (*receipt["output_to_source_raster"], 1)
    for (x, y), (u, v) in zip(checked_corners(receipt["source_corners"]), receipt["output_corners"], strict=True):
        if not -1e-8 <= u <= out_width + 1e-8 or not -1e-8 <= v <= out_height + 1e-8:
            raise ValueError("Output corner outside the processed raster")
        source = (x * width, y * height)
        if any(abs(a - b) > 1e-5 for a, b in zip(project_point(forward, source), (u, v), strict=True)):
            raise ValueError("Invalid source-to-output map")
        if any(abs(a - b) > 1e-5 for a, b in zip(project_point(reverse, (u, v)), source, strict=True)):
            raise ValueError("Invalid output-to-source map")


class ProcessedPage(ImmutableRecord):
    enhancement = models.ForeignKey("archive.EnhancementResult", on_delete=models.PROTECT)
    publication = models.ForeignKey("archive.FileOperation", on_delete=models.PROTECT)
    source_page = models.ForeignKey("archive.SourcePage", on_delete=models.PROTECT)
    derivative_sha256 = models.CharField(max_length=64)
    receipt_sha256 = models.CharField(max_length=64)
    bounds_points = models.JSONField()

    @property
    def page_index(self):
        return self.source_page.page_index

    def validate_identity(self):
        page = reference(self, "source_page")
        result = reference(self, "enhancement")
        file, request = result.derivative, result.request
        operation = reference(self, "publication")
        if (
            file.kind != "DERIVATIVE"
            or file.root_kind != "PROCESSED"
            or file.derived_from_id != request.source_id
            or file.source_version_id != page.source_version_id
            or request.source.source_version_id != page.source_version_id
            or request.source_hash != page.source_version.sha256
            or file.sha256 != self.derivative_sha256
            or operation.archive_file_id != file.pk
            or operation.target_root != file.root_kind
            or operation.expected_sha256 != file.sha256
            or operation.expected_size != file.byte_size
            or operation.state != "APPLIED"
            or file.processing_version != request.algorithm
            or request.algorithm not in SUPPORTED_PAGE_ALGORITHMS
            or self.receipt_sha256 != receipt_fingerprint(result, page.page_index)
        ):
            raise ValidationError("Processed page provenance changed.")
        evidence = result.pages[page.page_index]
        if evidence.get("source_page") != page.page_index + 1 or not evidence.get("geometry"):
            raise ValidationError("This page has no reviewed projective geometry receipt.")
        try:
            bounds = PageGeometry(self.bounds_points, self.bounds_points).effective_points
            size = evidence["geometry"]["output_size_mm"]
            if bounds[:2] != (0, 0) or any(
                abs(points * 25.4 / 72 - mm) > 0.001 for points, mm in zip(bounds[2:], size, strict=True)
            ):
                raise ValueError("Geometry receipt dimensions disagree")
        except (GeometryError, TypeError, ValueError, KeyError) as exc:
            raise ValidationError("Invalid processed page geometry.") from exc

    def clean(self):
        super().clean()
        self.validate_identity()
        try:
            _validate_projection(self.enhancement.pages[self.page_index]["geometry"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ValidationError("Invalid processed projective map.") from exc

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["enhancement", "source_page", "publication"], name="archive_processed_page_once"
            )
        ]


class ProcessedSelection(ImmutableRecord):
    logical_revision = models.OneToOneField(
        "archive.LogicalPageRevision", on_delete=models.PROTECT, related_name="processed_selection"
    )
    page = models.ForeignKey(ProcessedPage, on_delete=models.PROTECT)
    bounds_points = models.JSONField()
    name = models.CharField(max_length=80, blank=True, null=True)

    def validate_identity(self):
        logical = reference(self, "logical_revision")
        page = reference(self, "page")
        original = logical.source_page if logical.source_page_id else logical.region_revision.region.source_page
        if original.pk != page.source_page_id:
            raise ValidationError("Processed selection must pin the original source page.")
        page.validate_identity()
        try:
            geometry = PageGeometry(page.bounds_points, page.bounds_points)
            geometry.region(self.bounds_points)
        except GeometryError as exc:
            raise ValidationError("Invalid processed selection bounds.") from exc

    def clean(self):
        super().clean()
        self.validate_identity()
        if self.logical_revision.contentreference_set.exists():
            raise ValidationError("Existing ordered content cannot change coordinate space.")
