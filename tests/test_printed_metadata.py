import pytest

from apps.archive.printed_metadata import observations


def test_explicit_labels_preserve_conflicting_values_and_provenance():
    evidence = {
        "page": 2,
        "text_layer": "Composer: Ada Example\nArranger: Bea Example\nPublisher: Synthetic Press",
        "words": [
            {"text": "Komponist:", "box": [0, 0, 20, 10], "line": [1, 1, 1, 1]},
            {"text": "Other", "box": [21, 0, 40, 10], "line": [1, 1, 1, 1]},
        ],
    }
    result = observations(evidence)
    assert [(item.field, item.value, item.method) for item in result] == [
        ("composer", "Other", "ocr"),
        ("composer", "Ada Example", "text_layer"),
        ("arranger", "Bea Example", "text_layer"),
        ("publisher", "Synthetic Press", "text_layer"),
    ]
    assert [item.conflicting for item in result] == [True, True, False, False]
    assert all(item.page == 2 for item in result)


def test_names_without_explicit_labels_and_ambiguous_copyright_are_not_inferred():
    assert observations({"page": 0, "text_layer": "Ada Example\nCopyright 2026 Ada\nMusic by Ada"}) == []


def test_explicit_musical_context_labels_are_observations_not_catalog_inferences():
    result = observations(
        {
            "page": 3,
            "text_layer": "Schlüssel: Bass\nClef: Treble\nNotation: Concert pitch\n"
            "Heft: Synthetic marches\nSatz: Trio\nAbschnitt: Introduction\n"
            "Alternativtitel: Synthetic alternative\nPlattennummer: EX-123",
        }
    )
    assert [item.field for item in result] == [
        "clef",
        "clef",
        "notation",
        "collection",
        "movement",
        "section",
        "alternative_title",
        "printed_identifier",
    ]
    assert [item.conflicting for item in result] == [True, True, False, False, False, False, False, False]
    assert all(item.page == 3 and item.method == "text_layer" for item in result)
    assert observations({"page": 0, "text_layer": "Bass clef\nTrio\nSynthetic marches"}) == []


@pytest.mark.parametrize("evidence", [{"page": True}, {"page": 500}, {"page": 0, "words": [None]}])
def test_invalid_evidence_is_rejected(evidence):
    with pytest.raises(ValueError):
        observations(evidence)


def test_metadata_output_is_bounded_and_agreement_is_not_a_conflict():
    result = observations({"page": 0, "text_layer": "\n".join(f"Composer: Person {i}" for i in range(100))})
    assert len(result) == 32
    assert all(item.conflicting for item in result)
    agreed = observations({"page": 0, "text_layer": "Composer: Ada\nKomponist: ADA"})
    assert len(agreed) == 2
    assert not any(item.conflicting for item in agreed)


def test_malformed_oversized_coordinate_fails_without_overflow():
    with pytest.raises(ValueError):
        observations({"page": 0, "words": [{"text": "Composer: Ada", "box": [0, 0, 10**400, 10]}]})


def test_malformed_line_identity_is_not_retained_in_grouping():
    with pytest.raises(ValueError):
        observations({"page": 0, "words": [{"text": "Composer: Ada", "box": [0, 0, 20, 10], "line": {"bad": 1}}]})


@pytest.mark.parametrize("evidence", [None, [], "bad"])
def test_invalid_top_level_is_rejected(evidence):
    with pytest.raises(ValueError):
        observations(evidence)


def test_output_limit_does_not_hide_opposing_text_layer_value():
    result = observations(
        {
            "page": 0,
            "words": [
                {
                    "text": f"Composer:{' ' * (index + 1)}Ada",
                    "box": [0, index, 100, index + 1],
                    "line": [1, index, 1, 1],
                }
                for index in range(32)
            ],
            "text_layer": "Composer: Bea",
        }
    )
    assert len(result) == 32
    assert all(item.conflicting for item in result)
