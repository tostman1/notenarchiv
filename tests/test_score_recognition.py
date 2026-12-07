"""Conservative score proposals preserve ambiguity and prevent part leakage."""

import pytest

from apps.archive import recognition as rec
from core.score_recognition import propose_score_role
from tests.test_archive_recognition import catalog as catalog_fixture
from tests.test_archive_recognition import parts

catalog = catalog_fixture


@pytest.mark.parametrize(
    ("label", "role"),
    [
        ("Full Score", "FULL"),
        ("Partitur", "FULL"),
        ("Short Score", "CONDENSED"),
        ("Direktion", "DIRECTION"),
        ("Study Score", "STUDY"),
        ("Klavierauszug", "REDUCTION"),
    ],
)
def test_printed_labels_are_uncertain_not_classification(label, role):
    proposal = propose_score_role([label])
    assert proposal["roles"] == [role]
    assert proposal["state"] == "UNCERTAIN"
    assert proposal["requires_visual_review"]


@pytest.mark.parametrize("label", ["Piano", "Organ", "Duet", "Percussion", "A3", "Apartitur"])
def test_multistaff_and_format_words_are_not_score_authorities(label):
    assert not propose_score_role([label])["suppress_part_assignment"]


def test_many_catalog_labels_suppress_parts_without_claiming_score_type():
    result = propose_score_role(["Synthetic title"], instrument_ids=[1, 2, 3, 1])
    assert result["multiple_instrument_labels"]
    assert result["roles"] == []
    assert result["state"] == "UNCERTAIN"


def test_bounded_input_consumption():
    def lines():
        yield from ["Synthetic"] * 40
        raise AssertionError("Unbounded input consumption")

    assert propose_score_role(lines())["state"] == "NO_SCORE_EVIDENCE"


@pytest.mark.django_db
def test_score_label_cannot_create_parts_from_misleading_filename(catalog, archive):
    parts(catalog, catalog["posaune"], ["1"])
    candidate, candidates = rec.record_candidate(
        archive[1].pk,
        filename="Einzug der Garde - Posaune 1.pdf",
        text_lines=["Einzug der Garde", "Full Score", "Posaune 1"],
    )
    assert candidates == []
    assert not candidate.parts.exists()
    assert candidate.proposed_work_id == catalog["work"].pk
    assert candidate.score_role_proposal["roles"] == ["FULL"]
    assert "score_role_requires_review" in candidate.reasons
