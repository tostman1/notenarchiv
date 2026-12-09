"""Synthetic capture-only regression; no filesystem access or musical approval."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.archive.models import IndexEntry, SourceFile
from apps.projects import models as m
from apps.projects import numbered_import_snapshots as service
from apps.projects.numbered_import import ScanNotReadyError
from apps.projects.numbered_import_models import validate_evidence_payload
from tests.test_numbered_import import ALT1, ALT1_01, _copy, _counts, _folder, _scan

pytestmark = pytest.mark.django_db


@pytest.fixture
def context():
    actor = get_user_model().objects.create_user(username="synthetic-capture")
    project = m.Project.objects.create(name="Synthetic capture")
    scan = _scan("default")
    folder = _folder("default", ALT1)
    entry = _copy("default", scan, folder, ALT1_01)
    return actor, project, scan, entry


def capture(context):
    actor, project, scan, _ = context
    return service.capture_proposal(project.pk, scan.pk, actor=actor, expected_revision=project.revision)


def test_capture_preserves_pins_without_project_or_archive_changes(context):
    actor, project, scan, entry = context
    before = _counts("default")
    proposal = capture(context)
    assert _counts("default") == before
    project.refresh_from_db()
    assert project.revision == 1
    assert not m.ProjectRevision.objects.exists()
    assert proposal.creator_id == actor.pk
    assert proposal.index_scan_id == scan.pk
    assert proposal.entry_count == 1
    row = proposal.evidence.get()
    assert row.index_entry_id == entry.pk
    assert row.pinned_source_version_id == entry.source_version_id
    assert row.pinned_source_file_id == entry.source_version.source_file_id
    assert row.payload["source_sha256"] == entry.sha256
    assert service.validate_current(proposal.pk) == (service.OK, None)


@pytest.mark.parametrize("problem", ["actor", "revision", "scan", "archived"])
def test_failed_capture_rolls_back_all_rows(context, problem):
    actor, project, scan, _ = context
    revision = 1
    if problem == "actor":
        actor.is_active = False
        actor.save()
    elif problem == "revision":
        revision = 2
    elif problem == "scan":
        scan.completed = False
        scan.save()
    else:
        project.status = "ARCHIVED"
        project.save()
    with pytest.raises((ValidationError, ScanNotReadyError)):
        service.capture_proposal(project.pk, scan.pk, actor=actor, expected_revision=revision)
    assert not m.NumberedImportProposal.objects.exists()
    assert not m.NumberedImportEvidence.objects.exists()
    project.refresh_from_db()
    assert project.revision == 1


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("source", service.CHANGED_SOURCE),
        ("inventory", service.CHANGED_INVENTORY),
        ("project", service.STALE_PROJECT_REVISION),
        ("scan", service.SCAN_NOT_READY),
        ("payload", service.CAPTURE_INVALID),
    ],
)
def test_staleness_is_reported_without_repairing_capture(context, change, reason):
    _, project, scan, entry = context
    proposal = capture(context)
    before = proposal.snapshot_sha256
    if change == "source":
        SourceFile.objects.filter(pk=entry.source_version.source_file_id).update(presence="CHANGED")
    elif change == "inventory":
        IndexEntry.objects.filter(pk=entry.pk).update(error_code="SYNTHETIC")
    elif change == "project":
        m.Project.objects.filter(pk=project.pk).update(revision=2)
    elif change == "scan":
        type(scan).objects.filter(pk=scan.pk).update(completed=False)
    else:
        row = proposal.evidence.get()
        payload = dict(row.payload, original_path="synthetic-tamper")
        type(row).objects.filter(pk=row.pk).update(payload=payload)
    assert service.validate_current(proposal.pk) == (reason, None)
    proposal.refresh_from_db()
    assert proposal.snapshot_sha256 == before
    assert proposal.evidence.count() == 1


def test_capture_and_evidence_are_append_only_and_protect_pins(context):
    proposal = capture(context)
    row = proposal.evidence.get()
    for record in (proposal, row):
        with pytest.raises(ValidationError):
            record.save()
        with pytest.raises(ValidationError):
            record.delete()
    with pytest.raises(ProtectedError):
        get_user_model().objects.filter(pk=proposal.creator_id).delete()
    with pytest.raises(ProtectedError):
        IndexEntry.objects.filter(pk=row.index_entry_id).delete()


def test_bulk_capture_validates_each_payload_and_rolls_back(context, monkeypatch):
    original = service.asdict

    def corrupt(reference):
        payload = original(reference)
        payload["issues"] = ["x" * 65]
        return payload

    monkeypatch.setattr(service, "asdict", corrupt)
    with pytest.raises(ValidationError):
        capture(context)
    assert not m.NumberedImportProposal.objects.exists()
    assert not m.NumberedImportEvidence.objects.exists()


def test_capture_batches_evidence_without_per_entry_queries(context, django_assert_max_num_queries):
    for number in range(2, 101):
        _copy("default", context[2], context[3].folder, f"{ALT1}/{number:03d}_Synthetic{number}.pdf")

    with django_assert_max_num_queries(40):
        proposal = capture(context)

    assert proposal.evidence.count() == 100
    assert service.validate_current(proposal.pk) == (service.OK, None)


def test_strict_payload_and_pin_validation(context):
    proposal = capture(context)
    row = proposal.evidence.get()
    for invalid in (
        dict(row.payload, unexpected=True),
        dict(row.payload, source_revision=True),
        dict(row.payload, issues=["x"] * 17),
    ):
        with pytest.raises(ValidationError):
            validate_evidence_payload(invalid)
    row.pk = None
    row._state.adding = True
    row.ordinal = 1
    row.pinned_source_version = None
    row.pinned_source_file = None
    with pytest.raises(ValidationError, match="Pinned source version"):
        row.full_clean()
