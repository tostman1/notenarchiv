"""Explicit region-to-content proposals using the existing revision model."""

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_services import propose_content
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.services import ArchiveConflict
from apps.catalog.models import Arrangement, Part

SCORE_ROLE_CHOICES = {
    "FULL": "FULL score",
    "CONDENSED": "Condensed score",
    "DIRECTION": "Direction part",
    "STUDY": "Study score",
    "REDUCTION": "Piano reduction",
    "OTHER": "Other or unresolved score",
}
SCORE_PITCH_CHOICES = {"CONCERT", "TRANSPOSING", "UNKNOWN"}
SCORE_COMPLETENESS_CHOICES = {"FULL", "REDUCED", "UNKNOWN"}


def _score_metadata(*, score_role, notation_completeness, score_pitch, intended_usage, original_designation, movements):
    """Validate bounded explicit score metadata; never infer or normalize it."""
    if score_role not in SCORE_ROLE_CHOICES:
        raise ValidationError("A valid score role is required.")
    if notation_completeness not in SCORE_COMPLETENESS_CHOICES or score_pitch not in SCORE_PITCH_CHOICES:
        raise ValidationError("Explicit score notation and pitch states are required.")
    if not isinstance(intended_usage, str) or len(intended_usage) > 120:
        raise ValidationError("Intended usage must be a bounded string.")
    if not isinstance(original_designation, str) or len(original_designation) > 256:
        raise ValidationError("Original designation must be a bounded string.")
    if not isinstance(movements, list) or len(movements) > 100:
        raise ValidationError("Movement coverage must be a bounded ordered list.")
    if any(not isinstance(item, str) or not item.strip() or len(item) > 256 for item in movements):
        raise ValidationError("Movement labels must be nonempty bounded strings.")
    return {
        "score_role": score_role,
        "notation_completeness": notation_completeness,
        "score_pitch": score_pitch,
        "intended_usage": intended_usage,
        "original_designation": original_designation,
        "movement_coverage": list(movements),
    }


def create_content_edition(
    *,
    arrangement_id,
    part_id=None,
    score_role=None,
    notation_completeness="UNKNOWN",
    score_pitch="UNKNOWN",
    intended_usage="",
    original_designation="",
    movement_coverage=None,
    using="default",
):
    """Create an explicitly chosen edition identity, without inferred content.

    Exactly one of a playable part or an explicit score role is selected.
    Score metadata is stored immutably with the score identity; a playable-part
    edition never carries score metadata. The arrangement write lock is taken
    in the same order as the later content-proposal lock.
    """
    if (part_id is None) == (not score_role):
        raise ValidationError("Select exactly one playable part or one score role.")
    with transaction.atomic(using=using):
        if not Arrangement.objects.using(using).filter(pk=arrangement_id).update(revision=F("revision")):
            raise ValidationError("Arrangement does not exist.")
        arrangement = Arrangement.objects.using(using).select_related("work").get(pk=arrangement_id)
        if not arrangement.active or not arrangement.work.active:
            raise ValidationError("Select an active arrangement and work.")
        if part_id is None:
            kwargs = {
                "arrangement": arrangement,
                **_score_metadata(
                    score_role=score_role,
                    notation_completeness=notation_completeness,
                    score_pitch=score_pitch,
                    intended_usage=intended_usage,
                    original_designation=original_designation,
                    movements=movement_coverage or [],
                ),
            }
            return m.ContentEdition.objects.using(using).create(**kwargs)
        part = Part.objects.using(using).select_related("instrument").filter(pk=part_id).first()
        if part is None or not part.active or not part.instrument.active:
            raise ValidationError("Select an active arrangement and playable part.")
        if (
            score_role
            or notation_completeness != "UNKNOWN"
            or score_pitch != "UNKNOWN"
            or intended_usage
            or original_designation
            or movement_coverage
        ):
            raise ValidationError("Score metadata cannot be attached to a playable-part edition.")
        return m.ContentEdition.objects.using(using).create(arrangement=arrangement, part=part)


def propose_region_sequence(
    file_id,
    *,
    edition_id,
    expected_edition_number,
    expected_file_revision,
    source_version_id,
    region_revision_ids,
    orientations=None,
    using="default",
):
    """Save explicit ordered occurrences, never inspection or musical approval.

    Only current region revisions may start a new proposal. Historical preview
    remains independent. Repeated occurrences with matching orientations pin the same logical revision,
    while existing manifests and historical inputs are never mutated.
    """
    if not isinstance(region_revision_ids, (list, tuple)) or not 1 <= len(region_revision_ids) <= 16:
        raise ValidationError("Select one to sixteen explicit region revisions.")
    try:
        ids = [UUID(str(value)) for value in region_revision_ids]
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationError("Region revisions require explicit UUIDs.") from exc
    if type(expected_edition_number) is not int or expected_edition_number < 0:
        raise ValidationError("An explicit edition revision is required.")
    if orientations is None:
        orientations = [0] * len(ids)
    if (
        not isinstance(orientations, (list, tuple))
        or len(orientations) != len(ids)
        or any(type(value) is not int or value not in (0, 90, 180, 270) for value in orientations)
    ):
        raise ValidationError("Every occurrence requires an explicit quarter-turn orientation.")
    file = preview_file(file_id, using=using)
    if file.kind != "BASE":
        raise ValidationError("Content requires the exact unchanged source publication.")
    preview_bytes(file)
    with transaction.atomic(using=using):
        if not m.ArchiveFile.objects.using(using).filter(pk=file.pk).update(revision=F("revision")):
            raise ArchiveConflict()
        file.refresh_from_db(using=using)
        if (
            type(expected_file_revision) is not int
            or expected_file_revision != file.revision
            or str(source_version_id) != str(file.source_version_id)
            or file.publication_state != "AVAILABLE"
            or file.review_state in ("REJECTED", "WITHDRAWN")
        ):
            raise ArchiveConflict()
        regions = m.PageRegionRevision.objects.using(using).select_related("region__source_page").in_bulk(ids)
        logicals = {}
        for revision_id, orientation in dict.fromkeys(zip(ids, orientations, strict=True)):
            revision = regions.get(revision_id)
            if revision is None or revision.region.source_page.source_version_id != file.source_version_id:
                raise ValidationError("Region does not belong to the exact source version.")
            page = revision.region.source_page
            if page.original_crop_box is None or revision.page_fingerprint != page.geometry_fingerprint:
                raise ValidationError("Original source geometry is required.")
            latest = revision.region.revisions.using(using).order_by("-number").values_list("pk", flat=True).first()
            if latest != revision.pk:
                raise ArchiveConflict()
            logical = m.LogicalPage.objects.using(using).create()
            logicals[revision_id, orientation] = append_logical_page(
                logical.pk, expected_number=0, region_revision_id=revision.pk, orientation=orientation, using=using
            )
        return propose_content(
            edition_id,
            expected_number=expected_edition_number,
            inputs=[
                (logicals[revision_id, orientation].pk, file.pk)
                for revision_id, orientation in zip(ids, orientations, strict=True)
            ],
            using=using,
        )
