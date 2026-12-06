"""Explicit index-to-OCR scheduling is atomic and never a musical approval."""

from types import SimpleNamespace

import pytest
from django.db import transaction

from apps.archive import indexing, ocr_services
from apps.archive import models as m
from apps.archive.services import ArchiveConflict
from apps.jobs.models import Job


@pytest.fixture(autouse=True)
def supported_ocr_runtime(monkeypatch):
    monkeypatch.setattr(ocr_services.ocr_runtime, "problem", lambda: None)


@pytest.mark.django_db
def test_explicit_index_ocr_selection_is_durable_and_cannot_change_live_job():
    job = indexing.queue_index("selected", request_ocr=True)
    assert job.payload["request_ocr"] is True
    assert indexing.queue_index("selected", request_ocr=True).pk == job.pk
    with pytest.raises(ArchiveConflict):
        indexing.queue_index("selected")
    for invalid in (1, "on", None):
        with pytest.raises(ValueError):
            indexing.queue_index("other", request_ocr=invalid)
        with pytest.raises(ValueError):
            indexing.validate_payload({"scan_id": str(job.index_scan.pk), "request_ocr": invalid})
    assert indexing.validate_payload({"scan_id": str(job.index_scan.pk)}) == {"scan_id": str(job.index_scan.pk)}


def test_index_form_requires_explicit_ocr_value_and_cli_exposes_option():
    from django.core.management import call_command

    from apps.archive.index_forms import IndexSelection

    assert IndexSelection()["request_ocr"].value() is True
    form = IndexSelection({"folder": "", "confirm": "on"})
    assert form.is_valid() and form.cleaned_data["request_ocr"] is False
    form = IndexSelection({"folder": "", "confirm": "on", "request_ocr": "on"})
    assert form.is_valid() and form.cleaned_data["request_ocr"] is True
    # Help parsing does not enqueue jobs or access external files.
    with pytest.raises(SystemExit) as result:
        call_command("index_archive", "--help")
    assert result.value.code == 0


@pytest.mark.parametrize("runtime_disappears", [False, True])
def test_ocr_and_entry_checkpoint_roll_back_and_restart_is_idempotent(archive, monkeypatch, runtime_disappears):
    _, version, file, _ = archive
    job = indexing.queue_index(request_ocr=True)
    scan = job.index_scan
    entry = m.IndexEntry.objects.create(
        scan=scan,
        folder=version.source_file.folder,
        relative_path="synthetic.pdf",
        source_version=version,
        kind="FILE",
        fingerprint=[1, 2, 3, 4, 5],
    )
    # An entry's publication operation is the durable receipt of this scan's
    # work, including on restart after publication and before COPIED.
    operation = m.FileOperation.objects.create(
        archive_file=file,
        job=job,
        target_path=file.relative_path,
        expected_sha256=file.sha256,
        expected_size=file.byte_size,
    )
    m.IndexEntry.objects.filter(pk=entry.pk).update(operation=operation)
    monkeypatch.setattr(ocr_services, "preview_file", lambda *a, **k: file)
    before = (file.review_state, file.revision, file.current_proposal_id)

    def fenced(apply):
        with transaction.atomic():
            apply()
            raise RuntimeError("synthetic lost lease")

    context = SimpleNamespace(using="default", job_id=job.pk, payload=job.payload, commit_metadata=fenced)
    with pytest.raises(RuntimeError, match="lost lease"):
        indexing._finish_entry(context, entry)
    assert not Job.objects.filter(kind="OCR").exists()
    entry.refresh_from_db()
    assert entry.state == "PENDING"
    if runtime_disappears:
        monkeypatch.setattr(ocr_services.ocr_runtime, "problem", lambda: "OCR_EXECUTABLE_MISSING")
    context.commit_metadata = lambda apply: apply()
    indexing._finish_entry(context, entry)
    indexing._finish_entry(context, entry)
    assert Job.objects.filter(kind="OCR").count() == (0 if runtime_disappears else 1)
    scan.refresh_from_db()
    assert scan.error_code == ("OCR_EXECUTABLE_MISSING" if runtime_disappears else "")
    entry.refresh_from_db()
    assert entry.state == "COPIED"
    file.refresh_from_db()
    assert (file.review_state, file.revision, file.current_proposal_id) == before


def test_unchanged_publication_does_not_request_ocr(archive):
    _, version, _, _ = archive
    job = indexing.queue_index(request_ocr=True)
    entry = m.IndexEntry.objects.create(
        scan=job.index_scan,
        folder=version.source_file.folder,
        relative_path="synthetic.pdf",
        source_version=version,
        kind="FILE",
        fingerprint=[1, 2, 3, 4, 5],
    )
    context = SimpleNamespace(
        using="default", job_id=job.pk, payload=job.payload, commit_metadata=lambda apply: apply()
    )
    indexing._finish_entry(context, entry)
    assert not Job.objects.filter(kind="OCR").exists()
