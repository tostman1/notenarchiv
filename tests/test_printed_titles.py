"""Bounded read-only unknown printed-title observations; never identity."""

from uuid import uuid4

import pytest
from django.apps import apps
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.archive import compound_recognition, recognition
from apps.archive import models as m
from apps.archive.compound_recognition import (
    PROVENANCE_OCR,
    PROVENANCE_PDF_TEXT,
    PrintedTitleObservation,
    printed_title_observations,
)
from apps.archive.recognition import RuleSet
from tests.test_compound_recognition import word
from tests.test_preview import preview  # noqa: F401
from tests.test_raster_review import multipage_preview, state  # noqa: F401


def test_explicit_title_label_is_observed_with_provenance_and_pixel_box():
    rules = RuleSet("test")
    result = printed_title_observations(
        {"page": 2, "words": [word("Titel:", 1), word("Mystery", 1, 30), word("Waltz", 1, 60)]},
        rules,
    )
    assert result == [PrintedTitleObservation("Mystery Waltz", None, 2, PROVENANCE_OCR, (0, 10, 80, 30))]
    english = printed_title_observations({"page": 0, "words": [word("Title:", 1), word("X", 1, 40)]}, rules)
    assert english[0].title == "X" and english[0].number is None and english[0].box == (0, 10, 60, 30)


@pytest.mark.parametrize(
    ("text", "number", "title"),
    [
        ("Nr. 12 March", "12", "March"),
        ("No. 12 March", "12", "March"),
        ("Nr. 125. March", "125", "March"),
        ("No. 9) Waltz", "9", "Waltz"),
    ],
)
def test_explicit_printed_number_with_title_remainder(text, number, title):
    result = printed_title_observations({"page": 0, "words": [word(text, 1)]}, RuleSet("test"))
    assert [entry.number for entry in result] == [number]
    assert [entry.title for entry in result] == [title]
    assert [entry.provenance for entry in result] == [PROVENANCE_OCR]


@pytest.mark.parametrize(
    "text",
    [
        "1812 Overture",
        "12 March",
        "12. March",
        "12) March",
        "Nr. 12345 March",
        "March",
        "Title:",
        "Nr. 12",
    ],
)
@pytest.mark.parametrize("source", ["ocr", "pdf_text"])
def test_bare_numeric_prefixes_and_plain_text_never_infer_unknown_title(text, source):
    evidence = {
        "page": 0,
        "words": [word(text, 1)] if source == "ocr" else [],
        "text_layer": text if source == "pdf_text" else "",
    }
    assert printed_title_observations(evidence, RuleSet("test")) == []


def test_known_catalog_lines_keep_heading_precedence_and_are_not_duplicated():
    work = uuid4()
    rules = RuleSet("test", works={"march": [work]}, work_aliases={"polka alias": work})
    evidence = {
        "page": 0,
        "words": [
            word("March", 1),
            word("Polka", 1),
            word("Alias", 1),
            word("Nr.", 2),
            word("12", 2, 60),
            word("March", 2, 90),
            word("1812", 3),
            word("Overture", 3, 40),
        ],
    }
    assert printed_title_observations(evidence, rules) == []


def test_numbered_prefix_before_known_title_is_not_an_unknown_hint():
    work = uuid4()
    rules = RuleSet("test", works={"march": [work]})
    assert (
        printed_title_observations(
            {"page": 0, "words": [word("Nr.", 1), word("12", 1, 40), word("March", 1, 70)]}, rules
        )
        == []
    )


def test_repeated_and_multiple_unknown_titles_remain_distinct():
    rules = RuleSet("test")
    words = [
        word("Nr.", 1),
        word("7", 1, 40),
        word("March", 1, 70),
        word("Nr.", 2, 100),
        word("7", 2, 140),
        word("Polka", 2, 170),
    ]
    result = printed_title_observations({"page": 1, "words": words}, rules)
    assert [entry.title for entry in result] == ["March", "Polka"]
    assert [entry.number for entry in result] == ["7", "7"]
    assert all(entry.page == 1 for entry in result)
    assert result[0].box != result[1].box


def test_independent_pdf_text_lines_are_observed_with_pdf_text_provenance_and_no_box():
    evidence = {
        "page": 4,
        "words": [],
        "text_layer": "Nr. 12 Mystery Waltz\nTitle: Second Piece\n1812 Overture",
    }
    result = printed_title_observations(evidence, RuleSet("test"))
    assert [(entry.title, entry.number, entry.provenance, entry.box) for entry in result] == [
        ("Mystery Waltz", "12", PROVENANCE_PDF_TEXT, None),
        ("Second Piece", None, PROVENANCE_PDF_TEXT, None),
    ]
    assert all(entry.page == 4 for entry in result)


def test_pdf_text_known_titles_are_excluded_and_malformed_text_layer_fails_closed():
    work = uuid4()
    rules = RuleSet("test", works={"march": [work]})
    assert printed_title_observations({"page": 0, "text_layer": "Nr. 12 March\nTitle: March"}, rules) == []
    with pytest.raises(ValueError):
        printed_title_observations({"page": 0, "text_layer": "x" * 16385}, rules)


def test_observed_value_is_bounded_to_256_characters():
    value = "a" * 256
    long = "a" * 257
    rules = RuleSet("test")
    result = printed_title_observations({"page": 0, "words": [word("Titel:", 1), word(value, 1, 40)]}, rules)
    assert result[0].title == value
    assert printed_title_observations({"page": 0, "words": [word("Titel:", 1), word(long, 1, 40)]}, rules) == []
    assert (
        printed_title_observations({"page": 0, "words": [word("Nr.", 1), word("12", 1, 40), word(long, 1, 70)]}, rules)
        == []
    )


def test_observation_output_has_a_fixed_bound():
    words = [
        item
        for block in range(200)
        for item in (word("Nr.", block), word(str(block), block, 40), word("Piece", block, 70))
    ]
    result = printed_title_observations({"page": 0, "words": words}, RuleSet("test"))
    assert len(result) == 128
    result = printed_title_observations(
        {"page": 0, "text_layer": "\n".join(f"Nr. {i} Piece" for i in range(200))}, RuleSet("test")
    )
    assert len(result) == 128


@pytest.mark.parametrize(
    "evidence",
    [
        None,
        [],
        "not evidence",
        {"page": True},
        {"page": 500},
        {"page": 0, "words": [None]},
        {"page": 0, "text_layer": 7},
        {"page": 0, "words": []} | {"words": [word("March", block) for block in range(2049)]},
    ],
)
def test_unknown_title_observations_fail_closed_at_existing_bounds(evidence):
    with pytest.raises(ValueError):
        printed_title_observations(evidence, RuleSet("test"))


@pytest.mark.parametrize(
    "bad",
    [
        word("March", 1) | {"line": [True, 1, 1, 1]},
        word("March", 1) | {"box": [0, 0, float("nan"), 5]},
        word("March", 1) | {"box": [0, 0, float("inf"), 5]},
        word("March", 1) | {"box": [False, 0, 10, 5]},
        word("March", 1) | {"box": [0, 0, "10", 5]},
        word("March", 1) | {"box": [5, 5, 5, 10]},
        word("March", 1) | {"box": [0, 0, 10**400, 10]},
        word("March", 1) | {"text": "x" * 513},
    ],
)
def test_malformed_native_geometry_is_rejected(bad):
    with pytest.raises(ValueError):
        printed_title_observations({"page": 0, "words": [bad]}, RuleSet("test"))


def test_observations_are_pure_data_without_catalog_side_effects():
    rules = RuleSet("test")
    evidence = {"page": 0, "words": [word("Titel:", 1), word("<script>unsafe</script>", 1, 40)]}
    result = printed_title_observations(evidence, rules)
    assert result[0].title == "<script>unsafe</script>"
    assert isinstance(result[0], PrintedTitleObservation)
    assert result[0].box == (0, 10, 60, 30)
    # The observation carries no identity, confidence or assignment surface.
    assert not hasattr(result[0], "work_id") and not hasattr(result[0], "ambiguous")


@pytest.mark.parametrize("source", ["ocr", "pdf_text"])
@pytest.mark.parametrize(
    "text",
    [
        "March",
        "Alias",
        "Suite",
        "Title: March",
        "Titel: Alias",
        "Title: Suite",
        "Nr. 12 March",
        "No. 1 Alias",
        "Nr. 2 Suite",
        "Nr. 1812 Overture",
        "Title: Exact Label",
    ],
)
def test_both_sources_exclude_known_full_titles_aliases_ambiguous_and_remainders(source, text):
    work = uuid4()
    rules = RuleSet(
        "test",
        works={"march": [work], "suite": [uuid4(), uuid4()], "nr. 1812 overture": [work], "title: exact label": [work]},
        work_aliases={"alias": work},
    )
    evidence = {
        "page": 0,
        "words": [word(text, 1)] if source == "ocr" else [],
        "text_layer": text if source == "pdf_text" else "",
    }
    assert printed_title_observations(evidence, rules) == []


@pytest.mark.parametrize("source", ["ocr", "pdf_text", "mixed"])
def test_observation_construction_stops_at_limit(monkeypatch, source):
    original = compound_recognition.PrintedTitleObservation
    calls = []

    def observation(*args):
        calls.append(args)
        assert len(calls) <= 128
        return original(*args)

    monkeypatch.setattr(compound_recognition, "PrintedTitleObservation", observation)
    words = [word("Title: Repeated", index) for index in range(2048)] if source == "ocr" else []
    if source == "mixed":
        words = [word("Title: Repeated", index) for index in range(64)]
    layer = "\n".join(["Title: Repeated"] * 900) if source != "ocr" else ""
    result = printed_title_observations({"page": 0, "words": words, "text_layer": layer}, RuleSet("test"))
    assert len(result) == len(calls) == 128
    if source == "mixed":
        assert [entry.provenance for entry in result] == [PROVENANCE_OCR] * 64 + [PROVENANCE_PDF_TEXT] * 64


def _candidate(file, page, words, layer):
    key = uuid4().hex * 2
    evidence = m.OcrPageEvidence.objects.create(
        source_version=file.source_version,
        page=page,
        cache_key=key,
        evidence={
            "page": page,
            "cache_key": key,
            "sha256": file.sha256,
            "rules": recognition.build_rule_set().version,
            "words": words,
            "text_layer": layer,
        },
    )
    recognition.record_candidate(file.source_version_id, filename="synthetic.pdf", ocr_evidence=evidence)


def _catalog_state():
    return {
        model._meta.label: list(model.objects.order_by("pk").values())
        for model in apps.get_app_config("catalog").get_models()
    }


def test_authenticated_unknown_title_warnings_escape_and_preserve_all_state(multipage_preview, client):  # noqa: F811
    file, source_bytes, target = multipage_preview
    _candidate(
        file,
        1,
        [word("Nr. 12 <script>unsafe</script>", 1), word("Titel: Mystery", 2)],
        "No. 7 PDF Mystery\nTitle: Mystery",
    )
    before = state(file), _catalog_state()
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert not any(
        query["sql"].lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE", "REPLACE"} for query in queries
    )
    titles = response.context["candidates"][0].printed_titles
    assert [(item.title, item.number, item.page, item.provenance) for item in titles] == [
        ("<script>unsafe</script>", "12", 1, "ocr"),
        ("Mystery", None, 1, "ocr"),
        ("PDF Mystery", "7", 1, "pdf_text"),
        ("Mystery", None, 1, "pdf_text"),
    ]
    assert titles[0].box == (0, 10, 20, 30) and titles[-1].box is None
    assert response.context["candidates"][0].compound_headings == []
    html = response.content.decode()
    for label in [
        "Unbekannter gedruckter Titel",
        "ungeprüfte Hinweise",
        "Seite 2",
        "Herkunft",
        "Gedruckte Nummer (keine Werkidentität): 12",
        "OCR (Bildpixel des Ausschnitts)",
        "PDF-Text (eigenständig, ohne Bildposition)",
        "Keine Katalogerstellung, Zuordnung, Freigabe oder Region",
    ]:
        assert label in html
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in html and "<script>unsafe</script>" not in html
    assert (state(file), _catalog_state()) == before and target.read_bytes() == source_bytes
    client.logout()
    assert client.get(reverse("archive_review_detail", args=[file.pk])).status_code == 302


def test_review_known_numeric_identity_keeps_headings_and_no_unknown_warning(preview, client):  # noqa: F811
    from apps.catalog.models import Work

    file, _, _ = preview
    complete = Work.objects.create(title="Nr. 1812 Overture")
    Work.objects.create(title="Overture")
    Work.objects.create(title="March")
    lines = ["Nr. 1812 Overture", "Title: March", "Nr. 12 March"]
    _candidate(file, 0, [word(text, index) for index, text in enumerate(lines)], "\n".join(lines))
    before = state(file), _catalog_state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    candidate = response.context["candidates"][0]
    assert candidate.printed_titles == []
    assert candidate.compound_headings[0].work_id == complete.pk
    assert candidate.compound_headings[0].printed_number is None
    assert [entry.text for entry in candidate.compound_headings] == lines * 2
    assert [entry.printed_number for entry in candidate.compound_headings] == [None, None, "12"] * 2
    assert [entry.provenance for entry in candidate.compound_headings] == ["ocr"] * 3 + ["pdf_text"] * 3
    assert 'class="printed-titles"' not in response.content.decode()
    assert (state(file), _catalog_state()) == before


def test_review_title_display_is_bounded_and_stale_rules_suppress_hints(preview, client):  # noqa: F811
    from apps.catalog.models import Work

    file, _, _ = preview
    _candidate(file, 0, [word("Title: Mystery", index) for index in range(20)], "Title: PDF Mystery")
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert len(response.context["candidates"][0].printed_titles) == 16
    Work.objects.create(title="New catalog context")
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["candidates"][0].printed_titles == []


def test_known_heading_review_escapes_both_sources_and_does_not_invent_pdf_position(preview, client):  # noqa: F811
    from apps.catalog.models import Work

    file, _, target = preview
    title = "<script>Known march</script>"
    Work.objects.create(title=title)
    _candidate(file, 0, [word(title, 1)], "Title: " + title)
    before, content = (state(file), _catalog_state()), target.read_bytes()
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert not any(
        query["sql"].lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE", "REPLACE"} for query in queries
    )
    found = response.context["candidates"][0].compound_headings
    assert len(found) == 2 and found[1].box is None and found[1].provenance == "pdf_text"
    html = response.content.decode()
    assert "&lt;script&gt;Known march&lt;/script&gt;" in html and title not in html
    assert "PDF-Textschicht – keine Bildposition" in html
    assert "OCR · (0, 10, 20, 30)" in html
    assert "Title: &lt;script&gt;Known march&lt;/script&gt; · PDF-Textschicht – keine Bildposition</li>" in html
    assert (state(file), _catalog_state()) == before and target.read_bytes() == content
