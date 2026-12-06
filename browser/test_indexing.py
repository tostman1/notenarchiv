"""Actual browser index submission/cancellation; Linux copy/STATUS end-to-end."""

import os
import subprocess
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connections

from apps.archive import models as m
from apps.archive import ocr_runtime
from apps.jobs.models import Job, WorkerLease
from apps.jobs.services.worker import run_worker
from tests.publication_scenario import synthetic_pdf
from tests.test_indexing import raw_snapshot


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("ocr_available", [True, False], ids=["ocr-available", "ocr-unavailable"])
def test_index_submission_status_and_review_queue_in_browser(settings, tmp_path, request, monkeypatch, ocr_available):
    # This browser exercises the optional queueing flag. The package smoke
    # exercises the real engine; a generic Linux runner may not have it.
    monkeypatch.setattr(ocr_runtime, "problem", lambda: None if ocr_available else "OCR_EXECUTABLE_MISSING")
    settings.DEBUG_MODE = False
    # Transactional browser tests flush seeded data between cases.
    WorkerLease.objects.get_or_create(pk=1)
    settings.STATIC_ROOT = tmp_path / "staticfiles"
    for setting, name in (
        ("SOURCE_DIR", "raw"),
        ("CURATED_DIR", "clean"),
        ("PROCESSED_DIR", "processed"),
        ("STATUS_DIR", "status"),
    ):
        path = tmp_path / name
        path.mkdir()
        setattr(settings, setting, path)
    selected = settings.SOURCE_DIR / "Synthetic selected"
    selected.mkdir()
    (selected / "unknown.pdf").write_bytes(synthetic_pdf())
    before = raw_snapshot(settings.SOURCE_DIR)
    call_command("collectstatic", interactive=False, verbosity=0)
    get_user_model().objects.create_user("index-browser", password="Synthetic-index-135")
    server = request.getfixturevalue("live_server")
    script = str(Path(__file__).with_name("indexing.cjs"))
    mode = "queue-ocr" if ocr_available else "queue-without-ocr"
    subprocess.run(["node", script, server.url, mode], check=True, timeout=60)
    assert Job.objects.filter(kind="INDEX_SCAN", status="CANCELLED").count() == 1
    scan = m.IndexScan.objects.select_related("job").get(job__status="QUEUED")
    assert scan.selected_path == "Synthetic selected"
    assert scan.job.payload.get("request_ocr", False) is ocr_available
    if os.name == "posix":
        lock = Path(connections["default"].settings_dict["NAME"]).parent / "worker.lock"
        run_worker(lock, once=True)
        job = Job.objects.get(status="SUCCEEDED", kind="INDEX_SCAN")
        assert job.index_scan.completed
        file = m.ArchiveFile.objects.get(kind="BASE")
        if ocr_available:
            ocr = Job.objects.get(kind="OCR")
            assert ocr.status == "QUEUED" and ocr.payload == {"file_id": str(file.pk)}
        else:
            assert not Job.objects.filter(kind="OCR").exists()
        assert file.review_state == "PENDING" and not file.assignments.exists()
        folder = m.SourceFolder.objects.get(relative_path="Synthetic selected")
        subprocess.run(["node", script, server.url, "complete", str(folder.pk)], check=True, timeout=60)
        assert (settings.STATUS_DIR / folder.relative_path / "INDEXSTATUS.json").exists()
        assert not m.ArchiveFile.objects.usable().exists() and m.ReviewInspection.objects.count() == 0
    assert raw_snapshot(settings.SOURCE_DIR) == before
