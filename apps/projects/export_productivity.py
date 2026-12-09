"""Bounded grouped preparation using existing resolution and preflight contracts.

Counts are logical music pages, not imposed sheets or a printer submission. The
complete common list remains intact for every selected recipient.
"""

from itertools import islice
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.exports.conductor_export_services import report as conductor_report
from apps.projects import models as m
from apps.projects.preflight_services import build_report

MAX_RECIPIENTS = 100


def _ids(values):
    try:
        selected = tuple(UUID(str(value)) for value in islice(values, MAX_RECIPIENTS + 1))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(_("Ungültige Empfängerauswahl.")) from None
    if len(selected) > MAX_RECIPIENTS or len(set(selected)) != len(selected):
        raise ValidationError(_("Empfängerauswahl zu groß oder mehrfach angegeben."))
    return selected


def logical_volume(payload):
    """Count ordered logical occurrences, retaining explicit unknown page counts."""
    pages, unknown, missing, blocked = 0, 0, 0, 0
    documents = payload.get("documents", {})
    for cell in payload["cells"]:
        status = cell["status"]
        if cell.get("blocking"):
            blocked += 1
            continue
        if status == "RESERVE":
            continue
        if status == "MISSING":
            missing += 1
            continue
        if status not in {"AVAILABLE", "SUBSTITUTED"}:
            blocked += 1
            continue
        content = cell.get("content")
        if content:
            # Repeated source pages are distinct retained logical occurrences.
            pages += len(content["inputs"])
        else:
            inspection = documents.get(str(cell.get("file_id")))
            if inspection and "pages" in inspection and not inspection.get("error"):
                pages += len(inspection["pages"])
            else:
                unknown += 1
    return {
        "logical_music_pages": pages,
        "unknown_music_units": unknown,
        "missing_music_units": missing,
        "blocked_music_units": blocked,
        "physical_sheets": None,
        "includes_cover_contents_placeholders": False,
        "exact": not (unknown or missing or blocked),
    }


def prepare_group(project_id, *, participant_ids=(), conductor_ids=()):
    """Read-only preparation; never acknowledge missing music or enqueue work."""
    participants, conductors = _ids(participant_ids), _ids(conductor_ids)
    if not participants and not conductors or len(participants) + len(conductors) > MAX_RECIPIENTS:
        raise ValidationError(_("Wählen Sie 1 bis 100 Empfänger für vollständige Mappen."))
    if m.ProjectParticipant.objects.filter(project_id=project_id, active=True, pk__in=participants).count() != len(
        participants
    ) or m.ProjectConductor.objects.filter(project_id=project_id, active=True, pk__in=conductors).count() != len(
        conductors
    ):
        raise ValidationError(_("Empfänger müssen zum aktiven Projekt gehören."))
    reports = []
    if participants:
        preflight = build_report(project_id, participant_ids=participants, include_content=True)
        payload = preflight.payload
        blocked_keys = {
            (str(cell["resolution"].position_id), str(cell["resolution"].participant_id))
            for row in preflight.rows
            for cell in row["cells"]
            if cell["blocking"]
        }
        checked_cells = [
            cell | {"blocking": (cell["position_id"], cell["participant_id"]) in blocked_keys}
            for cell in payload["cells"]
        ]
        for participant in payload["participants"]:
            personal = payload | {
                "cells": [cell for cell in checked_cells if cell["participant_id"] == participant["id"]]
            }
            reports.append({"kind": "PARTICIPANT", "recipient": participant, "volume": logical_volume(personal)})
        project_revision = payload["revision"]
    else:
        project_revision = m.Project.objects.get(pk=project_id, status="ACTIVE").revision
    for conductor_id in conductors:
        payload = conductor_report(project_id, conductor_id)
        if payload["revision"] != project_revision:
            raise ValidationError(_("Projekt während der Vorbereitung geändert; erneut prüfen."))
        reports.append(
            {"kind": "CONDUCTOR", "recipient": payload["participants"][0], "volume": logical_volume(payload)}
        )
    if not m.Project.objects.filter(pk=project_id, status="ACTIVE", revision=project_revision).exists():
        raise ValidationError(_("Projekt während der Vorbereitung geändert; erneut prüfen."))
    return {"project_id": str(project_id), "revision": project_revision, "recipients": reports}
