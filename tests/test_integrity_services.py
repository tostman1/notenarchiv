"""Synthetic full-byte checks, durable result fencing and read-only contracts."""

from types import SimpleNamespace

import pytest
from django.core.management import call_command

from apps.archive import integrity_services as service
from apps.archive import models as m
from apps.jobs.models import Job
from core.files import FileError
from tests.test_archive_workflow import receipt


@pytest.mark.parametrize("payload", [{}, {"folder": "../bad"}, {"folder": True}, {"folder": "", "extra": 1}, []])
def test_invalid_selection(payload):
    with pytest.raises(ValueError):
        service.validate_payload(payload)


def context(job, commit=None):
    return SimpleNamespace(
        job_id=job.pk,
        using="default",
        payload=job.payload,
        attempt_number=1,
        checkpoint=lambda *args: None,
        commit_metadata=commit or (lambda apply: apply()),
    )


def published(archive):
    _, _, file, data = archive
    file, _ = receipt(file)
    return file, data


def test_check_is_durable_idempotent_and_does_not_change_approvals(archive, monkeypatch):
    file, data = published(archive)
    before = (file.revision, file.review_state, file.current_proposal_id)
    calls = []

    def verify(*args, **kwargs):
        calls.append(kwargs["sha256"])
        kwargs["checkpoint"]()
        assert args[2].write(data) == len(data)

    monkeypatch.setattr(service.preview, "copy_snapshot", verify)
    job = service.request("Synthetic")
    assert service.request("Synthetic").pk == job.pk
    service.run(context(job))
    service.run(context(job))
    assert calls == [file.sha256]
    assert job.operations.get().result["state"] == "VERIFIED"
    file.refresh_from_db()
    assert before == (file.revision, file.review_state, file.current_proposal_id)
    assert not file.assignments.exists()


@pytest.mark.parametrize(
    "error,state",
    [
        (FileNotFoundError(), "MISSING"),
        (FileError("CONTENT_CHANGED"), "CHANGED"),
        (FileError("UNSAFE_PATH"), "UNSAFE_OR_UNREADABLE"),
    ],
)
def test_failed_bytes_are_reported_without_mutation(archive, monkeypatch, error, state):
    file, _ = published(archive)

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(service.preview, "copy_snapshot", fail)
    job = service.request()
    service.run(context(job))
    assert job.operations.get().result["state"] == state
    file.refresh_from_db()
    assert file.publication_state == "AVAILABLE"


def test_stale_metadata_and_lost_fence_are_not_verified(archive, monkeypatch):
    file, _ = published(archive)

    def changed(*args, **kwargs):
        m.ArchiveFile.objects.filter(pk=file.pk).update(revision=file.revision + 1)

    monkeypatch.setattr(service.preview, "copy_snapshot", changed)
    job = service.request()
    service.run(context(job))
    assert job.operations.get().result["state"] == "STALE"
    job.operations.all().delete()

    def lost(apply):
        raise RuntimeError("synthetic lost lease")

    with pytest.raises(RuntimeError):
        service.run(context(job, lost))
    assert not job.operations.exists()


def test_actual_stream_hashes_bytes_without_creating_files(tmp_path, settings):
    import hashlib

    settings.CURATED_DIR = tmp_path
    settings.PDF_MAX_BYTES = 104857600
    data = b"synthetic immutable bytes" * 100
    (tmp_path / "synthetic.pdf").write_bytes(data)
    file = SimpleNamespace(
        root_kind="CLEAN", relative_path="synthetic.pdf", byte_size=len(data), sha256=hashlib.sha256(data).hexdigest()
    )
    assert service._verify(file, lambda: None) == "VERIFIED"
    (tmp_path / "synthetic.pdf").write_bytes(b"x" * len(data))
    assert service._verify(file, lambda: None) == "CHANGED"
    assert list(tmp_path.iterdir()) == [tmp_path / "synthetic.pdf"]


def test_command_and_authenticated_ui(archive, client, django_user_model):
    published(archive)
    from django.urls import reverse

    url = reverse("archive_index_start")
    assert client.post(url, {"action": "integrity", "folder": ""}).status_code == 302
    user = django_user_model.objects.create_user("synthetic-integrity")
    client.force_login(user)
    response = client.post(url, {"action": "integrity", "folder": ""})
    assert response.status_code == 302
    job = Job.objects.get(kind="INTEGRITY_CHECK")
    assert str(job.pk) in response.url
    call_command("check_archive_integrity")
    assert Job.objects.filter(kind="INTEGRITY_CHECK").count() == 1


def test_csrf_and_aggregate_status_are_read_only(archive, django_user_model, monkeypatch):
    from django.test import Client
    from django.urls import reverse

    file, _ = published(archive)
    user = django_user_model.objects.create_user("synthetic-integrity-status")
    browser = Client(enforce_csrf_checks=True)
    browser.force_login(user)
    assert browser.post(reverse("archive_index_start"), {"action": "integrity"}).status_code == 403
    assert not Job.objects.filter(kind="INTEGRITY_CHECK").exists()
    monkeypatch.setattr(service, "_verify", lambda *args: "CHANGED")
    job = service.request()
    service.run(context(job))
    before = (m.ArchiveFile.objects.get(pk=file.pk).revision, job.operations.count())
    response = browser.get(reverse("job_detail", args=[job.pk]))
    assert response.status_code == 200
    assert response.context["integrity"] == {
        "verified": 0,
        "missing": 0,
        "changed": 1,
        "unreadable": 0,
        "stale": 0,
    }
    assert "Abweichende Bytes" in response.content.decode()
    assert before == (m.ArchiveFile.objects.get(pk=file.pk).revision, job.operations.count())


def test_exact_folder_selection_and_cancellation_preserve_completed_results(archive, monkeypatch):
    file, _ = published(archive)
    assert not service._files("Other", "default").exists()
    assert list(service._files("Synthetic", "default")) == [file]
    job = service.request("Synthetic")
    seen = []

    def cancelled(*args):
        seen.append(True)
        raise RuntimeError("synthetic cancellation")

    monkeypatch.setattr(service, "_verify", cancelled)
    with pytest.raises(RuntimeError, match="synthetic cancellation"):
        service.run(context(job))
    assert not job.operations.exists()
    monkeypatch.setattr(service, "_verify", lambda *args: "VERIFIED")
    service.run(context(job))
    service.run(context(job))
    assert job.operations.count() == 1
    assert seen == [True]


def test_resumed_revision_checks_summarize_latest_file_without_truncation(
    archive, client, django_user_model, monkeypatch
):
    from uuid import uuid4

    from django.urls import reverse

    from apps.jobs.models import OperationIntent

    file, _ = published(archive)
    monkeypatch.setattr(service, "MAX_FILES", 1)
    monkeypatch.setattr(service, "_verify", lambda *args: "VERIFIED")
    job = service.request()
    service.run(context(job))
    # A resumed attempt observes a changed metadata revision for the same file.
    m.ArchiveFile.objects.filter(pk=file.pk).update(revision=file.revision + 1)
    monkeypatch.setattr(service, "_verify", lambda *args: "CHANGED")
    resumed = context(job)
    resumed.attempt_number = 2
    service.run(resumed)
    assert job.operations.count() == 2
    assert list(service.latest_results(job))[0]["state"] == "CHANGED"
    # Additional historical receipts must not consume a file-selection slice.
    other = uuid4()
    OperationIntent.objects.create(
        job=job,
        key=f"integrity:{other}:1",
        attempt=2,
        state="APPLIED",
        payload={"file_id": str(other), "revision": 1},
        result={"state": "MISSING"},
    )
    user = django_user_model.objects.create_user("synthetic-integrity-resume")
    client.force_login(user)
    response = client.get(reverse("job_detail", args=[job.pk]))
    assert response.context["integrity"] == {"verified": 0, "missing": 1, "changed": 1, "unreadable": 0, "stale": 0}
    assert job.operations.count() == 3
