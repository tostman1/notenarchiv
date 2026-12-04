"""Append-only manual source-page blank/content classification (partial AR-22/SC-05).

The authenticated review page offers an explicit, acknowledged classification of
one exact physical source page: ``UNKNOWN``, ``BLANK`` or ``CONTENT``. The state
is manual evidence only: it is independent of uncertain OCR white-raster hints,
never auto-applied, never inspects/confirms/approves, never assigns, excludes,
deletes or writes source/publication state, and never changes exports.

Byte verification of the authorized publication happens outside the SQLite
writer transaction. Inside the short writer boundary the file is re-checked
(availability, receipt, verified byte identity, current source version and page) before the
immutable history row is created. A stale or tampered request rolls back.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.services import ArchiveConflict

#: Explicit page states an archivist may record, distinct from any OCR hint.
CLASSIFICATIONS = ("UNKNOWN", "BLANK", "CONTENT")


def _closure(file, page):
    """Database-only identity/authorization snapshot, including the exact receipt."""
    version = file.source_version
    source = version.source_file
    operation = file.publication_operation
    intent = operation.intent
    return (
        tuple(
            getattr(file, key)
            for key in (
                "revision",
                "source_version_id",
                "kind",
                "root_kind",
                "relative_path",
                "sha256",
                "byte_size",
                "publication_state",
                "review_state",
                "publication_operation_id",
            )
        ),
        tuple(getattr(version, key) for key in ("revision", "sha256", "byte_size", "pdf_state", "page_info")),
        tuple(getattr(source, key) for key in ("revision", "current_version_id", "presence", "relative_path")),
        (
            operation.pk,
            operation.state,
            operation.archive_file_id,
            operation.expected_receipt,
            operation.effect_key,
            operation.effect_payload,
            intent.pk,
            intent.state,
            intent.key,
            intent.payload,
            intent.result,
        ),
        tuple(
            getattr(page, key)
            for key in (
                "pk",
                "page_index",
                "geometry_fingerprint",
                "media_box",
                "original_crop_box",
                "effective_crop_box",
                "rotation",
                "user_unit",
            )
        ),
    )


def _page(file, page, using):
    version = file.source_version
    source = version.source_file
    if source.presence != "PRESENT" or source.current_version_id != version.pk or not page < len(version.page_info):
        raise ArchiveConflict()
    row = m.SourcePage.objects.using(using).filter(source_version_id=version.pk, page_index=page).first()
    if row is None:
        raise ValidationError("The recorded source page is unavailable.")
    return row


def record_classification(
    file_id,
    *,
    page,
    classification,
    actor,
    expected_file_revision,
    source_version_id,
    using="default",
):
    """Append one acknowledged manual classification for one exact source page.

    Returns the new immutable history row. No review state, assignment,
    inspection, approval, sequence, exclusion or source change is implied; the
    page remains fully present in the source and in all outputs.
    """
    if type(page) is not int or not 0 <= page < 500:
        raise ValidationError("A source page between 0 and 499 is required.")
    if classification not in CLASSIFICATIONS:
        raise ValidationError("UNKNOWN, BLANK or CONTENT is required.")
    if actor is None or not actor.is_authenticated:
        raise ValidationError("An explicit authenticated review is required.")
    if type(expected_file_revision) is not int or not 1 <= expected_file_revision <= 10**18:
        raise ValidationError("The current file revision is required.")
    file = preview_file(file_id, using=using)
    if file.kind != "BASE":
        raise ValidationError("Classification requires the exact unchanged source publication.")
    if str(source_version_id) != str(file.source_version_id):
        raise ArchiveConflict()
    if expected_file_revision != file.revision:
        raise ArchiveConflict()
    page_row = _page(file, page, using)
    closure = _closure(file, page_row)
    # Authorized hash-verified read outside the SQLite writer boundary.
    preview_bytes(file)
    with transaction.atomic(using=using):
        # Acquire SQLite's writer without changing review revision or any state.
        if (
            not m.ArchiveFile.objects.using(using)
            .filter(pk=file.pk, kind="BASE", root_kind="CLEAN")
            .update(revision=F("revision"))
        ):
            raise ArchiveConflict()
        # BASE-only query performs no filesystem work and checks the complete
        # current publication operation/intent receipt again under the writer.
        file = preview_file(file.pk, using=using)
        page_row = _page(file, page, using)
        if _closure(file, page_row) != closure:
            raise ArchiveConflict()
        return m.SourcePageClassification.objects.using(using).create(
            source_page=page_row,
            classification=classification,
            actor=actor,
            file_revision=file.revision,
            source_sha256=file.sha256,
        )
