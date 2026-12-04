"""Manual page notes: exact publication closure, immutable history, no workflow edits."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.apps import apps
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import F
from django.http import Http404
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.archive import models as m
from apps.archive import page_classification_services as service
from apps.archive.raster_review import build_rule_set
from tests.test_preview import preview as preview_fixture
from tests.test_raster_review import add, data
from tests.test_raster_review import multipage_preview as multipage_fixture

preview = preview_fixture
multipage_preview = multipage_fixture


def actor(client):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(pk=client.session["_auth_user_id"])


def record(file, client, **changes):
    values = {
        "page": 0,
        "classification": "BLANK",
        "actor": actor(client),
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }
    return service.record_classification(file.pk, **(values | changes))


def state():
    """Every other archive/job row, including source, approvals, assignments and pins."""
    return {
        model._meta.label: list(model.objects.order_by("pk").values())
        for label in ("archive", "jobs")
        for model in apps.get_app_config(label).get_models()
        if model is not m.SourcePageClassification
    }


def post_values(file, **changes):
    return {
        "action": "page_classification",
        "page": 0,
        "classification": "BLANK",
        "explicit": "on",
        "expected_file_revision": file.revision,
        "source_version_id": str(file.source_version_id),
    } | changes


def test_manual_states_append_history_without_any_other_database_or_source_change(preview, client):
    file, source_bytes, target = preview
    before = state()
    rows = [record(file, client, classification=value) for value in ("BLANK", "CONTENT", "UNKNOWN")]
    # Deterministic timestamps avoid Windows clock ties and random UUID ordering.
    assert len({row.pk for row in rows}) == 3
    assert list(m.SourcePageClassification.objects.order_by("created_at", "pk")) == sorted(
        rows, key=lambda row: (row.created_at, row.pk)
    )
    for row in rows:
        assert row.actor_id == actor(client).pk and row.file_revision == file.revision
        assert row.source_sha256 == file.sha256 and row.source_page.page_index == 0
    page = file.source_version.pages.get()
    assert page.latest_classification.pk == max(rows, key=lambda row: (row.created_at, row.pk)).pk
    assert state() == before and target.read_bytes() == source_bytes


def test_confirmed_assignment_inspection_and_export_eligibility_unchanged(preview, client, settings):
    from apps.catalog import models as catalog
    from tests.test_archive_workflow import confirm, draft

    file, source_bytes, target = preview
    user = actor(client)
    work = catalog.Work.objects.create(title="Synthetic classified work")
    arrangement = catalog.Arrangement.objects.create(work=work)
    variant = catalog.InstrumentVariant.objects.create(name="Synthetic classified instrument")
    part = catalog.Part.objects.create(instrument=variant, code="1")
    file = confirm(file, draft(file, user, arrangement, [part]), user)
    target = settings.CURATED_DIR / file.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source_bytes)
    before = state()
    assert m.ArchiveFile.objects.usable().filter(pk=file.pk).exists()
    record(file, client)
    assert state() == before and target.read_bytes() == source_bytes
    assert m.ArchiveFile.objects.usable().filter(pk=file.pk).exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"page": True},
        {"page": False},
        {"page": -1},
        {"page": 500},
        {"page": 1},
        {"page": "0"},
        {"page": 0.0},
        {"classification": "AUTO"},
        {"classification": None},
        {"expected_file_revision": True},
        {"expected_file_revision": 0},
        {"expected_file_revision": 999},
        {"expected_file_revision": 10**18 + 1},
        {"source_version_id": uuid4()},
        {"actor": None},
        {"actor": AnonymousUser()},
    ],
)
def test_invalid_or_stale_requests_leave_no_orphans(preview, client, changes):
    file, _, _ = preview
    before = state()
    with pytest.raises(ValidationError):
        record(file, client, **changes)
    assert state() == before and not m.SourcePageClassification.objects.exists()


@pytest.mark.parametrize("failure", ["corrupt", "missing", "missing_page"])
def test_unavailable_bytes_or_recorded_page_rejected(preview, client, failure):
    file, _, target = preview
    if failure == "corrupt":
        target.write_bytes(b"Synthetic corrupt source")
    elif failure == "missing":
        target.unlink()
    else:
        # Synthetic malformed input: existing SourcePage convention allows bulk delete.
        m.SourcePage.objects.filter(source_version_id=file.source_version_id).delete()
    before = state()
    with pytest.raises((ValidationError, Http404, OSError, ValueError)):
        record(file, client)
    assert state() == before and not m.SourcePageClassification.objects.exists()


@pytest.mark.parametrize(
    "race",
    [
        "revision",
        "health",
        "review",
        "hash",
        "path",
        "receipt",
        "intent_result",
        "intent_payload",
        "intent_key",
        "operation_state",
        "intent_state",
        "source_current",
        "source_presence",
        "source_revision",
        "version_revision",
        "geometry",
        "file_version",
    ],
)
def test_closure_race_after_hash_read_rechecked_under_writer(preview, client, monkeypatch, race):
    file, _, _ = preview
    read = service.preview_bytes
    expected = []

    def changed(current):
        result = read(current)
        operation = current.publication_operation
        intent = operation.intent
        source = current.source_version.source_file
        if race in ("revision", "health", "review", "hash", "path", "file_version"):
            values = {
                "revision": {"revision": F("revision") + 1},
                "health": {"publication_state": "MISSING"},
                "review": {"review_state": "WITHDRAWN"},
                "hash": {"sha256": "0" * 64},
                "path": {"relative_path": "_Ungeprueft/other.pdf"},
                "file_version": {"source_version_id": None},
            }
            # A different valid version rather than an FK/NOT NULL failure.
            if race == "file_version":
                from apps.archive.services import observe_version

                version, _ = observe_version(
                    source.folder_id,
                    "Synthetic/other.pdf",
                    sha256="a" * 64,
                    byte_size=current.byte_size,
                    pdf_state="VALID",
                    page_info=current.source_version.page_info,
                )
                values[race] = {"source_version_id": version.pk}
            m.ArchiveFile.objects.filter(pk=file.pk).update(**values[race])
        elif race == "receipt":
            m.FileOperation.objects.filter(pk=operation.pk).update(expected_sha256="0" * 64)
        elif race == "operation_state":
            m.FileOperation.objects.filter(pk=operation.pk).update(state="PLANNED")
        elif race.startswith("intent_"):
            field = race.removeprefix("intent_")
            value = "PENDING" if field == "state" else "other" if field == "key" else {}
            type(intent).objects.filter(pk=intent.pk).update(**{field: value})
        elif race.startswith("source_"):
            values = {
                "source_current": {"current_version": None},
                "source_presence": {"presence": "CHANGED"},
                "source_revision": {"revision": F("revision") + 1},
            }
            m.SourceFile.objects.filter(pk=source.pk).update(**values[race])
        elif race == "version_revision":
            m.SourceVersion.objects.filter(pk=current.source_version_id).update(revision=F("revision") + 1)
        elif race == "geometry":
            m.SourcePage.objects.filter(source_version_id=current.source_version_id).update(rotation=90)
        expected.append(state())
        return result

    monkeypatch.setattr(service, "preview_bytes", changed)
    with pytest.raises((ValidationError, Http404)):
        record(file, client)
    assert state() == expected[0] and not m.SourcePageClassification.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_snapshot_outside_writer_noop_lock_first_and_only_state_write(preview, client, monkeypatch):
    file, _, _ = preview
    revision = file.revision
    original = service.preview_bytes
    statements = []

    def read(current):
        assert not connection.in_atomic_block
        return original(current)

    def observe(execute, sql, params, many, context):
        statements.append(sql)
        return execute(sql, params, many, context)

    monkeypatch.setattr(service, "preview_bytes", read)
    with connection.execute_wrapper(observe):
        record(file, client)
    begin = statements.index("BEGIN")
    assert statements[begin + 1].startswith('UPDATE "archive_archivefile"')
    assert '"revision" = "archive_archivefile"."revision"' in statements[begin + 1]
    writes = [sql for sql in statements if sql.startswith(("INSERT", "UPDATE", "DELETE"))]
    assert len(writes) == 2 and writes[1].startswith('INSERT INTO "archive_sourcepageclassification"')
    file.refresh_from_db()
    assert file.revision == revision


def test_model_and_durable_bulk_history_guards(preview, client):
    file, _, _ = preview
    row = record(file, client)
    row.classification = "CONTENT"
    with pytest.raises(ValidationError, match="append-only"):
        row.save()
    with pytest.raises(ValidationError, match="retained"):
        row.delete()
    for operation in (
        lambda: m.SourcePageClassification.objects.filter(pk=row.pk).update(classification="CONTENT"),
        lambda: m.SourcePageClassification.objects.filter(pk=row.pk).delete(),
    ):
        with pytest.raises(IntegrityError, match="immutable"), transaction.atomic():
            operation()
    with pytest.raises(ValidationError):
        m.SourcePageClassification.objects.create(
            source_page=row.source_page,
            actor=row.actor,
            classification="BLANK",
            file_revision=1,
            source_sha256="f" * 64,
        )
    assert m.SourcePageClassification.objects.get().classification == "BLANK"


def test_late_failure_rolls_back_append(preview, client, monkeypatch):
    file, _, _ = preview
    before = state()
    save = m.SourcePageClassification.save

    def fail(self, *args, **kwargs):
        save(self, *args, **kwargs)
        raise ValidationError("Synthetic late failure")

    monkeypatch.setattr(m.SourcePageClassification, "save", fail)
    with pytest.raises(ValidationError, match="late failure"):
        record(file, client)
    assert state() == before and not m.SourcePageClassification.objects.exists()


def test_get_renders_unchecked_manual_state_separate_from_uncertain_ocr(preview, client):
    file, _, _ = preview
    add(file, data(file, build_rule_set()))
    before = state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200 and "no-store" in response["Cache-Control"]
    choice = response.context["classification_forms"][0]
    assert choice["form"].initial["classification"] == "UNKNOWN" and choice["blank_hint"]
    body = response.content.decode()
    assert "Manuelle Seitenklassifikation – getrennt von OCR" in body
    assert "OCR/Raster: möglicherweise leer – unsicherer Hinweis" in body
    assert 'name="action" value="page_classification"' in body
    from html.parser import HTMLParser

    class Inputs(HTMLParser):
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "input" and attrs.get("id") == "page_class_0_explicit":
                assert "checked" not in attrs
                self.found = True

    parser = Inputs()
    parser.found = False
    parser.feed(body)
    assert parser.found and state() == before and not m.SourcePageClassification.objects.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"explicit": ""},
        {"page": "true"},
        {"page": -1},
        {"page": 500},
        {"classification": "INVALID"},
        {"source_version_id": str(uuid4())},
        {"expected_file_revision": 999},
    ],
)
def test_ui_invalid_no_ack_or_stale_never_writes(preview, client, changes):
    file, _, _ = preview
    before = state()
    response = client.post(reverse("archive_review_detail", args=[file.pk]), post_values(file, **changes))
    assert response.status_code == 302
    assert state() == before and not m.SourcePageClassification.objects.exists()


def test_ui_auth_csrf_success_and_methods(preview, client):
    file, _, _ = preview
    url = reverse("archive_review_detail", args=[file.pk])
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(actor(client))
    assert secure.post(url, post_values(file)).status_code == 403
    assert Client().post(url, post_values(file)).status_code == 302
    assert client.put(url).status_code == 405
    response = secure.get(url)
    import re

    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.content.decode()).group(1)
    before = state()
    response = secure.post(url, post_values(file), HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 302 and state() == before
    assert m.SourcePageClassification.objects.get().actor_id == actor(client).pk
    response = secure.get(url)
    assert response.context["classification_forms"][0]["latest"].classification == "BLANK"
    assert "Manuelle Klassifikationsgeschichte dieser Quellseite" in response.content.decode()


def test_history_bounded_per_page_not_globally_truncated(multipage_preview, client):
    file, _, _ = multipage_preview
    pages = list(file.source_version.pages.order_by("page_index"))
    user = actor(client)
    now = timezone.now()
    others = [record(file, client, page=page.page_index, classification="BLANK") for page in pages[1:]]
    rows = [
        m.SourcePageClassification(
            source_page=pages[0],
            actor=user,
            classification="CONTENT",
            file_revision=1,
            source_sha256=file.sha256,
        )
        for _ in range(2001)
    ]
    m.SourcePageClassification.objects.bulk_create(rows)
    # Bulk insert timestamps all precede this final state. History is immutable;
    # no synthetic UPDATE bypass of the durable guards is needed.
    latest = record(file, client, classification="UNKNOWN")
    assert latest.created_at >= now - timedelta(seconds=1)
    before = state()
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    choices = response.context["classification_forms"]
    assert choices[0]["latest"].pk == latest.pk and len(choices[0]["history"]) == 5
    for page, row in zip(pages[1:], others, strict=True):
        assert choices[page.page_index]["latest"].pk == row.pk
        assert len(choices[page.page_index]["history"]) == 1
    assert m.SourcePageClassification.objects.count() == 2004 and state() == before
