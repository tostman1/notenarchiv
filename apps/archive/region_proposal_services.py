"""Explicit current OCR partitions become geometry only, never musical content."""

import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.group_proposal_services import _evidence_digest
from apps.archive.ocr_services import validate
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.raster_review import selected_rows
from apps.archive.recognition import build_rule_set
from apps.archive.region_editor_services import _save_verified
from apps.archive.region_observations import region_boxes
from apps.archive.score_observations import score_page
from apps.archive.services import ArchiveConflict

FINGERPRINT_RE = re.compile(r"\Aregion1-[0-9a-f]{64}\Z")


def region_choices(file, rows, *, using="default"):
    """GET and POST share exact selected rows and inspected original geometry.

    The opaque choice pins the complete evidence digest and immutable row ID,
    file/source/receipt closure and original geometry as well as every box.
    Historical hints without original geometry remain read-only/manual fallback.
    """
    if file.kind != "BASE":
        return
    pages = {
        page.page_index: page
        for page in m.SourcePage.objects.using(using).filter(source_version_id=file.source_version_id)
    }
    version = file.source_version
    source = version.source_file
    operation = file.publication_operation
    if operation is None:
        return
    intent = operation.intent
    if intent is None:
        return
    rules = build_rule_set(using)
    for row in rows:
        evidence = row.evidence_row
        if evidence is not None and score_page(evidence.evidence, rules)["proposal"]["suppress_part_assignment"]:
            # Staff-aligned material is not a partition into playable voices.
            # Explicit manual region editing remains available after review.
            continue
        boxes = region_boxes(evidence.evidence) if evidence is not None else ()
        page = pages.get(row.page)
        if not boxes or page is None or page.original_crop_box is None:
            continue
        try:
            evidence_digest = _evidence_digest(evidence.evidence)
        except ValidationError:
            continue
        closure = {
            "file": [
                str(file.pk),
                file.revision,
                file.kind,
                file.root_kind,
                file.relative_path,
                file.sha256,
                file.byte_size,
                file.publication_state,
                file.review_state,
            ],
            "version": [
                str(version.pk),
                version.revision,
                version.sha256,
                version.byte_size,
                version.pdf_state,
                version.page_info,
            ],
            "source": [
                str(source.pk),
                source.revision,
                str(source.current_version_id),
                source.presence,
                source.relative_path,
            ],
            "receipt": [
                str(operation.pk),
                operation.state,
                str(operation.archive_file_id),
                operation.expected_receipt,
                operation.effect_key,
                operation.effect_payload,
                str(intent.pk),
                intent.state,
                intent.key,
                intent.payload,
                intent.result,
            ],
            "page": [
                str(page.pk),
                page.page_index,
                page.geometry_fingerprint,
                page.media_box,
                page.original_crop_box,
                page.effective_crop_box,
                page.rotation,
                page.user_unit,
            ],
            "evidence": [str(evidence.pk), evidence.page, evidence_digest],
            "boxes": boxes,
        }
        try:
            digest = _evidence_digest(closure)
        except ValidationError:
            continue
        yield row.page, boxes, "region1-" + digest


def _resolve(file, page, fingerprint, using):
    from apps.archive.proposal_dismissal_services import ensure_not_dismissed

    ensure_not_dismissed(file, using=using)
    for index, boxes, value in region_choices(file, selected_rows(file, using=using), using=using):
        if index == page and value == fingerprint:
            return boxes
    raise ArchiveConflict()


def apply_regions(file_id, *, page, fingerprint, expected_file_revision, source_version_id, using="default"):
    """Save ALL proposed rectangles atomically; leave every prior interpretation.

    Snapshot hashing happens outside the SQLite writer. After acquiring its lock,
    database-only authorization/receipt, source and current evidence selection are
    reloaded before any identity is created. No parser or filesystem work occurs
    inside this boundary. Region revisions carry no reading-order semantics.
    """
    if type(page) is not int or not 0 <= page < 500 or not isinstance(fingerprint, str):
        raise ValidationError("A current page and region choice are required.")
    if not FINGERPRINT_RE.fullmatch(fingerprint):
        raise ValidationError("A current region choice is required.")
    file = preview_file(file_id, using=using)
    boxes = _resolve(file, page, fingerprint, using)
    preview_bytes(file)
    with transaction.atomic(using=using):
        if not (
            m.ArchiveFile.objects.using(using)
            .filter(pk=file.pk, kind="BASE", root_kind="CLEAN")
            .update(revision=F("revision"))
        ):
            raise ArchiveConflict()
        current = preview_file(file.pk, using=using)
        if _resolve(current, page, fingerprint, using) != boxes:
            raise ArchiveConflict()
        revisions = []
        for box in boxes:
            payload = validate({"file_id": str(current.pk), "selection": {"page": page, "box": list(box)}})
            revisions.append(
                _save_verified(current, payload, expected_file_revision, source_version_id, None, 0, using)
            )
        return tuple(revisions)
