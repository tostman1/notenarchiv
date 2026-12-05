"""Explicit actor-bound print authorization preserves exact previous reading inputs."""

import copy
from uuid import UUID, uuid4

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.exports.models import (
    GenerationRun,
    GenerationSnapshot,
    SnapshotContentInput,
    SnapshotInput,
    SnapshotParticipant,
    SnapshotPosition,
    SnapshotProjectContentInput,
)
from apps.exports.snapshot_services import load_pinned_inputs
from apps.jobs.services import queue
from apps.printing.models import PrintTemplate
from apps.projects.preflight_services import fingerprint
from apps.projects.services import reviewer

SALT = "exports.print.v1"


def token(snapshot, actor, template=None):
    value = {"source": str(snapshot.pk), "sha256": snapshot.sha256, "actor": str(actor.pk), "request": str(uuid4())}
    if template is not None:
        value["template"] = {"id": template.pk, "sha256": fingerprint(template.pin())}
    return signing.dumps(
        value,
        salt=SALT,
    )


def _authorization(snapshot, authorization, actor):
    actor = reviewer(actor)
    try:
        value = signing.loads(authorization, salt=SALT, max_age=1800)
    except signing.BadSignature:
        raise ValidationError(_("Druckfreigabe abgelaufen oder ungültig.")) from None
    if (
        not isinstance(value, dict)
        or value.get("source") != str(snapshot.pk)
        or value.get("sha256") != snapshot.sha256
        or value.get("actor") != str(actor.pk)
        or (not value.get("template") and snapshot.payload["options"]["layout"] != "REGULAR")
        or snapshot.payload.get("output_variant") == "PRINT"
    ):
        raise ValidationError(_("Druckfreigabe passt nicht zu den festen Eingaben; erneut prüfen."))
    try:
        UUID(value["request"])
    except (KeyError, ValueError, TypeError):
        raise ValidationError(_("Ungültige Druckfreigabe.")) from None
    return value, actor


def _template(value):
    if "template" not in value:
        return None
    selected = value["template"]
    template = PrintTemplate.objects.filter(pk=selected["id"]).first()
    if not template or fingerprint(template.pin()) != selected["sha256"]:
        raise ValidationError(_("Die Druckvorlage wurde geändert. Bitte erneut auswählen."))
    return template.pin()


def _reading(snapshot):
    from apps.exports.generation import verified_complete

    if not verified_complete(snapshot.run):
        raise ValidationError(_("Die vollständige Lese-PDF ist nicht verfügbar."))


def _plan_artifact(artifact, settings):
    from core.pdf.imposition import impose
    from core.pdf.printing import logical_pieces
    from core.pdf.types import Limits, PageInfo

    try:
        pages = [
            PageInfo(**(page | {"media_box": tuple(page["media_box"]), "crop_box": tuple(page["crop_box"])}))
            for page in artifact.manifest["pages"]
        ]
        reading = logical_pieces(pages, artifact.manifest["origins"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValidationError(
            _("Geometriedaten fehlen. Bitte die Leseausgabe aus den festen Eingaben neu erstellen.")
        ) from exc
    pieces = tuple(
        piece
        for piece in reading
        if (
            (piece.kind != "COVER" or settings["include_cover"])
            and (piece.kind != "CONTENTS" or settings["include_contents"] or artifact.run.snapshot.kind == "CONTENTS")
        )
    )
    return impose(pieces, settings, mode=artifact.run.snapshot.kind, maximum_pages=Limits().max_pages)


def preview_print(snapshot, authorization, actor, artifact_id=None):
    value, _actor = _authorization(snapshot, authorization, actor)
    pin = _template(value)
    if pin is None:
        raise ValidationError(_("Bitte eine Druckvorlage auswählen."))
    _reading(snapshot)
    artifacts = list(snapshot.run.artifacts.order_by("pk"))
    artifact = next((item for item in artifacts if str(item.pk) == artifact_id), artifacts[0])
    return pin, artifacts, artifact, _plan_artifact(artifact, pin["configuration"])


def authorize_print(snapshot_id, authorization, actor):
    snapshot = GenerationSnapshot.objects.get(pk=snapshot_id)
    value, actor = _authorization(snapshot, authorization, actor)
    snapshot, pins = load_pinned_inputs(snapshot_id)
    _reading(snapshot)
    existing = GenerationSnapshot.objects.filter(
        request_id=value["request"], source_snapshot=snapshot, actor=actor
    ).first()
    if existing is not None:
        return existing.run
    # Check every personal output before enqueueing. Writer-lock work below is metadata only.
    pin = _template(value)
    if pin is not None:
        for artifact in snapshot.run.artifacts.all():
            _plan_artifact(artifact, pin["configuration"])
    payload = copy.deepcopy(snapshot.payload)
    payload["output_variant"] = "PRINT"
    with transaction.atomic():
        from django.db.models import F

        if snapshot.project_id:
            from apps.projects.models import Project

            Project.objects.filter(pk=snapshot.project_id).update(revision=F("revision"))
        elif snapshot.payload.get("schema") == 2:
            from apps.catalog.models import Arrangement

            Arrangement.objects.filter(pk=pins[0].payload["arrangement_id"]).update(revision=F("revision"))
        else:
            from apps.archive.models import ArchiveFile

            ArchiveFile.objects.filter(pk=pins[0].archive_file_id).update(revision=F("revision"))
        existing = GenerationSnapshot.objects.filter(request_id=value["request"]).first()
        if existing:
            if existing.source_snapshot_id != snapshot.pk or existing.actor_id != actor.pk:
                raise ValidationError(_("Druckfreigabe bereits anders verwendet."))
            return existing.run
        if pin is not None:
            payload["print_template"] = _template(value)
        target = GenerationSnapshot.objects.create(
            request_id=value["request"],
            project_id=snapshot.project_id,
            project_revision=snapshot.project_revision,
            kind=snapshot.kind,
            payload=payload,
            sha256=fingerprint(payload),
            preflight_sha256=fingerprint(payload),
            actor=actor,
            acknowledgements=snapshot.acknowledgements,
            source_snapshot=snapshot,
        )
        for model, related in (
            (SnapshotParticipant, "participants"),
            (SnapshotPosition, "positions"),
            (SnapshotInput, "inputs"),
            (SnapshotContentInput, "content_inputs"),
            (SnapshotProjectContentInput, "project_content_inputs"),
        ):
            for pin in getattr(snapshot, related).all():
                fields = {
                    f.attname: getattr(pin, f.attname)
                    for f in pin._meta.fields
                    if f.name not in {"id", "created_at", "snapshot"}
                }
                model.objects.create(snapshot=target, **fields)
        job = queue.enqueue("GENERATE", {"snapshot_id": str(target.pk), "sha256": target.sha256})
        return GenerationRun.objects.create(snapshot=target, job=job)
