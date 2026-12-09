"""Read-only revalidation of one persisted WP-43 numbered import decision.

``validate_decision`` re-derives one immutable, append-only
:class:`NumberedImportDecision` capture from database reads only and returns
the compiled shared-list decision when the stored header, every frozen slot
and the authoritative current state all still align.  It is review evidence
only: it confirms nothing, approves no PDF, mutates no project, list,
revision, history or archive state, touches no filesystem, and claims no
final transaction or byte verification.  An unknown, corrupt or stale
decision — a malformed header or slot, a capture that no longer validates
``OK``, absent or stale arrangement/work pins, a selected arrangement that is
no longer active, or a digest that no
longer matches the stored record — fails closed with ``ValidationError``
before anything is returned.
"""

import re

from django.core.exceptions import ValidationError

from apps.catalog.models import Arrangement
from apps.projects import models as m
from apps.projects import numbered_import as ni
from apps.projects import numbered_import_decisions as capture_service
from apps.projects import numbered_import_snapshots as snapshots
from apps.projects.numbered_import_models import UUID_PATTERN, _id_list, _number_list, validate_catalog_pins
from core.numbered_folder_decisions import (
    MAX_SLOTS,
    MODE_PRESERVE,
    MODE_RENUMBER,
    CompiledImportDecisions,
    SharedImportSlot,
    compile_import_decisions,
)
from core.numbered_folders import CANDIDATE as PLANNER_CANDIDATE

MODES = (MODE_PRESERVE, MODE_RENUMBER)
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _validate_header(decision):
    """Strict field checks for the stored header without any save or update."""
    if decision.mode not in MODES:
        raise ValidationError("Stored decision mode is invalid.")
    if type(decision.renumber_ack) is not bool or decision.renumber_ack != (decision.mode == MODE_RENUMBER):
        raise ValidationError("Stored decision mode and renumber acknowledgement must match.")
    if not _DIGEST.fullmatch(decision.digest or ""):
        raise ValidationError("Stored decision digest is invalid.")
    _number_list(decision.conflict_acks, "conflict_acks")
    _id_list(decision.excluded_evidence_ids, "excluded_evidence_ids")
    validate_catalog_pins(decision.catalog_pins)


def _validate_slots(slots):
    """Bounded strictly shaped slot rows, exactly as frozen in the database."""
    if not slots or len(slots) > MAX_SLOTS:
        raise ValidationError("A stored decision must contain bounded dense slots.")
    if [slot.order for slot in slots] != list(range(1, len(slots) + 1)):
        raise ValidationError("Stored decision slots must form a bounded dense order.")
    source_numbers = set()
    for slot in slots:
        if type(slot.order) is not int or type(slot.reserve) is not bool:
            raise ValidationError("Stored decision slot order and reserve types are invalid.")
        if type(slot.source_number) is not int or not 1 <= slot.source_number <= MAX_SLOTS:
            raise ValidationError("A stored decision slot source number is invalid.")
        if slot.source_number in source_numbers:
            raise ValidationError("Stored decision slot source numbers must be unique.")
        source_numbers.add(slot.source_number)
        if slot.reserve != (slot.arrangement_id is None):
            raise ValidationError("A stored slot is either an explicit reserve or one selected arrangement.")
        if slot.arrangement_id is not None and UUID_PATTERN.fullmatch(str(slot.arrangement_id)) is None:
            raise ValidationError("A stored decision slot arrangement must be a canonical identity.")
    return slots


def frozen_decision_slots(decision):
    """Check stored evidence without consulting mutable index, catalog or project state."""
    _validate_header(decision)
    slots = _validate_slots(list(decision.slots.order_by("order")[: MAX_SLOTS + 1]))
    compiled = CompiledImportDecisions(
        mode=decision.mode,
        slots=tuple(
            SharedImportSlot(
                slot.order, slot.source_number, str(slot.arrangement_id) if slot.arrangement_id else None, slot.reserve
            )
            for slot in slots
        ),
        acknowledged_conflicts=frozenset(decision.conflict_acks),
    )
    if (
        capture_service._decision_digest(
            decision.proposal, compiled, decision.excluded_evidence_ids, decision.catalog_pins
        )
        != decision.digest
    ):
        raise ValidationError("The stored decision digest no longer matches the stored decision.")
    return slots


def validate_decision(decision_id):
    """Revalidate one persisted immutable decision from reads only.

    Returns the immutable :class:`CompiledImportDecisions` when the stored
    header and slots are strict, the referenced capture still validates
    ``OK`` against the current authoritative state, the stored decisions
    compile exactly against the current planner proposal, every explicitly
    selected arrangement is still active with unchanged pinned arrangement/work
    identity and revisions (never substituted), the stored acknowledgement equals exactly the currently
    rejected evidence, and the recomputed canonical digest equals the stored
    digest.  Otherwise raises ``ValidationError``.  This is read-only review
    evidence; it is not a confirmation and claims no final transaction or
    byte verification.
    """
    try:
        decision = m.NumberedImportDecision.objects.get(pk=decision_id)
    except (ValidationError, ValueError, OverflowError, TypeError):
        raise ValidationError("A valid decision identifier is required.") from None
    except m.NumberedImportDecision.DoesNotExist:
        raise ValidationError("Unknown numbered import decision.") from None
    _validate_header(decision)
    slots = _validate_slots(list(decision.slots.order_by("order")[: MAX_SLOTS + 1]))

    reason, _ = snapshots.validate_current(decision.proposal_id)
    if reason != snapshots.OK:
        raise ValidationError("The captured proposal is no longer current.")
    try:
        current = ni.build_indexed_proposal(decision.proposal.index_scan_id)
    except ni.ProposalError:
        raise ValidationError("The captured proposal can no longer be derived.") from None

    # Exact compiler inputs reconstructed from the stored slots: PRESERVE keys
    # are the source numbers including explicit gap reserves, RENUMBER keys
    # are the observed numbers; the compiler re-enforces mode, coverage,
    # conflicts and renumber acknowledgement.
    decisions = {
        slot.source_number: str(slot.arrangement_id) if slot.arrangement_id is not None else None for slot in slots
    }
    excluded = set(decision.excluded_evidence_ids)
    try:
        compiled = compile_import_decisions(
            current.proposal,
            decision.mode,
            decisions,
            frozenset(decision.conflict_acks),
            decision.renumber_ack,
        )
    except ValueError:
        raise ValidationError("The stored decisions no longer compile against the current proposal.") from None

    stored_slots = [(slot.order, slot.source_number, decisions[slot.source_number], slot.reserve) for slot in slots]
    compiled_slots = [(slot.order, slot.source_number, slot.arrangement_id, slot.reserve) for slot in compiled.slots]
    if stored_slots != compiled_slots:
        raise ValidationError("Stored decision slot order no longer matches the compiled decision.")

    # Re-read under confirmation's SQLite writer boundary before any mutation.
    # Identity fields also catch direct ORM edits that bypass service revisions.
    arrangements = {}
    for arrangement_id in {slot.arrangement_id for slot in slots if slot.arrangement_id is not None}:
        try:
            found = Arrangement.objects.select_related("work").get(pk=arrangement_id, active=True, work__active=True)
        except Arrangement.DoesNotExist:
            raise ValidationError("Every selected arrangement must still be active in the catalog.") from None
        arrangements[str(arrangement_id)] = found
    if capture_service._catalog_pins(arrangements) != decision.catalog_pins:
        raise ValidationError("The selected catalog identity or revision no longer matches its frozen pins.")

    rejected_evidence = frozenset(
        reference.index_entry_id for reference in current.entries if reference.status == ni.REJECTED
    )
    eligible = [reference for reference in current.entries if reference.status == ni.ELIGIBLE]
    try:
        planner_rejected = frozenset(
            reference.index_entry_id
            for reference, entry in zip(eligible, current.proposal.entries, strict=True)
            if entry.status != PLANNER_CANDIDATE
        )
    except ValueError:
        raise ValidationError("The captured evidence no longer aligns with the current planner output.") from None
    if excluded != (rejected_evidence | planner_rejected):
        raise ValidationError("The stored acknowledgement no longer matches exactly the rejected evidence.")

    if (
        capture_service._decision_digest(decision.proposal, compiled, excluded, decision.catalog_pins)
        != decision.digest
    ):
        raise ValidationError("The stored decision digest no longer matches the stored decision.")
    return compiled
