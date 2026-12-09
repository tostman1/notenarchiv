"""Frozen selective inheritance preserves common lists and isolates all identities."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.projects import models as m
from apps.projects.template_services import GROUPS, freeze, instantiate
from tests.test_resolution import resolver_inputs as resolver_inputs_fixture

resolver_inputs = resolver_inputs_fixture


@pytest.mark.django_db
def test_frozen_template_clones_common_graph_and_saved_defaults(resolver_inputs):
    from apps.projects.conductor_services import add_conductor, choose_score

    actor, project, arrangement, _, people, positions, *_ = resolver_inputs
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    project.refresh_from_db()
    choose_score(conductor.pk, arrangement.pk, actor=actor, expected_revision=project.revision, score_role="STUDY")
    project.refresh_from_db()
    project.layout = "MARCHBOOK"
    project.save()
    template = freeze(project.pk, name="Synthetic annual marchbook", actor=actor, expected_revision=project.revision)
    original_rows = template.configuration["rows"]
    original_revision = project.revision
    m.Project.objects.filter(pk=project.pk).update(name="Changed after freeze")
    clone = instantiate(template.pk, name="Synthetic next year", groups=GROUPS, actor=actor)
    assert clone.pk != project.pk and clone.name == "Synthetic next year"
    assert clone.duplicated_from_id == project.pk
    assert clone.layout == "MARCHBOOK"
    copied_positions = list(clone.positions.order_by("order"))
    assert [row.arrangement_id for row in copied_positions] == [row.arrangement_id for row in positions]
    assert [row.order for row in copied_positions] == [row.order for row in positions]
    assert not {row.pk for row in copied_positions} & {row.pk for row in positions}
    copied_people = list(clone.participants.order_by("display_name"))
    assert sorted(str(row.default_part_id) for row in copied_people) == sorted(
        str(row.default_part_id) for row in people
    )
    assert not {row.pk for row in copied_people} & {row.pk for row in people}
    copied_conductor = clone.conductors.get()
    assert copied_conductor.pk != conductor.pk and copied_conductor.guest_id != conductor.guest_id
    copied_choice = copied_conductor.score_choices.get()
    assert copied_choice.score_role == "STUDY" and copied_choice.arrangement_id == arrangement.pk
    assert copied_choice.project_id == clone.pk
    template.refresh_from_db()
    assert template.configuration["rows"] == original_rows
    assert template.source_revision == original_revision
    assert clone.history.count() == 1
    with pytest.raises(ValidationError, match="immutable"):
        template.name = "Forbidden mutation"
        template.save()
    with pytest.raises(IntegrityError, match="immutable"), transaction.atomic():
        m.ProjectTemplate.objects.filter(pk=template.pk).update(name="Forbidden SQL mutation")


@pytest.mark.django_db
def test_explicit_groups_and_authenticated_interface(resolver_inputs, client):
    actor, project, *_ = resolver_inputs
    template = freeze(project.pk, name="Synthetic concert", actor=actor, expected_revision=project.revision)
    clone = instantiate(template.pk, name="Only shared list", groups=["positions"], actor=actor)
    assert clone.positions.count() == project.positions.count()
    assert not clone.participants.exists() and not clone.conductors.exists()
    before = m.Project.objects.count()
    for groups in (["preferences"], [], ["positions", "positions"], ["unknown"]):
        with pytest.raises(ValidationError):
            instantiate(template.pk, name="Invalid inheritance", groups=groups, actor=actor)
    assert m.Project.objects.count() == before
    url = reverse("project_templates", args=[project.pk])
    assert client.get(url).status_code == 302
    client.force_login(actor)
    assert client.get(url).status_code == 200
    response = client.post(
        url, {"action": "instantiate", "template": template.pk, "name": "New concert", "groups": ["layout"]}
    )
    assert response.status_code == 302
    csrf_client = type(client)(enforce_csrf_checks=True)
    csrf_client.force_login(actor)
    assert (
        csrf_client.post(url, {"action": "freeze", "name": "Blocked", "revision": project.revision}).status_code == 403
    )


@pytest.mark.django_db
def test_template_creation_is_revision_and_actor_gated(resolver_inputs):
    from apps.projects.services import ProjectConflict

    actor, project, *_ = resolver_inputs
    before = m.ProjectTemplate.objects.count()
    with pytest.raises(ProjectConflict):
        freeze(project.pk, name="Stale source", actor=actor, expected_revision=project.revision + 1)
    assert m.ProjectTemplate.objects.count() == before
    template = freeze(project.pk, name="Retained source", actor=actor, expected_revision=project.revision)
    actor.is_active = False
    actor.save(update_fields=["is_active"])
    with pytest.raises(ValidationError):
        instantiate(template.pk, name="Unauthorized new project", groups=["positions"], actor=actor)
    template.refresh_from_db()
    assert template.name == "Retained source"


@pytest.mark.django_db
def test_template_remaps_complete_local_graph_and_optional_roles(resolver_inputs):
    from apps.projects import ensemble_services as ensemble

    actor, project, _, parts, people, positions, *_ = resolver_inputs
    role = ensemble.save_role(
        project.pk, code="B", label="Synthetic brass", actor=actor, expected_revision=project.revision
    )
    project.refresh_from_db()
    ensemble.assign_role(project.pk, people[1].pk, role.pk, actor=actor, expected_revision=project.revision)
    project.refresh_from_db()
    ensemble.save_mapping(
        project.pk,
        role_id=role.pk,
        instrument_id=parts[1].instrument_id,
        part_id=parts[1].pk,
        position_id=positions[0].pk,
        actor=actor,
        expected_revision=project.revision,
    )
    project.refresh_from_db()
    m.PartOverride.objects.create(project=project, participant=people[0], position=positions[0], desired_part=parts[0])
    template = freeze(project.pk, name="Synthetic graph", actor=actor, expected_revision=project.revision)
    before = template.configuration
    clone = instantiate(template.pk, name="Synthetic remapped graph", groups=GROUPS, actor=actor)
    mapping = m.EnsembleMapping.objects.get(project=clone)
    assert mapping.project_id == clone.pk
    assert mapping.role.project_id == clone.pk and mapping.role_id != role.pk
    assert mapping.position.project_id == clone.pk and mapping.position_id != positions[0].pk
    override = m.PartOverride.objects.get(project=clone)
    assert override.participant.project_id == clone.pk and override.position.project_id == clone.pk
    assert override.participant_id != people[0].pk and override.position_id != positions[0].pk
    assert override.desired_part_id == parts[0].pk
    isolated = instantiate(template.pk, name="Synthetic saved defaults only", groups=["participants"], actor=actor)
    assert not isolated.roles.exists()
    assert not isolated.participants.exclude(role=None).exists()
    template.refresh_from_db()
    assert template.configuration == before
