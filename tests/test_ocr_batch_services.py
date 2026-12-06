from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.http import Http404
from django.urls import reverse
from django.utils import timezone

from apps.archive import models as m
from apps.archive import ocr_batch_services as services
from apps.archive import ocr_runtime
from apps.archive import services as archive_services
from apps.jobs.models import Job
from tests.test_archive_workflow import confirm, draft, receipt
from tests.test_archive_workflow import reviewed_inputs as reviewed_fixture
from tests.test_preview import preview  # noqa: F401

reviewed_inputs = reviewed_fixture


@pytest.fixture(autouse=True)
def supported_ocr_runtime(monkeypatch):
    monkeypatch.setattr(ocr_runtime, "problem", lambda: None)


def test_explicit_batch_preserves_order_deduplicates_and_reports_unavailable(monkeypatch):
    first, missing, last = uuid4(), uuid4(), uuid4()
    calls = []
    jobs = {first: uuid4(), last: uuid4()}

    def request(identifier, *, using):
        calls.append((identifier, using))
        if identifier == missing:
            raise Http404
        return SimpleNamespace(pk=jobs[identifier])

    monkeypatch.setattr(services, "request", request)
    result = services.request_batch([first, missing, str(first), last], using="default")
    assert calls == [(first, "default"), (missing, "default"), (last, "default")]
    assert result.jobs == (jobs[first], jobs[last])
    assert result.unavailable == (missing,)


def test_batch_reports_jobs_already_queued_if_runtime_becomes_unavailable(monkeypatch):
    first, second, third, job_id = (uuid4() for _ in range(4))
    calls = []

    def request(identifier, *, using):
        calls.append(identifier)
        if identifier == second:
            raise ocr_runtime.Unavailable("OCR_EXECUTABLE_MISSING")
        return SimpleNamespace(pk=job_id)

    monkeypatch.setattr(services, "request", request)
    result = services.request_batch([first, second, third])
    assert calls == [first, second]
    assert result.jobs == (job_id,) and not result.unavailable
    assert result.runtime_error == "OCR_EXECUTABLE_MISSING"


@pytest.mark.parametrize("identifiers", [[], [uuid4()] * 101, "bad", [uuid4(), "bad"], [None], [True]])
def test_invalid_batch_has_no_partial_queue_effect(monkeypatch, identifiers):
    monkeypatch.setattr(services, "request", lambda *args, **kwargs: pytest.fail("Must validate before queueing"))
    with pytest.raises(ValidationError):
        services.request_batch(identifiers)


def test_unexpected_queue_failure_is_not_reported_as_success_or_source_unavailability(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic queue failure")

    monkeypatch.setattr(services, "request", fail)
    with pytest.raises(RuntimeError, match="Synthetic queue failure"):
        services.request_batch([uuid4()])


def test_batch_action_requires_auth_csrf_and_acknowledgement(preview, client):  # noqa: F811
    from django.test import Client

    from apps.archive import models as m
    from apps.jobs.models import Job

    file, data, target = preview
    url = reverse("archive_ocr_batch")
    payload = {"files": [str(file.pk), str(file.pk)], "explicit": "on"}
    assert client.get(url).status_code == 405
    guarded = Client(enforce_csrf_checks=True)
    assert guarded.post(url, payload).status_code == 403
    assert client.post(url, {"files": [str(file.pk)]}).status_code == 400
    assert not Job.objects.filter(kind="OCR").exists()
    response = client.post(url, payload)
    assert response.status_code == 200
    assert len(response.context["result"].jobs) == 1
    assert Job.objects.get(kind="OCR").payload == {"file_id": str(file.pk)}
    assert client.post(url, payload).context["result"].jobs == response.context["result"].jobs
    assert not m.ReviewInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert target.read_bytes() == data
    client.logout()
    assert client.post(url, payload).status_code == 302


def test_folder_ocr_reuses_exact_folder_jobs_without_approval(preview, client):  # noqa: F811
    from apps.archive import models as m
    from apps.jobs.models import Job

    file, data, target = preview
    folder = file.source_version.source_file.folder
    payload = {"folder": str(folder.pk), "explicit": "on"}
    url = reverse("archive_ocr_batch")
    response = client.post(url, payload)
    assert response.status_code == 200
    assert Job.objects.get(kind="OCR").payload == {"file_id": str(file.pk)}
    assert client.post(url, payload).context["result"].jobs == response.context["result"].jobs
    assert client.post(url, dict(payload, files=[str(file.pk)])).status_code == 400
    assert client.post(url, {"folder": str(uuid4()), "explicit": "on"}).status_code == 400
    assert not m.ReviewInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert target.read_bytes() == data


def test_oversize_folder_rejects_before_any_queue_effect(monkeypatch):
    class Query:
        def using(self, using):
            return self

        def filter(self, **kwargs):
            return self

        def exists(self):
            return True

        def order_by(self, *args):
            return self

        def values_list(self, *args, **kwargs):
            return self

        def __getitem__(self, limit):
            assert limit.stop == 101
            return [uuid4() for _ in range(101)]

    monkeypatch.setattr(services.m.SourceFolder, "objects", Query())
    monkeypatch.setattr(services.m.ArchiveFile, "objects", Query())
    monkeypatch.setattr(services, "request", lambda *args, **kwargs: pytest.fail("No truncated batch"))
    with pytest.raises(ValidationError, match="size"):
        services.request_folder(uuid4())


def published_copy(folder, version, data, target, number):
    """Real DB publication receipt plus synthetic bytes, not native publication proof."""
    new_version, created = archive_services.observe_version(
        folder.pk,
        f"{folder.relative_path}/scan-{number}.pdf",
        sha256=version.sha256,
        byte_size=len(data),
        mtime_ns=1000,
        pdf_state="VALID",
        page_info=version.page_info,
    )
    assert created
    file = archive_services.register_base(new_version.pk, f"_Ungeprueft/scan-{number}.pdf")
    file, _operation = receipt(file)
    path = target.parent / f"scan-{number}.pdf"
    path.write_bytes(data)
    return file, path


@pytest.mark.parametrize("scope", ["archive", "folder"])
def test_real_database_101_rejects_without_enqueue_and_100_is_deterministic(preview, scope, client):  # noqa: F811
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    file, data, target = preview
    version = file.source_version
    folder = version.source_file.folder
    copies = [published_copy(folder, version, data, target, number) for number in range(100)]
    identifiers = [file.pk, *(copy.pk for copy, _path in copies)]
    # Ties exercise the explicit pk ordering rather than insertion/database order.
    m.ArchiveFile.objects.filter(pk__in=identifiers).update(created_at=timezone.now())
    launch = services.request_archive if scope == "archive" else lambda: services.request_folder(folder.pk)
    with CaptureQueriesContext(connection) as queries, pytest.raises(ValidationError, match="size"):
        launch()
    assert any("LIMIT 101" in query["sql"] for query in queries)
    assert not any(query["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")) for query in queries)
    payload = {scope: "on" if scope == "archive" else str(folder.pk), "explicit": "on"}
    response = client.post(reverse("archive_ocr_batch"), payload)
    assert response.status_code == 400 and "Ordner für Ordner" in response.content.decode()
    assert not Job.objects.filter(kind="OCR").exists()
    m.ArchiveFile.objects.filter(pk=copies[-1][0].pk).update(publication_state="MISSING")
    expected = tuple(sorted(identifiers[:-1]))
    before = list(m.ArchiveFile.objects.order_by("pk").values())
    result = launch()
    assert len(result.jobs) == 100 and result.unavailable == ()
    assert tuple(Job.objects.get(pk=pk).payload["file_id"] for pk in result.jobs) == tuple(map(str, expected))
    assert launch() == result
    assert Job.objects.filter(kind="OCR").count() == 100
    assert list(m.ArchiveFile.objects.order_by("pk").values()) == before
    assert not m.ReviewInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert not m.ArchiveAssignment.objects.exists()
    assert target.read_bytes() == data
    assert all(path.read_bytes() == data for _copy, path in copies)


def test_archive_empty_rejects_before_batch_dispatch(db, monkeypatch):
    monkeypatch.setattr(services, "request_batch", lambda *a, **k: pytest.fail("Empty archive must not dispatch"))
    with pytest.raises(ValidationError, match="size"):
        services.request_archive()
    assert not Job.objects.exists()


def test_archive_selection_spans_folders_excludes_unavailable_and_derivatives(preview, client):  # noqa: F811
    file, data, target = preview
    other = m.SourceFolder.objects.create(relative_path="Synthetic-other")
    included, included_path = published_copy(other, file.source_version, data, target, "other")
    missing, missing_path = published_copy(other, file.source_version, data, target, "missing")
    m.ArchiveFile.objects.filter(pk=missing.pk).update(publication_state="MISSING")
    derivative = m.ArchiveFile.objects.create(
        source_version=file.source_version,
        root_kind="PROCESSED",
        relative_path="_Ungeprueft/derived.pdf",
        sha256="2" * 64,
        byte_size=512,
        kind="DERIVATIVE",
        derived_from=file,
        processing_profile="synthetic",
        processing_version="1",
    )
    receipt(derivative, kind="DERIVATIVE")
    response = client.post(reverse("archive_ocr_batch"), {"archive": "on", "explicit": "on"})
    assert response.status_code == 200 and len(response.context["result"].jobs) == 2
    assert {payload["file_id"] for payload in Job.objects.filter(kind="OCR").values_list("payload", flat=True)} == {
        str(file.pk),
        str(included.pk),
    }
    assert target.read_bytes() == included_path.read_bytes() == missing_path.read_bytes() == data


def test_archive_launch_preserves_confirmed_history_and_has_no_review_writes(
    reviewed_inputs,
    settings,
    tmp_path,
    client,
):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    _folder, _version, file, actor, _other, arrangement, parts = reviewed_inputs
    file = confirm(file, draft(file, actor, arrangement, parts[:1]), actor)
    from tests.pdf_fixtures import pdf

    data = pdf()
    settings.CURATED_DIR = tmp_path / "clean"
    target = settings.CURATED_DIR / file.relative_path
    target.parent.mkdir(parents=True)
    target.write_bytes(data)
    client.force_login(actor)
    models = (
        m.SourceFolder,
        m.SourceFile,
        m.SourceVersion,
        m.ArchiveFile,
        m.ArchiveProposal,
        m.ArchiveAssignment,
        m.ReviewInspection,
        m.ContentConfirmation,
        m.AuditEvent,
    )
    before = [list(model.objects.order_by("pk").values()) for model in models]
    with CaptureQueriesContext(connection) as queries:
        first = client.post(reverse("archive_ocr_batch"), {"archive": "on", "explicit": "on"})
        again = client.post(reverse("archive_ocr_batch"), {"archive": "on", "explicit": "on"})
    assert first.status_code == again.status_code == 200
    assert first.context["result"] == again.context["result"]
    assert Job.objects.filter(kind="OCR").get().payload == {"file_id": str(file.pk)}
    assert [list(model.objects.order_by("pk").values()) for model in models] == before
    writes = [
        query["sql"] for query in queries if query["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]
    assert writes and all('"jobs_' in sql for sql in writes)
    assert target.read_bytes() == data
    assert m.ArchiveFile.objects.usable().get().pk == file.pk


@pytest.mark.parametrize(
    "scopes",
    [
        {"archive": "on", "files": ["FILE"]},
        {"archive": "on", "folder": "FOLDER"},
        {"archive": "on", "folder": "FOLDER", "files": ["FILE"]},
        {"archive": "on", "files": ["FILE", ""]},
        {"folder": "FOLDER", "files": ["FILE", ""]},
    ],
)
def test_mixed_scopes_reject_before_queueing(preview, client, scopes):  # noqa: F811
    file, _data, _target = preview
    payload = dict(scopes)
    if "files" in payload:
        payload["files"] = [str(file.pk) if value == "FILE" else value for value in payload["files"]]
    if "folder" in payload:
        payload["folder"] = str(file.source_version.source_file.folder_id)
    assert client.post(reverse("archive_ocr_batch"), {**payload, "explicit": "on"}).status_code == 400
    assert not Job.objects.filter(kind="OCR").exists()


def test_archive_action_requires_auth_post_csrf_and_explicit_acknowledgement(preview, client, django_user_model):  # noqa: F811
    from django.test import Client

    file, _data, _target = preview
    url = reverse("archive_ocr_batch")
    payload = {"archive": "on", "explicit": "on"}
    assert client.get(url).status_code == 405
    assert client.post(url, {"archive": "on"}).status_code == 400
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(django_user_model.objects.create_user("synthetic-archive-csrf"))
    assert strict.post(url, payload).status_code == 403
    assert not Job.objects.filter(kind="OCR").exists()
    strict.get(reverse("archive_index"))
    token = strict.cookies["notenarchiv_csrftoken"].value
    response = strict.post(url, {**payload, "csrfmiddlewaretoken": token})
    assert response.status_code == 200
    assert Job.objects.get(kind="OCR").payload == {"file_id": str(file.pk)}
    client.logout()
    assert client.post(url, payload).status_code == 302
    assert Job.objects.filter(kind="OCR").count() == 1
