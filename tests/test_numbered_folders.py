"""Focused synthetic tests for the pure numbered part-folder planner (WP-43)."""

import copy

import pytest

from core.numbered_folders import (
    DUPLICATE_PATH,
    DUPLICATE_POSITION,
    MALFORMED_NAME,
    MAX_GAPS,
    MAX_NUMBER,
    MISSING_TITLE,
    NOT_PDF,
    NUMBER_TITLE_CONFLICT,
    OUT_OF_RANGE_NUMBER,
    TITLE_NUMBER_CONFLICT,
    TITLE_TOO_LONG,
    UNEXPECTED_DEPTH,
    UNSAFE_PATH,
    plan_numbered_folders,
    title_key,
)

RADETZKY = "Altsax-1/01_Radetzkymarsch.pdf"
TRIUMPH = "Altsax-1/02_Triumphmarsch.pdf"
KORNETT_RAD = "Kornett/01_Radetzkymarsch.pdf"
KORNETT_TRI = "Kornett/02_Triumphmarsch.pdf"
TRIUMPH_ALT = "Altsax-1/03_Triumph_Marsch.pdf"
RAD_ETC = "Altsax-1/03_Radetzkymarsch_etc.pdf"


def _paths(paths):
    """Deterministic shuffled copy, still input-order distinct."""
    return sorted(paths, reverse=True)


def test_agreed_number_across_parts_proposes_one_shared_list():
    proposal = plan_numbered_folders(_paths([RADETZKY, TRIUMPH, KORNETT_RAD, KORNETT_TRI]))
    assert proposal.positions[0].number == 1
    assert proposal.positions[0].titles == ("Radetzkymarsch",)
    assert proposal.positions[0].parts == ("Altsax-1", "Kornett")
    assert proposal.positions[0].conflict is False
    assert proposal.positions[1].number == 2
    assert proposal.positions[1].titles == ("Triumphmarsch",)
    assert proposal.parts == ("Altsax-1", "Kornett")
    assert proposal.gaps == ()
    assert all(entry.issues == () for entry in proposal.entries)


def test_number_title_mismatch_requires_a_decision():
    proposal = plan_numbered_folders([RADETZKY, TRIUMPH, KORNETT_RAD, KORNETT_TRI, TRIUMPH_ALT, RAD_ETC])
    by_number = {position.number: position for position in proposal.positions}
    assert by_number[3].conflict is True
    # Display titles stay verbatim (no separators are rewritten); comparison only.
    assert set(by_number[3].titles) == {"Triumph_Marsch", "Radetzkymarsch_etc"}
    flagged = {
        entry.path
        for entry in proposal.entries
        if NUMBER_TITLE_CONFLICT in entry.issues or TITLE_NUMBER_CONFLICT in entry.issues
    }
    assert flagged == {TRIUMPH_ALT, RAD_ETC}
    # A matching number/title pair elsewhere is not affected by number 3's conflict.
    assert by_number[1].conflict is False


def test_same_title_different_numbers_is_a_conflict():
    proposal = plan_numbered_folders(["Alt/01_Walzer.pdf", "Alt/02_Walzer.pdf"])
    by_number = {position.number: position for position in proposal.positions}
    assert by_number[1].titles == by_number[2].titles == ("Walzer",)
    assert {number for number, position in by_number.items() if position.conflict} == {1, 2}
    for entry in proposal.entries:
        assert entry.issues == (TITLE_NUMBER_CONFLICT,)


def test_duplicates_per_part_and_duplicate_paths_never_silently_overwrite():
    # Same part and number claimed twice via distinct candidate paths (one a
    # full-width spelling of the same title hint) plus one exact duplicate:
    # nothing may silently replace anything.
    fullwidth = "Alt/01_\uff21.pdf"
    proposal = plan_numbered_folders(_paths(["Alt/01_A.pdf", fullwidth, fullwidth, "Alt/03_C.pdf"]))
    entries_by_path = {}
    for entry in proposal.entries:
        entries_by_path.setdefault(entry.path, []).append(entry)
    assert entries_by_path["Alt/01_A.pdf"][0].issues == (DUPLICATE_POSITION,)
    assert entries_by_path[fullwidth][0].issues == (DUPLICATE_POSITION,)
    assert entries_by_path["Alt/03_C.pdf"][0].issues == ()
    # The exact duplicate is reported separately and never folded into its twin.
    assert entries_by_path[fullwidth][1].issues == (DUPLICATE_POSITION, DUPLICATE_PATH)
    assert entries_by_path["Alt/01_A.pdf"][0].number == 1
    assert entries_by_path["Alt/01_A.pdf"][0].title == "A"
    assert entries_by_path[fullwidth][0].title == "A"
    # Every original candidate path is retained, one entry per supplied path.
    assert [entry.path for entry in proposal.entries] == _paths(["Alt/01_A.pdf", fullwidth, fullwidth, "Alt/03_C.pdf"])


def test_gaps_and_missing_parts_stay_visible_without_auto_addition():
    proposal = plan_numbered_folders(_paths([RADETZKY, TRIUMPH, TRIUMPH_ALT, KORNETT_TRI]))
    assert proposal.parts == ("Altsax-1", "Kornett")
    # Gaps are per part, up to the highest number observed in that part.
    assert [gap.number for gap in proposal.gaps if gap.part_label == "Altsax-1"] == []
    assert [gap.number for gap in proposal.gaps if gap.part_label == "Kornett"] == [1]
    observed = {position.number for position in proposal.positions}
    assert observed == {1, 2, 3}
    # The absent part folder and absent positions are neither invented nor
    # hidden: parts lists only observed folders, positions only observed numbers.
    assert "Bass" not in proposal.parts
    assert 4 not in observed
    assert 3 not in [gap.number for gap in proposal.gaps if gap.part_label == "Kornett"]


def test_unsafe_and_wrong_depth_paths_are_rejected_as_evidence():
    proposal = plan_numbered_folders(
        [
            RADETZKY,
            r"Alt\01_A.pdf",
            "C:\\Alt\\01_A.pdf",
            "/etc/passwd.pdf",
            "../outside/01_A.pdf",
            "Alt/sub/01_A.pdf",
            "01_A.pdf",
        ]
    )
    by_path = {entry.path: entry for entry in proposal.entries}
    assert by_path[RADETZKY].issues == ()
    assert by_path[r"Alt\01_A.pdf"].issues == (UNSAFE_PATH,)
    assert by_path["C:\\Alt\\01_A.pdf"].issues == (UNSAFE_PATH,)
    assert by_path["/etc/passwd.pdf"].issues == (UNSAFE_PATH,)
    assert by_path["../outside/01_A.pdf"].issues == (UNSAFE_PATH,)
    assert by_path["Alt/sub/01_A.pdf"].issues == (UNEXPECTED_DEPTH,)
    assert by_path["01_A.pdf"].issues == (UNEXPECTED_DEPTH,)
    assert [entry.path for entry in proposal.entries] == [
        RADETZKY,
        r"Alt\01_A.pdf",
        "C:\\Alt\\01_A.pdf",
        "/etc/passwd.pdf",
        "../outside/01_A.pdf",
        "Alt/sub/01_A.pdf",
        "01_A.pdf",
    ]


def test_non_pdf_and_malformed_entries_are_rejected():
    proposal = plan_numbered_folders(
        [
            "Alt/01_A.pdf",
            "Alt/notes.txt",
            "Alt/01.pdf",
            "Alt/_title.pdf",
            "Alt/02.pdf",
            "Alt/00_A.pdf",
            "Alt/10000_A.pdf",
            "Alt/1_A" + "t" * 513 + ".pdf",
        ]
    )
    by_path = {entry.path: entry for entry in proposal.entries}
    assert by_path["Alt/01_A.pdf"].issues == ()
    assert by_path["Alt/notes.txt"].issues == (NOT_PDF,)
    assert by_path["Alt/01.pdf"].issues == (MISSING_TITLE,)
    assert by_path["Alt/_title.pdf"].issues == (MALFORMED_NAME,)
    assert by_path["Alt/02.pdf"].issues == (MISSING_TITLE,)
    assert by_path["Alt/00_A.pdf"].issues == (OUT_OF_RANGE_NUMBER,)
    assert by_path["Alt/10000_A.pdf"].issues == (OUT_OF_RANGE_NUMBER,)
    assert by_path["Alt/1_A" + "t" * 513 + ".pdf"].issues == (TITLE_TOO_LONG,)
    rejected = [entry for entry in proposal.entries if entry.issues]
    assert all(entry.status == "REJECTED" and entry.number is None and entry.title is None for entry in rejected)
    # A part label parsed from an otherwise invalid entry is retained as evidence.
    assert all(entry.part_label == "Alt" for entry in rejected)


def test_unicode_titles_are_normalized_for_comparison_only():
    # Equivalent decomposed/composed spellings map to one shared title hint, so
    # the same number across parts stays a clean shared position ...
    shared = plan_numbered_folders(["Altsax-1/01_ma\u0308rsch.pdf", "Kornett/01_m\u00e4rsch.pdf"])
    assert title_key("ma\u0308rsch") == title_key("m\u00e4rsch")
    assert shared.positions[0].titles == ("m\u00e4rsch",)
    assert shared.positions[0].parts == ("Altsax-1", "Kornett")
    assert all(entry.issues == () for entry in shared.entries)
    # ... while the same title under two numbers is still a conflict that
    # requires an explicit decision; the original paths are preserved.
    conflicting = plan_numbered_folders(["Altsax-1/01_ma\u0308rsch.pdf", "Altsax-1/02_m\u00e4rsch.pdf"])
    assert [entry.issues for entry in conflicting.entries] == [(TITLE_NUMBER_CONFLICT,), (TITLE_NUMBER_CONFLICT,)]
    assert conflicting.entries[0].path == "Altsax-1/01_ma\u0308rsch.pdf"
    assert conflicting.positions[0].titles == conflicting.positions[1].titles == ("m\u00e4rsch",)


def test_bounds_fail_closed_without_partial_results():
    with pytest.raises(ValueError):
        plan_numbered_folders(["Alt/01_A.pdf"] * 10_001)
    with pytest.raises(ValueError):
        plan_numbered_folders("Alt/01_A.pdf")
    with pytest.raises(ValueError):
        plan_numbered_folders(["Alt/01_A.pdf", 7])
    # An over-length path is per-entry UNSAFE_PATH evidence, never a crash.
    long_entry = plan_numbered_folders(["Alt/" + "l" * 1024 + "/01_A.pdf"]).entries[0]
    assert long_entry.issues == (UNSAFE_PATH,) and long_entry.status == "REJECTED"
    assert len(plan_numbered_folders(["Alt/01_A.pdf"] * 10_000).entries) == 10_000


def test_order_is_deterministic_and_independent_of_input_order():
    first = plan_numbered_folders([RADETZKY, TRIUMPH, KORNETT_RAD, KORNETT_TRI, TRIUMPH_ALT])
    second = plan_numbered_folders(list(reversed(_paths([RADETZKY, TRIUMPH, KORNETT_RAD, KORNETT_TRI, TRIUMPH_ALT]))))
    # Entries keep the caller's input order...
    assert [entry.path for entry in first.entries] != [entry.path for entry in second.entries]
    # ...while every aggregate is identical across orderings.
    for field in ("parts", "gaps", "positions"):
        assert getattr(first, field) == getattr(second, field)
    assert sorted(first.entries, key=lambda entry: entry.path) == sorted(second.entries, key=lambda entry: entry.path)
    assert plan_numbered_folders(_paths([RADETZKY, TRIUMPH])) == plan_numbered_folders(_paths([RADETZKY, TRIUMPH]))


def test_proposal_records_are_immutable():
    proposal = plan_numbered_folders([RADETZKY, KORNETT_RAD])
    with pytest.raises(AttributeError):
        proposal.entries = ()
    with pytest.raises(AttributeError):
        proposal.entries[0].issues = ()
    assert isinstance(proposal.entries[0].issues, tuple)
    assert proposal == copy.deepcopy(proposal)


def test_aggregate_title_order_is_stable_for_conflicts_and_equal_keys():
    paths = ["Alt/01_z.pdf", "Bass/01_A.pdf", "Tenor/01_a.pdf"]
    first = plan_numbered_folders(paths)
    second = plan_numbered_folders(list(reversed(paths)))
    assert first.positions == second.positions
    assert first.positions[0].titles == ("A", "z")
    assert first.positions[0].conflict


def test_exact_duplicate_alone_is_a_duplicate_position():
    proposal = plan_numbered_folders([RADETZKY, RADETZKY])
    assert proposal.entries[0].issues == (DUPLICATE_POSITION,)
    assert proposal.entries[1].issues == (DUPLICATE_POSITION, DUPLICATE_PATH)
    assert proposal.positions[0].conflict


def test_gap_evidence_exhaustion_fails_before_expansion():
    parts = MAX_GAPS // (MAX_NUMBER - 1) + 1
    with pytest.raises(ValueError, match="gap evidence"):
        plan_numbered_folders([f"Part-{part}/{MAX_NUMBER}_Title.pdf" for part in range(parts)])
    assert plan_numbered_folders([f"Alt/{MAX_NUMBER}_Title.pdf"]).positions[0].number == MAX_NUMBER
    assert plan_numbered_folders([f"Alt/{MAX_NUMBER + 1}_Title.pdf"]).entries[0].issues == (OUT_OF_RANGE_NUMBER,)
