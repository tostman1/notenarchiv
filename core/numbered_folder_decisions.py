"""Pure decision compiler for WP-43 numbered part-folder imports.

Compiles one existing :class:`core.numbered_folders.NumberedFolderProposal`
plus explicit caller decisions into one bounded, immutable shared-list
decision record.  This module performs no catalog, database, filesystem or
OCR access and never mutates its proposal.  Arrangement UUID selections are
unvalidated catalog hints: the later durable service must validate each
selected arrangement as an active arrangement before any confirmation.

Modes:

- ``PRESERVE``: decisions must cover every number ``1..max_observed``
  exactly.  An observed number selects a UUID or becomes an intentional
  reserve (``None``); a never-observed number must be an explicit ``None``
  reserve, never an invented assignment.  The compiled list is dense
  ``1..N``.
- ``RENUMBER``: decisions must cover every observed number exactly, without
  fabricated gaps, and require ``renumber_ack=True``.  Observed numbers may
  also become intentional reserves.  The compiled list is dense in original
  number order and retains the original number in each slot's trace.

Conflict acknowledgement is explicit: ``conflict_acks`` must equal exactly
the proposal positions flagged ``conflict=True`` (no automatic filename
choice); acknowledgements for non-conflicting positions are rejected.  The
compiler does not acknowledge rejected inventory evidence, PDF visual
review or musical completeness; the later durable service does.
"""

import re
from dataclasses import dataclass
from uuid import UUID

from core.numbered_folders import MAX_NUMBER, NumberedFolderPosition, NumberedFolderProposal

MODE_PRESERVE = "PRESERVE"
MODE_RENUMBER = "RENUMBER"
MAX_SLOTS = MAX_NUMBER

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


@dataclass(frozen=True)
class SharedImportSlot:
    """One dense position of the compiled shared import list."""

    order: int
    source_number: int
    arrangement_id: str | None
    reserve: bool


@dataclass(frozen=True)
class CompiledImportDecisions:
    """Immutable compiled decision record for one shared numbered list."""

    mode: str
    slots: tuple[SharedImportSlot, ...]
    acknowledged_conflicts: frozenset[int]


def _uuid_or_reserve(value):
    """Validate one decision value: canonical UUID string or explicit None."""
    if value is None:
        return None
    if not isinstance(value, str) or _UUID.fullmatch(value) is None:
        raise ValueError("arrangement selections must be canonical UUID strings or explicit None")
    return str(UUID(value))


def _int_set(values, name):
    """Validate a set/frozenset whose elements are exactly integers."""
    if not isinstance(values, (set, frozenset)):
        raise ValueError(f"{name} must be a set or frozenset of position numbers")
    if any(type(number) is not int for number in values):
        raise ValueError(f"{name} must contain integers only")
    return frozenset(values)


def compile_import_decisions(proposal, mode, decisions, conflict_acks, renumber_ack):
    """Compile explicit shared-list decisions for one numbered-folder proposal.

    Returns an immutable :class:`CompiledImportDecisions`.  Any unknown mode,
    invalid type, out-of-bounds or duplicate proposal number, extra or
    missing decision key, invented assignment to a never-observed number,
    non-conflict conflict acknowledgement or inconsistent renumber
    acknowledgement raises ``ValueError``; no partial result is returned.
    """
    if not isinstance(proposal, NumberedFolderProposal):
        raise ValueError("proposal must be a NumberedFolderProposal")
    if mode not in (MODE_PRESERVE, MODE_RENUMBER):
        raise ValueError("mode must be PRESERVE or RENUMBER")
    if type(renumber_ack) is not bool:
        raise ValueError("renumber_ack must be a boolean")
    if renumber_ack != (mode == MODE_RENUMBER):
        raise ValueError("RENUMBER requires renumber_ack=True and PRESERVE requires renumber_ack=False")

    observed = []
    if not isinstance(proposal.positions, tuple) or len(proposal.positions) > MAX_SLOTS:
        raise ValueError("proposal positions must be a bounded tuple")
    for position in proposal.positions:
        if not isinstance(position, NumberedFolderPosition) or type(position.conflict) is not bool:
            raise ValueError("proposal positions must have explicit boolean conflict flags")
        if type(position.number) is not int or not 1 <= position.number <= MAX_NUMBER:
            raise ValueError(f"proposal position numbers must be integers within 1..{MAX_NUMBER}")
        observed.append(position.number)
    if len(observed) != len(set(observed)):
        raise ValueError("proposal position numbers must be unique")
    if not observed:
        raise ValueError("proposal must contain at least one position")
    observed.sort()

    acknowledged = _int_set(conflict_acks, "conflict_acks")
    conflicts = frozenset(position.number for position in proposal.positions if position.conflict)
    if acknowledged != conflicts:
        raise ValueError("conflict_acks must contain exactly the conflicting position numbers")

    if not isinstance(decisions, dict):
        raise ValueError("decisions must be a dict of position number to UUID string or None")
    if any(type(number) is not int for number in decisions):
        raise ValueError("decision keys must be integers (position numbers)")
    observed_set = set(observed)
    required = frozenset(range(1, max(observed) + 1)) if mode == MODE_PRESERVE else frozenset(observed)
    if frozenset(decisions) != required:
        raise ValueError("decisions must cover the required position numbers exactly")
    if mode == MODE_PRESERVE:
        invented = [number for number in required - observed_set if decisions[number] is not None]
        if invented:
            raise ValueError("never-observed numbers must be explicit None reserves, never invented assignments")

    if len(required) > MAX_SLOTS:
        raise ValueError(f"compiled list exceeds {MAX_SLOTS} slots")
    slots = []
    for order, source in enumerate(sorted(required), start=1):
        arrangement_id = _uuid_or_reserve(decisions[source])
        slots.append(SharedImportSlot(order, source, arrangement_id, arrangement_id is None))
    return CompiledImportDecisions(mode, tuple(slots), acknowledged)
