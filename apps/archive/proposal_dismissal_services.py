"""Exact-set automatic proposal dismissal; no interpretation or source mutation."""

import json
import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive.group_proposal_services import _evidence_digest, group_choices
from apps.archive.page_classification_services import _closure, _page
from apps.archive.preview_services import preview_bytes, preview_file
from apps.archive.raster_review import selected_rows
from apps.archive.region_proposal_services import region_choices
from apps.archive.services import ArchiveConflict

FINGERPRINT_RE = re.compile(r"\Adismissal1-[0-9a-f]{64}\Z")


def proposal_set(file, *, rows=None, using="default"):
    """Pin eligible group/region choices and their full current evidence closure.

    Selection includes all current whole-page OCR rows, even excluded blank or
    ambiguous pages. A newly selected immutable row revives proposals; no OCR text
    or client-supplied choice list is stored. Existing choice adapters own policy.
    """
    if file.kind != "BASE":
        return None
    rows = list(selected_rows(file, using=using) if rows is None else rows)
    choices = sorted(
        [value for _, value in group_choices(file, rows) if value]
        + [value for _, _, value in region_choices(file, rows, using=using)]
    )
    if not choices:
        return None
    pages = list(
        m.SourcePage.objects.using(using).filter(source_version_id=file.source_version_id).order_by("page_index")[:501]
    )
    if not pages or len(pages) > 500:
        raise ArchiveConflict()
    # Reuse the exact publication/source/page closure of manual review notes.
    _page(file, pages[0].page_index, using)
    closure = json.loads(
        json.dumps(
            {"publication": _closure(file, pages[0])[:-1], "pages": [_closure(file, page)[-1] for page in pages]},
            default=str,
        )
    )
    payload = {
        "v": 1,
        "file_id": str(file.pk),
        "choices": choices,
        "closure": closure,
        "selected": [
            [row.page, str(row.evidence_row.pk), _evidence_digest(row.evidence_row.evidence)]
            for row in rows
            if row.evidence_row is not None
        ],
    }
    return "dismissal1-" + _evidence_digest(payload)


def current_dismissal(file, *, fingerprint=None, using="default"):
    fingerprint = proposal_set(file, using=using) if fingerprint is None else fingerprint
    if fingerprint is None:
        return None
    return (
        m.AutomaticProposalDismissal.objects.using(using)
        .filter(archive_file_id=file.pk, fingerprint=fingerprint)
        .select_related("actor")
        .first()
    )


def ensure_not_dismissed(file, *, using="default"):
    if current_dismissal(file, using=using) is not None:
        raise ValidationError("The exact current automatic proposal set has been explicitly rejected.")


def dismiss_proposals(file_id, *, fingerprint, actor, expected_file_revision, source_version_id, using="default"):
    """Append an acknowledged rejection after a database-only writer recheck.

    A repeated request for the same set is idempotent. A different set has its own
    retained record; no historical dismissal is updated, removed or auto-reused.
    """
    if actor is None or not actor.is_authenticated:
        raise ValidationError("An authenticated explicit rejection is required.")
    if not isinstance(fingerprint, str) or not FINGERPRINT_RE.fullmatch(fingerprint):
        raise ValidationError("The exact current automatic proposal set is required.")
    if type(expected_file_revision) is not int or not 1 <= expected_file_revision <= 10**18:
        raise ValidationError("The current file revision is required.")
    file = preview_file(file_id, using=using)
    if (
        expected_file_revision != file.revision
        or str(source_version_id) != str(file.source_version_id)
        or proposal_set(file, using=using) != fingerprint
    ):
        raise ArchiveConflict()
    preview_bytes(file)
    with transaction.atomic(using=using):
        if not (
            m.ArchiveFile.objects.using(using)
            .filter(pk=file.pk, kind="BASE", root_kind="CLEAN")
            .update(revision=F("revision"))
        ):
            raise ArchiveConflict()
        current = preview_file(file.pk, using=using)
        if proposal_set(current, using=using) != fingerprint:
            raise ArchiveConflict()
        previous = current_dismissal(current, fingerprint=fingerprint, using=using)
        if previous is not None:
            return previous
        return m.AutomaticProposalDismissal.objects.using(using).create(
            archive_file=current,
            source_version_id=current.source_version_id,
            actor=actor,
            file_revision=current.revision,
            source_sha256=current.sha256,
            fingerprint=fingerprint,
        )
