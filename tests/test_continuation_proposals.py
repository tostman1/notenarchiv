"""Focused tests for conservative continuation proposals (WP-56, AR19/AR22/AR25).

Synthetic Heading fixtures and deterministic UUIDs only; no database access.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from uuid import UUID

import pytest

from apps.archive.compound_recognition import Heading
from apps.archive.continuation_proposals import GroupProposal, PageObservation, propose_groups

WORK_A = UUID("11111111-1111-1111-1111-111111111111")
WORK_B = UUID("22222222-2222-2222-2222-222222222222")
WORK_C = UUID("33333333-3333-3333-3333-333333333333")


def heading(text: str, work_id: UUID | None, page: int, ambiguous: bool = False) -> Heading:
    return Heading(text=text, work_id=work_id, ambiguous=ambiguous, page=page, box=(1, 2, 3, 4))


def observation(page: int, headings: tuple[Heading, ...] = (), classification: str = "unknown") -> PageObservation:
    return PageObservation(page=page, headings=headings, classification=classification)


def single(page: int, work_id: UUID) -> PageObservation:
    return observation(page, (heading("Title", work_id, page),))


def test_continuation_example_single_work_pages_then_second_work_blank_then_third() -> None:
    observations = [
        single(0, WORK_A),
        observation(1),
        observation(2, classification="music"),
        single(3, WORK_B),
        observation(4),
        observation(5, classification="blank"),
        single(6, WORK_C),
    ]
    groups = propose_groups(observations)
    expected_a = GroupProposal(
        (0, 1, 2),
        WORK_A,
        ("work_heading", "continuation_without_heading", "continuation_without_heading"),
        True,
    )
    expected_b = GroupProposal((3, 4), WORK_B, ("work_heading", "continuation_without_heading"), True)
    expected_blank = GroupProposal((5,), None, ("blank_page",), True)
    expected_c = GroupProposal((6,), WORK_C, ("work_heading",), True)
    assert groups == (expected_a, expected_b, expected_blank, expected_c)
    assert all(g.uncertain for g in groups)


def test_repeated_same_work_heading_continues_group() -> None:
    observations = [single(0, WORK_A), observation(1), single(2, WORK_A), single(3, WORK_B)]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal(
            (0, 1, 2), WORK_A, ("work_heading", "continuation_without_heading", "repeated_work_heading"), True
        ),
        GroupProposal((3,), WORK_B, ("work_heading",), True),
    )


def test_different_known_sole_work_starts_new_group() -> None:
    observations = [single(0, WORK_A), single(1, WORK_B)]
    groups = propose_groups(observations)
    assert len(groups) == 2
    assert groups[0].work_id == WORK_A
    assert groups[1].work_id == WORK_B


def test_multiple_headings_even_same_work_breaks_into_standalone_group() -> None:
    observations = [
        single(0, WORK_A),
        observation(1, (heading("A", WORK_A, 1), heading("A", WORK_A, 1))),
        observation(2),
    ]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal((0,), WORK_A, ("work_heading",), True),
        GroupProposal((1,), None, ("compound_or_ambiguous_page",), True),
        GroupProposal((2,), None, ("unidentified_page",), True),
    )


def test_two_different_works_on_one_page_break_group() -> None:
    observations = [single(0, WORK_A), observation(1, (heading("A", WORK_A, 1), heading("B", WORK_B, 1)))]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal((0,), WORK_A, ("work_heading",), True),
        GroupProposal((1,), None, ("compound_or_ambiguous_page",), True),
    )


def test_ambiguous_sole_heading_is_standalone_uncertain() -> None:
    ambiguous = heading("Marche", None, 1, ambiguous=True)
    observations = [single(0, WORK_A), observation(1, (ambiguous,))]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal((0,), WORK_A, ("work_heading",), True),
        GroupProposal((1,), None, ("compound_or_ambiguous_page",), True),
    )


def test_blank_and_cover_break_prior_group_with_classification_reason() -> None:
    observations = [single(0, WORK_A), observation(1), observation(2, classification="cover"), single(3, WORK_B)]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal((0, 1), WORK_A, ("work_heading", "continuation_without_heading"), True),
        GroupProposal((2,), None, ("cover_page",), True),
        GroupProposal((3,), WORK_B, ("work_heading",), True),
    )


def test_initial_headingless_page_standalone_and_consecutive_headingless_form_one_group() -> None:
    observations = [observation(0), observation(1), single(2, WORK_A)]
    groups = propose_groups(observations)
    assert groups == (
        GroupProposal((0, 1), None, ("unidentified_page",), True),
        GroupProposal((2,), WORK_A, ("work_heading",), True),
    )


def test_blank_classification_does_not_attach_to_active_group() -> None:
    observations = [observation(0), observation(1, classification="blank"), observation(2)]
    groups = propose_groups(observations)
    assert [g.pages for g in groups] == [(0,), (1,), (2,)]
    assert groups[1].reasons == ("blank_page",)
    assert groups[2].reasons == ("unidentified_page",)


def test_gap_in_pages_rejected() -> None:
    with pytest.raises(ValueError, match="consecutive"):
        propose_groups([single(0, WORK_A), single(2, WORK_B)])


def test_out_of_order_pages_rejected() -> None:
    with pytest.raises(ValueError, match="consecutive"):
        propose_groups([single(1, WORK_A), single(0, WORK_B)])


def test_page_must_be_plain_int_bool_rejected() -> None:
    bad = PageObservation(page=True, headings=(), classification="unknown")
    with pytest.raises(ValueError, match="int"):
        propose_groups([bad])
    with pytest.raises(ValueError, match="int"):
        propose_groups([PageObservation(page=1.0, headings=(), classification="unknown")])


def test_page_out_of_bounds_rejected() -> None:
    with pytest.raises(ValueError, match="range"):
        propose_groups([observation(500)])
    with pytest.raises(ValueError, match="range"):
        propose_groups([observation(-1)])


def test_over_500_observations_rejected() -> None:
    observations = [observation(i) for i in range(501)]
    with pytest.raises(ValueError, match="too many"):
        propose_groups(observations)


def test_exactly_500_observations_accepted() -> None:
    observations = [observation(i) for i in range(500)]
    groups = propose_groups(observations)
    assert len(groups) == 1
    assert groups[0].pages == tuple(range(500))
    assert groups[0].reasons == ("unidentified_page",)


def test_tuple_input_accepted_and_other_containers_rejected() -> None:
    assert propose_groups((single(0, WORK_A),)) == propose_groups([single(0, WORK_A)])
    with pytest.raises(ValueError, match="list"):
        propose_groups("bad")


def test_non_page_observation_entry_rejected() -> None:
    with pytest.raises(ValueError, match="PageObservation"):
        propose_groups([observation(0), "not-a-page"])  # type: ignore[list-item]


def test_invalid_classification_rejected() -> None:
    with pytest.raises(ValueError, match="classification"):
        propose_groups([observation(0, classification="score")])


def test_heading_page_mismatch_rejected() -> None:
    mismatched = heading("Title", WORK_A, 5)
    with pytest.raises(ValueError, match="match"):
        propose_groups([observation(0, (mismatched,))])


def test_unambiguous_heading_without_work_id_rejected() -> None:
    with pytest.raises(ValueError, match="work_id"):
        propose_groups([observation(0, (heading("Title", None, 0),))])


def test_ambiguous_heading_with_work_id_rejected() -> None:
    with pytest.raises(ValueError, match="work_id"):
        propose_groups([observation(0, (heading("Title", WORK_A, 0, ambiguous=True),))])


def test_headings_must_be_tuple_and_bounded() -> None:
    with pytest.raises(ValueError, match="tuple"):
        propose_groups([PageObservation(page=0, headings=[heading("Title", WORK_A, 0)], classification="unknown")])
    many = tuple(heading("T", WORK_A, 0) for _ in range(129))
    with pytest.raises(ValueError, match="too many headings"):
        propose_groups([observation(0, many)])
    # 128 headings on one page are accepted (same work repeated: standalone group).
    limit = tuple(heading("T", WORK_A, 0) for _ in range(128))
    groups = propose_groups([observation(0, limit)])
    assert groups[0].reasons == ("compound_or_ambiguous_page",)


def test_non_heading_entry_rejected() -> None:
    with pytest.raises(ValueError, match="Heading"):
        propose_groups([PageObservation(page=0, headings=("text-only",), classification="unknown")])  # type: ignore[list-item]


def test_outputs_are_immutable_frozen_tuples() -> None:
    observations = [single(0, WORK_A), observation(1)]
    groups = propose_groups(observations)
    assert type(groups) is tuple
    for group in groups:
        assert isinstance(group, GroupProposal)
        assert type(group.pages) is tuple
        assert type(group.reasons) is tuple
        with pytest.raises(FrozenInstanceError):
            group.pages = (999,)  # type: ignore[misc]
        with pytest.raises(FrozenInstanceError):
            group.uncertain = False  # type: ignore[misc]
    obs = observation(0, (heading("Title", WORK_A, 0),))
    with pytest.raises(FrozenInstanceError):
        obs.classification = "blank"  # type: ignore[misc]


def test_default_page_observation_values() -> None:
    obs = PageObservation(page=7)
    assert obs.headings == ()
    assert obs.classification == "unknown"
    assert replace(obs, page=8).page == 8  # frozen dataclass still supports replace


def test_single_resolved_cross_source_agreement_is_not_compound_and_keeps_observations():
    ocr = heading("March", WORK_A, 0)
    layer = replace(ocr, text="Title: Alias", provenance="pdf_text", box=None)
    obs = observation(0, (ocr, layer))
    assert propose_groups([obs, observation(1)]) == (
        GroupProposal((0, 1), WORK_A, ("work_heading", "continuation_without_heading")),
    )
    assert obs.headings == (ocr, layer) and layer.box is None


@pytest.mark.parametrize("kind", ["opposing", "numbers", "same_source", "repeat", "ambiguous", "mixed_ambiguity"])
def test_cross_source_identity_aggregation_does_not_hide_compound_or_ambiguous(kind):
    first = heading("March", WORK_A, 0)
    second = replace(first, provenance="pdf_text", box=None)
    pair = (first, second)
    if kind == "opposing":
        pair = (first, replace(second, work_id=WORK_B))
    elif kind == "numbers":
        pair = (replace(first, printed_number="1"), replace(second, printed_number="2"))
    elif kind == "same_source":
        pair = (first, first)
    elif kind == "repeat":
        pair = (first, second, second)
    elif kind == "ambiguous":
        pair = (
            replace(first, ambiguous=True, work_id=None),
            replace(second, text="Other ambiguity set", ambiguous=True, work_id=None),
        )
    else:
        pair = (first, replace(second, ambiguous=True, work_id=None))
    assert propose_groups([observation(0, pair)])[0] == GroupProposal((0,), None, ("compound_or_ambiguous_page",))


def test_invalid_heading_provenance_fails_closed():
    with pytest.raises(ValueError, match="provenance"):
        propose_groups([observation(0, (replace(heading("March", WORK_A, 0), provenance="unknown"),))])
