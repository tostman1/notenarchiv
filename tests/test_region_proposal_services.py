"""Current OCR geometry application: exact source closure, no musical approval."""

from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import F
from django.http import Http404
from django.test import Client
from django.urls import reverse

from apps.archive import models as m
from apps.archive import region_editor_services as editor
from apps.archive import region_proposal_services as proposals
from apps.archive import services
from apps.archive.raster_review import build_rule_set, selected_rows
from core.page_geometry import PageGeometry
from tests.archive_fixtures import PAGE
from tests.pdf_fixtures import pdf
from tests.test_archive_workflow import receipt
from tests.test_preview import preview  # noqa: F401
from tests.test_raster_review import add, data, state
from tests.test_region_observations import evidence


@pytest.fixture
def proposed(preview, settings):  # noqa: F811
    original, _, _ = preview
    source_bytes = pdf(crop=[20, 30, 500, 800], rotation=90, unit=2)
    geometry = PageGeometry(PAGE["media_box"], [20, 30, 500, 800], 90, 2)
    width, height = geometry.display_points
    metadata = {
        **PAGE,
        "crop_box": [20, 30, 500, 800],
        "rotation": 90,
        "user_unit": 2,
        "width_points": width,
        "height_points": height,
    }
    version, _ = services.observe_version(
        original.source_version.source_file.folder_id,
        "Synthetic/partition.pdf",
        sha256=sha256(source_bytes).hexdigest(),
        byte_size=len(source_bytes),
        pdf_state="UNCHECKED",
    )
    version = services.record_validation(
        version.pk,
        expected_revision=version.revision,
        pdf_state="VALID",
        page_info=[metadata],
        original_crop_boxes=[[20, 30, 500, 800]],
    )
    file = services.register_base(version.pk, "_Ungeprueft/partition.pdf")
    file, _ = receipt(file)
    target = settings.CURATED_DIR / file.relative_path
    target.write_bytes(source_bytes)
    row = add(file, data(file, build_rule_set(), **evidence()))
    return file, source_bytes, target, row


def choice(file):
    return list(proposals.region_choices(file, selected_rows(file)))[0]


def newer(file, row, payload):
    item = add(file, payload)
    # Windows clock granularity can tie created_at; don't depend on random UUID order.
    m.OcrPageEvidence.objects.filter(pk=item.pk).update(created_at=row.created_at + timedelta(seconds=1))
    return item


def apply(file, **changes):
    page, _, fingerprint = choice(file)
    values = {
        "page": page,
        "fingerprint": fingerprint,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }
    return proposals.apply_regions(file.pk, **(values | changes))


def no_content():
    assert m.ContentInspection.objects.count() == m.ContentConfirmation.objects.count() == 0
    assert m.LogicalPage.objects.count() == m.LogicalPageRevision.objects.count() == 0
    assert m.ContentEditionRevision.objects.count() == 0


@pytest.mark.parametrize("count", [2, 4])
def test_all_regions_exact_rotated_original_geometry_without_history_changes(proposed, count):
    file, source_bytes, target, row = proposed
    if count == 4:
        payload = deepcopy(row.evidence)
        payload["region_proposals"]["candidates"] = [
            {"box": [left, top, right, bottom], "uncertain": True, "reason": "white_gutter_with_heading_anchors"}
            for left, right in ((0, 0.4), (0.4, 1))
            for top, bottom in ((0, 0.6), (0.6, 1))
        ]
        newer(file, row, payload)
    before = state(file)
    boxes = choice(file)[1]
    revisions = apply(file)
    assert len(revisions) == m.PageRegion.objects.count() == m.PageRegionRevision.objects.count() == count
    page = file.source_version.pages.get()
    geometry = PageGeometry(page.media_box, page.original_crop_box, page.rotation, page.user_unit)
    from apps.archive.ocr_services import selection_bounds

    for revision, box in zip(revisions, boxes, strict=True):
        assert revision.bounds_points == pytest.approx(selection_bounds(geometry, box))
        assert revision.page_fingerprint == page.geometry_fingerprint and revision.number == 1
    after = state(file)
    assert after[:3] == before[:3] and after[4:] == before[4:]
    no_content()
    assert target.read_bytes() == source_bytes


@pytest.mark.parametrize(
    "change",
    [
        {"page": 1},
        {"page": True},
        {"fingerprint": "region1-" + "0" * 64},
        {"fingerprint": "bad"},
        {"expected_file_revision": 999},
        {"source_version_id": uuid4()},
    ],
)
def test_stale_or_tampered_client_pins_leave_no_orphans(proposed, change):
    file, _, _, _ = proposed
    before = state(file)
    with pytest.raises(ValidationError):
        apply(file, **change)
    assert state(file) == before and m.PageRegionRevision.objects.count() == 0
    no_content()


@pytest.mark.parametrize(
    "field,value",
    [
        ("rules", "stale"),
        ("sha256", "a" * 64),
        ("runtime", "other-runtime"),
        ("orientation", 90),
        ("display_box", [0, 0, 0.5, 1]),
        ("profile", {"version": "page-v4"}),
    ],
)
def test_evidence_change_rejects_presented_choice(proposed, field, value):
    file, _, _, row = proposed
    fingerprint = choice(file)[2]
    payload = deepcopy(row.evidence)
    payload[field] = value
    m.OcrPageEvidence.objects.filter(pk=row.pk).update(evidence=payload)
    before = state(file)
    with pytest.raises(ValidationError):
        proposals.apply_regions(
            file.pk,
            page=0,
            fingerprint=fingerprint,
            expected_file_revision=file.revision,
            source_version_id=file.source_version_id,
        )
    assert state(file) == before and m.PageRegionRevision.objects.count() == 0


@pytest.mark.parametrize(
    "race",
    [
        "new_ocr",
        "evidence_digest",
        "rules",
        "file_revision",
        "file_health",
        "file_path",
        "receipt",
        "intent",
        "source_revision",
        "source_current",
        "source_geometry",
    ],
)
def test_database_race_after_verified_snapshot_fails_atomically(proposed, monkeypatch, race):
    file, _, _, row = proposed
    fingerprint = choice(file)[2]
    read = proposals.preview_bytes

    def changed(current):
        result = read(current)
        if race == "new_ocr":
            newer(file, row, row.evidence)
        elif race == "evidence_digest":
            payload = deepcopy(row.evidence)
            payload["text_layer"] = "Changed synthetic evidence"
            m.OcrPageEvidence.objects.filter(pk=row.pk).update(evidence=payload)
        elif race == "rules":
            from apps.archive import raster_review
            from apps.archive.recognition import RuleSet

            monkeypatch.setattr(raster_review, "build_rule_set", lambda using="default": RuleSet("changed"))
        elif race == "file_revision":
            m.ArchiveFile.objects.filter(pk=file.pk).update(revision=F("revision") + 1)
        elif race == "file_health":
            m.ArchiveFile.objects.filter(pk=file.pk).update(publication_state="MISSING")
        elif race == "file_path":
            m.ArchiveFile.objects.filter(pk=file.pk).update(relative_path="_Ungeprueft/other.pdf")
        elif race == "receipt":
            m.FileOperation.objects.filter(pk=file.publication_operation_id).update(expected_sha256="0" * 64)
        elif race == "intent":
            intent = file.publication_operation.intent
            type(intent).objects.filter(pk=intent.pk).update(result={})
        elif race == "source_revision":
            m.SourceVersion.objects.filter(pk=file.source_version_id).update(revision=F("revision") + 1)
        elif race == "source_current":
            m.SourceFile.objects.filter(pk=file.source_version.source_file_id).update(current_version=None)
        elif race == "source_geometry":
            m.SourcePage.objects.filter(source_version_id=file.source_version_id).update(original_crop_box=None)
        return result

    monkeypatch.setattr(proposals, "preview_bytes", changed)
    with pytest.raises((ValidationError, Http404)):
        proposals.apply_regions(
            file.pk,
            page=0,
            fingerprint=fingerprint,
            expected_file_revision=file.revision,
            source_version_id=file.source_version_id,
        )
    assert m.PageRegion.objects.count() == m.PageRegionRevision.objects.count() == 0
    no_content()


def test_late_failure_rolls_back_all_new_regions_and_preserves_manual(proposed, monkeypatch):
    file, _, _, _ = proposed
    manual = editor.save_rectangle(
        file.pk,
        expected_file_revision=file.revision,
        source_version_id=file.source_version_id,
        selection={"page": 0, "box": [0.1, 0.1, 0.8, 0.9]},
    )
    before = state(file)
    saved = list(m.PageRegionRevision.objects.values())
    original = proposals._save_verified
    calls = []

    def fail_late(*args):
        result = original(*args)
        calls.append(result)
        if len(calls) == 2:
            raise ValidationError("Synthetic late failure")
        return result

    monkeypatch.setattr(proposals, "_save_verified", fail_late)
    with pytest.raises(ValidationError, match="late failure"):
        apply(file)
    assert len(calls) == 2 and state(file) == before
    assert list(m.PageRegionRevision.objects.values()) == saved
    assert m.PageRegionRevision.objects.get(pk=manual.pk).number == 1


@pytest.mark.parametrize("failure", ["missing", "corrupt"])
def test_unavailable_source_bytes_fail_before_geometry(proposed, failure):
    file, _, target, _ = proposed
    if failure == "missing":
        target.unlink()
    else:
        target.write_bytes(b"Synthetic corrupt bytes")
    before = state(file)
    with pytest.raises((OSError, Http404, ValueError)):
        apply(file)
    assert state(file) == before and m.PageRegionRevision.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_snapshot_hashing_outside_sqlite_writer(proposed, monkeypatch):
    file, _, _, _ = proposed
    original_read = proposals.preview_bytes
    original_save = proposals._save_verified
    calls = []

    def read(current):
        assert not connection.in_atomic_block
        calls.append("read")
        return original_read(current)

    def save(*args):
        assert connection.in_atomic_block
        calls.append("save")
        return original_save(*args)

    monkeypatch.setattr(proposals, "preview_bytes", read)
    monkeypatch.setattr(proposals, "_save_verified", save)
    apply(file)
    assert calls == ["read", "save", "save"]


def test_application_auth_csrf_and_methods(proposed, client, settings):
    file, _, _, _ = proposed
    url = reverse("archive_review_detail", args=[file.pk])
    page, _, fingerprint = choice(file)
    values = {
        "action": "region_proposal",
        "page": page + 1,
        "fingerprint": fingerprint,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
        "explicit": "on",
    }
    secure = Client(enforce_csrf_checks=True)
    secure.cookies = client.cookies
    assert secure.post(url, values).status_code == 403
    response = secure.get(url)
    assert response.status_code == 200
    token = secure.cookies[settings.CSRF_COOKIE_NAME].value
    assert secure.post(url, {**values, "csrfmiddlewaretoken": token}).status_code == 302
    assert m.PageRegion.objects.count() == 2
    assert client.put(url).status_code == 405
    secure.logout()
    before = state(file)
    anonymous = Client()
    assert anonymous.get(url).status_code == 302
    assert anonymous.post(url, values).status_code == 302
    assert state(file) == before


def test_get_readonly_form_pins_and_explicit_post(proposed, client):
    file, source_bytes, target, _ = proposed
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and state(file) == before
    form = response.context["region_application_choices"][0]["form"]
    assert form.initial["fingerprint"] == choice(file)[2]
    assert form.fields["explicit"].required and form.fields["explicit"].initial is False
    assert "Musikalische Zuordnung und geordnete Inhaltsfolge" in response.content.decode()
    values = {**form.initial, "action": "region_proposal"}
    url = reverse("archive_review_detail", args=[file.pk])
    assert client.post(url, values).status_code == 302
    assert state(file) == before
    assert client.post(url, {**values, "explicit": "on"}).status_code == 302
    assert m.PageRegionRevision.objects.count() == 2
    no_content()
    assert target.read_bytes() == source_bytes


def test_apply_preserves_existing_manual_region_revision(proposed):
    file, source_bytes, target, _ = proposed
    manual = editor.save_rectangle(
        file.pk,
        expected_file_revision=file.revision,
        source_version_id=file.source_version_id,
        selection={"page": 0, "box": [0.1, 0.1, 0.8, 0.9]},
    )
    saved = m.PageRegionRevision.objects.filter(pk=manual.pk).values().get()
    apply(file)
    assert m.PageRegion.objects.count() == m.PageRegionRevision.objects.count() == 3
    assert m.PageRegionRevision.objects.filter(pk=manual.pk).values().get() == saved
    no_content()
    assert target.read_bytes() == source_bytes


def test_legacy_geometry_keeps_hint_readonly_and_manual_fallback(preview, client):  # noqa: F811
    file, _, _ = preview
    add(file, data(file, build_rule_set(), **evidence()))
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and response.context["region_hints"]
    assert response.context["region_application_choices"] == []
    assert state(file) == before
