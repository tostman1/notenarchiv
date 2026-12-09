"""Deterministic structural comparison of two captured project configuration checkpoints.

Read-only.  Compares two ``ProjectRevisionState`` rows of the SAME project only,
reports structural configuration differences and returns conservative
regeneration RECOMMENDATIONS.  It never asserts physical print compatibility,
never invalidates existing outputs and never touches disk, PDF or hash state.
"""

from dataclasses import dataclass, field

from django.core.exceptions import ValidationError

from apps.projects.productivity_models import ROW_MODELS, ProjectRevisionState, state_for, validate_payload

#: Row-level fields compared per model; row identity is the key, not compared.
FIELD_SETS = {
    "ProjectRole": ("code", "label", "active"),
    "ProjectPosition": ("arrangement_id", "active", "print_front_start", "print_break_before", "print_keep_next"),
    "ProjectParticipant": ("display_name", "default_part_id", "role_id", "active", "member_revision", "default_origin"),
    "ProjectConductor": ("display_name", "score_role", "active"),
    "ConductorScoreChoice": (
        "conductor_id",
        "arrangement_id",
        "position_id",
        "score_role",
        "edition_id",
        "active",
        "needs_revalidation",
    ),
    "PartOverride": ("participant_id", "position_id", "desired_part_id", "edition_id", "active", "needs_revalidation"),
    "ProjectEditionPreference": ("arrangement_id", "part_id", "edition_id", "active"),
    "PositionEditionPreference": ("position_id", "part_id", "edition_id", "active", "needs_revalidation"),
    "EnsembleMapping": ("role_id", "instrument_id", "position_id", "part_id", "active"),
    "ReplacementRule": ("position_id", "desired_part_id", "replacement_part_id", "active"),
}


@dataclass(frozen=True)
class RowChange:
    kind: str  # ADDED | REMOVED | CHANGED | REPLACED | REORDERED
    model: str
    row_id: str
    details: dict = field(default_factory=dict)


@dataclass(frozen=True)
class RevisionDiff:
    project_id: str
    from_revision: int
    to_revision: int
    unchanged: bool
    changed_fields: tuple[str, ...]
    row_changes: tuple[RowChange, ...]
    affected_participant_ids: tuple[str, ...]
    affected_conductor_ids: tuple[str, ...]
    recommendations: tuple[str, ...]


def _rows_by_id(payload, model_name):
    return {row["id"]: row for row in payload["rows"][model_name]}


def _attribute(rows, model_name, row, participants, conductors):
    """Conservatively attribute a structural row change to affected recipients."""
    rows = rows["rows"]
    if model_name == "PartOverride" and row.get("active"):
        participants.add(row["participant_id"])
    elif model_name == "ProjectParticipant" and row.get("active"):
        participants.add(row["id"])
    elif model_name == "ConductorScoreChoice" and row.get("active"):
        conductors.add(row["conductor_id"])
    elif model_name == "ProjectConductor" and row.get("active"):
        conductors.add(row["id"])
    elif model_name == "ProjectPosition":
        # The shared piece list (order, contents, print options) is everyone's.
        participants.update(row["id"] for row in rows.get("ProjectParticipant", ()) if row.get("active"))
        conductors.update(row["id"] for row in rows.get("ProjectConductor", ()) if row.get("active"))
    elif model_name in {"ProjectRole", "EnsembleMapping"}:
        role_id = row["id"] if model_name == "ProjectRole" else row.get("role_id")
        participants.update(
            row["id"]
            for row in rows.get("ProjectParticipant", ())
            if row.get("active") and row.get("role_id") == role_id
        )
    elif model_name in {"ProjectEditionPreference", "PositionEditionPreference", "ReplacementRule"}:
        # Broadly shared notation configuration: keep the attribution conservative.
        participants.update(row["id"] for row in rows.get("ProjectParticipant", ()) if row.get("active"))


def _participant_assignments(payload):
    """Project-local assignment view: position -> (part_id, edition_id, origin).

    Describes project-local precedence at configuration level only
    (personal override, then role mapping candidates, then saved default) without any
    disk, PDF or hash inspection; ambiguous mappings keep a deterministic
    sorted candidate tuple.
    """
    positions = [
        row for row in payload["rows"]["ProjectPosition"] if row["active"] and row["arrangement_id"] is not None
    ]
    overrides = {
        (row["participant_id"], row["position_id"]): row for row in payload["rows"]["PartOverride"] if row["active"]
    }
    position_prefs = {
        (row["position_id"], row["part_id"]): row
        for row in payload["rows"]["PositionEditionPreference"]
        if row["active"]
    }
    project_prefs = {
        (row["arrangement_id"], row["part_id"]): row
        for row in payload["rows"]["ProjectEditionPreference"]
        if row["active"]
    }
    mappings_by_position: dict[tuple[str, str], set[str]] = {}
    mappings_by_role: dict[str, set[str]] = {}
    for mapping in payload["rows"]["EnsembleMapping"]:
        if not mapping["active"]:
            continue
        if mapping["position_id"] is not None:
            key: str | tuple[str, str] = (mapping["role_id"], mapping["position_id"])
            target = mappings_by_position
        else:
            key = mapping["role_id"]
            target = mappings_by_role
        target.setdefault(key, set()).add(mapping["part_id"])
    assignments = {}
    for participant in payload["rows"]["ProjectParticipant"]:
        if not participant["active"]:
            continue
        by_position = {}
        for position in positions:
            override = overrides.get((participant["id"], position["id"]))
            if override is not None:
                part_id, origin = override["desired_part_id"], "PERSONAL"
                if override["needs_revalidation"]:
                    origin = "PERSONAL_REVALIDATION_REQUIRED"
            elif participant["role_id"] is not None:
                candidates = mappings_by_position.get((participant["role_id"], position["id"])) or mappings_by_role.get(
                    participant["role_id"]
                )
                if candidates:
                    candidates = tuple(sorted(candidates))
                    part_id = candidates[0] if len(candidates) == 1 else candidates
                    origin = "ENSEMBLE"
                else:
                    part_id, origin = None, "MAPPING_MISSING"
            else:
                part_id, origin = participant["default_part_id"], "SAVED_DEFAULT"
            edition_id = None
            if override is not None and override["edition_id"] is not None:
                edition_id = override["edition_id"]
            elif part_id:
                preference = position_prefs.get((position["id"], part_id)) or project_prefs.get(
                    (position["arrangement_id"], part_id)
                )
                edition_id = preference["edition_id"] if preference else None
                if preference and preference.get("needs_revalidation"):
                    origin += "_EDITION_REVALIDATION_REQUIRED"
            by_position[position["id"]] = (part_id, edition_id, origin)
        assignments[participant["id"]] = by_position
    return assignments


def _conductor_views(payload):
    choices = payload["rows"]["ConductorScoreChoice"]
    views = {}
    for conductor in payload["rows"]["ProjectConductor"]:
        if not conductor["active"]:
            continue
        rows = [row for row in choices if row["conductor_id"] == conductor["id"] and row["active"]]
        views[conductor["id"]] = {
            "score_role": conductor["score_role"],
            "defaults": {
                row["arrangement_id"]: (row["score_role"] or conductor["score_role"], row["edition_id"])
                for row in rows
                if row["position_id"] is None
            },
            "occurrences": {
                row["position_id"]: (
                    row["score_role"] or conductor["score_role"],
                    row["edition_id"],
                    row["needs_revalidation"],
                )
                for row in rows
                if row["position_id"] is not None
            },
        }
    return views


def compare_states(from_state, to_state):
    """Compare two checkpoints of one project; pure and deterministic."""
    if not isinstance(from_state, ProjectRevisionState) or not isinstance(to_state, ProjectRevisionState):
        raise ValidationError("Comparison requires captured revision states.")
    if from_state.project_id != to_state.project_id:
        raise ValidationError("Revision checkpoints can only be compared within the same project.")
    if from_state.revision_number == to_state.revision_number:
        raise ValidationError("Comparison requires two distinct revisions.")
    validate_payload(from_state.payload, from_state.fingerprint)
    validate_payload(to_state.payload, to_state.fingerprint)
    old, new = from_state.payload, to_state.payload

    from apps.projects.services import FIELDS

    changed_fields = tuple(name for name in FIELDS if old["project"][name] != new["project"][name])
    row_changes = []
    participants = set()
    conductors = set()
    if changed_fields:
        # Layout, cover and contents settings affect every selected recipient.
        _attribute(old, "ProjectPosition", {}, participants, conductors)
        _attribute(new, "ProjectPosition", {}, participants, conductors)

    for model_name in ROW_MODELS:
        old_rows = _rows_by_id(old, model_name)
        new_rows = _rows_by_id(new, model_name)
        for row_id in sorted(set(new_rows) - set(old_rows)):
            row_changes.append(RowChange("ADDED", model_name, row_id, {"row": new_rows[row_id]}))
            _attribute(new, model_name, new_rows[row_id], participants, conductors)
        for row_id in sorted(set(old_rows) - set(new_rows)):
            row_changes.append(RowChange("REMOVED", model_name, row_id, {"row": old_rows[row_id]}))
            _attribute(old, model_name, old_rows[row_id], participants, conductors)
        for row_id in sorted(set(old_rows) & set(new_rows)):
            before, after = old_rows[row_id], new_rows[row_id]
            diff = {
                name: {"from": before.get(name), "to": after.get(name)}
                for name in FIELD_SETS[model_name]
                if before.get(name) != after.get(name)
            }
            if diff:
                if model_name == "ProjectPosition" and before["active"] != after["active"]:
                    # Removed slots remain in the immutable graph as inactive
                    # identities, but are removed from the shared list.
                    kind = "ADDED" if after["active"] else "REMOVED"
                elif model_name == "ProjectPosition" and "arrangement_id" in diff:
                    old_arr, new_arr = before.get("arrangement_id"), after.get("arrangement_id")
                    kind = "REPLACED" if old_arr and new_arr else "CHANGED"
                else:
                    kind = "CHANGED"
                row_changes.append(RowChange(kind, model_name, row_id, diff))
                _attribute(old, model_name, before, participants, conductors)
                _attribute(new, model_name, after, participants, conductors)

    ordered_old = [
        row["id"]
        for row in sorted(old["rows"]["ProjectPosition"], key=lambda row: (row["order"] or 0, row["id"]))
        if row["active"]
    ]
    ordered_new = [
        row["id"]
        for row in sorted(new["rows"]["ProjectPosition"], key=lambda row: (row["order"] or 0, row["id"]))
        if row["active"]
    ]
    if ordered_old != ordered_new:
        old_index = {row_id: index for index, row_id in enumerate(ordered_old)}
        new_index = {row_id: index for index, row_id in enumerate(ordered_new)}
        for row_id in sorted(set(old_index) & set(new_index)):
            if old_index[row_id] != new_index[row_id]:
                row_changes.append(
                    RowChange(
                        "REORDERED",
                        "ProjectPosition",
                        row_id,
                        {"from_order": old_index[row_id] + 1, "to_order": new_index[row_id] + 1},
                    )
                )
        _attribute(new, "ProjectPosition", {}, participants, conductors)

    old_assignments = _participant_assignments(old)
    new_assignments = _participant_assignments(new)
    for participant_id in sorted(set(old_assignments) | set(new_assignments)):
        before, after = old_assignments.get(participant_id), new_assignments.get(participant_id)
        if before == after:
            continue
        participants.add(participant_id)
        changed_positions = sorted(
            position_id
            for position_id in set(before or {}) | set(after or {})
            if (before or {}).get(position_id) != (after or {}).get(position_id)
        )
        row_changes.append(
            RowChange(
                "CHANGED",
                "ParticipantAssignment",
                participant_id,
                {
                    "position_ids": changed_positions,
                    "from": {key: list(before[key]) for key in changed_positions if key in (before or {})},
                    "to": {key: list(after[key]) for key in changed_positions if key in (after or {})},
                },
            )
        )

    old_conductors = _conductor_views(old)
    new_conductors = _conductor_views(new)
    for conductor_id in sorted(set(old_conductors) | set(new_conductors)):
        if old_conductors.get(conductor_id) != new_conductors.get(conductor_id):
            conductors.add(conductor_id)

    recommendations = []
    if participants:
        recommendations.append("REGENERATE_PARTICIPANT_FOLDERS")
    if conductors:
        recommendations.append("REGENERATE_CONDUCTOR_SCORES")
    if changed_fields:
        recommendations.append("RECHECK_PROJECT_SETTINGS")

    return RevisionDiff(
        project_id=str(from_state.project_id),
        from_revision=from_state.revision_number,
        to_revision=to_state.revision_number,
        unchanged=not row_changes and not changed_fields,
        changed_fields=changed_fields,
        row_changes=tuple(row_changes),
        affected_participant_ids=tuple(sorted(participants)),
        affected_conductor_ids=tuple(sorted(conductors)),
        recommendations=tuple(recommendations),
    )


def compare_revisions(project_id, from_revision, to_revision):
    """Public entry point: load two checkpoints of one project and compare them."""
    return compare_states(state_for(project_id, from_revision), state_for(project_id, to_revision))
