"""Immutable project configuration revision checkpoints (WP-60b).

``ProjectRevision.data`` only retains the bounded SETTINGS snapshot and cannot
reconstruct the project graph at that revision (conductor choices, notation
preferences, layout and ordering are not covered).  ``ProjectRevisionState``
adds one separate, append-only row per revision with a bounded canonical
payload of the complete project configuration graph captured atomically with
the revision record.  It holds UUID strings and exact FK identities only; no
PDF, hash or other disk I/O happens under the writer lock, and no export is
generated or mutated.  Revisions created before this model has no state row:
they remain explicitly unavailable and are never backfilled.
"""

import hashlib
import json
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import models

from apps.projects.models import Project, ProjectRevision, Record

#: Graph model names captured in the bounded payload, in ``graph_rows`` order.
ROW_MODELS = (
    "ProjectRole",
    "ProjectPosition",
    "ProjectParticipant",
    "ProjectConductor",
    "ConductorScoreChoice",
    "PartOverride",
    "ProjectEditionPreference",
    "PositionEditionPreference",
    "EnsembleMapping",
    "ReplacementRule",
)


class RevisionUnavailable(ValidationError):
    """A revision predates checkpoint capture; its configuration is not reconstructable."""

    def __init__(self, project_id, revision_number):
        super().__init__(
            f"No immutable configuration checkpoint exists for revision {revision_number}; "
            "pre-WP-60b history is retained but not reconstructable and is never backfilled."
        )


class ProjectRevisionState(Record):
    """Bounded canonical configuration captured atomically with one project revision."""

    SCHEMA = "project-revision-state-v1"
    MAX_PAYLOAD_BYTES = 8 * 1024**2

    revision = models.OneToOneField(ProjectRevision, on_delete=models.PROTECT, related_name="state")
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="revision_states")
    revision_number = models.PositiveBigIntegerField()
    fingerprint = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Project revision states are append-only.")
        from apps.archive.validation import bounded_json

        bounded_json(self.payload, maximum=self.MAX_PAYLOAD_BYTES)
        if self.revision.project_id != self.project_id:
            raise ValidationError("Revision state must reference its own project.")
        if self.revision_number != self.revision.revision:
            raise ValidationError("Revision state number must match its project revision.")
        validate_payload(self.payload, self.fingerprint)

    class Meta:
        ordering = ["revision_number", "id"]


def canonical_bytes(payload):
    """Deterministic canonical encoding for fingerprints (shared with templates)."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def validate_payload(payload, fingerprint=None):
    """Bounded canonical payload schema; never asserts compatibility of referenced bytes."""
    if not isinstance(payload, dict) or set(payload) != {"schema", "project", "rows"}:
        raise ValidationError("Invalid project revision state payload.")
    if payload["schema"] != ProjectRevisionState.SCHEMA or not isinstance(payload["rows"], dict):
        raise ValidationError("Unsupported project revision state schema.")
    if not isinstance(payload["project"], dict) or set(payload["project"]) != {
        "name",
        "layout",
        "width_mm",
        "height_mm",
        "cover_enabled",
        "cover_title",
    }:
        raise ValidationError("Incomplete project revision state settings.")
    if set(payload["rows"]) != set(ROW_MODELS):
        raise ValidationError("Incomplete project revision state graph.")
    for model_name in ROW_MODELS:
        rows = payload["rows"][model_name]
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("id") for row in rows):
            raise ValidationError("Invalid project revision state row.")
        from apps.projects import models as project_models

        model = getattr(project_models, model_name)
        fields = [field for field in model._meta.concrete_fields if field.name not in {"created_at", "project"}]
        seen = set()
        for row in rows:
            if set(row) != {field.attname for field in fields}:
                raise ValidationError("Incomplete project revision state row.")
            for field in fields:
                value = row[field.attname]
                if value is None:
                    if not field.null:
                        raise ValidationError("Invalid null project revision state value.")
                elif isinstance(field, (models.UUIDField, models.ForeignKey)):
                    try:
                        if not isinstance(value, str) or str(UUID(value)) != value:
                            raise ValueError
                    except (ValueError, TypeError, AttributeError):
                        raise ValidationError("Invalid project revision state identity.") from None
                elif isinstance(field, models.BooleanField):
                    if type(value) is not bool:
                        raise ValidationError("Invalid project revision state flag.")
                elif isinstance(field, models.IntegerField):
                    if type(value) is not int or value < 0:
                        raise ValidationError("Invalid project revision state number.")
                elif not isinstance(value, str):
                    raise ValidationError("Invalid project revision state text.")
            if row["id"] in seen:
                raise ValidationError("Duplicate project revision state identity.")
            seen.add(row["id"])
    encoded = canonical_bytes(payload)
    if len(encoded) > ProjectRevisionState.MAX_PAYLOAD_BYTES:
        raise ValidationError("Project revision state payload exceeds its bound.")
    if fingerprint is not None and hashlib.sha256(encoded).hexdigest() != fingerprint:
        raise ValidationError("Project revision state fingerprint mismatch.")


def serialize_row(record):
    """Exact FK identities as UUID strings plus scalar configuration; no related objects."""
    data = {}
    for field in record._meta.concrete_fields:
        if field.name in {"created_at", "project"}:
            continue
        value = getattr(record, field.attname)
        data[field.attname] = str(value) if isinstance(value, UUID) else value
    return data


def serialize_project(project):
    """Bounded canonical payload of the complete project configuration graph.

    Reuses ``graph_rows`` so the exact supported bounds apply; raises a
    ``ValidationError`` instead of truncating when a bound is exceeded.
    """
    from apps.projects.services import FIELDS, graph_rows

    rows = {}
    for model, records in graph_rows(project).items():
        rows[model.__name__] = sorted((serialize_row(record) for record in records), key=lambda row: row["id"])
    payload = {
        "schema": ProjectRevisionState.SCHEMA,
        "project": {field: getattr(project, field) for field in FIELDS},
        "rows": rows,
    }
    validate_payload(payload)
    return payload


def capture_state(project, revision):
    """Create the immutable state row for an already-created ``ProjectRevision``.

    Called inside the same short transaction as the revision record so both
    commit or roll back together; bounded DB reads only, no disk I/O.
    """
    payload = serialize_project(project)
    return ProjectRevisionState.objects.create(
        project=project,
        revision=revision,
        revision_number=revision.revision,
        fingerprint=hashlib.sha256(canonical_bytes(payload)).hexdigest(),
        payload=payload,
    )


def state_for(project_id, revision_number):
    """Load the checkpoint of one revision or raise ``RevisionUnavailable`` explicitly."""
    if type(revision_number) is not int or revision_number < 1:
        raise RevisionUnavailable(project_id, revision_number)
    state = (
        ProjectRevisionState.objects.filter(project_id=project_id, revision_number=revision_number)
        .select_related("revision")
        .first()
    )
    if state is None:
        raise RevisionUnavailable(project_id, revision_number)
    return state


def latest_state(project_id):
    """Newest captured checkpoint of a project, or ``None`` when nothing is captured yet."""
    return (
        ProjectRevisionState.objects.filter(project_id=project_id)
        .order_by("-revision_number", "-revision__created_at", "-id")
        .select_related("revision")
        .first()
    )
