"""AR-10 synthetic DB/UI evidence: configured rules only, no approval writes."""

from types import SimpleNamespace

import pytest
from django.apps import apps
from django.urls import reverse

from apps.archive import models as m
from apps.archive import raster_review, recognition
from apps.archive.compound_proposal_services import document_groups
from apps.catalog.models import InstrumentAlias, InstrumentVariant, Part, Work
from tests.test_compound_recognition import word
from tests.test_preview import preview as preview_fixture
from tests.test_raster_review import add, data, raster

preview = preview_fixture


def workflow_state():
    return {
        model._meta.label: list(model.objects.order_by("pk").values())
        for label in ("archive", "jobs")
        for model in apps.get_app_config(label).get_models()
    }


@pytest.mark.parametrize("label", ["Pos. 2", "Trb. 2", "B. Bass", "B. Bass 2", "Pos.2", "Trb.2", "B.Bass", "B.Bass2"])
@pytest.mark.parametrize("source", ["ocr", "pdf_text"])
def test_unconfigured_native_labels_visible_readonly_in_authenticated_review(preview, client, label, source):
    file, source_bytes, target = preview
    bass = InstrumentVariant.objects.create(name="Bass", transposition="C")
    Part.objects.create(instrument=bass, code="2")
    rules = raster_review.build_rule_set()
    add(
        file,
        data(
            file,
            rules,
            words=[word(label, 1)] if source == "ocr" else [],
            text_layer=label if source == "pdf_text" else "",
            raster=raster(count=1),
        ),
    )
    selected = raster_review.selected_rows(file)
    assert len(selected) == 1
    context = selected[0].observation.instrument
    assert context.label == label and context.variant_id is None and context.part_ids == ()
    before = workflow_state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert label in response.content.decode()
    groups = response.context["automatic_groups"]
    assert groups[0]["part_labels"] == [label]
    assert workflow_state() == before and target.read_bytes() == source_bytes
    assert not m.ArchiveAssignment.objects.exists()
    assert not m.ContentConfirmation.objects.exists()


@pytest.mark.parametrize("label", ["Pos. 2", "Trb. 2", "B. Bass", "Pos.2", "Trb.2", "B.Bass"])
def test_unconfigured_pdf_text_candidate_preserves_label_without_inheriting_filename_part(archive, label):
    _folder, version, file, _bytes = archive
    variant = InstrumentVariant.objects.create(name="Trombone", transposition="C")
    Part.objects.create(instrument=variant, code="2")
    candidate, candidate_parts = recognition.record_candidate(
        version.pk, filename="Unknown - Trombone.pdf", text_lines=[label]
    )
    assert label in candidate.excerpt
    assert candidate_parts == [] and not candidate.parts.exists()
    file.refresh_from_db()
    assert file.review_state == "PENDING" and file.publication_state == "UNPUBLISHED"
    assert file.approved_proposal_id is None and not file.assignments.exists()
    assert not m.ArchiveProposal.objects.exists()


@pytest.mark.parametrize("label", ["Pos. 2", "Trb. 2", "B. Bass", "Pos.2", "Trb.2", "B.Bass"])
def test_unconfigured_filename_candidate_preserves_uncertain_label(archive, label):
    _folder, version, file, _bytes = archive
    candidate, candidate_parts = recognition.record_candidate(version.pk, filename=f"Unknown - {label}.pdf")
    assert "Unaufgelöste Stimmbezeichnung: " + label in candidate.excerpt
    assert "instrument_unresolved" in candidate.reasons and candidate_parts == []
    assert not file.assignments.exists() and not m.ArchiveProposal.objects.exists()


def test_alias_lookup_uses_existing_map_without_scanning_aliases():
    class LookupOnly(dict):
        def items(self):
            raise AssertionError("alias scan is not permitted")

        def __iter__(self):
            raise AssertionError("alias scan is not permitted")

    rules = recognition.RuleSet(
        "test",
        variants=({"id": 1, "name_key": "trombone", "pitch_key": "C"},),
        instrument_by_alias=LookupOnly({"pos.": 1}),
    )
    assert recognition.match_instrument("Pos. 2", rules) == ([1], [], False)


@pytest.mark.parametrize("label", ["B. Bass", "B. Bass 2", "B.Bass", "B.Bass2"])
def test_unknown_whole_filename_label_blocks_known_bass_suffix(archive, label):
    _folder, version, file, _bytes = archive
    bass = InstrumentVariant.objects.create(name="Bass", transposition="C")
    bass_part = Part.objects.create(instrument=bass, code="2")
    rules = recognition.build_rule_set()
    ordinary = recognition._filename_evidence("March - Bass 2", rules)
    assert ordinary["instrument_id"] == bass.pk and ordinary["parts"] == [bass_part.pk]
    evidence = recognition._filename_evidence(f"March - {label}", rules)
    assert evidence["visible_label"] == label and evidence["title"] == "March"
    assert evidence["instrument_id"] is None and evidence["instrument_ids"] == []
    assert evidence["parts"] == [] and evidence["part_codes"] == []
    candidate, candidate_parts = recognition.record_candidate(version.pk, filename=f"March - {label}.pdf")
    assert "Unaufgelöste Stimmbezeichnung: " + label in candidate.excerpt
    assert "instrument_unresolved" in candidate.reasons and candidate_parts == []
    assert not file.assignments.exists()


@pytest.mark.parametrize("kind", ["part", "instrument", "parsed_name"])
def test_configured_whole_filename_label_keeps_precedence_over_bass_suffix(archive, kind):
    InstrumentVariant.objects.create(name="Bass", transposition="C")
    target = InstrumentVariant.objects.create(name="Tuba", transposition="Bb")
    target_part = Part.objects.create(instrument=target, code="2")
    if kind == "part":
        InstrumentAlias.objects.create(alias="B. Bass 2", part=target_part)
    else:
        InstrumentAlias.objects.create(alias="B. Bass" if kind == "parsed_name" else "B. Bass 2", instrument=target)
    evidence = recognition._filename_evidence("March - B. Bass 2", recognition.build_rule_set())
    assert evidence["instrument_id"] == target.pk and evidence["parts"] == [target_part.pk]
    assert evidence["visible_label"] == "" and evidence["title"] == "March"


@pytest.mark.parametrize("label", ["Pos. 3", "Trb. 3", "B. Bass 3", "B.Bass3", "Sax. F# 3", "Sax. H# 3"])
@pytest.mark.parametrize("source", ["pdf_text", "ocr", "supplemental_pdf_text"])
def test_rejected_text_adds_no_parts_to_independent_filename_proposal(archive, label, source):
    _folder, version, file, _bytes = archive
    work = Work.objects.create(title="March")
    trombone = InstrumentVariant.objects.create(name="Trombone", transposition="C")
    filename_part = Part.objects.create(instrument=trombone, code="2")
    Part.objects.create(instrument=trombone, code="3")
    sax = InstrumentVariant.objects.create(name="Saxophone", transposition="Bb")
    Part.objects.create(instrument=sax, code="3")
    InstrumentAlias.objects.create(alias="Sax.", instrument=sax)
    rules = recognition.build_rule_set()
    filename = recognition._filename_evidence("March - Trombone 2", rules)
    text = recognition._text_evidence([label], rules, filename)
    assert text["visible_label"] == label and text["parts"] == [] and text["part_codes"] == []
    kwargs = {}
    if source != "pdf_text":
        kwargs["ocr_evidence"] = SimpleNamespace(
            source_version_id=version.pk,
            cache_key="synthetic-abbreviation-review",
            evidence={
                "rules": rules.version,
                "text_layer": label if source == "supplemental_pdf_text" else "",
                "page": 0,
            },
        )
    candidate, candidate_parts = recognition.record_candidate(
        version.pk,
        filename="March - Trombone 2.pdf",
        text_lines=[] if source == "supplemental_pdf_text" else [label],
        **kwargs,
    )
    assert label in candidate.excerpt and candidate.proposed_work_id == work.pk
    assert [item.part_id for item in candidate_parts] == [filename_part.pk]
    file.refresh_from_db()
    assert file.candidate_state == "PROPOSED" and file.review_state == "PENDING"
    assert file.approved_proposal_id is None and not file.assignments.exists()
    assert not m.ArchiveProposal.objects.exists()


@pytest.mark.parametrize("label,codes", [("Pos. 2", ["2"]), ("Pos. II", ["2"]), ("Pos. II/III", ["2", "3"])])
def test_configured_alias_pdf_candidate_keeps_one_document_multiple_parts(archive, label, codes):
    _folder, version, file, _bytes = archive
    variant = InstrumentVariant.objects.create(name="Trombone", transposition="C")
    configured_parts = [Part.objects.create(instrument=variant, code=code) for code in codes]
    InstrumentAlias.objects.create(alias="Pos.", instrument=variant)
    candidate, candidate_parts = recognition.record_candidate(version.pk, filename="Unknown.pdf", text_lines=[label])
    assert {item.part_id for item in candidate_parts} == {part.pk for part in configured_parts}
    assert candidate.source_version_id == version.pk
    assert not file.assignments.exists() and not m.ArchiveProposal.objects.exists()


@pytest.mark.parametrize("label,codes", [("Pos. 2", ["2"]), ("Pos. II", ["2"]), ("Pos. II/III", ["2", "3"])])
def test_configured_alias_native_review_remains_uncertain_and_readonly(preview, client, label, codes):
    file, source_bytes, target = preview
    variant = InstrumentVariant.objects.create(name="Trombone", transposition="C")
    configured_parts = [Part.objects.create(instrument=variant, code=code) for code in codes]
    InstrumentAlias.objects.create(alias="Pos.", instrument=variant)
    rules = raster_review.build_rule_set()
    add(file, data(file, rules, words=[word(label, 1)], raster=raster(count=1)))
    context = raster_review.selected_rows(file)[0].observation.instrument
    assert context.variant_id == variant.pk
    assert set(context.part_ids) == {part.pk for part in configured_parts}
    before = workflow_state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and label in response.content.decode()
    assert document_groups(file)[0].uncertain
    assert "Unsicher – musikalisch prüfen" in response.content.decode()
    assert workflow_state() == before and target.read_bytes() == source_bytes


def test_opposing_alias_pitch_has_no_ids_in_candidate_or_native_review(preview, client):
    file, source_bytes, target = preview
    alias_target = InstrumentVariant.objects.create(name="Clarinet", transposition="Bb")
    other = InstrumentVariant.objects.create(name="Clarinet", transposition="A")
    Part.objects.create(instrument=alias_target, code="2")
    Part.objects.create(instrument=other, code="2")
    InstrumentAlias.objects.create(alias="Clar.", instrument=alias_target)
    candidate, candidate_parts = recognition.record_candidate(
        file.source_version_id, filename="Unknown.pdf", text_lines=["Clar. A 2"]
    )
    assert "instrument_unresolved" in candidate.reasons and candidate_parts == []
    assert "Clar. A 2" in candidate.excerpt
    rules = raster_review.build_rule_set()
    add(file, data(file, rules, text_layer="Clar. A 2", raster=raster(count=1)))
    context = raster_review.selected_rows(file)[0].observation.instrument
    assert context.variant_id is None and context.part_ids == () and not context.exact
    before = workflow_state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and "Clar. A 2" in response.content.decode()
    assert workflow_state() == before and target.read_bytes() == source_bytes
