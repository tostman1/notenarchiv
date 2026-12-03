"""Explicit group application pins originals and fails closed without orphan history."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from uuid import uuid4

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import F
from django.http import Http404
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.archive import group_proposal_services as groups
from apps.archive import models as m
from apps.archive import raster_review, whole_page_sequence_services
from apps.archive.services import ArchiveConflict, observe_version, record_validation, register_base
from apps.catalog import models as c
from tests.archive_fixtures import PAGE
from tests.pdf_fixtures import A4, pdf
from tests.test_archive_workflow import receipt
from tests.test_compound_recognition import word
from tests.test_raster_review import add, data, raster
from tests.test_region_preview import region_preview  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def group_input(region_preview, settings):  # noqa: F811
    original, _, _ = region_preview
    content = pdf(sizes=(A4,) * 3)
    version, _ = observe_version(
        original.source_version.source_file.folder_id,
        "Synthetic region preview/application.pdf",
        sha256=sha256(content).hexdigest(),
        byte_size=len(content),
        pdf_state="UNCHECKED",
    )
    version = record_validation(
        version.pk,
        expected_revision=version.revision,
        pdf_state="VALID",
        page_info=[PAGE] * 3,
        original_crop_boxes=[PAGE["crop_box"]] * 3,
    )
    file, _ = receipt(register_base(version.pk, "group-application.pdf"))
    target = settings.CURATED_DIR / file.relative_path
    target.write_bytes(content)
    c.Work.objects.create(title="March")
    instrument = c.InstrumentVariant.objects.create(name="Trombone")
    for code in ("2", "3"):
        c.Part.objects.create(instrument=instrument, code=code)
    # Deliberately unrelated target identity: observed work/part never assigns it.
    edition = m.ContentEdition.objects.create(
        arrangement=c.Arrangement.objects.create(work=c.Work.objects.create(title="Explicit target")),
        part=c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Explicit part"), code="1"),
    )
    rules = raster_review.build_rule_set()
    rows = [
        add(file, data(file, rules, 0), page=0),
        add(
            file, data(file, rules, 1, words=[word("March", 1), word("Trombone 2", 2)], raster=raster(count=1)), page=1
        ),
        add(file, data(file, rules, 2, raster=raster(count=1)), page=2),
    ]
    return file, edition, rows, target


def choice(client, file):
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    presented = response.context["automatic_groups"]
    assert [group["pages"] for group in presented] == [(0,), (1, 2)]
    assert "content_form" not in presented[0]
    return presented[1]["content_form"].initial["fingerprint"]


def values(client, file, edition):
    return {
        "fingerprint": choice(client, file),
        "edition_id": edition.pk,
        "expected_edition_number": 0,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }


def no_content():
    assert not m.LogicalPage.objects.exists()
    assert not m.LogicalPageRevision.objects.exists()
    assert not m.ContentEditionRevision.objects.exists()
    assert not m.ContentReference.objects.exists()


def protected_state():
    return [
        list(model.objects.values())
        for model in (
            m.ArchiveFile,
            m.ArchiveAssignment,
            m.ProposalPart,
            m.PageRegion,
            m.PageRegionRevision,
            m.ReviewInspection,
            m.ContentInspection,
            m.ContentConfirmation,
            m.AuditEvent,
            m.OcrPageEvidence,
        )
    ]


def test_selected_group_after_blank_pins_all_originals_without_assigning_or_confirming(group_input, client):
    file, edition, _, target = group_input
    before, content = protected_state(), target.read_bytes()
    revision = groups.apply_group(file.pk, **values(client, file, edition))
    references = list(revision.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    assert [ref.logical_page_revision.source_page.page_index for ref in references] == [1, 2]
    assert all(ref.logical_page_revision.orientation == 0 for ref in references)
    assert all(ref.logical_page_revision.region_revision_id is None for ref in references)
    assert all(ref.archive_file_id == file.pk and ref.file_revision == file.revision for ref in references)
    assert revision.edition_id == edition.pk
    assert protected_state() == before and target.read_bytes() == content


def test_authenticated_csrf_explicit_post_and_replay(group_input, client):
    file, edition, _, _ = group_input
    payload = values(client, file, edition)
    payload["edition"] = str(payload.pop("edition_id"))
    payload.update(action="group_content", explicit="on")
    url = reverse("archive_review_detail", args=[file.pk])
    strict = Client(enforce_csrf_checks=True)
    assert strict.get(url).status_code == 302
    assert Client().post(url, payload).status_code == 302
    assert strict.post(url, payload).status_code == 403
    no_content()
    strict.force_login(get_user_model().objects.get(username="synthetic-region-preview"))
    assert strict.post(url, payload).status_code == 403
    no_content()
    strict.get(url)
    payload["csrfmiddlewaretoken"] = strict.cookies[settings.CSRF_COOKIE_NAME].value
    missing = {key: value for key, value in payload.items() if key != "explicit"}
    assert strict.post(url, missing).status_code == 302
    no_content()
    assert strict.post(url, payload).status_code == 302
    assert edition.revisions.count() == 1
    assert strict.post(url, payload).status_code == 302
    assert edition.revisions.count() == 1 and m.LogicalPage.objects.count() == 2
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.parametrize(
    "change",
    [
        "file_revision",
        "source_revision",
        "ocr",
        "new_ocr",
        "rules",
        "runtime",
        "profile",
        "edition",
        "source_id",
        "bytes",
    ],
)
def test_stale_identity_rejects_atomically(group_input, client, change):
    file, edition, evidence, target = group_input
    request = values(client, file, edition)
    if change == "file_revision":
        m.ArchiveFile.objects.filter(pk=file.pk).update(revision=F("revision") + 1)
    elif change == "source_revision":
        m.SourceVersion.objects.filter(pk=file.source_version_id).update(revision=F("revision") + 1)
    elif change in ("ocr", "runtime", "profile"):
        payload = deepcopy(evidence[1].evidence)
        if change == "ocr":
            payload["words"][0]["confidence"] = 0.01
        elif change == "runtime":
            payload["runtime"] = "changed-runtime"
        else:
            payload["profile"] = {"version": "changed"}
        m.OcrPageEvidence.objects.filter(pk=evidence[1].pk).update(evidence=payload)
    elif change == "new_ocr":
        add(file, evidence[1].evidence, page=1)
    elif change == "rules":
        c.Work.objects.create(title="Changed rules")
    elif change == "edition":
        request["expected_edition_number"] = 1
    elif change == "source_id":
        request["source_version_id"] = uuid4()
    else:
        target.write_bytes(b"changed synthetic source bytes")
    with pytest.raises((ValidationError, ArchiveConflict, Http404, ValueError)):
        groups.apply_group(file.pk, **request)
    no_content()


@pytest.mark.parametrize("fingerprint", ["", "wp56g1-" + "a" * 64, "wp56g1-" + "0" * 65, "1,2", None])
def test_tampered_group_never_creates_logicals(group_input, client, fingerprint):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    request["fingerprint"] = fingerprint
    with pytest.raises(ValidationError):
        groups.apply_group(file.pk, **request)
    no_content()


def test_combined_part_label_remains_one_intact_group_not_an_assignment(group_input, client):
    file, edition, _, _ = group_input
    rules = raster_review.build_rule_set()
    add(
        file, data(file, rules, 1, words=[word("March", 1), word("Trombone II/III", 2)], raster=raster(count=1)), page=1
    )
    request = values(client, file, edition)
    before = protected_state()
    revision = groups.apply_group(file.pk, **request)
    assert revision.references.count() == 2
    assert protected_state() == before


@pytest.mark.parametrize("kind", ["compound", "ambiguous", "part_conflict", "raster_conflict", "blank", "unidentified"])
def test_excluded_group_has_no_application_control_and_old_choice_rejects(group_input, client, kind):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    rules = raster_review.build_rule_set()
    words = [word("March", 1)]
    if kind == "compound":
        c.Work.objects.create(title="Second march")
        rules = raster_review.build_rule_set()
        words.append(word("Second march", 2))
    elif kind == "ambiguous":
        from apps.archive.recognition import RuleSet

        rules = RuleSet(rules.version, works={"march": [uuid4(), uuid4()]})
    elif kind == "part_conflict":
        words.extend([word("Trombone 2", 2), word("Trombone 3", 3)])
    elif kind in ("blank", "unidentified"):
        words = []
    add(
        file,
        data(file, rules, 1, words=words, raster=raster(count=0 if kind in ("blank", "raster_conflict") else 1)),
        page=1,
    )
    # Ambiguous catalog evidence is exercised with an injected current rule set;
    # ordinary database rule changes have independent coverage above.
    if kind == "ambiguous":
        from unittest.mock import patch

        with patch.object(raster_review, "build_rule_set", return_value=rules):
            presented = client.get(reverse("archive_review_detail", args=[file.pk])).context["automatic_groups"]
            assert all("content_form" not in group for group in presented)
            with pytest.raises(ValidationError):
                groups.apply_group(file.pk, **request)
    else:
        presented = client.get(reverse("archive_review_detail", args=[file.pk])).context["automatic_groups"]
        assert all("content_form" not in group for group in presented)
        with pytest.raises(ValidationError):
            groups.apply_group(file.pk, **request)
    no_content()


@pytest.mark.parametrize("change", ["evidence", "health", "receipt", "edition"])
def test_after_byte_read_race_rechecks_current_closure_outside_native_transaction(
    group_input, client, monkeypatch, change
):
    file, edition, evidence, _ = group_input
    request = values(client, file, edition)
    original = whole_page_sequence_services.preview_bytes
    reads = []

    def read_then_change(current):
        # pytest wraps this test in an outer atomic; the service must not add
        # another transaction until after native/hash verification finishes.
        reads.append(len(connection.atomic_blocks))
        result = original(current)
        if change == "evidence":
            add(file, evidence[1].evidence, page=1)
        elif change == "health":
            m.ArchiveFile.objects.filter(pk=file.pk).update(publication_state="CORRUPT")
        elif change == "receipt":
            m.FileOperation.objects.filter(pk=file.publication_operation_id).update(expected_sha256="f" * 64)
        else:
            c.Arrangement.objects.filter(pk=edition.arrangement_id).update(active=False)
        return result

    depth = len(connection.atomic_blocks)
    monkeypatch.setattr(whole_page_sequence_services, "preview_bytes", read_then_change)
    with pytest.raises((ValidationError, ArchiveConflict, Http404)):
        groups.apply_group(file.pk, **request)
    assert reads == [depth]
    no_content()


def test_mid_reference_failure_rolls_back_every_logical(group_input, client, monkeypatch):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    original = m.ContentReference.save
    calls = []

    def fail_second(self, *args, **kwargs):
        calls.append(self.sequence)
        if len(calls) == 2:
            raise ValidationError("Synthetic reference failure")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(m.ContentReference, "save", fail_second)
    with pytest.raises(ValidationError):
        groups.apply_group(file.pk, **request)
    assert calls == [0, 1]
    no_content()


def test_new_edition_revision_preserves_prior_history_and_rejects_old_request(group_input, client):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    prior = groups.apply_group(file.pk, **request)
    before = [
        list(model.objects.values())
        for model in (
            m.LogicalPage,
            m.LogicalPageRevision,
            m.ContentEditionRevision,
            m.ContentReference,
        )
    ]
    with pytest.raises(ArchiveConflict):
        groups.apply_group(file.pk, **request)
    assert [
        list(model.objects.values())
        for model in (
            m.LogicalPage,
            m.LogicalPageRevision,
            m.ContentEditionRevision,
            m.ContentReference,
        )
    ] == before
    assert prior.references.count() == 2


@pytest.mark.parametrize("source", ["pdf_only", "agreement"])
def test_pdf_heading_group_is_uncertain_readonly_and_explicitly_applicable(group_input, client, source):
    file, edition, _, target = group_input
    rules = raster_review.build_rule_set()
    evidence = add(
        file,
        data(
            file,
            rules,
            1,
            words=[word("March", 1)] if source == "agreement" else [],
            text_layer="Title: March",
            raster=raster(count=1),
        ),
        page=1,
    )
    selected = raster_review.selected_rows(file)
    found = selected[1].observation.headings
    assert [entry.provenance for entry in found] == (["ocr", "pdf_text"] if source == "agreement" else ["pdf_text"])
    assert found[-1].box is None and selected[1].evidence_row.pk == evidence.pk
    before, content = protected_state(), target.read_bytes()
    with CaptureQueriesContext(connection) as queries:
        request = values(client, file, edition)
    assert not any(
        query["sql"].lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE", "REPLACE"} for query in queries
    )
    proposed = list(groups.group_choices(file, selected))[1]
    assert proposed[0].uncertain and proposed[0].work_id == c.Work.objects.get(title="March").pk
    assert proposed[1] == request["fingerprint"]
    assert protected_state() == before
    revision = groups.apply_group(file.pk, **request)
    assert [ref.logical_page_revision.source_page.page_index for ref in revision.references.order_by("sequence")] == [
        1,
        2,
    ]
    assert protected_state() == before and target.read_bytes() == content
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.parametrize("kind", ["opposing", "repeat_ocr", "repeat_pdf", "different_numbers", "ambiguous"])
def test_independent_heading_conflicts_preserve_occurrences_and_reject_application(group_input, client, kind):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    words, layer = [word("March", 1)], "March"
    if kind == "opposing":
        c.Work.objects.create(title="Polka")
        layer = "Polka"
    elif kind == "repeat_ocr":
        words.append(word("March", 2))
    elif kind == "repeat_pdf":
        layer = "March\nMarch"
    elif kind == "different_numbers":
        words, layer = [word("1. March", 1)], "2. March"
    else:
        c.Work.objects.create(title="March")
    rules = raster_review.build_rule_set()
    add(file, data(file, rules, 1, words=words, text_layer=layer, raster=raster(count=1)), page=1)
    selected = raster_review.selected_rows(file)
    found = next(row.observation.headings for row in selected if row.page == 1)
    assert len(found) == (3 if kind in ("repeat_ocr", "repeat_pdf") else 2)
    if kind == "different_numbers":
        assert [entry.printed_number for entry in found] == ["1", "2"]
    if kind == "ambiguous":
        assert all(entry.ambiguous and entry.work_id is None for entry in found)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert all("content_form" not in group for group in response.context["automatic_groups"])
    assert any("compound_or_ambiguous_page" in group.reasons for group, _ in groups.group_choices(file, selected))
    with pytest.raises(ValidationError):
        groups.apply_group(file.pk, **request)
    no_content()


def test_heading_provenance_and_optional_geometry_are_fingerprinted(group_input):
    file, _, _, _ = group_input
    rows = raster_review.selected_rows(file)[1:]
    group = groups.propose_groups([row.observation for row in rows])[0]

    def fingerprint(selected):
        return groups.group_fingerprint(
            file,
            group=group,
            rows=selected,
            evidence_rows=[row.evidence_row for row in rows],
            source_version=file.source_version,
        )

    original = fingerprint(rows)
    heading = rows[0].observation.headings[0]
    for changed in (replace(heading, provenance="pdf_text"), replace(heading, box=None)):
        updated = [replace(rows[0], observation=replace(rows[0].observation, headings=(changed,))), rows[1]]
        assert fingerprint(updated) != original


def test_same_work_changed_source_provenance_invalidates_old_application(group_input, client):
    file, edition, _, _ = group_input
    request = values(client, file, edition)
    rules = raster_review.build_rule_set()
    add(file, data(file, rules, 1, text_layer="March\nTrombone 2", raster=raster(count=1)), page=1)
    assert choice(client, file) != request["fingerprint"]
    with pytest.raises(ValidationError):
        groups.apply_group(file.pk, **request)
    no_content()
