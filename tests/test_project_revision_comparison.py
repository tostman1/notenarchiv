"""WP-60b: immutable project configuration revision checkpoints and structural compare.

Bounded canonical payloads are captured atomically with every project revision;
old history remains explicitly unavailable (never backfilled).  Comparison is
same-project only, deterministic, and returns conservative regeneration
recommendations without asserting physical compatibility or invalidating output.
"""

import hashlib

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage, LogicalPageRevision
from apps.catalog.models import Arrangement, Part
from apps.projects import conductor_services as cs
from apps.projects import ensemble_services as es
from apps.projects import list_services as ls
from apps.projects import matrix_edit_services as ms
from apps.projects import models as m
from apps.projects import participant_services as ps
from apps.projects import productivity_models as pm
from apps.projects import revision_comparison as rc
from apps.projects import rule_services as rs
from apps.projects import services as s
from tests.test_projects import values
from tests.test_resolution import resolver_inputs as resolver_inputs

pytestmark = pytest.mark.django_db

FIELDS = ("name", "layout", "width_mm", "height_mm", "cover_enabled", "cover_title")


@pytest.fixture
def project_inputs(request):
    inputs = request.getfixturevalue("resolver_inputs")
    actor, project, *_ = inputs
    # Fixture graph rows were created AFTER revision 1; capture an honest new
    # baseline via a public edit, never rewrite or backfill that checkpoint.
    s.save_project(values(), actor=actor, project_id=project.pk, expected_revision=1)
    return inputs


def rev(project):
    project.refresh_from_db()
    return project.revision


def test_revision_states_are_bounded_canonical_and_atomic_with_revisions(project_inputs):
    actor, project, _arrangement, _parts, _people, positions, *_ = project_inputs
    project.refresh_from_db()
    assert project.revision == 2
    original = pm.state_for(project.pk, 1)
    assert all(not rows for rows in original.payload["rows"].values())
    created = m.ProjectRevision.objects.get(project=project, revision=2)
    state = pm.latest_state(project.pk)
    assert state is not None and state.revision_id == created.id
    assert state.revision_number == 2 and state.project_id == project.pk
    # Bounded canonical payload: exact UUID-string identities, all graph rows, settings.
    assert state.payload["schema"] == "project-revision-state-v1"
    assert state.payload["project"] == {field: getattr(project, field) for field in FIELDS}
    assert set(state.payload["rows"]) == set(pm.ROW_MODELS)
    for rows in state.payload["rows"].values():
        assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)
    assert {tuple(sorted(row.items())) for row in state.payload["rows"]["ProjectPosition"]} == {
        tuple(
            sorted(
                {
                    "id": str(row.pk),
                    "arrangement_id": str(row.arrangement_id) if row.arrangement_id else None,
                    "order": row.order,
                    "active": row.active,
                    "print_front_start": row.print_front_start,
                    "print_break_before": row.print_break_before,
                    "print_keep_next": row.print_keep_next,
                }.items()
            )
        )
        for row in positions
    }
    # Deterministic fingerprint of the canonical encoding.
    assert state.fingerprint == hashlib.sha256(pm.canonical_bytes(state.payload)).hexdigest()
    pm.validate_payload(state.payload, state.fingerprint)
    # The legacy ProjectRevision.data shape is preserved unchanged.
    assert created.data == {field: getattr(project, field) for field in FIELDS}
    # A new revision captures a new immutable state atomically with its record.
    with transaction.atomic(), s.edit(project.pk, project.revision, actor=actor, event="SETTINGS_CHANGED") as edited:
        edited.cover_title = "Changed cover"
        edited.save()
    assert rev(project) == 3
    assert m.ProjectRevision.objects.filter(project=project, revision=3).count() == 1
    assert pm.latest_state(project.pk).revision_number == 3
    assert pm.state_for(project.pk, 2).payload == state.payload
    assert pm.state_for(project.pk, 1).payload == original.payload


def test_legacy_revisions_remain_explicitly_unavailable_and_never_backfilled(project_inputs):
    actor, project, *_ = project_inputs
    legacy = m.Project.objects.create(name="Legacy synthetic program")
    assert legacy.revision == 1 and pm.latest_state(legacy.pk) is None
    s.save_project(values(), actor=actor, project_id=legacy.pk, expected_revision=1)
    assert m.ProjectRevision.objects.filter(project=legacy).count() == 1
    assert m.ProjectRevisionState.objects.filter(project=legacy).count() == 1
    with pytest.raises(pm.RevisionUnavailable):
        pm.state_for(legacy.pk, 1)
    with pytest.raises(pm.RevisionUnavailable):
        rc.compare_revisions(legacy.pk, 1, 2)
    with pytest.raises(pm.RevisionUnavailable):
        pm.state_for(legacy.pk, 0)
    # Pre-capture revisions are not backfilled later by new edits either.
    s.save_project(values(), actor=actor, project_id=legacy.pk, expected_revision=2)
    assert m.ProjectRevisionState.objects.filter(project=legacy).count() == 2
    with pytest.raises(pm.RevisionUnavailable):
        rc.compare_revisions(legacy.pk, 1, 3)
    # Current checkpoints of unrelated projects never mix into the legacy history.
    assert pm.latest_state(project.pk) is not None and pm.latest_state(project.pk).project_id != legacy.pk


def test_checkpoint_guards_block_mutation_and_disposable_delete(project_inputs):
    actor, project, *_ = project_inputs
    state = pm.latest_state(project.pk)
    # Model-level append-only guard.
    with pytest.raises(ValidationError):
        state.save()
    # SQLite UPDATE/DELETE guards (queryset paths bypass the model delete guard).
    with pytest.raises(IntegrityError), transaction.atomic():
        type(state).objects.filter(pk=state.pk).update(fingerprint="0" * 64)
    with pytest.raises(IntegrityError), transaction.atomic():
        type(state).objects.filter(pk=state.pk).delete()
    assert pm.state_for(project.pk, state.revision_number).fingerprint == state.fingerprint


def test_participant_assignment_role_and_settings_changes_are_reported(project_inputs):
    actor, project, _arrangement, parts, people, positions, *_ = project_inputs
    project.refresh_from_db()
    base = pm.latest_state(project.pk)
    s.save_project(
        {**values(), "layout": "REGULAR"}, actor=actor, project_id=project.pk, expected_revision=base.revision_number
    )
    ps.change_participant(
        project.pk,
        people[0].pk,
        actor=actor,
        expected_revision=rev(project),
        action="default",
        part_id=parts[1].pk,
    )
    es.save_role(project.pk, code="B", label="Brass", actor=actor, expected_revision=rev(project))
    role = project.roles.get(code="B")
    es.assign_role(project.pk, people[1].pk, role.pk, actor=actor, expected_revision=rev(project))
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert not diff.unchanged
    assert diff.changed_fields == ("layout",)
    assert diff.recommendations == ("REGENERATE_PARTICIPANT_FOLDERS", "RECHECK_PROJECT_SETTINGS")
    changed = {(change.model, change.kind) for change in diff.row_changes}
    assert ("ProjectParticipant", "CHANGED") in changed
    assert ("ProjectRole", "ADDED") in changed
    assert str(people[0].pk) in diff.affected_participant_ids
    assert str(people[1].pk) in diff.affected_participant_ids
    assert str(people[2].pk) in diff.affected_participant_ids  # shared layout changed
    default_assign = next(
        change
        for change in diff.row_changes
        if change.model == "ParticipantAssignment" and change.row_id == str(people[0].pk)
    )
    assert default_assign.details["to"][str(positions[0].pk)][0] == str(parts[1].pk)
    role_assign = next(
        change
        for change in diff.row_changes
        if change.model == "ParticipantAssignment" and change.row_id == str(people[1].pk)
    )
    assert role_assign.details["from"][str(positions[0].pk)] == [str(parts[1].pk), None, "SAVED_DEFAULT"]
    assert role_assign.details["to"][str(positions[0].pk)] == [None, None, "MAPPING_MISSING"]


def test_conductor_saved_role_and_choices_are_tracked_per_conductor(project_inputs):
    actor, project, arrangement, _parts, _people, positions, first, *_ = project_inputs
    project.refresh_from_db()
    base = pm.latest_state(project.pk)
    conductor = cs.add_conductor(
        project.pk,
        actor=actor,
        expected_revision=base.revision_number,
        display_name="Synthetic conductor",
        score_role="FULL",
    )
    cs.choose_score(
        conductor.pk,
        arrangement.pk,
        actor=actor,
        expected_revision=rev(project),
        position_id=positions[0].pk,
        score_role="FULL",
    )
    cs.clear_occurrence_choice(conductor.pk, positions[0].pk, actor=actor, expected_revision=rev(project))
    logical = LogicalPage.objects.create()
    page = LogicalPageRevision.objects.create(
        logical_page=logical, number=1, source_page=first.source_version.pages.first()
    )
    edition = ContentEdition.objects.create(arrangement=arrangement, score_role="FULL")
    content_revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, first.pk)])
    inspection = inspect_content(
        content_revision.pk, actor=actor, expected_fingerprint=content_revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    cs.choose_score(
        conductor.pk,
        arrangement.pk,
        actor=actor,
        expected_revision=rev(project),
        position_id=positions[1].pk,
        score_role="FULL",
        edition_id=edition.pk,
    )
    project.refresh_from_db()
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert diff.affected_conductor_ids == (str(conductor.pk),)
    assert diff.affected_participant_ids == ()
    assert diff.recommendations == ("REGENERATE_CONDUCTOR_SCORES",)
    kinds = {(change.model, change.kind) for change in diff.row_changes}
    assert ("ProjectConductor", "ADDED") in kinds
    assert ("ConductorScoreChoice", "ADDED") in kinds
    # The cleared occurrence stays retained as an inactive row in the checkpoint.
    payload = pm.latest_state(project.pk).payload
    choices = {row["position_id"]: row for row in payload["rows"]["ConductorScoreChoice"]}
    assert choices[str(positions[0].pk)]["active"] is False
    assert choices[str(positions[1].pk)]["edition_id"] == str(edition.pk)


def test_cleared_preference_is_reported_against_retained_history(project_inputs):
    actor, project, arrangement, parts, people, positions, first, *_ = project_inputs
    preference = rs.set_edition(
        project.pk,
        arrangement_id=arrangement.pk,
        part_id=parts[1].pk,
        edition_id=first.assignments.get().pk,
        position_id=positions[0].pk,
        actor=actor,
        expected_revision=rev(project),
    )
    base = pm.latest_state(project.pk)
    rs.clear_edition(project.pk, preference.pk, position_scope=True, actor=actor, expected_revision=rev(project))
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    change = next(c for c in diff.row_changes if c.model == "PositionEditionPreference")
    assert change.kind == "CHANGED" and change.details["active"] == {"from": True, "to": False}
    assert set(diff.affected_participant_ids) == {str(person.pk) for person in people}
    assert m.PositionEditionPreference.objects.filter(pk=preference.pk, active=False).exists()
    assert pm.state_for(project.pk, base.revision_number).payload == base.payload


def test_notation_preference_and_replacement_rule_changes_affect_recipients(project_inputs):
    actor, project, arrangement, parts, people, _positions, first, *_ = project_inputs
    project.refresh_from_db()
    base = pm.latest_state(project.pk)
    rs.set_edition(
        project.pk,
        arrangement_id=arrangement.pk,
        part_id=parts[1].pk,
        edition_id=first.assignments.get().pk,
        actor=actor,
        expected_revision=base.revision_number,
    )
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert set(diff.affected_participant_ids) == {str(person.pk) for person in people}
    assert ("ProjectEditionPreference", "ADDED") in {(c.model, c.kind) for c in diff.row_changes}
    assert diff.recommendations == ("REGENERATE_PARTICIPANT_FOLDERS",)
    # Replacement rule added then cleared: retained row, configuration change only.
    base = pm.latest_state(project.pk)
    target = Part.objects.create(instrument=parts[0].instrument, code="4")
    rule = rs.save_replacement(
        project_id=project.pk,
        desired_part_id=parts[2].pk,
        replacement_part_id=target.pk,
        actor=actor,
        expected_revision=base.revision_number,
    )
    added = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert ("ReplacementRule", "ADDED") in {(c.model, c.kind) for c in added.row_changes}
    base = pm.latest_state(project.pk)
    rs.clear_replacement(rule.pk, project_id=project.pk, actor=actor, expected_revision=rev(project))
    cleared = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    change = next(c for c in cleared.row_changes if c.model == "ReplacementRule")
    assert change.kind == "CHANGED" and change.details["active"] == {"from": True, "to": False}
    assert m.ReplacementRule.objects.filter(pk=rule.pk).count() == 1


def test_position_reorder_reserves_replacement_and_print_options(project_inputs):
    actor, project, arrangement, _parts, people, positions, *_ = project_inputs
    project.refresh_from_db()
    conductor = cs.add_conductor(
        project.pk,
        actor=actor,
        expected_revision=rev(project),
        display_name="Synthetic conductor",
    )
    base = pm.latest_state(project.pk)
    # Reorder: second position to the front.
    ls.move(project.pk, positions[1].pk, 1, actor=actor, expected_revision=base.revision_number)
    moved = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    reordered = {
        change.row_id: (change.details["from_order"], change.details["to_order"])
        for change in moved.row_changes
        if change.model == "ProjectPosition" and change.kind == "REORDERED"
    }
    assert reordered == {
        str(positions[0].pk): (1, 2),
        str(positions[1].pk): (2, 1),
    }
    assert set(moved.affected_participant_ids) == {str(person.pk) for person in people}
    assert moved.affected_conductor_ids == (str(conductor.pk),)
    assert moved.recommendations == ("REGENERATE_PARTICIPANT_FOLDERS", "REGENERATE_CONDUCTOR_SCORES")
    # Print options change on the first position.
    base = pm.latest_state(project.pk)
    ls.set_print_preferences(
        project.pk, positions[0].pk, (True, False, True), actor=actor, expected_revision=base.revision_number
    )
    printed = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    option = next(c for c in printed.row_changes if c.model == "ProjectPosition" and c.row_id == str(positions[0].pk))
    assert option.kind == "CHANGED" and "print_front_start" in option.details and "print_keep_next" in option.details
    # Reserve then replacement of the same slot: explicit arrangement changes.
    base = pm.latest_state(project.pk)
    ls.replace(project.pk, positions[0].pk, None, actor=actor, expected_revision=base.revision_number, acknowledge=True)
    reserved = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    reserve_change = next(c for c in reserved.row_changes if c.model == "ProjectPosition")
    assert reserve_change.kind == "CHANGED"
    assert reserve_change.details["arrangement_id"] == {"from": str(arrangement.pk), "to": None}
    target = Arrangement.objects.create(work=arrangement.work, edition="Synthetic replacement")
    ls.replace(project.pk, positions[0].pk, target.pk, actor=actor, expected_revision=rev(project), acknowledge=True)
    replaced = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    replace_change = next(c for c in replaced.row_changes if c.model == "ProjectPosition")
    assert replace_change.kind == "REPLACED"
    assert replace_change.details["arrangement_id"] == {"from": str(arrangement.pk), "to": str(target.pk)}


def test_insert_and_remove_report_positions_and_shifts(project_inputs):
    actor, project, arrangement, _parts, _people, positions, *_ = project_inputs
    project.refresh_from_db()
    base = pm.latest_state(project.pk)
    ls.insert(project.pk, arrangement_id=arrangement.pk, at=1, actor=actor, expected_revision=base.revision_number)
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert ("ProjectPosition", "ADDED") in {(c.model, c.kind) for c in diff.row_changes}
    shifted = {
        change.row_id: (change.details["from_order"], change.details["to_order"])
        for change in diff.row_changes
        if change.kind == "REORDERED"
    }
    assert shifted == {str(positions[i].pk): (i + 1, i + 2) for i in range(3)}
    base = pm.latest_state(project.pk)
    ls.remove(project.pk, positions[0].pk, actor=actor, expected_revision=base.revision_number)
    removed = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    removed_rows = {c.row_id for c in removed.row_changes if c.kind == "REMOVED"}
    assert removed_rows == {str(positions[0].pk)}
    shifted = {
        change.row_id: (change.details["from_order"], change.details["to_order"])
        for change in removed.row_changes
        if change.kind == "REORDERED"
    }
    assert shifted == {str(positions[1].pk): (3, 2), str(positions[2].pk): (4, 3)}
    # The removed row itself stays retained, never deleted.
    assert m.ProjectPosition.objects.filter(pk=positions[0].pk, active=False, order__isnull=True).count() == 1


def test_comparison_is_same_project_deterministic_and_never_invents(project_inputs, django_assert_num_queries):
    actor, project, *_ = project_inputs
    project.refresh_from_db()
    s.save_project(values("Compare A"), actor=actor, project_id=project.pk, expected_revision=2)
    s.save_project(values("Compare B"), actor=actor, project_id=project.pk, expected_revision=3)
    first = rc.compare_revisions(project.pk, 2, 3)
    second = rc.compare_revisions(project.pk, 2, 3)
    assert first == second
    assert first.project_id == str(project.pk) and (first.from_revision, first.to_revision) == (2, 3)
    assert first.changed_fields == ("name",)
    before, after = pm.state_for(project.pk, 2), pm.state_for(project.pk, 3)
    with django_assert_num_queries(0):
        assert rc.compare_states(before, after) == first
        assert rc.compare_states(before, after) == first
    # Comparing identical revisions is rejected, not invented.
    state = pm.state_for(project.pk, 1)
    with pytest.raises(ValidationError):
        rc.compare_states(state, pm.state_for(project.pk, 1))
    # Cross-project comparison is rejected.
    other = s.save_project(values("Other project"), actor=actor)
    with pytest.raises(ValidationError):
        rc.compare_states(pm.latest_state(project.pk), pm.latest_state(other.pk))
    # A no-change revision pair reports no affected recipients and no recommendations.
    s.archive_project(project.pk, actor=actor, expected_revision=4)
    s.archive_project(project.pk, actor=actor, expected_revision=5, archived=False)
    same = rc.compare_revisions(project.pk, 5, 6)
    assert same.unchanged and not same.row_changes and not same.recommendations


def test_edit_fails_atomically_when_graph_bound_or_payload_rejected(project_inputs, monkeypatch):
    actor, project, *_ = project_inputs
    before = rev(project)

    # Exceeding a graph bound must fail the whole edit (revision and state together).
    def boom(_project):
        raise ValidationError("Projekt zu groß für eine begrenzte sichere Duplikation.")

    monkeypatch.setattr("apps.projects.services.graph_rows", boom)
    with pytest.raises(ValidationError):
        s.save_project(values(), actor=actor, project_id=project.pk, expected_revision=before)
    project.refresh_from_db()
    assert project.revision == before
    assert m.ProjectRevision.objects.filter(project=project, revision=before + 1).count() == 0
    assert pm.latest_state(project.pk).revision_number == before
    # Oversized canonical payloads are rejected at capture time.
    oversized = pm.state_for(project.pk, before).payload
    oversized["project"]["cover_title"] = "x" * (8 * 1024 * 1024)
    with pytest.raises(ValidationError):
        pm.validate_payload(oversized)
    revision = m.ProjectRevision.objects.create(
        project=project,
        actor=actor,
        revision=99,
        event="SYNTHETIC",
        data={field: getattr(project, field) for field in FIELDS},
    )
    minimal = {
        "schema": pm.ProjectRevisionState.SCHEMA,
        "project": {field: "" for field in FIELDS},
        "rows": {name: [] for name in pm.ROW_MODELS},
    }
    with pytest.raises(ValidationError):
        pm.ProjectRevisionState.objects.create(
            project=project, revision=revision, revision_number=98, fingerprint="0" * 64, payload=minimal
        )
    with pytest.raises(ValidationError):
        pm.ProjectRevisionState.objects.create(
            project=project,
            revision=revision,
            revision_number=99,
            fingerprint="0" * 64,
            payload={**minimal, "rows": {**minimal["rows"], "ProjectRole": [{"id": "0" * 36}]}},
        )


def test_personal_edition_wins_and_default_changes_do_not_replace_it(project_inputs):
    actor, project, arrangement, parts, people, positions, first, second, *_ = project_inputs
    rs.set_edition(
        project.pk,
        arrangement_id=arrangement.pk,
        part_id=parts[1].pk,
        edition_id=first.assignments.get().pk,
        actor=actor,
        expected_revision=rev(project),
    )
    base = pm.latest_state(project.pk)
    selected = second.assignments.get()
    ms.set_cell(
        project.pk,
        positions[0].pk,
        people[1].pk,
        ms.choice_token(selected, actor),
        actor=actor,
        expected_revision=rev(project),
    )
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert diff.affected_participant_ids == (str(people[1].pk),)
    assignment = next(c for c in diff.row_changes if c.model == "ParticipantAssignment")
    assert assignment.details["to"][str(positions[0].pk)] == [str(parts[1].pk), str(selected.pk), "PERSONAL"]
    base = pm.latest_state(project.pk)
    ps.change_participant(
        project.pk,
        people[1].pk,
        actor=actor,
        expected_revision=rev(project),
        action="default",
        part_id=parts[0].pk,
    )
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assignment = next(c for c in diff.row_changes if c.model == "ParticipantAssignment")
    assert assignment.details["position_ids"] == [str(positions[1].pk)]
    assert pm.latest_state(project.pk).payload["rows"]["PartOverride"] == base.payload["rows"]["PartOverride"]


def test_ensemble_mapping_and_recipient_removal_are_attributed(project_inputs):
    actor, project, _arrangement, parts, people, positions, *_ = project_inputs
    role = es.save_role(project.pk, code="B", label="Brass", actor=actor, expected_revision=rev(project))
    es.assign_role(project.pk, people[1].pk, role.pk, actor=actor, expected_revision=rev(project))
    base = pm.latest_state(project.pk)
    es.save_mapping(
        project.pk,
        role_id=role.pk,
        instrument_id=parts[1].instrument_id,
        part_id=parts[1].pk,
        actor=actor,
        expected_revision=rev(project),
    )
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert diff.affected_participant_ids == (str(people[1].pk),)
    assignment = next(c for c in diff.row_changes if c.model == "ParticipantAssignment")
    assert assignment.details["to"][str(positions[0].pk)] == [str(parts[1].pk), None, "ENSEMBLE"]
    base = pm.latest_state(project.pk)
    ps.change_participant(project.pk, people[1].pk, action="remove", actor=actor, expected_revision=rev(project))
    diff = rc.compare_revisions(project.pk, base.revision_number, rev(project))
    assert diff.affected_participant_ids == (str(people[1].pk),)
    assignment = next(c for c in diff.row_changes if c.model == "ParticipantAssignment")
    assert assignment.details["to"] == {}


def test_payload_capture_failure_rolls_back_graph_revision_and_audit(project_inputs, monkeypatch):
    actor, project, arrangement, *_ = project_inputs
    base = pm.latest_state(project.pk)
    counts = (project.positions.count(), project.position_history.count(), project.history.count())
    monkeypatch.setattr(pm.ProjectRevisionState, "MAX_PAYLOAD_BYTES", 16)
    with pytest.raises(ValidationError):
        ls.insert(project.pk, arrangement_id=arrangement.pk, at=1, actor=actor, expected_revision=rev(project))
    assert rev(project) == base.revision_number
    assert (project.positions.count(), project.position_history.count(), project.history.count()) == counts
    assert pm.latest_state(project.pk).payload == base.payload


def test_stale_or_unauthorized_edits_create_no_checkpoint(project_inputs):
    actor, project, *_ = project_inputs
    base = pm.latest_state(project.pk)
    with pytest.raises(s.ProjectConflict):
        s.save_project(values("Stale"), actor=actor, project_id=project.pk, expected_revision=1)
    with pytest.raises(ValidationError):
        s.save_project(values("Unauthorized"), actor=None, project_id=project.pk, expected_revision=rev(project))
    assert rev(project) == base.revision_number
    assert pm.latest_state(project.pk).payload == base.payload


def test_comparison_rejects_incomplete_or_tampered_payload(project_inputs):
    actor, project, *_ = project_inputs
    base = pm.latest_state(project.pk)
    s.save_project(values("Changed"), actor=actor, project_id=project.pk, expected_revision=rev(project))
    state = pm.latest_state(project.pk)
    state.payload["project"]["name"] = "Tampered"
    with pytest.raises(ValidationError):
        rc.compare_states(base, state)
    payload = pm.serialize_project(project)
    payload["rows"]["ProjectPosition"][0].pop("order")
    with pytest.raises(ValidationError):
        pm.validate_payload(payload)
    assert pm.state_for(project.pk, state.revision_number).payload["project"]["name"] == "Changed"
