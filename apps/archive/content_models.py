"""Additive immutable geometry identities; no implied musical confirmation."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.archive.models import Record
from apps.archive.validation import bounded_json, reference
from core.page_geometry import SCHEMA, GeometryError, PageGeometry


class ImmutableRecord(Record):
    class Meta:
        abstract = True

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Content revision history is immutable.")


class SourceDocument(ImmutableRecord):
    source_file = models.OneToOneField("archive.SourceFile", on_delete=models.PROTECT, related_name="document")


class PageRegion(ImmutableRecord):
    source_page = models.ForeignKey("archive.SourcePage", on_delete=models.PROTECT, related_name="regions")


class PageRegionRevision(ImmutableRecord):
    region = models.ForeignKey(PageRegion, on_delete=models.PROTECT, related_name="revisions")
    number = models.PositiveIntegerField()
    bounds_points = models.JSONField()
    geometry_schema = models.CharField(max_length=48, default=SCHEMA)
    page_fingerprint = models.CharField(max_length=64)
    name = models.CharField(max_length=80, blank=True, null=True)
    transform_chain = models.JSONField(default=list, blank=True)

    def clean(self):
        super().clean()
        page = reference(reference(self, "region"), "source_page")
        if page.original_crop_box is None:
            raise ValidationError("Original source geometry must be inspected before defining regions.")
        if self.geometry_schema != SCHEMA or self.page_fingerprint != page.geometry_fingerprint:
            raise ValidationError("Region geometry must pin the exact source-page schema and fingerprint.")
        bounded_json(self.transform_chain, maximum=4096)
        # Canonical regions need no lossy display transforms. UI conversions are
        # calculated through DisplayTransform; unsupported transforms fail closed.
        if self.transform_chain != []:
            raise ValidationError("Only canonical PDF-point region coordinates are supported.")
        try:
            geometry = PageGeometry(page.media_box, page.original_crop_box, page.rotation, page.user_unit)
            self.bounds_points = list(geometry.region(self.bounds_points).bounds)
        except GeometryError as exc:
            raise ValidationError("Invalid canonical source region.") from exc

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["region", "number"], name="archive_region_revision_number"),
            models.CheckConstraint(condition=Q(number__gt=0), name="archive_region_revision_positive"),
        ]


class LogicalPage(ImmutableRecord):
    """Stable logical identity, independent of output paper size."""


class LogicalPageRevision(ImmutableRecord):
    logical_page = models.ForeignKey(LogicalPage, on_delete=models.PROTECT, related_name="revisions")
    number = models.PositiveIntegerField()
    source_page = models.ForeignKey("archive.SourcePage", on_delete=models.PROTECT, null=True, blank=True)
    region_revision = models.ForeignKey(PageRegionRevision, on_delete=models.PROTECT, null=True, blank=True)
    orientation = models.PositiveSmallIntegerField(default=0)
    content_bounds_points = models.JSONField(null=True, blank=True)

    def clean(self):
        super().clean()
        if (self.source_page_id is None) == (self.region_revision_id is None):
            raise ValidationError("A logical page pins exactly one complete source page or region revision.")
        if self.orientation not in (0, 90, 180, 270):
            raise ValidationError("Invalid logical orientation.")
        if self.region_revision_id:
            region = reference(self, "region_revision")
            bounds = region.bounds_points
        else:
            page = reference(self, "source_page")
            bounds = [float(value) * page.user_unit for value in page.effective_crop_box]
        if self.content_bounds_points is None:
            self.content_bounds_points = list(bounds)
        # Use the same canonical finite-positive/contained rectangle validator.
        try:
            geometry = PageGeometry(bounds, bounds)
            self.content_bounds_points = list(geometry.region(self.content_bounds_points).bounds)
        except GeometryError as exc:
            raise ValidationError("Invalid logical content bounds.") from exc

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["logical_page", "number"], name="archive_logical_revision_number"),
            models.CheckConstraint(condition=Q(number__gt=0), name="archive_logical_revision_positive"),
            models.CheckConstraint(
                condition=(
                    Q(source_page__isnull=False, region_revision__isnull=True)
                    | Q(source_page__isnull=True, region_revision__isnull=False)
                ),
                name="archive_logical_exact_input",
            ),
            models.CheckConstraint(condition=Q(orientation__in=[0, 90, 180, 270]), name="archive_logical_orientation"),
        ]


class ContentEdition(ImmutableRecord):
    class ScoreRole(models.TextChoices):
        FULL = "FULL", "Full score"
        CONDENSED = "CONDENSED", "Condensed score"
        DIRECTION = "DIRECTION", "Direction part"
        STUDY = "STUDY", "Study score"
        REDUCTION = "REDUCTION", "Piano reduction"
        OTHER = "OTHER", "Other or unresolved score"

    arrangement = models.ForeignKey("catalog.Arrangement", on_delete=models.PROTECT)
    part = models.ForeignKey("catalog.Part", on_delete=models.PROTECT, null=True, blank=True)
    score_role = models.CharField(max_length=16, choices=ScoreRole.choices, blank=True, default="")
    notation_completeness = models.CharField(
        max_length=16, choices=[("FULL", "Full"), ("REDUCED", "Reduced"), ("UNKNOWN", "Unknown")], default="UNKNOWN"
    )
    intended_usage = models.CharField(max_length=120, blank=True, default="")
    original_designation = models.CharField(max_length=256, blank=True, default="")
    score_pitch = models.CharField(
        max_length=16,
        choices=[("CONCERT", "Concert"), ("TRANSPOSING", "Transposing"), ("UNKNOWN", "Unknown")],
        default="UNKNOWN",
    )
    movement_coverage = models.JSONField(default=list, blank=True)

    def clean(self):
        super().clean()
        if not isinstance(self.movement_coverage, list) or len(self.movement_coverage) > 100:
            raise ValidationError("Movement coverage must be a bounded ordered list.")
        if any(not isinstance(item, str) or not item.strip() or len(item) > 256 for item in self.movement_coverage):
            raise ValidationError("Movement labels must be nonempty bounded strings.")
        if self.part_id and (
            self.notation_completeness != "UNKNOWN"
            or self.score_pitch != "UNKNOWN"
            or self.intended_usage
            or self.original_designation
            or self.movement_coverage
        ):
            raise ValidationError("Score metadata cannot be attached to a playable-part edition.")

    @property
    def score_metadata(self):
        if not self.score_role:
            return None
        return {
            "role": self.score_role,
            "completeness": self.notation_completeness,
            "usage": self.intended_usage,
            "designation": self.original_designation,
            "pitch": self.score_pitch,
            "movements": list(self.movement_coverage),
        }

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(part__isnull=False, score_role="")
                    | Q(
                        part__isnull=True,
                        score_role__in=["FULL", "CONDENSED", "DIRECTION", "STUDY", "REDUCTION", "OTHER"],
                    )
                ),
                name="archive_content_part_or_score",
            )
        ]


class ScorePreference(ImmutableRecord):
    """Append-only archive choice, including explicit clearing of a preference."""

    arrangement = models.ForeignKey("catalog.Arrangement", on_delete=models.PROTECT)
    score_role = models.CharField(max_length=16, choices=ContentEdition.ScoreRole.choices)
    edition = models.ForeignKey(ContentEdition, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    arrangement_revision = models.PositiveBigIntegerField()

    def clean(self):
        super().clean()
        if self.edition_id and (
            self.edition.arrangement_id != self.arrangement_id
            or self.edition.part_id is not None
            or self.edition.score_role != self.score_role
        ):
            raise ValidationError("Score preference must match the exact arrangement and role.")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["arrangement", "arrangement_revision"], name="archive_score_preference_revision"
            )
        ]


class ContentEditionRevision(ImmutableRecord):
    edition = models.ForeignKey(ContentEdition, on_delete=models.PROTECT, related_name="revisions")
    number = models.PositiveIntegerField()
    # Ordered, immutable proposal manifest. Relational pins are checked against it.
    manifest = models.JSONField()
    fingerprint = models.CharField(max_length=64)

    def clean(self):
        super().clean()
        from apps.archive.content_manifest import manifest_fingerprint

        if self.fingerprint != manifest_fingerprint(self.manifest):
            raise ValidationError("Content proposal fingerprint does not match its ordered manifest.")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["edition", "number"], name="archive_content_revision_number"),
            models.CheckConstraint(condition=Q(number__gt=0), name="archive_content_revision_positive"),
        ]


class ContentReference(ImmutableRecord):
    revision = models.ForeignKey(ContentEditionRevision, on_delete=models.PROTECT, related_name="references")
    sequence = models.PositiveIntegerField()
    logical_page_revision = models.ForeignKey(LogicalPageRevision, on_delete=models.PROTECT)
    archive_file = models.ForeignKey("archive.ArchiveFile", on_delete=models.PROTECT)
    file_revision = models.PositiveIntegerField()

    def clean(self):
        super().clean()
        self.validate_input()

    def validate_input(self, *, historical=False):
        proposal = reference(self, "revision")
        logical = reference(self, "logical_page_revision")
        file = reference(self, "archive_file")
        page = logical.source_page if logical.source_page_id else logical.region_revision.region.source_page
        expected = {
            "occurrence_id": str(self.pk),
            "logical_page_revision_id": str(logical.pk),
            "archive_file_id": str(file.pk),
            "file_revision": self.file_revision,
        }
        processed = getattr(logical, "processed_selection", None)
        if processed is not None:
            expected["processed_selection_id"] = str(processed.pk)
        if self.sequence >= len(proposal.manifest) or proposal.manifest[self.sequence] != expected:
            raise ValidationError("Content occurrence does not match its immutable proposal position.")
        if processed is not None:
            processed.validate_identity()
            if file.pk != processed.page.enhancement.derivative_id:
                raise ValidationError("Content references require the exact verified processed publication.")
            if not historical and processed.page.publication_id != file.publication_operation_id:
                raise ValidationError("Processed content requires the current verified publication.")
        elif file.kind != "BASE" or file.source_version_id != page.source_version_id:
            raise ValidationError("Content references require the exact byte-identical source publication.")
        if file.revision != self.file_revision and (not historical or processed is None):
            raise ValidationError("Content publication changed.")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["revision", "sequence"], name="archive_content_sequence")]


class ContentInspection(ImmutableRecord):
    revision = models.ForeignKey(ContentEditionRevision, on_delete=models.PROTECT, related_name="inspections")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    fingerprint = models.CharField(max_length=64)
    visually_reviewed = models.BooleanField(default=False)

    def clean(self):
        super().clean()
        from apps.archive.content_services import _latest

        if self.visually_reviewed is not True or self.fingerprint != reference(self, "revision").fingerprint:
            raise ValidationError("Explicit visual review of the exact ordered content proposal is required.")
        if not reference(self, "reviewer").is_active:
            raise ValidationError("An active reviewer is required.")
        _latest(reference(self, "revision"), self._state.db or "default")


class ContentConfirmation(ImmutableRecord):
    inspection = models.OneToOneField(ContentInspection, on_delete=models.PROTECT, related_name="confirmation")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    def clean(self):
        super().clean()
        from apps.archive.content_services import _latest

        if self.actor_id != reference(self, "inspection").reviewer_id or not reference(self, "actor").is_active:
            raise ValidationError("Only the active inspecting reviewer can confirm this content revision.")
        _latest(reference(self, "inspection").revision, self._state.db or "default")
