"""Pure, read-only part-aware instrument context and continuation proposals.

AR-19/AR-25 and SC-06: ``instrument_context`` derives a bounded per-page
instrument/part observation from independent OCR lines and the PDF text layer,
and ``propose_groups`` turns those observations into conservative page groups.
Opposing known variants or different nonempty part sets are a *conflict*, never
merged into one identity; a combined label such as ``II/III`` is one identity
tuple. Cover-level hints stay provenance-only and never classify a page as a
cover. Everything is deterministic, synthetic and database-free: a proposal is
never an approval and no assignment is ever made here.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from uuid import UUID

import pytest

from apps.archive.compound_recognition import Heading
from apps.archive.continuation_proposals import (
    GroupProposal,
    InstrumentContext,
    PageObservation,
    instrument_context,
    propose_groups,
)
from apps.archive.recognition import RuleSet

WORK_A = UUID("11111111-1111-1111-1111-111111111111")
WORK_B = UUID("22222222-2222-2222-2222-222222222222")

# Catalog-like deterministic identity fixtures (synthetic; not a real catalog).
TRB = UUID("a0000000-0000-4000-8000-000000000001")
TPT = UUID("a0000000-0000-4000-8000-000000000002")
SAX_EB = UUID("a0000000-0000-4000-8000-000000000003")
SAX_BB = UUID("a0000000-0000-4000-8000-000000000004")
TRB_2 = UUID("b0000000-0000-4000-8000-000000000001")
TRB_3 = UUID("b0000000-0000-4000-8000-000000000002")
TPT_1 = UUID("b0000000-0000-4000-8000-000000000003")


def rules() -> RuleSet:
    """A bounded catalog-like rule set: works plus variants and playable parts."""
    return RuleSet(
        version="test",
        works={"march": [WORK_A], "polka": [WORK_B]},
        variants=(
            {"id": TRB, "name_key": "trombone", "pitch_key": None},
            {"id": TPT, "name_key": "trumpet", "pitch_key": None},
            {"id": SAX_EB, "name_key": "saxophone", "pitch_key": "Eb"},
            {"id": SAX_BB, "name_key": "saxophone", "pitch_key": "Bb"},
        ),
        parts_by_instrument={
            TRB: [
                {"id": TRB_2, "code": "2", "code_key": "2"},
                {"id": TRB_3, "code": "3", "code_key": "3"},
            ],
            TPT: [{"id": TPT_1, "code": "1", "code_key": "1"}],
        },
        part_instrument={TRB_2: TRB, TRB_3: TRB, TPT_1: TPT},
    )


def word(text, block=1, left=0):
    return {"text": text, "box": [left, 10, left + 20, 30], "line": [1, block, 1, 1]}


def heading(text, work_id, page, ambiguous=False):
    return Heading(text=text, work_id=work_id, ambiguous=ambiguous, page=page, box=(1, 2, 3, 4))


def obs(page, headings=(), classification="unknown", instrument=None):
    return PageObservation(page=page, headings=headings, classification=classification, instrument=instrument)


def ctx(label, variant_id, part_ids, page, provenance="ocr", exact=False, conflict=False):
    return InstrumentContext(
        label=label,
        variant_id=variant_id,
        part_ids=part_ids,
        exact=exact,
        conflict=conflict,
        provenance=provenance,
        page=page,
    )


# --- instrument_context: resolution and conflict semantics -------------------


def test_single_known_instrument_and_part_resolve_and_preserve_label():
    context = instrument_context({"words": [word("Trombone 2")], "text_layer": ""}, rules(), page=1)
    assert context is not None
    assert context.label == "Trombone 2"
    assert context.variant_id == TRB
    assert context.part_ids == (TRB_2,)
    assert context.conflict is False
    assert context.provenance == "ocr"
    assert context.page == 1
    # One identity tuple; a combined reading is never split here.
    assert context.identity == (TRB, (TRB_2,))


def test_opposing_known_variants_are_a_conflict_never_union():
    context = instrument_context(
        {"words": [word("Trombone 2", block=1), word("Trumpet 1", block=2)], "text_layer": ""},
        rules(),
        page=1,
    )
    assert context is not None
    assert context.conflict is True
    assert context.variant_id is None
    assert context.part_ids == ()
    # The observed labels remain visible; nothing is merged into one identity.
    assert "Trombone 2" in context.label and "Trumpet 1" in context.label


def test_different_nonempty_part_sets_same_variant_are_a_conflict():
    context = instrument_context(
        {"words": [word("Trombone 2", block=1), word("Trombone 3", block=2)], "text_layer": ""},
        rules(),
        page=1,
    )
    assert context is not None
    assert context.conflict is True
    assert context.variant_id is None
    # A union (both part ids) would silently merge two distinct parts; rejected.
    assert context.part_ids == ()


def test_agreeing_part_lines_same_variant_resolve_to_one_identity():
    context = instrument_context(
        {"words": [word("Trombone 2", block=1), word("Trombone 2", block=2)], "text_layer": ""},
        rules(),
        page=1,
    )
    assert context is not None
    assert context.conflict is False
    assert context.variant_id == TRB
    assert context.part_ids == (TRB_2,)


def test_combined_part_label_is_one_identity_tuple_not_split():
    context = instrument_context(
        {"words": [word("Trombone", block=1, left=0), word("II/III", block=1, left=25)]}, rules(), page=1
    )
    assert context is not None
    assert context.conflict is False
    assert context.variant_id == TRB
    # II/III is one combined tuple: both parts, exactly one identity.
    assert context.part_ids == (TRB_2, TRB_3)
    assert context.identity == (TRB, (TRB_2, TRB_3))


def test_preserves_actual_matched_label_not_first_work_line():
    # A work heading line precedes the instrument line; the label must be the
    # actually matched instrument reading, not the first (work) line.
    context = instrument_context(
        {"words": [word("March", block=1), word("Trombone 2", block=2)], "text_layer": ""},
        rules(),
        page=1,
        work_heading_present=True,
    )
    assert context is not None
    assert context.label == "Trombone 2"
    assert context.variant_id == TRB


def test_text_layer_only_instrument_carries_pdf_text_provenance():
    context = instrument_context({"words": [], "text_layer": "Trombone 2"}, rules(), page=2)
    assert context is not None
    assert context.label == "Trombone 2"
    assert context.variant_id == TRB
    assert context.provenance == "pdf_text"


def test_ambiguous_variant_remains_unresolved_and_unconflicted():
    context = instrument_context({"words": [word("Saxophone", block=1)], "text_layer": ""}, rules(), page=1)
    assert context is not None
    assert context.variant_id is None
    assert context.conflict is False
    assert context.part_ids == ()
    assert context.label == "Saxophone"


def test_ambiguous_plus_resolved_is_a_conservative_conflict():
    # The ambiguous reading must not disappear behind the resolved one.
    context = instrument_context(
        {"words": [word("Saxophone", block=1), word("Trombone 2", block=2)], "text_layer": ""},
        rules(),
        page=1,
    )
    assert context is not None
    assert context.conflict is True
    assert context.variant_id is None
    assert "Saxophone" in context.label and "Trombone 2" in context.label


def test_explicit_pitch_disambiguates_ambiguous_name():
    context = instrument_context(
        {"words": [word("Saxophone", block=1, left=0), word("Eb", block=1, left=25)], "text_layer": ""},
        rules(),
        page=1,
    )
    assert context is not None
    assert context.conflict is False
    assert context.variant_id == SAX_EB


def test_no_instrument_evidence_returns_none():
    assert instrument_context({"words": [word("Some ordinary line")], "text_layer": ""}, rules(), page=1) is None
    assert instrument_context({"words": [], "text_layer": ""}, rules(), page=1) is None


@pytest.mark.parametrize("label", ["Pos. 2", "Trb. 2", "B. Bass", "Pos.2", "Trb.2", "B.Bass"])
@pytest.mark.parametrize("source", ["ocr", "pdf_text"])
def test_unconfigured_abbreviation_retains_visible_identity_free_context(label, source):
    evidence = {"words": [word(label)] if source == "ocr" else [], "text_layer": label if source == "pdf_text" else ""}
    context = instrument_context(evidence, rules(), page=1)
    assert context == InstrumentContext(label, None, provenance=source, page=1)
    assert context.identity == (None, ())


@pytest.mark.parametrize(
    "label,expected", [("Trb. 2", (TRB_2,)), ("Trb. II", (TRB_2,)), ("Trb. II/III", (TRB_2, TRB_3))]
)
def test_configured_abbreviation_resolves_context_without_splitting(label, expected):
    configured = replace(rules(), instrument_by_alias={"trb.": TRB})
    context = instrument_context({"words": [word(label)]}, configured, page=1)
    assert context.variant_id == TRB
    assert context.part_ids == expected
    assert context.label == label


def test_configured_alias_pitch_contradiction_never_substitutes_other_variant():
    configured = replace(rules(), instrument_by_alias={"sax.": SAX_EB})
    context = instrument_context({"text_layer": "Sax. Bb"}, configured, page=1)
    assert context == InstrumentContext("Sax. Bb", None, provenance="pdf_text", page=1)


@pytest.mark.parametrize("label", ["Sax. F# 2", "Sax. H# 2"])
@pytest.mark.parametrize("source", ["ocr", "pdf_text"])
def test_punctuated_opposing_pitch_retains_unresolved_native_context(label, source):
    configured = replace(rules(), instrument_by_alias={"sax.": SAX_BB})
    evidence = {"words": [word(label)] if source == "ocr" else [], "text_layer": label if source == "pdf_text" else ""}
    context = instrument_context(evidence, configured, page=1)
    assert context == InstrumentContext(label, None, provenance=source, page=1)
    assert context.identity == (None, ())


def test_unconfigured_and_resolved_context_remain_visible_as_conflict():
    context = instrument_context({"text_layer": "Trombone 2\nPos. 2"}, rules(), page=1)
    assert context.conflict and context.variant_id is None and context.part_ids == ()
    assert "Trombone 2" in context.label and "Pos. 2" in context.label


@pytest.mark.parametrize(
    "label", ["Ordinary sentence.", "This is e.g. some ordinary sentence", "Pos. " + "2" * 257, "Pos. 2/", "Pos. -2"]
)
def test_malformed_or_sentence_context_is_not_instrument_identity(label):
    assert instrument_context({"text_layer": label}, rules(), page=1) is None


# --- instrument_context: cover hint and provenance ---------------------------


def test_leading_page_without_work_heading_is_a_cover_hint():
    context = instrument_context(
        {"words": [word("Trombone 2")], "text_layer": ""},
        rules(),
        page=0,
        cover=True,
        work_heading_present=False,
    )
    assert context is not None
    assert context.provenance == "cover_hint"
    assert context.page == 0
    # Still a real, resolved observation; the hint only changes provenance.
    assert context.variant_id == TRB
    assert context.conflict is False


def test_leading_page_with_work_heading_keeps_ocr_provenance():
    context = instrument_context(
        {"words": [word("Trombone 2")], "text_layer": ""},
        rules(),
        page=0,
        cover=True,
        work_heading_present=True,
    )
    assert context is not None
    assert context.provenance == "ocr"


def test_non_leading_page_instrument_is_never_a_cover_hint():
    context = instrument_context({"words": [word("Trombone 2")], "text_layer": ""}, rules(), page=3)
    assert context is not None
    assert context.provenance == "ocr"


# --- instrument_context: strict validation ------------------------------------


@pytest.mark.parametrize("page", [True, 1.5, -1, 500, "1"])
def test_instrument_page_must_be_plain_int(page):
    with pytest.raises(ValueError, match="page"):
        instrument_context({"words": [word("Trombone 2")], "text_layer": ""}, rules(), page=page)


@pytest.mark.parametrize("flags", [(True, "on"), ("no", False), (1, False), (False, "no")])
def test_instrument_flags_must_be_bool(flags):
    work_heading_present, cover = flags
    with pytest.raises(ValueError, match="flags"):
        instrument_context(
            {"words": [word("Trombone 2")], "text_layer": ""},
            rules(),
            page=1,
            work_heading_present=work_heading_present,
            cover=cover,
        )


def test_instrument_invalid_provenance_rejected():
    with pytest.raises(ValueError, match="provenance"):
        instrument_context({"words": [word("Trombone 2")], "text_layer": ""}, rules(), page=1, provenance="filename")


@pytest.mark.parametrize(
    "bad_word",
    [
        word("Trombone 2") | {"box": [0, 0, 20.0, 30]},  # non-int box coordinate
        word("Trombone 2") | {"box": [0, 0, 20]},  # box not four values
        word("Trombone 2") | {"box": [0, 0, 10**400, 30]},  # oversized integer
        word("Trombone 2") | {"line": [1, 1, 1, True]},  # non-int line identity
        word("Trombone 2") | {"line": [1, 1, 1]},  # line not four values
        word("x" * 513),  # text over the bound
        word(""),  # empty text
        word("Trombone 2") | {"box": [5, 0, 4, 30]},  # inverted box
    ],
)
def test_instrument_malformed_word_geometry_rejected(bad_word):
    with pytest.raises(ValueError):
        instrument_context({"words": [bad_word], "text_layer": ""}, rules(), page=1)


def test_instrument_evidence_must_be_bounded_dict():
    with pytest.raises(ValueError, match="dict"):
        instrument_context("not a dict", rules(), page=1)
    with pytest.raises(ValueError, match="words"):
        instrument_context({"words": [word("Trombone 2")] * 2049, "text_layer": ""}, rules(), page=1)
    with pytest.raises(ValueError, match="text layer"):
        instrument_context({"words": [], "text_layer": "x" * 16385}, rules(), page=1)


# --- propose_groups: part-aware AR-19 same-work different parts ---------------


@pytest.mark.parametrize("heading_present", [False, True])
@pytest.mark.parametrize("explicit_first", [False, True])
def test_instrument_only_repetition_keeps_compatible_explicit_part(heading_present, explicit_first):
    parts = [(TRB_2,), ()] if explicit_first else [(), (TRB_2,)]
    groups = propose_groups(
        [
            obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone", TRB, parts[0], 0)),
            obs(
                1,
                (heading("March", WORK_A, 1),) if heading_present else (),
                instrument=ctx("Trombone", TRB, parts[1], 1),
            ),
        ]
    )
    assert len(groups) == 1
    assert groups[0].pages == (0, 1)
    assert groups[0].work_id == WORK_A
    assert groups[0].instrument.part_ids == (TRB_2,)


@pytest.mark.parametrize("heading_present", [False, True])
def test_ambiguous_context_cannot_bridge_active_known_part(heading_present):
    groups = propose_groups(
        [
            obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
            obs(
                1,
                (heading("March", WORK_A, 1),) if heading_present else (),
                instrument=InstrumentContext("Saxophone", None, page=1),
            ),
            obs(2),
        ]
    )
    assert [group.pages for group in groups] == [(0,), (1,), (2,)]
    assert groups[1].conflict
    assert groups[1].instrument is None
    assert groups[2].work_id is None


def test_matching_explicit_page_replaces_cover_provenance_before_next_work():
    cover = InstrumentContext("Trombone 2", TRB, (TRB_2,), provenance="cover_hint", page=0)
    groups = propose_groups(
        [
            obs(0, instrument=cover),
            obs(1, (heading("March", WORK_A, 1),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 1)),
            obs(2, (heading("Polka", WORK_B, 2),)),
        ]
    )
    assert groups[0].instrument.provenance == "ocr"
    assert groups[0].instrument.page == 1
    assert groups[1].instrument is None


def _ar19_observations(blank_page8: bool):
    """Same work, different explicit parts across silent pages.

    Pages 0-2 carry part II, 3-4 part III, 5-7 part II again. Page 8 is either a
    blank observation (pure engine) or absent (gap, handled by the adapter).
    Pages 9-10 carry part III again.
    """
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
        obs(1),
        obs(2),
        obs(3, (heading("March", WORK_A, 3),), instrument=ctx("Trombone 3", TRB, (TRB_3,), 3)),
        obs(4),
        obs(5, (heading("March", WORK_A, 5),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 5)),
        obs(6),
        obs(7),
    ]
    if blank_page8:
        observations.append(obs(8, classification="blank"))
    else:
        observations.append(obs(8))
    observations += [
        obs(9, (heading("March", WORK_A, 9),), instrument=ctx("Trombone 3", TRB, (TRB_3,), 9)),
        obs(10),
    ]
    return observations


def test_ar19_same_work_different_parts_pure_blank_page8():
    groups = propose_groups(_ar19_observations(blank_page8=True))
    # Four work groups (0-2, 3-4, 5-7, 9-10) plus the standalone blank page 8.
    assert [group.pages for group in groups] == [(0, 1, 2), (3, 4), (5, 6, 7), (8,), (9, 10)]
    assert [group.work_id for group in groups] == [WORK_A, WORK_A, WORK_A, None, WORK_A]
    assert all(group.uncertain for group in groups)
    # The same work starts a NEW normal group for each different explicit part.
    assert groups[0].reasons == ("work_heading", "continuation_uncertain", "continuation_uncertain")
    assert groups[2].reasons == ("work_heading", "continuation_uncertain", "continuation_uncertain")
    assert groups[1].reasons == ("work_heading", "continuation_uncertain")
    assert groups[3].reasons == ("blank_page",)
    # Part labels are retained per group; a different part is never a conflict.
    assert groups[0].part_labels == ("Trombone 2",)
    assert groups[1].part_labels == ("Trombone 3",)
    assert groups[2].part_labels == ("Trombone 2",)
    assert groups[4].part_labels == ("Trombone 3",)
    for group in groups:
        if group.pages != (8,):
            assert group.conflict is False
            assert group.instrument is not None


def test_silent_pages_absorb_into_the_active_part_group():
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
        obs(1),
        obs(2, classification="music"),
        obs(3),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1, 2, 3)]
    assert groups[0].work_id == WORK_A
    # The group already carries a part context, so heading-less follow-ups are
    # an uncertain continuation, not a plain heading-less continuation.
    assert groups[0].reasons == (
        "work_heading",
        "continuation_uncertain",
        "continuation_uncertain",
        "continuation_uncertain",
    )
    assert groups[0].part_labels == ("Trombone 2",)


def test_combined_part_label_never_splits_a_group():
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone II/III", TRB, (TRB_2, TRB_3), 0)),
        obs(1),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1)]
    assert groups[0].work_id == WORK_A
    assert groups[0].part_labels == ("Trombone II/III",)
    # One identity for the combined reading; no split into II and III.
    assert groups[0].instrument.identity == (TRB, (TRB_2, TRB_3))


def test_within_page_conflict_is_a_standalone_group_and_resets():
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
        obs(1),
        obs(2, instrument=ctx("Trombone 2 / Trumpet 1", None, (), 2, conflict=True)),
        obs(3, (heading("March", WORK_A, 3),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 3)),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1), (2,), (3,)]
    # The contradictory page stands alone and is flagged as a conflict.
    assert groups[1].work_id is None
    assert groups[1].reasons == ("part_context_conflict",)
    assert groups[1].conflict is True
    assert groups[1].part_labels == ("Trombone 2 / Trumpet 1",)
    # The following work heading starts fresh; the conflict did not merge.
    assert groups[2].work_id == WORK_A
    assert groups[2].conflict is False


def test_headingless_new_explicit_part_starts_fresh_uncertain_group():
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
        obs(1),
        # A heading-less page carrying a different explicit part: a new normal
        # uncertain group, not a conflict and without inheriting the work.
        obs(2, instrument=ctx("Trombone 3", TRB, (TRB_3,), 2)),
        obs(3),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1), (2, 3)]
    assert groups[0].work_id == WORK_A
    assert groups[1].work_id is None
    assert groups[1].reasons == ("unidentified_page", "continuation_uncertain")
    assert groups[1].conflict is False
    assert groups[1].part_labels == ("Trombone 3",)


# --- propose_groups: cover hint propagation -----------------------------------


def test_cover_hint_propagates_to_following_work_heading_absent_explicit_context():
    observations = [
        # Leading page: a resolved instrument with no work heading -> cover hint.
        obs(0, instrument=ctx("Trombone 2", TRB, (TRB_2,), 0, provenance="cover_hint")),
        # The following work heading has no explicit instrument context, so it
        # attaches and the group keeps the cover-hint context and label.
        obs(1, (heading("March", WORK_A, 1),)),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1)]
    assert groups[0].work_id == WORK_A
    assert groups[0].reasons == ("unidentified_page", "work_heading")
    assert groups[0].instrument is not None
    assert groups[0].instrument.provenance == "cover_hint"
    assert groups[0].part_labels == ("Trombone 2",)
    # The cover hint never classifies the page as a cover.
    assert groups[0].conflict is False


def test_cover_hint_stops_at_opposing_explicit_context():
    observations = [
        obs(0, instrument=ctx("Trombone 2", TRB, (TRB_2,), 0, provenance="cover_hint")),
        # A different explicit part on a work heading stops the propagation and
        # starts a fresh group; the stale cover context is not carried over.
        obs(1, (heading("March", WORK_A, 1),), instrument=ctx("Trombone 3", TRB, (TRB_3,), 1)),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0,), (1,)]
    assert groups[0].work_id is None
    assert groups[0].instrument is not None
    assert groups[0].instrument.provenance == "cover_hint"
    assert groups[1].work_id == WORK_A
    # The new group carries the explicit context, not the stale cover hint.
    assert groups[1].instrument is not None
    assert groups[1].instrument.provenance == "ocr"
    assert groups[1].part_labels == ("Trombone 3",)


def test_cover_hint_group_gains_work_then_a_different_work_does_not_bridge():
    observations = [
        # Leading page: a resolved instrument with no work heading -> cover hint.
        obs(0, instrument=ctx("Trombone 2", TRB, (TRB_2,), 0, provenance="cover_hint")),
        # The work heading has no explicit context, so the group gains its work.
        obs(1, (heading("March", WORK_A, 1),)),
        # A different work heading (no context) must start a fresh group and must
        # NOT graft onto the work the cover-hint group already gained.
        obs(2, (heading("Polka", WORK_B, 2),)),
    ]
    groups = propose_groups(observations)
    assert [group.pages for group in groups] == [(0, 1), (2,)]
    assert groups[0].work_id == WORK_A
    assert groups[0].instrument is not None
    assert groups[0].instrument.provenance == "cover_hint"
    assert groups[1].work_id == WORK_B
    # No stale old-work bridge: the second group carries the new work, not WORK_A.
    assert groups[1].reasons == ("work_heading",)


def test_proposal_attributes_are_immutable():
    observations = [
        obs(0, (heading("March", WORK_A, 0),), instrument=ctx("Trombone 2", TRB, (TRB_2,), 0)),
    ]
    groups = propose_groups(observations)
    assert isinstance(groups[0], GroupProposal)
    with pytest.raises(FrozenInstanceError):
        groups[0].part_labels = ("changed",)  # type: ignore[misc]
