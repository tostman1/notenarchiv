"""Bounded shared evidence selection and authenticated read-only raster hints."""

from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.urls import reverse

from apps.archive import compound_proposal_services, raster_review
from apps.archive import models as m
from apps.archive.recognition import RuleSet
from tests.archive_fixtures import PAGE
from tests.pdf_fixtures import A4, pdf
from tests.test_archive_workflow import receipt
from tests.test_compound_proposal_services import _part_query, _part_rules
from tests.test_compound_recognition import word
from tests.test_preview import preview  # noqa: F401


def raster(*, count=0, width=10, height=20, digest="d" * 64):
    return {
        "method": "owned-rgb-v1",
        "width": width,
        "height": height,
        "nonwhite_pixels": count,
        "blank_candidate": count == 0,
        "pixel_sha256": digest,
    }


def data(file, rules, page=0, **extra):
    return {
        "page": page,
        "sha256": file.sha256,
        "rules": rules.version,
        "display_box": [0, 0, 1, 1],
        "orientation": 0,
        "runtime": "synthetic-runtime",
        "profile": {"version": "synthetic"},
        "words": [],
        "text_layer": "",
        "raster": raster(),
        **extra,
    }


@pytest.mark.parametrize("page", [True, False, -1, 2, 500, "0", 0.0])
def test_invalid_page_never_selects_context(monkeypatch, page):
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}] * 2)
    )
    rules = RuleSet("rules")
    rows = [
        SimpleNamespace(page=page, evidence=data(file, rules, page, runtime="invalid-newest")),
        SimpleNamespace(page=0, evidence=data(file, rules)),
    ]
    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: _part_query(rows))
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    selected = raster_review.selected_rows(file)
    assert [row.page for row in selected] == [0]
    assert selected[0].raster.blank_candidate


@pytest.mark.parametrize(
    "invalid",
    [
        {"page": True},
        {"page": -1},
        {"page": 2},
        {"sha256": "b" * 64},
        {"rules": "stale"},
        {"display_box": [0, 0, 0.5, 1]},
        {"display_box": [False, 0, 1, 1]},
        {"orientation": 90},
        {"orientation": False},
        {"runtime": ""},
        {"runtime": {"unexpected": "identity"}},
        {"profile": []},
        {"words": [{"text": "bad"}]},
        {"text_layer": "x" * 16385},
    ],
)
def test_invalid_newest_db_row_does_not_reserve_page_or_context(preview, client, invalid):  # noqa: F811
    file, _, _ = preview
    rules = raster_review.build_rule_set()
    add(file, data(file, rules))
    newest = data(file, rules, runtime="invalid-newest")
    newest.update(invalid)
    add(file, newest)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert [hint["number"] for hint in response.context["raster_hints"]] == [1]
    assert response.context["automatic_groups"][0]["pages"] == (0,)


def add(file, payload, *, page=0):
    key = uuid4().hex * 2
    payload = {**payload, "cache_key": key}
    item = m.OcrPageEvidence.objects.create(
        source_version=file.source_version,
        page=page,
        cache_key=key,
        evidence={**payload, "page": page, "sha256": file.sha256},
    )
    # Simulate malformed/stale historical JSON without relaxing model validation.
    m.OcrPageEvidence.objects.filter(pk=item.pk).update(evidence=payload)
    return item


@pytest.fixture
def multipage_preview(preview, settings):  # noqa: F811
    from apps.archive import services

    original, _, _ = preview
    source_bytes = pdf(sizes=(A4,) * 3)
    version, _ = services.observe_version(
        original.source_version.source_file.folder_id,
        "Synthetic/raster-pages.pdf",
        sha256=sha256(source_bytes).hexdigest(),
        byte_size=len(source_bytes),
        mtime_ns=1001,
        pdf_state="VALID",
        page_info=[PAGE] * 3,
    )
    file = services.register_base(version.pk, "_Ungeprueft/raster-pages.pdf")
    file, _ = receipt(file)
    target = settings.CURATED_DIR / file.relative_path
    target.write_bytes(source_bytes)
    return file, source_bytes, target


def state(file):
    file.refresh_from_db()
    return (
        deepcopy(m.ArchiveFile.objects.filter(pk=file.pk).values().get()),
        list(m.ArchiveAssignment.objects.values()),
        list(m.ProposalPart.objects.values()),
        list(m.PageRegion.objects.values()),
        list(m.ContentConfirmation.objects.values()),
        list(m.ReviewInspection.objects.values()),
        list(m.AuditEvent.objects.values()),
    )


def test_white_raster_is_standalone_uncertain_readonly_with_actual_page_navigation(
    multipage_preview, client, monkeypatch
):
    file, source_bytes, target = multipage_preview
    rules = raster_review.build_rule_set()
    for page in range(3):
        add(file, data(file, rules, page, raster=raster(count=1) if page != 1 else raster(digest="f" * 64)), page=page)
    before = state(file)
    calls = []
    original = raster_review.selected_rows

    def selected(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(raster_review, "selected_rows", selected)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and len(calls) == 1
    assert [hint["number"] for hint in response.context["raster_hints"]] == [2]
    assert [group["pages"] for group in response.context["automatic_groups"]] == [(0,), (1,), (2,)]
    html = response.content.decode()
    assert "Möglicherweise leere Seite – unsicher" in html
    assert 'data-preview-page="2"' in html
    assert response.context["repeated_rasters"][0]["pages"] == [{"page": 0, "number": 1}, {"page": 2, "number": 3}]
    assert "Gleiches Raster – keine PDF- oder Musikidentität" in html
    assert "Unsicher – musikalisch prüfen" in html
    retained = client.get(reverse("archive_review_detail", args=[file.pk]), {"page": 3, "retain": 1})
    assert retained.context["initial_page"] == 3 and retained.context["retain_page"]
    assert retained.context["whole_page_content"]["page_numbers"].value() == "3"
    other = client.get(reverse("archive_review_detail", args=[file.pk]), {"page": 2, "retain": 1})
    assert other.context["initial_page"] == 2 and not other.context["retain_page"]
    assert not other.context["whole_page_content"]["page_numbers"].value()
    assert state(file) == before and target.read_bytes() == source_bytes
    client.logout()
    assert client.get(reverse("archive_review_detail", args=[file.pk])).status_code == 302


def test_equal_white_rasters_warn_without_omitting_any_page(multipage_preview, client):
    file, _, _ = multipage_preview
    rules = raster_review.build_rule_set()
    for page in (0, 1):
        add(file, data(file, rules, page), page=page)
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert [hint["number"] for hint in response.context["raster_hints"]] == [1, 2]
    assert response.context["repeated_rasters"][0]["pages"] == [{"page": 0, "number": 1}, {"page": 1, "number": 2}]
    assert [group["pages"] for group in response.context["automatic_groups"]] == [(0,), (1,)]
    assert state(file) == before


def test_region_proposals_use_current_whole_page_selection_without_writes(multipage_preview, client):
    from tests.test_region_observations import evidence

    file, source_bytes, target = multipage_preview
    rules = raster_review.build_rule_set()
    hints = evidence()
    add(file, data(file, rules, 0, raster=raster(count=1), **hints), page=0)
    add(file, data(file, rules, 1, display_box=[0, 0, 0.5, 1], **hints), page=1)
    add(file, data(file, rules, 2, sha256="b" * 64, **hints), page=2)
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["region_hints"] == [{"number": 1, "boxes": ((0, 0, 0.5, 1), (0.5, 0, 1, 1))}]
    html = response.content.decode()
    assert "Unbestätigte Regionsvorschläge" in html
    assert "Keine Teilung, Zuordnung oder Lesereihenfolge ist bestätigt" in html
    assert state(file) == before and target.read_bytes() == source_bytes


@pytest.mark.parametrize("text_source", ["ocr", "pdf"])
def test_white_text_conflict_retains_work_instrument_and_group(preview, client, monkeypatch, text_source):  # noqa: F811
    file, _, _ = preview
    rules, work, _, _, _ = _part_rules()
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using="default": rules)
    words = [word("March", 1)]
    layer = ""
    if text_source == "ocr":
        words.append({**word("Trombone 2", 2), "confidence": 0.001})
    else:
        layer = "Trombone 2"
    add(file, data(file, rules, words=words, text_layer=layer))
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["raster_hints"] == []
    assert [hint["number"] for hint in response.context["raster_conflicts"]] == [1]
    group = response.context["automatic_groups"][0]
    assert group["work_id"] == work and group["instrument_label"] == "Trombone 2"
    assert group["pages"] == (0,)
    assert "Widerspruch: weißes Raster mit OCR oder PDF-Text" in response.content.decode()
    assert state(file) == before


@pytest.mark.parametrize("bad_raster", [None, {}, raster(width=True), raster(count=1), raster(digest="bad")])
def test_malformed_or_nonwhite_raster_preserves_ordinary_observation(preview, client, monkeypatch, bad_raster):  # noqa: F811
    file, _, _ = preview
    rules, work, _, _, _ = _part_rules()
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using="default": rules)
    payload = data(file, rules, words=[word("March", 1), word("Trombone 2", 2)], raster=bad_raster)
    if bad_raster is None:
        payload.pop("raster")  # Legacy evidence still supplies musical observations.
    add(file, payload)
    before = state(file)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["raster_hints"] == response.context["raster_conflicts"] == []
    assert response.context["automatic_groups"][0]["work_id"] == work
    assert response.context["automatic_groups"][0]["instrument_label"] == "Trombone 2"
    assert state(file) == before


@pytest.mark.parametrize("difference", ["dimensions", "digest", "runtime", "profile"])
def test_repeat_requires_dimensions_digest_and_context(multipage_preview, client, difference):
    file, _, _ = multipage_preview
    rules = raster_review.build_rule_set()
    older = data(file, rules, raster=raster(count=1))
    newer = data(file, rules, 1, raster=raster(count=1))
    if difference == "dimensions":
        newer["raster"]["width"] = 20
    elif difference == "digest":
        newer["raster"]["pixel_sha256"] = "e" * 64
    else:
        newer[difference] = "other-runtime" if difference == "runtime" else {"version": "other"}
    add(file, older)
    add(file, newer, page=1)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert response.context["repeated_rasters"] == []
    assert response.context["raster_hints"] == []


def test_adapter_preserves_all_equal_white_pages_and_uncertainty(monkeypatch):
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}] * 2)
    )
    rules = RuleSet("rules")
    rows = [SimpleNamespace(page=page, evidence=data(file, rules, page)) for page in (1, 0)]
    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: _part_query(rows))
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    groups = compound_proposal_services.document_groups(file)
    assert [group.pages for group in groups] == [(0,), (1,)]
    assert all(group.uncertain and group.work_id is None and group.reasons == ("blank_page",) for group in groups)


def test_review_queue_and_source_pages_have_independent_navigation(multipage_preview, client):
    file, _, _ = multipage_preview
    detail = reverse("archive_review_detail", args=[file.pk])
    queue = reverse("archive_review_queue")
    response = client.get(detail, {"page": 2, "source_page": 1})
    assert response.context["initial_page"] == 1
    assert f'href="{queue}?page=2"' in response.content.decode()
    response = client.get(detail, {"page": 2, "source_page": 3})
    assert response.context["initial_page"] == 3
    assert f'href="{queue}?page=2"' in response.content.decode()
    response = client.get(detail, {"page": 3})
    assert response.context["initial_page"] == 3
    assert f'href="{queue}"' in response.content.decode()
    queue_response = client.get(queue)
    assert f'href="{detail}?page=1&amp;source_page=1"' in queue_response.content.decode()
