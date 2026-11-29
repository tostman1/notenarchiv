"""Explicit mixed occurrences through existing immutable content revisions."""

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_services import propose_content
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.services import ArchiveConflict


def propose_mixed_sequence(
    file_id,
    *,
    edition_id,
    expected_edition_number,
    expected_file_revision,
    source_version_id,
    occurrences,
    using="default",
):
    """Save explicitly ordered page/region selections; never inspect or approve."""
    if not isinstance(occurrences, (list, tuple)) or not 1 <= len(occurrences) <= 16:
        raise ValidationError("Select one to sixteen explicit occurrences.")
    if type(expected_edition_number) is not int or expected_edition_number < 0:
        raise ValidationError("An explicit edition revision is required.")
    selections = []
    for item in occurrences:
        if not isinstance(item, dict) or set(item) not in ({"page", "orientation"}, {"region", "orientation"}):
            raise ValidationError("Each occurrence requires one page or region and an orientation.")
        orientation = item["orientation"]
        if type(orientation) is not int or orientation not in (0, 90, 180, 270):
            raise ValidationError("Each occurrence requires a quarter-turn orientation.")
        if "page" in item:
            value = item["page"]
            if type(value) is not int or not 0 <= value < 500:
                raise ValidationError("A source page index from zero to 499 is required.")
            selections.append(("page", value, orientation))
        else:
            try:
                value = UUID(str(item["region"]))
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValidationError("A region revision UUID is required.") from exc
            selections.append(("region", value, orientation))
    file = preview_file(file_id, using=using)
    if file.kind != "BASE":
        raise ValidationError("Content requires the unchanged source publication.")
    preview_bytes(file)
    with transaction.atomic(using=using):
        if not m.ArchiveFile.objects.using(using).filter(pk=file.pk).update(revision=F("revision")):
            raise ArchiveConflict()
        file.refresh_from_db(using=using)
        if (
            type(expected_file_revision) is not int
            or file.revision != expected_file_revision
            or str(file.source_version_id) != str(source_version_id)
            or file.publication_state != "AVAILABLE"
            or file.review_state in ("REJECTED", "WITHDRAWN")
        ):
            raise ArchiveConflict()
        pages = {
            page.page_index: page
            for page in m.SourcePage.objects.using(using).filter(
                source_version_id=file.source_version_id,
                page_index__in=[value for kind, value, _ in selections if kind == "page"],
            )
        }
        regions = (
            m.PageRegionRevision.objects.using(using)
            .select_related("region__source_page")
            .in_bulk([value for kind, value, _ in selections if kind == "region"])
        )
        logicals = {}
        for kind, value, orientation in dict.fromkeys(selections):
            if kind == "page":
                page = pages.get(value)
                if page is None or page.original_crop_box is None:
                    raise ValidationError("Exact original page geometry is required.")
                pin = {"source_page_id": page.pk}
            else:
                region = regions.get(value)
                if region is None or region.region.source_page.source_version_id != file.source_version_id:
                    raise ValidationError("Region requires the exact source version.")
                page = region.region.source_page
                if page.original_crop_box is None or region.page_fingerprint != page.geometry_fingerprint:
                    raise ValidationError("Exact original region geometry is required.")
                if (
                    region.region.revisions.using(using).order_by("-number").values_list("pk", flat=True).first()
                    != region.pk
                ):
                    raise ArchiveConflict()
                pin = {"region_revision_id": region.pk}
            logical = m.LogicalPage.objects.using(using).create()
            logicals[kind, value, orientation] = append_logical_page(
                logical.pk, expected_number=0, orientation=orientation, using=using, **pin
            )
        return propose_content(
            edition_id,
            expected_number=expected_edition_number,
            inputs=[(logicals[selection].pk, file.pk) for selection in selections],
            using=using,
        )
