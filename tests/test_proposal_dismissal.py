"""Exact-set dismissal: real SQLite history, security, races and unchanged originals."""

from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import F
from django.http import Http404
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.archive import group_proposal_services as groups
from apps.archive import models as m
from apps.archive import proposal_dismissal_services as service
from apps.archive import region_proposal_services as regions
from apps.archive import whole_page_sequence_services as whole
from apps.archive.raster_review import selected_rows
from apps.catalog import models as catalog
from tests.test_group_proposal_application import group_input  # noqa: F401
from tests.test_raster_review import add
from tests.test_region_observations import evidence
from tests.test_region_preview import region_preview  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def proposals(group_input):  # noqa: F811
    file, edition, rows, target = group_input
    for row in rows:
        payload = deepcopy(row.evidence)
        payload["profile"] = evidence()["profile"]
        if row.page == 0:
            payload["region_proposals"] = evidence()["region_proposals"]
        newer(file, row, payload)
    assert any(value for _, value in groups.group_choices(file, selected_rows(file)))
    assert list(regions.region_choices(file, selected_rows(file)))
    return file, edition, target


def newer(file, row, payload):
    item = add(file, payload, page=row.page)
    m.OcrPageEvidence.objects.filter(pk=item.pk).update(created_at=row.created_at + timedelta(seconds=1))
    return item


def actor(client):
    return get_user_model().objects.get(pk=client.session["_auth_user_id"])


def values(file, client):
    return {
        "fingerprint": service.proposal_set(file),
        "actor": actor(client),
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }


def state():
    return {
        model._meta.label: list(model.objects.order_by("pk").values())
        for label in ("archive", "jobs")
        for model in apps.get_app_config(label).get_models()
        if model is not m.AutomaticProposalDismissal
    }


def apply_values(file, edition):
    return {
        "fingerprint": next(value for _, value in groups.group_choices(file, selected_rows(file)) if value),
        "edition_id": edition.pk,
        "expected_edition_number": edition.revisions.count(),
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }


def region_values(file):
    page, _, fingerprint = next(regions.region_choices(file, selected_rows(file)))
    return {
        "page": page,
        "fingerprint": fingerprint,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("attempt", [1, 2])
def test_transactional_dismissal_preserves_guard_and_allows_disposable_teardown(proposals, client, attempt):
    """Each real commit remains protected; teardown flush must permit the next case."""
    file, _, _ = proposals
    assert m.AutomaticProposalDismissal.objects.count() == 0
    record = service.dismiss_proposals(file.pk, **values(file, client))
    assert record.pk is not None
    assert m.AutomaticProposalDismissal.objects.count() == 1
    with pytest.raises(IntegrityError), transaction.atomic():
        m.AutomaticProposalDismissal.objects.filter(pk=record.pk).delete()
    assert m.AutomaticProposalDismissal.objects.filter(pk=record.pk).exists()


def test_exact_rejection_retains_existing_regions_sequences_notes_and_source(proposals, client):
    file, edition, target = proposals
    # Already materialized interpretations are not removed by rejection.
    regions.apply_regions(file.pk, **region_values(file))
    groups.apply_group(file.pk, **apply_values(file, edition))
    from apps.archive.page_classification_services import record_classification

    record_classification(
        file.pk,
        page=0,
        classification="BLANK",
        actor=actor(client),
        expected_file_revision=file.revision,
        source_version_id=file.source_version_id,
    )
    request = values(file, client)
    before, content = state(), target.read_bytes()
    row = service.dismiss_proposals(file.pk, **request)
    assert service.dismiss_proposals(file.pk, **request).pk == row.pk
    assert row.actor_id == actor(client).pk and row.source_version_id == file.source_version_id
    assert row.file_revision == file.revision and row.source_sha256 == file.sha256
    assert row.created_at and row.fingerprint == request["fingerprint"]
    assert m.AutomaticProposalDismissal.objects.count() == 1
    assert service.current_dismissal(file).pk == row.pk
    with pytest.raises(ValidationError):
        groups.apply_group(file.pk, **apply_values(file, edition))
    with pytest.raises(ValidationError):
        regions.apply_regions(file.pk, **region_values(file))
    assert state() == before and target.read_bytes() == content
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.context["proposal_dismissal"].pk == row.pk
    assert not response.context["proposal_dismissal_form"]
    assert not response.context["region_application_choices"]
    assert all("content_form" not in group for group in response.context["automatic_groups"])
    assert not any(q["sql"].lstrip().split()[0] in {"INSERT", "UPDATE", "DELETE"} for q in queries)
    assert state() == before
    # The independent manual intact-page workflow remains available.
    whole.propose_whole_page_sequence(
        file.pk,
        edition_id=edition.pk,
        expected_edition_number=1,
        expected_file_revision=file.revision,
        source_version_id=file.source_version_id,
        page_indices=[0, 1, 2],
    )
    assert edition.revisions.count() == 2


def test_auth_csrf_and_unchecked_acknowledgement(proposals, client):
    file, _, _ = proposals
    url = reverse("archive_review_detail", args=[file.pk])
    payload = values(file, client)
    payload.pop("actor")
    payload.update(action="dismiss_automatic_proposals", explicit="on")
    strict = Client(enforce_csrf_checks=True)
    assert Client().post(url, payload).status_code == 302
    assert strict.post(url, payload).status_code == 403
    strict.force_login(actor(client))
    assert strict.post(url, payload).status_code == 403
    response = strict.get(url)
    assert response.context["proposal_dismissal_form"].fields["explicit"].initial is False
    payload["csrfmiddlewaretoken"] = strict.cookies[settings.CSRF_COOKIE_NAME].value
    assert strict.post(url, {key: value for key, value in payload.items() if key != "explicit"}).status_code == 302
    assert not m.AutomaticProposalDismissal.objects.exists()
    assert strict.post(url, payload).status_code == 302
    assert strict.post(url, payload).status_code == 302
    assert m.AutomaticProposalDismissal.objects.count() == 1


@pytest.mark.parametrize("change", ["new_ocr", "runtime", "profile", "evidence", "rules", "source", "file"])
def test_changed_evidence_revives_not_old_rejection(proposals, client, change):
    file, _, _ = proposals
    request = values(file, client)
    old = service.dismiss_proposals(file.pk, **request)
    selected = selected_rows(file)
    row = selected[0].evidence_row
    if change in ("new_ocr", "runtime", "profile", "evidence"):
        for selected_row in selected:
            row = selected_row.evidence_row
            payload = deepcopy(row.evidence)
            if change == "runtime":
                payload["runtime"] = "new-synthetic-runtime"
            elif change == "profile":
                payload["profile"]["configuration"] = "new-synthetic-profile"
            elif change == "evidence":
                payload["text_layer"] = "Changed synthetic observation"
            newer(file, row, payload)
    elif change == "rules":
        catalog.Work.objects.create(title="New synthetic rules")
        from apps.archive.raster_review import build_rule_set

        for selected_row in selected:
            row = selected_row.evidence_row
            payload = deepcopy(row.evidence)
            payload["rules"] = build_rule_set().version
            newer(file, row, payload)
    elif change == "source":
        m.SourceVersion.objects.filter(pk=file.source_version_id).update(revision=F("revision") + 1)
    else:
        m.ArchiveFile.objects.filter(pk=file.pk).update(revision=F("revision") + 1)
    file = service.preview_file(file.pk)
    assert service.proposal_set(file) and service.proposal_set(file) != old.fingerprint
    assert service.current_dismissal(file) is None
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.context["proposal_dismissal_form"]
    before = state()
    with pytest.raises(ValidationError):
        service.dismiss_proposals(file.pk, **request)
    assert state() == before and m.AutomaticProposalDismissal.objects.count() == 1
    new = service.dismiss_proposals(file.pk, **values(file, client))
    assert new.pk != old.pk and m.AutomaticProposalDismissal.objects.count() == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"fingerprint": ""},
        {"fingerprint": "dismissal1-" + "0" * 64},
        {"source_version_id": uuid4()},
        {"expected_file_revision": True},
        {"expected_file_revision": 999},
        {"actor": AnonymousUser()},
        {"actor": None},
    ],
)
def test_invalid_stale_or_unauthenticated_no_writes(proposals, client, changes):
    file, _, _ = proposals
    before = state()
    with pytest.raises(ValidationError):
        service.dismiss_proposals(file.pk, **(values(file, client) | changes))
    assert not m.AutomaticProposalDismissal.objects.exists() and state() == before


@pytest.mark.parametrize("race", ["ocr", "rules", "source_current", "receipt", "file", "geometry"])
def test_after_byte_snapshot_race_rechecked_under_writer(proposals, client, monkeypatch, race):
    file, _, _ = proposals
    request = values(file, client)
    read = service.preview_bytes
    depth = len(connection.atomic_blocks)

    def changed(current):
        assert len(connection.atomic_blocks) == depth
        result = read(current)
        if race == "ocr":
            row = selected_rows(file)[0].evidence_row
            newer(file, row, row.evidence)
        elif race == "rules":
            catalog.Work.objects.create(title="Synthetic changed rules")
        elif race == "source_current":
            m.SourceFile.objects.filter(pk=file.source_version.source_file_id).update(current_version=None)
        elif race == "receipt":
            m.FileOperation.objects.filter(pk=file.publication_operation_id).update(expected_sha256="f" * 64)
        elif race == "file":
            m.ArchiveFile.objects.filter(pk=file.pk).update(revision=F("revision") + 1)
        else:
            m.SourcePage.objects.filter(source_version_id=file.source_version_id, page_index=0).update(rotation=90)
        return result

    monkeypatch.setattr(service, "preview_bytes", changed)
    with CaptureQueriesContext(connection) as queries, pytest.raises((ValidationError, Http404)):
        service.dismiss_proposals(file.pk, **request)
    assert any('UPDATE "archive_archivefile"' in q["sql"] for q in queries)
    assert not m.AutomaticProposalDismissal.objects.exists()


@pytest.mark.parametrize("kind", ["group", "region"])
def test_dismissal_arriving_during_apply_blocks_writer_recheck(proposals, client, monkeypatch, kind):
    file, edition, _ = proposals
    request = apply_values(file, edition) if kind == "group" else region_values(file)
    module = whole if kind == "group" else regions
    read = module.preview_bytes

    def reject_then_return(current):
        result = read(current)
        service.dismiss_proposals(file.pk, **values(file, client))
        return result

    before = state()
    monkeypatch.setattr(module, "preview_bytes", reject_then_return)
    with pytest.raises(ValidationError):
        (groups.apply_group if kind == "group" else regions.apply_regions)(file.pk, **request)
    assert state() == before and m.AutomaticProposalDismissal.objects.count() == 1


def test_sqlite_and_model_history_guards_and_migration_state(proposals, client):
    file, _, _ = proposals
    row = service.dismiss_proposals(file.pk, **values(file, client))
    with pytest.raises(ValidationError):
        row.save()
    with pytest.raises(ValidationError):
        row.delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        m.AutomaticProposalDismissal.objects.filter(pk=row.pk).update(fingerprint="dismissal1-" + "0" * 64)
    with pytest.raises(IntegrityError), transaction.atomic():
        m.AutomaticProposalDismissal.objects.filter(pk=row.pk).delete()
    call_command("makemigrations", "archive", check=True, dry_run=True, verbosity=0)


@pytest.mark.parametrize("failure", ["corrupt_bytes", "missing_bytes", "late_insert"])
def test_unavailable_bytes_or_late_failure_leave_no_dismissal(proposals, client, monkeypatch, failure):
    file, _, target = proposals
    request = values(file, client)
    before = state()
    if failure == "corrupt_bytes":
        target.write_bytes(b"Changed synthetic source")
    elif failure == "missing_bytes":
        target.unlink()
    else:
        original = m.AutomaticProposalDismissal.save

        def save_then_fail(self, *args, **kwargs):
            original(self, *args, **kwargs)
            raise ValidationError("Synthetic late dismissal failure")

        monkeypatch.setattr(m.AutomaticProposalDismissal, "save", save_then_fail)
    with pytest.raises((ValidationError, Http404, ValueError, OSError)):
        service.dismiss_proposals(file.pk, **request)
    assert state() == before and not m.AutomaticProposalDismissal.objects.exists()


def test_only_excluded_page_new_ocr_revives_current_choices(proposals, client):
    file, edition, _ = proposals
    old = service.dismiss_proposals(file.pk, **values(file, client))
    row = selected_rows(file)[0].evidence_row
    payload = deepcopy(row.evidence)
    payload.pop("region_proposals")
    newer(file, row, payload)
    assert service.proposal_set(file) != old.fingerprint
    assert service.current_dismissal(file) is None
    groups.apply_group(file.pk, **apply_values(file, edition))
    assert edition.revisions.count() == 1


def test_no_eligible_choices_cannot_be_dismissed(proposals, client):
    file, _, _ = proposals
    request = values(file, client)
    catalog.Work.objects.all().update(active=False)
    assert service.proposal_set(file) is None
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.context["proposal_dismissal_form"] is None
    with pytest.raises(ValidationError):
        service.dismiss_proposals(file.pk, **request)
    assert not m.AutomaticProposalDismissal.objects.exists()
