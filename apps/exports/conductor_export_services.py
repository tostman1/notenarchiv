"""Score-only project exports with separate preflight and immutable historical pins."""

import uuid

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.exports.content_generation import render_editions
from apps.exports.content_inputs import capture_content, load_content
from apps.exports.models import GenerationRun, GenerationSnapshot, SnapshotConductorInput
from apps.jobs.services import queue
from apps.projects.conductor_services import conductor_preflight
from apps.projects.models import Project
from apps.projects.preflight_services import fingerprint
from apps.projects.services import reviewer

SALT = "exports.conductor.v1"


def report(project_id, conductor_id, *, verify=True):
    conductor, rows = conductor_preflight(project_id, conductor_id, verify=verify)
    positions, cells, piece_metadata = [], [], {}
    blocking = 0
    sources = {}
    available_count = 0
    for row in rows:
        position = row["position"]
        positions.append(
            {
                "id": str(position.pk),
                "order": position.order,
                "title": str(position.arrangement) if position.arrangement_id else "Reserve",
                "arrangement": str(position.arrangement_id),
            }
        )
        if position.arrangement_id:
            piece_metadata[str(position.arrangement_id)] = {
                "work_id": str(position.arrangement.work_id),
                "composer": position.arrangement.work.composer,
            }
        result = row["resolution"]
        content = None
        if row["status"] == "AVAILABLE":
            content = capture_content(result.edition.edition_id, verify=verify)
            available_count += 1
            for item in content["inputs"]:
                sources[item["file_id"]] = item["byte_size"]
            if (
                available_count > 1000
                or len(sources) > 16
                or sum(sources.values()) > min(settings.PDF_MAX_BYTES, 104_857_600)
            ):
                raise ValidationError("Conductor export input bound exceeded.")
        elif row["status"] not in {"RESERVE", "MISSING"}:
            blocking += 1
        cells.append(
            {
                "position_id": str(position.pk),
                "participant_id": str(conductor.pk),
                "status": row["status"],
                "content": content,
            }
        )
    return {
        "schema": 4,
        "project": str(project_id),
        "revision": conductor.project.revision,
        "project_name": conductor.project.name,
        "blocking": blocking,
        "positions": positions,
        "participants": [{"id": str(conductor.pk), "name": conductor.display_name, "score_role": conductor.score_role}],
        "cells": cells,
        "dependencies": {},
        "piece_metadata": piece_metadata,
        "score_print_policy": "ORIGINAL",
        "output_variant": "READING",
        "options": {"layout": "REGULAR", "width_mm": 210, "height_mm": 297, "cover_enabled": False, "cover_title": ""},
    }


def token(payload, actor):
    actor = reviewer(actor)

    return signing.dumps(
        {"sha256": fingerprint(payload), "actor": str(actor.pk), "request": str(uuid.uuid4())}, salt=SALT, compress=True
    )


def authorize(project_id, conductor_id, authorization, *, actor, acknowledgements=(), output_variant="READING"):
    actor = reviewer(actor)
    try:
        signed = signing.loads(authorization, salt=SALT, max_age=1800)
    except signing.BadSignature:
        raise ValidationError("Conductor authorization is invalid or expired.") from None
    try:
        request_id = uuid.UUID(signed["request"])
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ValidationError("Conductor request identity is invalid.") from None
    payload = report(project_id, conductor_id)
    if (
        not isinstance(signed, dict)
        or signed.get("actor") != str(actor.pk)
        or signed.get("sha256") != fingerprint(payload)
        or payload["blocking"]
        or output_variant not in {"READING", "PRINT", "FORSCORE"}
    ):
        raise ValidationError("Conductor preflight changed or contains unresolved choices.")
    missing = {f"{c['position_id']}:{c['participant_id']}" for c in payload["cells"] if c["status"] == "MISSING"}
    if set(acknowledgements) != missing or len(acknowledgements) != len(missing):
        raise ValidationError("Acknowledge every missing conductor score.")
    payload["output_variant"] = output_variant
    with transaction.atomic():
        if not Project.objects.filter(pk=project_id, status="ACTIVE", revision=payload["revision"]).update(
            revision=F("revision")
        ):
            raise ValidationError("Project changed during authorization.")
        current = report(project_id, conductor_id, verify=False)
        current["output_variant"] = output_variant
        if current != payload:
            raise ValidationError("Score preflight changed during authorization.")
        existing = GenerationRun.objects.select_related("snapshot").filter(snapshot__request_id=request_id).first()
        if existing:
            if existing.snapshot.actor_id != actor.pk or existing.snapshot.payload != payload:
                raise ValidationError("Conductor request was already used for different output.")
            return existing
        snapshot = GenerationSnapshot.objects.create(
            request_id=request_id,
            project_id=project_id,
            project_revision=payload["revision"],
            kind="CONDUCTOR",
            actor=actor,
            payload=payload,
            sha256=fingerprint(payload),
            preflight_sha256=fingerprint(payload),
            acknowledgements=list(acknowledgements),
        )
        for cell in payload["cells"]:
            if cell["content"]:
                SnapshotConductorInput.objects.create(
                    snapshot=snapshot,
                    conductor_id=conductor_id,
                    position_id=cell["position_id"],
                    confirmation_id=cell["content"]["confirmation_id"],
                    payload=cell["content"],
                )
        job = queue.enqueue("GENERATE", {"snapshot_id": str(snapshot.pk), "sha256": snapshot.sha256})
        return GenerationRun.objects.create(snapshot=snapshot, job=job)


def load_pins(snapshot, checkpoint=lambda: None, *, verify_source=None):
    pins = list(snapshot.conductor_inputs.all())
    expected = {
        (c["position_id"], c["participant_id"]): c["content"] for c in snapshot.payload["cells"] if c["content"]
    }
    if len(pins) != len(expected) or snapshot.inputs.exists() or snapshot.content_inputs.exists():
        raise ValidationError("Conductor pin inventory mismatch.")
    for pin in pins:
        checkpoint()
        if expected.get((str(pin.position_id), str(pin.conductor_id))) != pin.payload:
            raise ValidationError("Conductor pin identity mismatch.")
        pin.full_clean()
        load_content(pin.payload, verify_source=verify_source)
    return pins


def pieces(snapshot, pins, person, processor):
    by_position = {str(pin.position_id): pin for pin in pins if str(pin.conductor_id) == person["id"]}
    cells = {cell["position_id"]: cell for cell in snapshot.payload["cells"] if cell["participant_id"] == person["id"]}
    available = [
        position for position in snapshot.payload["positions"] if cells[position["id"]]["status"] == "AVAILABLE"
    ]
    rendered = iter(
        render_editions(
            [load_content(by_position[position["id"]].payload) for position in available],
            [position["title"] for position in available],
            processor,
        )
    )
    result = []
    for position in snapshot.payload["positions"]:
        cell = cells[position["id"]]
        if cell["status"] == "AVAILABLE":
            piece = next(rendered)
            piece["number"] = position["order"]
            result.append(piece)
        else:
            result.append(
                {"number": position["order"], "title": position["title"], "state": cell["status"], "data": None}
            )
    return result
