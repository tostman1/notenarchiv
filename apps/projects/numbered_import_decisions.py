"""Durable, append-only capture of explicit WP-43 numbered import decisions.

``capture_decisions`` persists the caller's explicit, already-compiled
decisions for one persisted immutable proposal as one
:class:`NumberedImportDecision` header plus dense
:class:`NumberedImportDecisionSlot` rows.  It is decision capture only: no
confirmation, no PDF approval, no project revision increment, no list,
archive or history mutation, and no claim of final musical review.

The transaction first runs one conditional no-op ``UPDATE`` of the ACTIVE
project at the exact expected revision (the same writer-lock pattern as the
capture stage); the persisted capture must additionally still validate
``OK`` against the current authoritative state and the expected revision
must equal the capture's recorded revision.  The planner proposal is then
derived from the current adapter on top of that verified capture.  The pure
compiler validates the exact conflicts, gaps and renumber decisions; each
selected catalog arrangement is explicitly fetched as active (arrangement
and work) with no inference or substitution.  The excluded-evidence
acknowledgement must equal exactly the index-entry IDs rejected by the
adapter plus the IDs behind the planner's rejected entries; all captured
evidence rows stay untouched and preserved.

IDs are strict UUID strings (``set``/``frozenset``), bounded by
``MAX_CAPTURE_IDS``; the canonical digest covers the proposal's snapshot
digest and every decision, acknowledgement, catalog pin and slot field. Slots are
validated before ``bulk_create`` and any invalid capture rolls back
atomically.  No idempotency is claimed: later confirmation needs it.
"""

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F

from apps.catalog.models import Arrangement
from apps.projects import models as m
from apps.projects import numbered_import as ni
from apps.projects import numbered_import_snapshots as snapshots
from apps.projects.numbered_import_models import MAX_CAPTURE_IDS, UUID_PATTERN, validate_catalog_pins
from apps.projects.services import ProjectConflict, reviewer
from core.numbered_folder_decisions import MODE_PRESERVE, MODE_RENUMBER, compile_import_decisions
from core.numbered_folders import CANDIDATE as PLANNER_CANDIDATE

MODES = (MODE_PRESERVE, MODE_RENUMBER)


def _uuid_ids(value, name):
    """Strict bounded UUID set: every element a canonical UUID string."""
    if not isinstance(value, (set, frozenset)):
        raise ValidationError(f"{name} must be a set or frozenset of UUID identifiers.")
    if len(value) > MAX_CAPTURE_IDS:
        raise ValidationError(f"{name} exceeds its bound.")
    normalized = set()
    for item in value:
        if type(item) is not str or UUID_PATTERN.fullmatch(item) is None:
            raise ValidationError(f"{name} must contain UUID identifiers only.")
        normalized.add(str(UUID(item)))
    return normalized


def _capture_slot_rows(decision, compiled, arrangements):
    """Bounded dense slot rows, each instance-validated before bulk_create."""
    if [slot.order for slot in compiled.slots] != list(range(1, len(compiled.slots) + 1)):
        raise ValidationError("Compiled slots must form a bounded dense order.")
    rows = []
    for slot in compiled.slots:
        row = m.NumberedImportDecisionSlot(
            decision=decision,
            arrangement=arrangements.get(slot.arrangement_id),
            order=slot.order,
            source_number=slot.source_number,
            reserve=slot.reserve,
        )
        row.full_clean()
        rows.append(row)
    return rows


def capture_decisions(
    proposal_id,
    *,
    actor,
    expected_revision,
    mode,
    decisions,
    conflict_acks,
    renumber_ack,
    excluded_evidence_ids,
):
    """Capture one immutable, append-only decision record for one proposal.

    ``proposal_id`` identifies the persisted capture; ``actor`` must be an
    active authenticated user; ``expected_revision`` is the exact positive
    project revision still observed by the reviewer; ``mode``,
    ``decisions``, ``conflict_acks`` and ``renumber_ack`` are the compiler's
    explicit inputs; ``excluded_evidence_ids`` is the bounded strict UUID
    set acknowledging exactly the rejected evidence.  Returns the persisted
    :class:`NumberedImportDecision`.  No confirmation, approval, revision or
    list mutation happens; the capture claims no final musical review.
    """
    if type(expected_revision) is not int or expected_revision < 1:
        raise ProjectConflict()
    if mode not in MODES:
        raise ValidationError("Decision mode must be PRESERVE or RENUMBER.")
    if type(renumber_ack) is not bool:
        raise ValidationError("renumber_ack must be a boolean.")
    if not isinstance(conflict_acks, (set, frozenset)):
        raise ValidationError("conflict_acks must be a set or frozenset of position numbers.")
    excluded = _uuid_ids(excluded_evidence_ids, "excluded_evidence_ids")
    if not isinstance(decisions, dict):
        raise ValidationError("decisions must be a dict of position number to UUID string or None.")
    try:
        proposal = m.NumberedImportProposal.objects.get(pk=proposal_id)
    except (ValidationError, ValueError, OverflowError):
        raise ValidationError("A valid capture identifier is required") from None
    except m.NumberedImportProposal.DoesNotExist:
        raise ValidationError("Unknown numbered import capture") from None
    if expected_revision != proposal.captured_project_revision:
        raise ProjectConflict()

    with transaction.atomic():
        # One conditional no-op UPDATE asserts the capture's project is still
        # ACTIVE at the expected revision while holding the writer lock.
        if not m.Project.objects.filter(pk=proposal.project_id, revision=expected_revision, status="ACTIVE").update(
            revision=F("revision")
        ):
            raise ProjectConflict()
        user = reviewer(actor)
        reason, _ = snapshots.validate_current(proposal.pk)
        if reason != snapshots.OK:
            raise ProjectConflict()
        try:
            current = ni.build_indexed_proposal(proposal.index_scan.pk)
        except ni.ProposalError as error:
            raise ValidationError("The captured proposal can no longer be derived.") from error
        try:
            compiled = compile_import_decisions(current.proposal, mode, decisions, conflict_acks, renumber_ack)
        except ValueError as error:
            raise ValidationError(str(error)) from None

        # Every selected arrangement is explicitly verified active in the
        # catalog (arrangement and its work); no inference or substitution.
        arrangements = {}
        for slot in compiled.slots:
            if slot.arrangement_id is None:
                continue
            if slot.arrangement_id in arrangements:
                continue
            try:
                found = Arrangement.objects.select_related("work").get(
                    pk=UUID(slot.arrangement_id), active=True, work__active=True
                )
            except (Arrangement.DoesNotExist, ValidationError, ValueError):
                raise ValidationError("Every selected arrangement must be active in the catalog.") from None
            arrangements[slot.arrangement_id] = found

        # Evidence rejected by the adapter, plus the index entries behind the
        # planner's rejected candidate entries: exactly what the reviewer
        # excluded from the shared list.
        rejected_evidence = frozenset(
            reference.index_entry_id for reference in current.entries if reference.status == ni.REJECTED
        )
        eligible = [reference for reference in current.entries if reference.status == ni.ELIGIBLE]
        planner_rejected = frozenset(
            reference.index_entry_id
            for reference, entry in zip(eligible, current.proposal.entries, strict=True)
            if entry.status != PLANNER_CANDIDATE
        )
        if excluded != (rejected_evidence | planner_rejected):
            raise ValidationError("excluded_evidence_ids must acknowledge exactly the rejected evidence.")

        catalog_pins = _catalog_pins(arrangements)
        digest = _decision_digest(proposal, compiled, excluded, catalog_pins)
        decision = m.NumberedImportDecision.objects.create(
            proposal=proposal,
            creator=user,
            mode=compiled.mode,
            renumber_ack=compiled.mode == MODE_RENUMBER,
            conflict_acks=sorted(compiled.acknowledged_conflicts),
            excluded_evidence_ids=sorted(excluded),
            catalog_pins=catalog_pins,
            digest=digest,
        )
        try:
            m.NumberedImportDecisionSlot.objects.bulk_create(
                _capture_slot_rows(decision, compiled, arrangements), batch_size=1000
            )
        except (ValidationError, IntegrityError) as error:
            raise ValidationError("Bounded decision slot capture failed") from error
        return decision


def _catalog_pins(arrangements):
    """Freeze revision contracts and displayed musical identity, not live FK names."""
    pins = {
        "version": 1,
        "arrangements": [
            {
                "arrangement_id": str(arrangement.pk),
                "arrangement_revision": arrangement.revision,
                "work_id": str(arrangement.work_id),
                "work_revision": arrangement.work.revision,
                "title": arrangement.work.title,
                "composer": arrangement.work.composer,
                "arranger": arrangement.arranger,
                "edition": arrangement.edition,
            }
            for _, arrangement in sorted(arrangements.items())
        ],
    }
    validate_catalog_pins(pins)
    return pins


def _decision_digest(proposal, compiled, excluded, catalog_pins):
    """Canonical digest over the proposal snapshot digest and all decision fields."""
    from apps.projects.preflight_services import fingerprint

    return fingerprint(
        {
            "proposal_id": str(proposal.pk),
            "proposal_snapshot_sha256": proposal.snapshot_sha256,
            "mode": compiled.mode,
            "renumber_ack": compiled.mode == MODE_RENUMBER,
            "conflict_acks": sorted(compiled.acknowledged_conflicts),
            "excluded_evidence_ids": sorted(excluded),
            "catalog_pins": catalog_pins,
            "slots": [
                {
                    "order": slot.order,
                    "source_number": slot.source_number,
                    "arrangement_id": slot.arrangement_id,
                    "reserve": slot.reserve,
                }
                for slot in compiled.slots
            ],
        }
    )
