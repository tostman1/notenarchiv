from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.http import Http404
from django.urls import reverse

from apps.archive import ocr_batch_services as services
from tests.test_preview import preview  # noqa: F401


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
    payload = {"files": [str(file.pk)], "explicit": "on"}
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
