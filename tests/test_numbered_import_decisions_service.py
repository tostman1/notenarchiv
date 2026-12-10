"""Synthetic decision capture; never confirms music or changes the shared list."""

from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.catalog.models import Arrangement, Work
from apps.projects import models as m
from apps.projects import numbered_import_decisions as service
from tests.test_numbered_import import ALT1, _copy, _counts, _entry, _folder
from tests.test_numbered_import_snapshots import capture, context  # noqa: F401

pytestmark = pytest.mark.django_db


def decide(ctx, proposal, **changes):
    actor, project, _, _ = ctx
    arguments = dict(
        actor=actor,
        expected_revision=project.revision,
        mode="PRESERVE",
        decisions={1: None},
        conflict_acks=set(),
        renumber_ack=False,
        excluded_evidence_ids=set(),
    )
    arguments.update(changes)
    return service.capture_decisions(proposal.pk, **arguments)


def test_success_preserves_project_archive_and_proposal(context):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    before = _counts("default")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    assert _counts("default") == before
    assert decision.slots.get().arrangement_id == arrangement.pk
    assert len(decision.digest) == 64
    context[1].refresh_from_db()
    assert context[1].revision == 1
    assert not m.ProjectRevision.objects.exists()
    assert not m.ProjectPosition.objects.exists()
    assert proposal.evidence.count() == 1


@pytest.mark.parametrize("problem", ["actor", "revision", "source", "catalog", "work", "ack"])
def test_failure_rolls_back_decision(context, problem):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    changes = {"decisions": {1: str(arrangement.pk)}}
    if problem == "actor":
        context[0].is_active = False
        context[0].save()
    elif problem == "revision":
        changes["expected_revision"] = 2
    elif problem == "source":
        source = context[3].source_version.source_file
        type(source).objects.filter(pk=source.pk).update(revision=2)
    elif problem in ("catalog", "work"):
        target = arrangement if problem == "catalog" else arrangement.work
        target.active = False
        target.save()
    else:
        changes["excluded_evidence_ids"] = {str(context[3].pk)}
    with pytest.raises(ValidationError):
        decide(context, proposal, **changes)
    assert not m.NumberedImportDecision.objects.exists()
    assert not m.NumberedImportDecisionSlot.objects.exists()
    assert proposal.evidence.count() == 1


def test_rejected_rows_do_not_misalign_planner_acknowledgement(context):  # noqa: F811
    _, _, scan, _ = context
    folder = context[3].folder
    _entry("default", scan, folder, "000-readme.txt", state="SKIPPED")
    malformed = _copy("default", scan, folder, ALT1 + "/malformed.pdf")
    proposal = capture(context)
    rejected = {str(row.index_entry_id) for row in proposal.evidence.exclude(index_entry=context[3])}
    assert str(malformed.pk) in rejected
    with pytest.raises(ValidationError):
        decide(context, proposal, excluded_evidence_ids=rejected - {str(malformed.pk)})
    decision = decide(context, proposal, excluded_evidence_ids=rejected)
    assert set(decision.excluded_evidence_ids) == rejected


def test_explicit_gaps_renumber_and_conflicts(context):  # noqa: F811
    _, _, scan, _ = context
    folder = context[3].folder
    _copy("default", scan, folder, ALT1 + "/03_Radetzky.pdf")
    proposal = capture(context)
    preserved = decide(context, proposal, decisions={1: None, 2: None, 3: None})
    assert list(preserved.slots.values_list("order", "source_number")) == [(1, 1), (2, 2), (3, 3)]
    renumbered = decide(context, proposal, mode="RENUMBER", renumber_ack=True, decisions={1: None, 3: None})
    assert list(renumbered.slots.values_list("order", "source_number")) == [(1, 1), (2, 3)]


def test_append_only_protected_decisions_and_strict_ids(context):  # noqa: F811
    decision = decide(context, capture(context))
    for record in (decision, decision.slots.get()):
        with pytest.raises(ValidationError):
            record.save()
        with pytest.raises(ValidationError):
            record.delete()
    with pytest.raises(ProtectedError):
        m.NumberedImportProposal.objects.filter(pk=decision.proposal_id).delete()
    for invalid in ({UUID(int=1)}, {"1"}, {str(UUID(int=1)) + "\n"}, []):
        with pytest.raises(ValidationError):
            decide(context, decision.proposal, excluded_evidence_ids=invalid)


def test_filename_conflict_requires_exact_explicit_ack(context):  # noqa: F811
    scan = context[2]
    folder = _folder("default", scan.selected_path + "/Other")
    _copy("default", scan, folder, folder.relative_path + "/01_Conflicting.pdf")
    proposal = capture(context)
    with pytest.raises(ValidationError):
        decide(context, proposal)
    decision = decide(context, proposal, conflict_acks={1})
    assert decision.conflict_acks == [1]
    assert decision.slots.get().reserve


def test_invalid_slot_rolls_back_header_and_all_slots(context, monkeypatch):  # noqa: F811
    proposal = capture(context)
    original = service._capture_slot_rows

    def corrupt(decision, compiled, arrangements):
        rows = original(decision, compiled, arrangements)
        rows[0].reserve = False
        rows[0].full_clean()
        return rows

    monkeypatch.setattr(service, "_capture_slot_rows", corrupt)
    with pytest.raises(ValidationError):
        decide(context, proposal)
    assert not m.NumberedImportDecision.objects.exists()
    assert not m.NumberedImportDecisionSlot.objects.exists()
