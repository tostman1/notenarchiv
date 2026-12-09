"""Synthetic exactly-once confirmation, failure atomicity and history."""

from uuid import UUID, uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.archive.models import IndexEntry, SourceFile
from apps.catalog.models import Arrangement, Work
from apps.catalog.services import save_record
from apps.projects import models as m
from apps.projects.numbered_import_confirmation import confirm_import
from apps.projects.numbered_import_decision_validation import validate_decision
from tests.test_numbered_import import _copy
from tests.test_numbered_import_decisions_service import decide
from tests.test_numbered_import_snapshots import capture, context  # noqa: F401

pytestmark = pytest.mark.django_db


def request_args(ctx, proposal, decision):
    return dict(
        project_id=ctx[1].pk,
        proposal_id=proposal.pk,
        decision_id=decision.pk,
        actor=ctx[0],
        expected_revision=1,
        token=uuid4(),
        decision_digest=decision.digest,
    )


def test_exactly_once_receipt_and_history(context):  # noqa: F811
    _copy("default", context[2], context[3].folder, "Stimmen/Altsax-1/03_Second.pdf")
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    proposal = capture(context)
    decision = decide(context, proposal, decisions={1: str(arrangement.pk), 2: None, 3: None})
    args = request_args(context, proposal, decision)
    receipt = confirm_import(**args)
    context[1].refresh_from_db()
    assert context[1].revision == 2
    rows = list(context[1].positions.order_by("order"))
    assert [row.order for row in rows] == [1, 2, 3]
    assert [row.arrangement_id for row in rows] == [arrangement.pk, None, None]
    assert receipt.position_ids == [str(row.pk) for row in rows]
    assert m.PositionChange.objects.count() == 3
    assert set(m.PositionChange.objects.values_list("project_revision", flat=True)) == {2}
    assert m.ProjectRevision.objects.get().event == "NUMBERED_IMPORT_CONFIRMED"
    assert confirm_import(**args).pk == receipt.pk
    # Even subsequent edits / archive drift cannot replay the successful request.
    m.Project.objects.filter(pk=context[1].pk).update(revision=8, status="ARCHIVED")
    SourceFile.objects.filter(pk=context[3].source_version.source_file_id).update(revision=8)
    assert confirm_import(**args).pk == receipt.pk
    assert m.NumberedImportReceipt.objects.count() == 1
    assert m.ProjectRevision.objects.count() == 1
    assert m.PositionChange.objects.count() == 3
    with pytest.raises(ValidationError):
        receipt.save()
    with pytest.raises(ValidationError):
        receipt.delete()
    with pytest.raises(ProtectedError):
        m.NumberedImportDecision.objects.filter(pk=decision.pk).delete()
    with pytest.raises(ProtectedError):
        m.ProjectRevision.objects.all().delete()


@pytest.mark.parametrize(
    "field", ["token", "decision_id", "proposal_id", "expected_revision", "decision_digest", "project_id"]
)
def test_mismatched_retry_fails_closed(context, field):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)
    args = request_args(context, proposal, decision)
    confirm_import(**args)
    args[field] = 2 if field == "expected_revision" else "f" * 64 if field == "decision_digest" else uuid4()
    with pytest.raises(ValidationError):
        confirm_import(**args)
    assert m.NumberedImportReceipt.objects.count() == 1
    assert m.ProjectPosition.objects.count() == 1
    assert m.ProjectRevision.objects.count() == 1


@pytest.mark.parametrize(
    "problem",
    [
        "revision",
        "archived",
        "populated",
        "removed",
        "digest",
        "source",
        "inventory",
        "scan",
        "catalog",
        "work",
        "slots",
        "actor",
    ],
)
def test_failure_rolls_back_without_history_or_receipt(context, problem):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    args = request_args(context, proposal, decision)
    if problem == "revision":
        m.Project.objects.filter(pk=context[1].pk).update(revision=2)
    elif problem == "archived":
        m.Project.objects.filter(pk=context[1].pk).update(status="ARCHIVED")
    elif problem in {"populated", "removed"}:
        m.ProjectPosition.objects.create(
            project=context[1], order=1 if problem == "populated" else None, active=problem == "populated"
        )
    elif problem == "digest":
        m.NumberedImportDecision.objects.filter(pk=decision.pk).update(digest="f" * 64)
        args["decision_digest"] = "f" * 64
    elif problem == "source":
        SourceFile.objects.filter(pk=context[3].source_version.source_file_id).update(revision=2)
    elif problem == "inventory":
        IndexEntry.objects.filter(pk=context[3].pk).update(error_code="CHANGED")
    elif problem == "scan":
        context[2].completed = False
        context[2].save()
    elif problem == "catalog":
        Arrangement.objects.filter(pk=arrangement.pk).update(active=False)
    elif problem == "work":
        Work.objects.filter(pk=arrangement.work_id).update(active=False)
    elif problem == "slots":
        m.NumberedImportDecisionSlot.objects.filter(decision=decision).update(source_number=2)
    else:
        context[0].is_active = False
        context[0].save()
    before_revision = m.Project.objects.get(pk=context[1].pk).revision
    before_positions = m.ProjectPosition.objects.count()
    with pytest.raises(ValidationError):
        confirm_import(**args)
    assert not m.NumberedImportReceipt.objects.exists()
    assert not m.ProjectRevision.objects.exists()
    assert not m.PositionChange.objects.exists()
    assert m.ProjectPosition.objects.count() == before_positions
    assert m.Project.objects.get(pk=context[1].pk).revision == before_revision
    assert proposal.evidence.count() == 1


def test_receipt_failure_rolls_back_every_mutation(context, monkeypatch):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)

    def fail(*args, **kwargs):
        raise ValidationError("Synthetic receipt persistence failure")

    monkeypatch.setattr(m.NumberedImportReceipt, "save", fail)
    with pytest.raises(ValidationError):
        confirm_import(**request_args(context, proposal, decision))
    assert m.Project.objects.get(pk=context[1].pk).revision == 1
    assert not m.ProjectPosition.objects.exists()
    assert not m.PositionChange.objects.exists()
    assert not m.ProjectRevision.objects.exists()


def test_renumber_trace_is_retained(context):  # noqa: F811
    _copy("default", context[2], context[3].folder, "Stimmen/Altsax-1/03_Second.pdf")
    proposal = capture(context)
    decision = decide(context, proposal, mode="RENUMBER", renumber_ack=True, decisions={1: None, 3: None})
    receipt = confirm_import(**request_args(context, proposal, decision))
    assert list(decision.slots.values_list("order", "source_number")) == [(1, 1), (2, 3)]
    assert len(receipt.position_ids) == 2


def test_alternate_decision_for_confirmed_proposal_cannot_replay(context):  # noqa: F811
    proposal = capture(context)
    first = decide(context, proposal)
    second = decide(context, proposal)
    confirm_import(**request_args(context, proposal, first))
    with pytest.raises(ValidationError):
        confirm_import(**request_args(context, proposal, second))
    assert m.ProjectPosition.objects.count() == 1
    assert m.NumberedImportReceipt.objects.count() == 1


def test_retry_by_another_actor_fails_closed(context):  # noqa: F811
    from django.contrib.auth import get_user_model

    proposal = capture(context)
    decision = decide(context, proposal)
    args = request_args(context, proposal, decision)
    confirm_import(**args)
    args["actor"] = get_user_model().objects.create_user(username="other-synthetic-reviewer")
    with pytest.raises(ValidationError):
        confirm_import(**args)
    assert m.NumberedImportReceipt.objects.count() == 1


def test_token_cannot_be_reused_for_another_project(context):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)
    args = request_args(context, proposal, decision)
    confirm_import(**args)
    other = m.Project.objects.create(name="Other synthetic token scope")
    from apps.projects.numbered_import_snapshots import capture_proposal

    other_proposal = capture_proposal(other.pk, context[2].pk, actor=context[0], expected_revision=1)
    other_decision = decide((context[0], other, context[2], context[3]), other_proposal)
    with pytest.raises(ValidationError):
        confirm_import(
            **{
                **args,
                "project_id": other.pk,
                "proposal_id": other_proposal.pk,
                "decision_id": other_decision.pk,
                "decision_digest": other_decision.digest,
            }
        )
    other.refresh_from_db()
    assert other.revision == 1
    assert not other.positions.exists()
    assert m.NumberedImportReceipt.objects.count() == 1


@pytest.mark.parametrize("corrupted", ["positions", "revision", "catalog_pins"])
def test_corrupt_confirmation_receipt_is_never_reported_as_success(context, client, corrupted):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)
    args = request_args(context, proposal, decision)
    receipt = confirm_import(**args)
    if corrupted == "positions":
        m.NumberedImportReceipt.objects.filter(pk=receipt.pk).update(position_ids=[])
    elif corrupted == "revision":
        wrong_revision = m.ProjectRevision.objects.create(
            project=context[1], revision=3, actor=context[0], event="POSITION_INSERTED", data={"synthetic": True}
        )
        m.NumberedImportReceipt.objects.filter(pk=receipt.pk).update(project_revision=wrong_revision)
    else:
        m.NumberedImportDecision.objects.filter(pk=decision.pk).update(catalog_pins=None)
    with pytest.raises(ValidationError):
        confirm_import(**args)

    from django.urls import reverse

    client.force_login(context[0])
    url = reverse("project_numbered_confirm", args=[context[1].pk, decision.pk])
    response = client.get(url)
    assert response.status_code == 409
    assert "Importbeleg ist beschädigt" in response.content.decode()
    assert "bereits genau einmal" not in response.content.decode()
    assert context[1].positions.count() == 1


@pytest.mark.parametrize("token", [None, "broken", 1, UUID(int=1)])
def test_token_is_a_uuid(context, token):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)
    args = request_args(context, proposal, decision)
    args["token"] = token
    if isinstance(token, UUID):
        assert confirm_import(**args).token == token
    else:
        with pytest.raises(ValidationError):
            confirm_import(**args)


@pytest.mark.parametrize("via_service", [False, True])
@pytest.mark.parametrize("field", ["work", "edition", "arranger", "title", "composer", "revision", "work_revision"])
def test_catalog_identity_drift_rejected_before_any_confirmation_mutation(context, field, via_service):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    target = arrangement.work if field in {"title", "composer", "work_revision"} else arrangement
    name = "revision" if field == "work_revision" else field
    value = (
        Work.objects.create(title="Other active synthetic work")
        if field == "work"
        else 2
        if name == "revision"
        else "Edited"
    )
    setattr(target, name, value)
    if via_service:
        save_record(target, expected_revision=1)
    else:
        target.save()  # Direct ORM edits intentionally bypass the revision service.
    args = request_args(context, proposal, decision)
    with pytest.raises(ValidationError, match="catalog identity or revision"):
        validate_decision(decision.pk)
    with pytest.raises(ValidationError, match="catalog identity or revision"):
        confirm_import(**args)
    assert m.Project.objects.get(pk=context[1].pk).revision == 1
    assert not m.ProjectPosition.objects.exists()
    assert not m.PositionChange.objects.exists()
    assert not m.ProjectRevision.objects.exists()
    assert not m.NumberedImportReceipt.objects.exists()
    decision.refresh_from_db()
    assert decision.catalog_pins["arrangements"][0]["edition"] == "Test"


def test_mixed_case_service_selections_capture_revalidate_and_confirm(context):  # noqa: F811
    _copy("default", context[2], context[3].folder, "Stimmen/Altsax-1/02_Second.pdf")
    arrangement = Arrangement.objects.create(
        id=UUID("abcdefab-cdef-4abc-8def-abcdefabcdef"), work=Work.objects.create(title="Synthetic")
    )
    proposal = capture(context)
    decision = decide(context, proposal, decisions={1: str(arrangement.pk).upper(), 2: str(arrangement.pk)})
    canonical = decide(context, proposal, decisions={1: str(arrangement.pk), 2: str(arrangement.pk)})
    assert decision.digest == canonical.digest
    assert len(decision.catalog_pins["arrangements"]) == 1
    assert [slot.arrangement_id for slot in validate_decision(decision.pk).slots] == [str(arrangement.pk)] * 2
    receipt = confirm_import(**request_args(context, proposal, decision))
    assert len(receipt.position_ids) == 2
    assert list(context[1].positions.values_list("arrangement_id", flat=True)) == [arrangement.pk] * 2


@pytest.mark.parametrize("problem", ["legacy", "missing", "extra", "revision", "identity", "digest"])
def test_catalog_pin_tampering_fails_before_confirmation_mutations(context, problem):  # noqa: F811
    from apps.projects.numbered_import_decisions import _decision_digest

    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    compiled = validate_decision(decision.pk)
    pins = decision.catalog_pins
    if problem == "legacy":
        pins = None
    elif problem == "missing":
        pins["arrangements"] = []
    elif problem == "extra":
        pins["arrangements"][0]["unexpected"] = "tampered"
    elif problem == "revision":
        pins["arrangements"][0]["arrangement_revision"] = True
    elif problem == "identity":
        pins["arrangements"][0]["work_id"] = str(uuid4())
    else:
        # Coherent substitution of live fields and pins must still fail the digest.
        Arrangement.objects.filter(pk=arrangement.pk).update(edition="Tampered")
        pins["arrangements"][0]["edition"] = "Tampered"
    digest = decision.digest if problem == "digest" else _decision_digest(proposal, compiled, set(), pins)
    m.NumberedImportDecision.objects.filter(pk=decision.pk).update(catalog_pins=pins, digest=digest)
    decision.refresh_from_db()
    with pytest.raises(ValidationError):
        confirm_import(**request_args(context, proposal, decision))
    assert m.Project.objects.get(pk=context[1].pk).revision == 1
    assert not m.ProjectPosition.objects.exists()
    assert not m.PositionChange.objects.exists()
    assert not m.ProjectRevision.objects.exists()
    assert not m.NumberedImportReceipt.objects.exists()
