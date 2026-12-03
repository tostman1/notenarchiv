"""Explicit intact-page proposals, independent of optional region segmentation."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_services import propose_content
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.services import ArchiveConflict


def propose_whole_page_sequence(
    file_id,
    *,
    edition_id,
    expected_edition_number,
    expected_file_revision,
    source_version_id,
    page_indices,
    orientations=None,
    using="default",
    validate_current=None,
):
    """Pin ordered original pages without creating regions or musical approval."""
    if (
        not isinstance(page_indices, (list, tuple))
        or not 1 <= len(page_indices) <= 500
        or any(type(index) is not int or not 0 <= index < 500 for index in page_indices)
    ):
        raise ValidationError("Select one to five hundred explicit source pages.")
    if type(expected_edition_number) is not int or expected_edition_number < 0:
        raise ValidationError("An explicit edition revision is required.")
    if orientations is None:
        orientations = [0] * len(page_indices)
    if (
        not isinstance(orientations, (list, tuple))
        or len(orientations) != len(page_indices)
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
        if validate_current is not None:
            # Optional evidence guard runs under the existing SQLite writer lock,
            # after byte verification and before any logical identities exist.
            validate_current(file)
        pages = {
            page.page_index: page
            for page in m.SourcePage.objects.using(using).filter(
                source_version_id=file.source_version_id, page_index__in=page_indices
            )
        }
        logicals = {}
        for index, orientation in dict.fromkeys(zip(page_indices, orientations, strict=True)):
            page = pages.get(index)
            if page is None or page.original_crop_box is None:
                raise ValidationError("Exact original source-page geometry is required.")
            logical = m.LogicalPage.objects.using(using).create()
            logicals[index, orientation] = append_logical_page(
                logical.pk,
                expected_number=0,
                source_page_id=page.pk,
                orientation=orientation,
                using=using,
            )
        return propose_content(
            edition_id,
            expected_number=expected_edition_number,
            inputs=[
                (logicals[index, orientation].pk, file.pk)
                for index, orientation in zip(page_indices, orientations, strict=True)
            ],
            using=using,
        )
