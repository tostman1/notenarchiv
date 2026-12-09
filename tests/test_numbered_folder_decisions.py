"""Focused synthetic tests for the pure numbered-folder decision compiler (WP-43)."""

import copy

import pytest

from core.numbered_folder_decisions import (
    MODE_PRESERVE,
    MODE_RENUMBER,
    CompiledImportDecisions,
    SharedImportSlot,
    compile_import_decisions,
)
from core.numbered_folders import (
    NumberedFolderPosition,
    NumberedFolderProposal,
    plan_numbered_folders,
)

U1 = "11111111-1111-4111-8111-111111111111"
U2 = "22222222-2222-4222-8222-222222222222"


def _proposal(*numbers, conflict_numbers=()):
    positions = tuple(NumberedFolderPosition(number, ("T",), ("P",), number in conflict_numbers) for number in numbers)
    return NumberedFolderProposal((), (), (), positions)


def test_preserve_emits_dense_slots_and_explicit_reserves():
    proposal = plan_numbered_folders(["Alt/01_A.pdf", "Alt/03_C.pdf"])
    compiled = compile_import_decisions(proposal, MODE_PRESERVE, {1: U1, 2: None, 3: U2}, set(), False)
    assert compiled.mode == MODE_PRESERVE
    assert isinstance(compiled, CompiledImportDecisions)
    assert compiled.slots == (
        SharedImportSlot(1, 1, U1, False),
        SharedImportSlot(2, 2, None, True),
        SharedImportSlot(3, 3, U2, False),
    )
    assert compiled.acknowledged_conflicts == frozenset()


def test_renumber_requires_ack_keeps_dense_order_and_trace():
    compiled = compile_import_decisions(_proposal(1, 3), MODE_RENUMBER, {1: None, 3: U1}, set(), True)
    assert [slot.order for slot in compiled.slots] == [1, 2]
    assert [slot.source_number for slot in compiled.slots] == [1, 3]
    assert compiled.slots[0].reserve is True
    assert compiled.slots[1].arrangement_id == U1


def test_conflict_acks_must_match_conflicting_positions_exactly():
    # One title under two numbers flags both positions as conflicts.
    proposal = plan_numbered_folders(["Alt/01_Walzer.pdf", "Alt/02_Walzer.pdf"])
    compiled = compile_import_decisions(proposal, MODE_RENUMBER, {1: U1, 2: U2}, {1, 2}, True)
    assert compiled.acknowledged_conflicts == frozenset({1, 2})


@pytest.mark.parametrize(
    ("proposal", "mode", "decisions", "acks", "ack"),
    [
        pytest.param(_proposal(1), "SHUFFLE", {1: None}, set(), False, id="unknown-mode"),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: None}, set(), True, id="preserve-acks-renumber"),
        pytest.param(_proposal(1), MODE_RENUMBER, {1: None}, set(), False, id="renumber-missing-ack"),
        pytest.param(_proposal(1), MODE_RENUMBER, {1: None}, set(), 1, id="renumber-ack-not-bool"),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: U1}, (1,), False, id="acks-not-a-set"),
        pytest.param(_proposal(1), MODE_PRESERVE, {"1": None}, set(), False, id="string-key"),
        pytest.param(_proposal(1), MODE_PRESERVE, [1], set(), False, id="decisions-not-dict"),
        pytest.param(_proposal(1, 2), MODE_PRESERVE, {1: None}, set(), False, id="missing-key"),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: None, 2: None}, set(), False, id="extra-key"),
        pytest.param(_proposal(1, 3), MODE_PRESERVE, {1: U1, 2: U2, 3: U1}, set(), False, id="invented-gap-assignment"),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: "not-a-uuid"}, set(), False, id="malformed-uuid"),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: U1 + "\n"}, set(), False, id="uuid-trailing-newline"),
        pytest.param(NumberedFolderProposal((), (), (), (None,)), MODE_PRESERVE, {}, set(), False, id="bad-position"),
        pytest.param(
            NumberedFolderProposal((), (), (), (NumberedFolderPosition(1, (), (), 1),)),
            MODE_PRESERVE,
            {1: None},
            set(),
            False,
            id="nonboolean-conflict",
        ),
        pytest.param(_proposal(1), MODE_PRESERVE, {1: 1}, set(), False, id="non-string-selection"),
        pytest.param(
            _proposal(1, 2, conflict_numbers=(2,)), MODE_RENUMBER, {1: None, 2: None}, {1}, True, id="ack-non-conflict"
        ),
        pytest.param(
            _proposal(1, 2, conflict_numbers=(2,)),
            MODE_RENUMBER,
            {1: None, 2: None},
            set(),
            True,
            id="missing-conflict-ack",
        ),
        pytest.param(NumberedFolderProposal((), (), (), ()), MODE_PRESERVE, {}, set(), False, id="empty-proposal"),
        pytest.param(_proposal(1, 1), MODE_PRESERVE, {1: None}, set(), False, id="duplicate-position"),
        pytest.param(_proposal(0), MODE_PRESERVE, {0: None}, set(), False, id="zero-position"),
        pytest.param(_proposal(1001), MODE_PRESERVE, {1001: None}, set(), False, id="out-of-range-position"),
        pytest.param("nope", MODE_PRESERVE, {}, set(), False, id="not-a-proposal"),
    ],
)
def test_invalid_input_fails_closed_without_partial_results(proposal, mode, decisions, acks, ack):
    with pytest.raises(ValueError):
        compile_import_decisions(proposal, mode, decisions, acks, ack)


def test_slot_bound_is_exactly_1000():
    proposal = _proposal(*range(1, 1001))
    compiled = compile_import_decisions(proposal, MODE_PRESERVE, dict.fromkeys(range(1, 1001)), set(), False)
    assert len(compiled.slots) == 1000
    with pytest.raises(ValueError):
        compile_import_decisions(_proposal(*range(1, 1002)), MODE_PRESERVE, dict.fromkeys(range(1, 1002)), set(), False)


def test_outputs_are_immutable_and_input_is_not_mutated():
    proposal = plan_numbered_folders(["Alt/01_A.pdf", "Alt/03_C.pdf"])
    before = copy.deepcopy(proposal)
    first = compile_import_decisions(proposal, MODE_PRESERVE, {1: U1, 2: None, 3: U2}, set(), False)
    second = compile_import_decisions(proposal, MODE_PRESERVE, {1: U1, 2: None, 3: U2}, set(), False)
    assert proposal == before
    assert first == second
    with pytest.raises(AttributeError):
        first.slots = ()
    with pytest.raises(AttributeError):
        first.slots[0].reserve = False


def test_uuid_selections_are_canonicalized_without_mutating_inputs():
    canonical = "abcdefab-cdef-4abc-8def-abcdefabcdef"
    decisions = {1: canonical.upper(), 2: canonical}
    compiled = compile_import_decisions(_proposal(1, 2), MODE_PRESERVE, decisions, set(), False)
    assert [slot.arrangement_id for slot in compiled.slots] == [canonical, canonical]
    assert decisions[1] == canonical.upper()
