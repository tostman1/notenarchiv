"""Explicitly applying one currently valid automatic whole-page group.

WP-56 partial: a read-only automatic page group from the review page can be
materialized as an *unconfirmed* whole-page content sequence for an explicitly
user-selected content edition. The server recomputes the exact same evidence
selection and grouping as the presentation and only accepts the request when
the opaque server-generated group fingerprint still identifies the same
evidence: the source/hash/page tuple, file/source revisions, current rule
version, shared runtime/profile context, the group's bounded headings and
instrument observations and the immutable OCR evidence rows. Stale, changed,
tampered, blank, conflicting or compound-ambiguous groups are rejected
atomically without leaving orphan logical pages.

Applying never inspects, confirms or approves, never writes the source
publication, never assigns the group's observed work/instrument to the edition
(the edition is always explicitly user-selected) and never omits, reorders or
splits pages: all group pages enter as intact originals in their original
order.
"""

import hashlib
import json
import math
import re

from django.core.exceptions import ValidationError

from apps.archive import models as m
from apps.archive.continuation_proposals import (
    REASON_CONTINUATION_UNCERTAIN,
    REASON_CONTINUATION_WITHOUT_HEADING,
    REASON_REPEATED_WORK_HEADING,
    REASON_WORK_HEADING,
    GroupProposal,
    propose_groups,
)
from apps.archive.preview_services import preview_file
from apps.archive.services import ArchiveConflict
from apps.archive.whole_page_sequence_services import propose_whole_page_sequence

FINGERPRINT_RE = re.compile(r"\Awp56g1-[0-9a-f]{64}\Z")

#: A group may be applied automatically only when it is anchored by one exact
#: known work heading and every other page is an explicit continuation of it.
#: Blank, cover, compound/ambiguous, conflicting and unidentified groups keep
#: the manual intact whole-page workflow.
_ALLOWED_FOLLOWUP_REASONS = (
    REASON_REPEATED_WORK_HEADING,
    REASON_CONTINUATION_WITHOUT_HEADING,
    REASON_CONTINUATION_UNCERTAIN,
)


def _canonical(value):
    """Deterministic JSON normalization: stable key order, typed scalars only."""
    if isinstance(value, dict):
        return {str(key): _canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("evidence contains a non-finite number")
    if isinstance(value, (int, float, str)):
        return value
    raise ValueError("evidence contains an unsupported value")


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _evidence_digest(evidence):
    try:
        return hashlib.sha256(_canonical_json(_canonical(evidence)).encode("utf-8")).hexdigest()
    except (TypeError, ValueError) as exc:
        raise ValidationError("OCR evidence cannot be pinned for this group.") from exc


def is_presentable(group):
    """Automatic-materialization policy for one read-only group proposal.

    Only a *pure recognized* group is allowed: anchored by one exact known
    work heading (``work_heading`` first reason), never conflicting, carrying
    a work identity, and followed only by explicit continuation pages
    (repeated heading or heading-less continuation). Unknown continuation
    pages are fine because the group as a whole stays unconfirmed. Blank,
    cover, compound/ambiguous, conflicting and unidentified groups are not
    materialized automatically; the manual intact workflow remains intact.
    """
    if not isinstance(group, GroupProposal) or not group.pages:
        return False
    if not group.uncertain or group.conflict or group.work_id is None:
        return False
    if len(group.reasons) != len(group.pages) or group.reasons[0] != REASON_WORK_HEADING:
        return False
    return all(reason in _ALLOWED_FOLLOWUP_REASONS for reason in group.reasons[1:])


def group_fingerprint(file, *, group, rows, evidence_rows, source_version):
    """Server-generated opaque identity for one currently presented group.

    The digest covers the source/hash/page tuple (file, source version, SHA-256,
    file and source revisions), the current rule version, the shared
    runtime/profile context, the complete bounded heading/instrument
    observation of the group's pages and one digest per immutable OCR evidence
    row (with row ids). Clients never submit page numbers, headings, rules or
    evidence rows: the entire group choice is this single digest.
    """
    if not rows or not evidence_rows or len(rows) != len(evidence_rows):
        raise ValidationError("A currently valid group presentation is required.")
    first = evidence_rows[0].evidence
    runtime = first.get("runtime")
    profile = first.get("profile")
    instrument = group.instrument
    group_payload = {
        "pages": list(group.pages),
        "work_id": str(group.work_id) if group.work_id else None,
        "reasons": list(group.reasons),
        "uncertain": group.uncertain,
        "conflict": group.conflict,
        "instrument": None
        if instrument is None
        else {
            "label": instrument.label,
            "variant_id": str(instrument.variant_id) if instrument.variant_id else None,
            "part_ids": [str(part) for part in instrument.part_ids],
            "exact": instrument.exact,
            "conflict": instrument.conflict,
            "provenance": instrument.provenance,
        },
        "part_labels": list(group.part_labels),
    }
    rows_payload = [
        {
            "page": row.page,
            "classification": row.observation.classification,
            "headings": [
                {
                    "text": heading.text,
                    "work_id": str(heading.work_id) if heading.work_id else None,
                    "ambiguous": heading.ambiguous,
                    "box": list(heading.box) if heading.box is not None else None,
                    "printed_number": heading.printed_number,
                    "provenance": heading.provenance,
                }
                for heading in row.observation.headings
            ],
            "instrument": None
            if row.observation.instrument is None
            else {
                "label": row.observation.instrument.label,
                "variant_id": str(row.observation.instrument.variant_id)
                if row.observation.instrument.variant_id
                else None,
                "part_ids": [str(part) for part in row.observation.instrument.part_ids],
                "exact": row.observation.instrument.exact,
                "conflict": row.observation.instrument.conflict,
                "provenance": row.observation.instrument.provenance,
            },
        }
        for row in rows
    ]
    payload = {
        "v": 1,
        "file_id": str(file.pk),
        "source_version_id": str(file.source_version_id),
        "sha256": file.sha256,
        "byte_size": file.byte_size,
        "root_kind": file.root_kind,
        "relative_path": file.relative_path,
        "publication_operation_id": str(file.publication_operation_id),
        "file_revision": file.revision,
        "source_revision": source_version.revision,
        "rules_version": first.get("rules"),
        "runtime": runtime,
        "profile": _canonical(profile) if profile is not None else None,
        "group": group_payload,
        "rows": rows_payload,
        "evidence": [
            {"id": str(row.pk), "page": row.page, "digest": _evidence_digest(row.evidence)} for row in evidence_rows
        ],
    }
    try:
        blob = _canonical_json(payload)
    except (TypeError, ValueError) as exc:
        raise ValidationError("The group evidence cannot be pinned.") from exc
    return "wp56g1-" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _validate_fingerprint(value):
    if not isinstance(value, str) or not FINGERPRINT_RE.fullmatch(value):
        raise ValidationError("A currently valid group choice is required.")


def _contiguous_runs(rows):
    runs = []
    run = []
    for row in rows:
        if run and row.page != run[-1].page + 1:
            runs.append(run)
            run = []
        run.append(row)
    if run:
        runs.append(run)
    return runs


def _evidence_context(evidence_rows):
    """Re-verify one shared whole-page runtime/profile context for the run."""
    first = evidence_rows[0].evidence
    runtime = first.get("runtime")
    profile = first.get("profile")
    if not isinstance(runtime, str) or not runtime.strip() or not isinstance(profile, dict):
        raise ValidationError("OCR evidence changed since the group was presented.")
    for row in evidence_rows[1:]:
        data = row.evidence
        if (
            data.get("page") != row.page
            or data.get("sha256") != first.get("sha256")
            or data.get("rules") != first.get("rules")
            or data.get("runtime") != runtime
            or data.get("profile") != profile
            or data.get("orientation") != 0
            or data.get("display_box") != [0, 0, 1, 1]
            or not isinstance(data.get("words"), list)
        ):
            raise ValidationError("OCR evidence changed since the group was presented.")
    return runtime, profile


def group_choices(file, rows):
    """Pair every group with its exact selected rows, including excluded groups.

    GET and POST share this adapter. A missing immutable row keeps the read-only
    presentation available but cannot produce an application choice.
    """
    for run_rows in _contiguous_runs(rows):
        offset = 0
        for group in propose_groups([row.observation for row in run_rows]):
            length = len(group.pages)
            run_slice = run_rows[offset : offset + length]
            offset += length
            value = None
            if (
                [row.page for row in run_slice] == list(group.pages)
                and is_presentable(group)
                and all(row.evidence_row is not None for row in run_slice)
                and not any(row.raster is not None and row.raster.conflict for row in run_slice)
            ):
                evidence_rows = [row.evidence_row for row in run_slice]
                try:
                    _evidence_context(evidence_rows)
                    value = group_fingerprint(
                        file,
                        group=group,
                        rows=run_slice,
                        evidence_rows=evidence_rows,
                        source_version=file.source_version,
                    )
                except (ValidationError, TypeError, ValueError):
                    # Historical malformed JSON must not break read-only review;
                    # an unpinnable group simply keeps the manual fallback.
                    value = None
            yield group, value


def _resolve_group(file, fingerprint, using):
    """Recompute current selection and grouping under the writer boundary."""
    from apps.archive.proposal_dismissal_services import ensure_not_dismissed
    from apps.archive.raster_review import selected_rows

    ensure_not_dismissed(file, using=using)

    for group, value in group_choices(file, selected_rows(file, using=using)):
        if value == fingerprint:
            return list(group.pages)
    raise ValidationError("The presented group no longer matches the current evidence.")


def apply_group(
    file_id,
    *,
    fingerprint,
    edition_id,
    expected_edition_number,
    expected_file_revision,
    source_version_id,
    using="default",
):
    """Apply one currently valid automatic whole-page group.

    All writes run in one atomic boundary so a rejected or conflicting
    application leaves no orphan logical pages, revisions or references. The
    original bytes are verified before the transaction; the group's pages enter
    as intact upright originals in their original order. No inspection,
    confirmation, approval, assignment, source write, omission or deletion.
    """
    _validate_fingerprint(fingerprint)
    file = preview_file(file_id, using=using)
    page_indices = _resolve_group(file, fingerprint, using)

    def validate_current(current):
        # Reload the full publication receipt/source closure after acquiring the
        # writer lock. This is database-only: no hashing/native work in atomic.
        current = preview_file(current.pk, using=using)
        if (
            current.sha256 != file.sha256
            or current.byte_size != file.byte_size
            or current.relative_path != file.relative_path
            or current.root_kind != file.root_kind
            or _resolve_group(current, fingerprint, using) != page_indices
        ):
            raise ArchiveConflict()
        if (
            not m.ContentEdition.objects.using(using)
            .filter(
                pk=edition_id,
                arrangement__active=True,
                arrangement__work__active=True,
                part__active=True,
                part__instrument__active=True,
            )
            .exists()
        ):
            raise ValidationError("Select an active explicit content edition.")

    return propose_whole_page_sequence(
        file.pk,
        edition_id=edition_id,
        expected_edition_number=expected_edition_number,
        expected_file_revision=expected_file_revision,
        source_version_id=source_version_id,
        page_indices=page_indices,
        orientations=[0] * len(page_indices),
        using=using,
        validate_current=validate_current,
    )
