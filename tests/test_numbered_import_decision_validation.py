"""Synthetic read-only revalidation of persisted numbered import decisions."""

from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.catalog.models import Arrangement, Work
from apps.projects import models as m
from apps.projects import numbered_import_decision_validation as validation
from tests.test_numbered_import import _copy, _counts, _folder
from tests.test_numbered_import_decisions_service import decide
from tests.test_numbered_import_snapshots import capture, context  # noqa: F401

pytestmark = pytest.mark.django_db

TAMPER = "0" * 63 + "1"


def test_valid_preserve_with_reserve_revalidates_read_only(context):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    _, _, _, entry = context
    before = _counts("default")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    compiled = validation.validate_decision(decision.pk)
    assert _counts("default") == before
    assert compiled.mode == "PRESERVE"
    assert [(slot.order, slot.source_number, slot.reserve, slot.arrangement_id) for slot in compiled.slots] == [
        (1, 1, False, str(arrangement.pk))
    ]
    assert compiled.acknowledged_conflicts == frozenset()
    assert str(entry.pk) not in decision.excluded_evidence_ids


def test_renumber_slots_revalidate_read_only(context):  # noqa: F811
    _, _, scan, _ = context
    folder = context[3].folder
    _copy("default", scan, folder, "Stimmen/Altsax-1/03_Radetzky.pdf")
    proposal = capture(context)
    decision = decide(context, proposal, mode="RENUMBER", renumber_ack=True, decisions={1: None, 3: None})
    context[1].refresh_from_db()
    assert context[1].revision == 1
    compiled = validation.validate_decision(decision.pk)
    assert compiled.mode == "RENUMBER"
    assert [(slot.order, slot.source_number) for slot in compiled.slots] == [(1, 1), (2, 3)]
    assert all(slot.reserve for slot in compiled.slots)
    assert not m.ProjectRevision.objects.exists()
    assert not m.ProjectPosition.objects.exists()


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda decision: type(decision).objects.filter(pk=decision.pk).update(digest=TAMPER), "digest"),
        (
            lambda decision: type(decision.slots.get())
            .objects.filter(pk=decision.slots.get().pk)
            .update(source_number=2),
            "compile",
        ),
        (
            lambda decision: type(decision)
            .objects.filter(pk=decision.pk)
            .update(excluded_evidence_ids=[str(UUID(int=1))]),
            "acknowledgement",
        ),
    ],
)
def test_tampered_decision_fails_closed_and_stays_persisted(context, mutate, message):  # noqa: F811
    proposal = capture(context)
    decision = decide(context, proposal)
    mutate(decision)
    with pytest.raises(ValidationError, match=message):
        validation.validate_decision(decision.pk)
    assert m.NumberedImportDecision.objects.filter(pk=decision.pk).exists()
    assert m.NumberedImportDecisionSlot.objects.filter(decision=decision).exists()
    assert proposal.evidence.count() == 1  # capture evidence stays preserved untouched


def test_tampered_conflict_acks_require_recompile_failure(context):  # noqa: F811
    _, _, scan, _ = context
    folder = _folder("default", scan.selected_path + "/Other")
    _copy("default", scan, folder, folder.relative_path + "/01_Conflicting.pdf")
    proposal = capture(context)
    decision = decide(context, proposal, conflict_acks={1})
    assert decision.conflict_acks == [1]
    type(decision).objects.filter(pk=decision.pk).update(conflict_acks=[])
    with pytest.raises(ValidationError, match="compile"):
        validation.validate_decision(decision.pk)


@pytest.mark.parametrize("problem", ["catalog", "work", "revision", "source"])
def test_authoritative_drift_fails_closed(context, problem):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    if problem == "catalog":
        arrangement.active = False
        arrangement.save()
    elif problem == "work":
        arrangement.work.active = False
        arrangement.work.save()
    elif problem == "revision":
        m.Project.objects.filter(pk=context[1].pk).update(revision=2)
    else:
        source = context[3].source_version.source_file
        type(source).objects.filter(pk=source.pk).update(revision=2)
    with pytest.raises(ValidationError):
        validation.validate_decision(decision.pk)
    assert m.NumberedImportDecision.objects.filter(pk=decision.pk).exists()


@pytest.mark.parametrize("decision_id", [UUID(int=1), "not-a-uuid", None, "1"])
def test_unknown_or_invalid_decision_identity_fails_closed(context, decision_id):  # noqa: F811
    with pytest.raises(ValidationError):
        validation.validate_decision(decision_id)


def test_read_only_validation_preserves_all_state(context):  # noqa: F811
    proposal = capture(context)
    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic"), edition="Test")
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    row = decision.slots.get()
    for record in (decision, row):
        with pytest.raises(ValidationError):
            record.save()
        with pytest.raises(ValidationError):
            record.delete()
    with pytest.raises(ProtectedError):
        m.NumberedImportProposal.objects.filter(pk=proposal.pk).delete()
    before = _counts("default")
    compiled = validation.validate_decision(decision.pk)
    assert _counts("default") == before
    assert compiled.slots[0].arrangement_id == str(arrangement.pk)
    assert m.NumberedImportDecisionSlot.objects.count() == 1


def test_header_field_checks_fail_closed_on_in_memory_captures():
    """Header checks catch DB-bypassing corruption before any digest or fetch."""
    for invalid in (
        dict(mode="ARCHIVE"),
        dict(mode="RENUMBER"),
        dict(renumber_ack=True),
        dict(conflict_acks=["1"]),
        dict(conflict_acks=[1, 1]),
        dict(excluded_evidence_ids=set()),
        dict(digest="x" * 64),
        dict(digest=""),
    ):
        fields = dict(
            mode="PRESERVE", renumber_ack=False, digest="a" * 64, catalog_pins={"version": 1, "arrangements": []}
        )
        fields.update(invalid)
        with pytest.raises(ValidationError):
            validation._validate_header(m.NumberedImportDecision(**fields))


def test_slot_checks_fail_closed_on_in_memory_rows():
    """Slot checks catch DB-bypassing corruption before any digest or fetch."""
    for invalid in (
        dict(order=0),
        dict(order=2),
        dict(order=True),
        dict(source_number=0),
        dict(reserve=1),
        dict(reserve=False, arrangement=None),
    ):
        fields = dict(order=1, source_number=1, reserve=True)
        fields.update(invalid)
        with pytest.raises(ValidationError):
            validation._validate_slots([m.NumberedImportDecisionSlot(**fields)])
    with pytest.raises(ValidationError):
        validation._validate_slots([])


def test_swapped_stored_source_order_is_not_silently_recompiled(context):  # noqa: F811
    scan, folder = context[2], context[3].folder
    _copy("default", scan, folder, "Stimmen/Altsax-1/03_Radetzky.pdf")
    decision = decide(context, capture(context), mode="RENUMBER", renumber_ack=True, decisions={1: None, 3: None})
    rows = list(decision.slots.order_by("order"))
    m.NumberedImportDecisionSlot.objects.filter(pk=rows[0].pk).update(source_number=3)
    m.NumberedImportDecisionSlot.objects.filter(pk=rows[1].pk).update(source_number=1)
    with pytest.raises(ValidationError, match="slot order"):
        validation.validate_decision(decision.pk)


@pytest.mark.parametrize(
    "problem",
    [
        "null",
        "list",
        "extra",
        "version_bool",
        "unknown_version",
        "rows_type",
        "rows_bound",
        "duplicate",
        "uuid_case",
        "uuid_type",
        "revision_bool",
        "revision_zero",
        "revision_bound",
        "field_type",
        "field_bound",
        "field_missing",
    ],
)
def test_catalog_pin_schema_is_strict_and_bounded(problem):
    from apps.projects.numbered_import_models import validate_catalog_pins

    row = {
        "arrangement_id": "abcdefab-cdef-4abc-8def-abcdefabcdef",
        "arrangement_revision": 1,
        "work_id": str(UUID(int=1)),
        "work_revision": 1,
        "title": "Synthetic",
        "composer": "",
        "arranger": "",
        "edition": "",
    }
    pins = {"version": 1, "arrangements": [row]}
    validate_catalog_pins(pins)
    if problem == "null":
        pins = None
    elif problem == "list":
        pins = []
    elif problem == "extra":
        pins["unexpected"] = True
    elif problem == "version_bool":
        pins["version"] = True
    elif problem == "unknown_version":
        pins["version"] = 2
    elif problem == "rows_type":
        pins["arrangements"] = {}
    elif problem in {"rows_bound", "duplicate"}:
        pins["arrangements"] = [row] * (1001 if problem == "rows_bound" else 2)
    elif problem == "uuid_case":
        row["arrangement_id"] = row["arrangement_id"].upper()
    elif problem == "uuid_type":
        row["work_id"] = UUID(int=1)
    elif problem.startswith("revision"):
        row["work_revision"] = {"revision_bool": True, "revision_zero": 0, "revision_bound": 2_147_483_648}[problem]
    elif problem == "field_type":
        row["title"] = None
    elif problem == "field_bound":
        row["composer"] = "x" * 161
    else:
        del row["edition"]
    with pytest.raises(ValidationError):
        validate_catalog_pins(pins)
