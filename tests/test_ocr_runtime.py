"""Unavailable OCR is actionable without rewriting history or bypassing review."""

import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from django.urls import reverse

from apps.archive import ocr_runtime, ocr_services
from apps.jobs.models import Job
from apps.jobs.services import queue
from apps.jobs.services.worker import run_worker
from core.ocr import OcrError
from tests.test_preview import preview  # noqa: F401


def test_packaged_prerequisites_are_distinguished(monkeypatch, tmp_path, settings):
    settings.OCR_LANGUAGES = "deu+eng"
    platform = SimpleNamespace(name="nt", access=os.access, R_OK=os.R_OK, X_OK=os.X_OK)
    monkeypatch.setattr(ocr_runtime, "os", platform)
    executable = tmp_path / "tesseract"
    manifest = tmp_path / "installed"
    monkeypatch.setattr(ocr_runtime, "EXECUTABLE", executable)
    monkeypatch.setattr(ocr_runtime, "LANGUAGE_DATA", tmp_path)
    monkeypatch.setattr(ocr_runtime, "MANIFEST", manifest)
    assert ocr_runtime.problem() == "OCR_PLATFORM_UNSUPPORTED"
    platform.name = "posix"
    assert ocr_runtime.problem() == "OCR_EXECUTABLE_MISSING"
    executable.touch(mode=0o700)
    (tmp_path / "deu.traineddata").touch()
    assert ocr_runtime.problem() == "OCR_LANGUAGE_DATA_MISSING"
    (tmp_path / "eng.traineddata").touch()
    assert ocr_runtime.problem() == "OCR_RUNTIME_UNAVAILABLE"
    manifest.touch()
    assert ocr_runtime.problem() is None
    settings.OCR_LANGUAGES = "../outside"
    monkeypatch.setattr(ocr_runtime, "_readable", lambda *args: pytest.fail("Invalid profile must not probe paths"))
    assert ocr_runtime.problem() == "OCR_PROFILE_INVALID"


def test_unavailable_runtime_preserves_indexing_and_blocks_ocr(preview, client, monkeypatch):  # noqa: F811
    file, data, path = preview
    before = set(Job.objects.values_list("pk", flat=True))
    monkeypatch.setattr(ocr_runtime, "problem", lambda: "OCR_EXECUTABLE_MISSING")
    overview = client.get(reverse("archive_index"))
    assert overview.context["form"]["request_ocr"].field.widget.attrs["disabled"]
    assert overview.context["form"]["request_ocr"].value() is False
    details = reverse("archive_review_detail", kwargs={"file_id": file.pk})
    assert "Tesseract" in client.get(details).content.decode()
    response = client.post(details, {"action": "ocr"}, follow=True)
    assert "Tesseract" in response.content.decode()
    response = client.post(reverse("archive_ocr_batch"), {"files": [file.pk], "explicit": "on"})
    assert response.status_code == 409 and "Tesseract" in response.content.decode()
    index = reverse("archive_index_start")
    response = client.post(index, {"confirm": "on", "request_ocr": "on"})
    assert response.status_code == 400 and "Tesseract" in response.content.decode()
    assert set(Job.objects.values_list("pk", flat=True)) == before
    assert client.post(index, {"confirm": "on"}).status_code == 302
    assert Job.objects.exclude(pk__in=before).get().kind == Job.Kind.INDEX_SCAN
    assert path.read_bytes() == data


@pytest.mark.parametrize(
    ("failure", "code", "text"),
    [
        ("RUNTIME_UNAVAILABLE", "OCR_EXECUTABLE_MISSING", "Tesseract"),
        ("TIMEOUT", "OCR_TIMEOUT", "Zeitlimit"),
        ("PROCESS_FAILED", "OCR_PROCESSING_FAILED", "Texterkennung"),
    ],
)
def test_worker_persists_safe_reason(preview, client, tmp_path, monkeypatch, failure, code, text):  # noqa: F811
    file, _, _ = preview
    monkeypatch.setattr(ocr_runtime, "problem", lambda: "OCR_EXECUTABLE_MISSING")

    # The worker lifecycle test injects an OCR engine; there is no installed
    # native runtime involved, even when running this test on Windows.
    paths = (ocr_runtime.EXECUTABLE, ocr_runtime.LANGUAGE_DATA, ocr_runtime.MANIFEST)
    monkeypatch.setattr(ocr_runtime, "active_runtime", lambda **kwargs: nullcontext(paths))

    def engine(*args, **kwargs):
        raise OcrError(failure)

    monkeypatch.setattr(ocr_services, "Engine", engine)
    job = queue.enqueue(Job.Kind.OCR, {"file_id": str(file.pk)})
    run_worker(tmp_path / "worker.lock", once=True)
    job.refresh_from_db()
    assert (job.status, job.progress, job.error_code) == (Job.Status.FAILED, 0, code)
    assert job.history.get().error_code == code
    details = reverse("job_detail", kwargs={"job_id": job.pk})
    assert text in client.get(details).content.decode()
    Job.objects.filter(pk=job.pk).update(error_code="HANDLER_FAILED")
    assert "Aktuelle OCR-Voraussetzungen" in client.get(details).content.decode()
    job.refresh_from_db()
    assert job.error_code == "HANDLER_FAILED"
    assert job.history.get().error_code == code


@pytest.mark.parametrize(
    ("unavailable", "code"),
    [("input", "OCR_INPUT_UNAVAILABLE"), ("scratch", "OCR_SCRATCH_UNAVAILABLE")],
)
def test_worker_preserves_publication_when_prerequisites_are_lost(preview, tmp_path, unavailable, code):  # noqa: F811
    file, _data, path = preview
    if unavailable == "input":
        path.write_bytes(b"synthetic mismatched bytes")
    else:
        (tmp_path / "ocr-scratch").touch()
    before = path.read_bytes()
    job = queue.enqueue(Job.Kind.OCR, {"file_id": str(file.pk)})
    run_worker(tmp_path / "worker.lock", once=True)
    job.refresh_from_db()
    file.refresh_from_db()
    assert (job.status, job.progress, job.error_code) == (Job.Status.FAILED, 0, code)
    assert path.read_bytes() == before
    assert file.publication_state == "AVAILABLE" and file.source_version.sha256 == file.sha256
