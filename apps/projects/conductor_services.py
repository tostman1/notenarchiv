"""Independent conductor graph and shared score resolution over common positions."""

from uuid import uuid4

from django.core.exceptions import ValidationError

from apps.archive.score_resolver import resolve_score
from apps.projects import models as m
from apps.projects.services import edit


def add_conductor(project_id, *, actor, expected_revision, display_name, member_id=None, score_role="FULL"):
    with edit(project_id, expected_revision, actor=actor, event="CONDUCTOR_ADDED") as project:
        return m.ProjectConductor.objects.create(
            project=project,
            member_id=member_id,
            guest_id=None if member_id else uuid4(),
            display_name=display_name,
            score_role=score_role,
        )


def choose_score(
    conductor_id, arrangement_id, *, actor, expected_revision, position_id=None, score_role="", edition_id=None
):
    conductor = m.ProjectConductor.objects.get(pk=conductor_id, active=True)
    role = score_role or conductor.score_role
    selected = None
    if edition_id is not None:
        selected = resolve_score(arrangement_id, score_role=role, explicit_edition_id=edition_id).edition
        if selected is None:
            raise ValidationError("Select a confirmed score for the exact arrangement and role.")
    with edit(conductor.project_id, expected_revision, actor=actor, event="CONDUCTOR_SCORE_CHANGED") as project:
        conductor = m.ProjectConductor.objects.get(pk=conductor_id, project=project, active=True)
        if (
            selected is not None
            and resolve_score(arrangement_id, score_role=role, explicit_edition_id=edition_id, verify=False).edition
            != selected
        ):
            raise ValidationError("Score changed during authorization.")
        scope = {"position_id": position_id} if position_id else {"position_id": None, "arrangement_id": arrangement_id}
        choice = m.ConductorScoreChoice.objects.filter(project=project, conductor=conductor, **scope).first()
        if choice is None:
            choice = m.ConductorScoreChoice(project=project, conductor=conductor, position_id=position_id)
        choice.arrangement_id = arrangement_id
        choice.score_role, choice.edition_id = score_role, edition_id
        choice.needs_revalidation = False
        choice.active = True
        choice.save()
        return choice


def clear_occurrence_choice(conductor_id, position_id, *, actor, expected_revision):
    conductor = m.ProjectConductor.objects.get(pk=conductor_id, active=True)
    with edit(conductor.project_id, expected_revision, actor=actor, event="CONDUCTOR_OCCURRENCE_CLEARED") as project:
        position = m.ProjectPosition.objects.get(pk=position_id, project=project, active=True)
        choice = m.ConductorScoreChoice.objects.get(project=project, conductor=conductor, position=position)
        choice.active = False
        choice.save()
        return choice


def conductor_preflight(project_id, conductor_id, *, verify=True):
    conductor = m.ProjectConductor.objects.select_related("project").get(
        pk=conductor_id, project_id=project_id, active=True
    )
    positions = list(
        conductor.project.positions.filter(active=True)
        .select_related("arrangement__work")
        .order_by("order", "pk")[:2001]
    )
    choices = list(conductor.score_choices.filter(active=True).select_related("edition")[:4001])
    if len(positions) > 2000 or len(choices) > 4000:
        raise ValidationError("Conductor preflight exceeds the supported bound.")
    defaults = {choice.arrangement_id: choice for choice in choices if choice.position_id is None}
    overrides = {choice.position_id: choice for choice in choices if choice.position_id is not None}
    rows = []
    for position in positions:
        override = overrides.get(position.pk)
        if override and (override.needs_revalidation or override.arrangement_id != position.arrangement_id):
            rows.append({"position": position, "status": "REVALIDATION_REQUIRED", "resolution": None})
            continue
        if position.arrangement_id is None:
            rows.append({"position": position, "status": "RESERVE", "resolution": None})
            continue
        choice = overrides.get(position.pk) or defaults.get(position.arrangement_id)
        result = resolve_score(
            position.arrangement_id,
            score_role=(choice.score_role if choice else "") or conductor.score_role,
            explicit_edition_id=choice.edition_id if choice else None,
            verify=verify,
        )
        rows.append({"position": position, "status": result.status, "resolution": result})
    return conductor, rows
