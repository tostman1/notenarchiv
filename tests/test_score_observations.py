from copy import deepcopy
from uuid import uuid4

import pytest

from apps.archive.recognition import RuleSet
from apps.archive.score_observations import score_page, score_sequence
from tests.test_preview import preview  # noqa: F401


def rules():
    return RuleSet(
        "synthetic-score",
        works={"synthetic suite": [uuid4()]},
        instrument_by_alias={name: uuid4() for name in ("flute", "clarinet", "trombone")},
    )


def page(index, text, labels=()):
    return {
        "page": index,
        "text_layer": text,
        "words": [
            {"text": label, "line": [1, number, 1, 1], "box": [10, number * 30, 90, number * 30 + 20]}
            for number, label in enumerate(labels, 1)
        ],
    }


def test_spatial_labels_are_proposals_not_parts_or_pdf_regions():
    evidence = page(0, "Synthetic Suite\nFull Score\nMovement I\nPage 1", ("Flute", "Clarinet", "Trombone"))
    original = deepcopy(evidence)
    result = score_page(evidence, rules())
    assert result["vertically_aligned_labels"]
    assert result["proposal"]["suppress_part_assignment"]
    assert result["proposal"]["roles"] == ["FULL"]
    assert all(label["provenance"] == "ocr" for label in result["instrument_labels"])
    assert result["movements"][0]["label"] == "I"
    assert evidence == original
    assert "parts" not in result and "regions" not in result


def test_independent_pdf_role_after_many_ocr_lines_is_not_hidden():
    evidence = page(0, "Full Score\nFlute", tuple("ordinary" for _ in range(45)))
    result = score_page(evidence, rules())
    assert result["proposal"]["roles"] == ["FULL"]
    assert result["proposal"]["suppress_part_assignment"]


def test_combined_scan_preserves_order_movements_role_changes_and_gaps():
    evidence = [
        page(0, "Synthetic Suite\nFull Score\nMovement I\nPage 1"),
        page(1, "Synthetic Suite\nFull Score\nMovement II\nPage 3"),
        page(2, "Synthetic Suite\nShort Score\nPage 3"),
        page(3, "Synthetic Suite\nFlute\nPage 1"),
    ]
    original = deepcopy(evidence)
    result = score_sequence(evidence, rules())
    assert [row["page"] for row in result] == [0, 1, 2, 3]
    assert "repeated_work_header_not_new_work" in result[1]["reasons"]
    assert "page_continuity_review" in result[1]["reasons"]
    assert "document_role_change_review" in result[2]["reasons"]
    assert "possible_duplicate_printed_page" in result[2]["reasons"]
    assert "possible_score_to_part_transition" in result[3]["reasons"]
    assert all(row["uncertain"] for row in result)
    assert evidence == original


@pytest.mark.parametrize("label", ["Piano", "Organ", "Duet", "Percussion", "A3"])
def test_multistaff_and_size_words_do_not_create_score_role(label):
    result = score_page(page(0, label), rules())
    assert not result["proposal"]["suppress_part_assignment"]


def test_pdf_text_does_not_invent_spatial_coordinates_and_bounds_fail_closed():
    result = score_page(page(0, "Flute\nClarinet\nTrombone"), rules())
    assert all(label["box"] is None for label in result["instrument_labels"])
    assert not result["vertically_aligned_labels"]
    with pytest.raises(ValueError, match="Too many"):
        score_sequence((page(0, "") for _ in range(501)), rules())
    with pytest.raises(ValueError, match="geometry"):
        score_page({"page": 0, "words": [{"text": "Flute", "line": [1, 1, 1, 1], "box": [0, 0, 0, 1]}]}, rules())


def test_score_review_retains_sources_and_never_proposes_instrument_groups(preview, client, monkeypatch):  # noqa: F811
    from django.urls import reverse

    from apps.archive import raster_review, recognition
    from tests.test_raster_review import add, data, state

    file, original_bytes, path = preview
    catalog = rules()
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using="default": catalog)
    monkeypatch.setattr(recognition, "build_rule_set", lambda using="default": catalog)
    evidence = data(
        file,
        catalog,
        text_layer="Synthetic Suite\nFull Score\nMovement I\nPage 1\nFlute",
    )
    stored = add(file, evidence)
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["score_hints"][0]["proposal"]["roles"] == ["FULL"]
    assert response.context["score_hints"][0]["movements"][0]["label"] == "I"
    assert raster_review.selected_rows(file)[0].observation.instrument is None
    stored.refresh_from_db()
    assert stored.evidence == {**evidence, "cache_key": stored.cache_key}
    assert state(file) == before
    assert path.read_bytes() == original_bytes
