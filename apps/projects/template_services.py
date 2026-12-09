"""Explicit selective inheritance of a bounded, frozen existing project graph."""

import hashlib
import json
import uuid
from itertools import islice

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.projects import models as m
from apps.projects.services import FIELDS, ProjectConflict, graph_rows, record_revision, reviewer
from apps.projects.template_models import ProjectTemplate

GROUPS = ("layout", "positions", "participants", "conductors", "ensemble", "preferences")
MODEL_GROUPS = {
    "ProjectRole": "ensemble",
    "ProjectPosition": "positions",
    "ProjectParticipant": "participants",
    "ProjectConductor": "conductors",
    "ConductorScoreChoice": "preferences",
    "PartOverride": "preferences",
    "ProjectEditionPreference": "preferences",
    "PositionEditionPreference": "preferences",
    "EnsembleMapping": "ensemble",
    "ReplacementRule": "preferences",
}
MAX_BYTES = 8 * 1024**2


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def validate_configuration(configuration, fingerprint):
    if not isinstance(configuration, dict) or set(configuration) != {"schema", "project", "rows"}:
        raise ValidationError("Invalid frozen project template configuration.")
    if configuration["schema"] != "project-template-v1" or not isinstance(configuration["rows"], dict):
        raise ValidationError("Unsupported project template schema.")
    encoded = _canonical(configuration)
    if len(encoded) > MAX_BYTES or hashlib.sha256(encoded).hexdigest() != fingerprint:
        raise ValidationError("Project template integrity or size check failed.")
    if (
        not isinstance(configuration["project"], dict)
        or set(configuration["project"]) != set(FIELDS)
        or set(configuration["rows"]) != set(MODEL_GROUPS)
    ):
        raise ValidationError("Incomplete project template graph.")
    for key, rows in configuration["rows"].items():
        model = getattr(m, key)
        expected = {
            field.attname for field in model._meta.concrete_fields if field.name not in {"created_at", "project"}
        }
        if not isinstance(rows, list) or len(rows) > 50_000:
            raise ValidationError("Invalid bounded template rows.")
        identifiers = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != expected:
                raise ValidationError("Invalid frozen template row shape.")
            try:
                identifier = uuid.UUID(row["id"])
            except (ValueError, TypeError, AttributeError) as error:
                raise ValidationError("Invalid template identity.") from error
            if identifier in identifiers:
                raise ValidationError("Duplicate frozen project identity.")
            identifiers.add(identifier)


def freeze(project_id, *, name, actor, expected_revision):
    with transaction.atomic():
        if type(expected_revision) is not int or not m.Project.objects.filter(
            pk=project_id, revision=expected_revision, status="ACTIVE"
        ).update(revision=F("revision")):
            raise ProjectConflict()
        actor = reviewer(actor)
        project = m.Project.objects.get(pk=project_id)
        graph = graph_rows(project)
        rows = {}
        for model, records in graph.items():
            rows[model.__name__] = []
            for row in records:
                for relation in ("position", "participant", "role", "conductor"):
                    if getattr(row, relation + "_id", None) and getattr(row, relation).project_id != project.pk:
                        raise ValidationError("Cross-project reference in template source.")
                if (
                    isinstance(row, (m.PartOverride, m.PositionEditionPreference))
                    and row.active
                    and not row.needs_revalidation
                ):
                    part_id = row.desired_part_id if isinstance(row, m.PartOverride) else row.part_id
                    if row.edition_id and (
                        row.edition.part_id != part_id
                        or row.edition.archive_file.arrangement_id != row.position.arrangement_id
                    ):
                        raise ValidationError("Invalid retained edition scope in template source.")
                if isinstance(row, m.ProjectEditionPreference) and (
                    row.edition.part_id != row.part_id or row.edition.archive_file.arrangement_id != row.arrangement_id
                ):
                    raise ValidationError("Invalid retained project edition scope in template source.")
                if isinstance(row, m.EnsembleMapping) and row.part.instrument_id != row.instrument_id:
                    raise ValidationError("Invalid playable ensemble variant in template source.")
                if isinstance(row, m.ConductorScoreChoice):
                    row.clean()
                data = {}
                for field in model._meta.concrete_fields:
                    if field.name in {"created_at", "project"}:
                        continue
                    value = getattr(row, field.attname)
                    data[field.attname] = str(value) if isinstance(value, uuid.UUID) else value
                rows[model.__name__].append(data)
        configuration = {
            "schema": "project-template-v1",
            "project": {field: getattr(project, field) for field in FIELDS},
            "rows": rows,
        }
        return ProjectTemplate.objects.create(
            name=name,
            source_project=project,
            source_revision=project.revision,
            actor=actor,
            configuration=configuration,
            fingerprint=hashlib.sha256(_canonical(configuration)).hexdigest(),
        )


def instantiate(template_id, *, name, groups, actor):
    selected = tuple(islice(groups, len(GROUPS) + 1))
    if (
        not selected
        or len(selected) > len(GROUPS)
        or len(set(selected)) != len(selected)
        or set(selected) - set(GROUPS)
    ):
        raise ValidationError("Select explicit unique template inheritance groups.")
    if "preferences" in selected and not {"positions", "participants", "conductors", "ensemble"} <= set(selected):
        raise ValidationError("Notation preferences require their complete position and recipient context.")
    with transaction.atomic():
        actor = reviewer(actor)
        template = ProjectTemplate.objects.get(pk=template_id)
        validate_configuration(template.configuration, template.fingerprint)
        values = (
            dict(template.configuration["project"])
            if "layout" in selected
            else {
                "layout": "REGULAR",
                "width_mm": 170,
                "height_mm": 120,
                "cover_enabled": True,
                "cover_title": "",
            }
        )
        values["name"] = name
        project = m.Project.objects.create(**values, duplicated_from=template.source_project)
        selected_rows = {
            key: rows for key, rows in template.configuration["rows"].items() if MODEL_GROUPS[key] in selected
        }
        maps = {key: {row["id"]: uuid.uuid4() for row in rows} for key, rows in selected_rows.items()}
        # The established graph ordering places referenced roles/positions/recipients before dependent rows.
        for model in graph_rows(project):
            key = model.__name__
            copied = []
            for row in selected_rows.get(key, []):
                data = dict(row)
                old_id = data.pop("id")
                for field in model._meta.concrete_fields:
                    if not field.is_relation or field.name == "project":
                        continue
                    value = data.get(field.attname)
                    related = field.related_model.__name__
                    if related not in MODEL_GROUPS or value is None:
                        continue
                    if related not in maps:
                        # Participant ensemble roles are optional when the ensemble group is excluded.
                        if field.name == "role" and field.null:
                            data[field.attname] = None
                            continue
                        raise ValidationError("Selected template group requires an excluded project identity.")
                    if value not in maps[related]:
                        raise ValidationError("Frozen template has an invalid project reference.")
                    data[field.attname] = maps[related][value]
                if key in {"ProjectParticipant", "ProjectConductor"} and data.get("guest_id"):
                    data["guest_id"] = uuid.uuid4()
                # Retained explicit editions are not asserted available; normal preflight remains authoritative.
                copied.append(model(id=maps[key][old_id], project=project, **data))
            model.objects.bulk_create(copied, batch_size=100)
        record_revision(
            project,
            actor,
            "TEMPLATE_CREATED",
            {
                "template": str(template.pk),
                "source_revision": template.source_revision,
                "groups": list(selected),
            },
        )
        return project
