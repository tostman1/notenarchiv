"""Atomic shared-list confirmation; durable retries never replay mutations."""

import re
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils.translation import gettext as _

from apps.projects import list_services, services
from apps.projects import models as m
from apps.projects.numbered_import_decision_validation import frozen_decision_slots, validate_decision
from apps.projects.numbered_import_models import _id_list
from core.numbered_folder_decisions import MAX_SLOTS


def validate_receipt(receipt):
    """Match the original committed insertions, independent of later project edits."""
    decision, proposal, revision = receipt.decision, receipt.proposal, receipt.project_revision
    _id_list(receipt.position_ids, "position_ids")
    error = ValidationError(_("Der gespeicherte Importbeleg ist beschädigt."))
    if (
        not 1 <= len(receipt.position_ids) <= MAX_SLOTS
        or decision.proposal_id != proposal.pk
        or decision.digest != receipt.decision_digest
        or proposal.captured_project_revision != receipt.expected_revision
        or revision.project_id != proposal.project_id
        or revision.revision != receipt.expected_revision + 1
        or revision.event != "NUMBERED_IMPORT_CONFIRMED"
        or revision.actor_id != receipt.creator_id
    ):
        raise error
    slots = frozen_decision_slots(decision)
    if len(receipt.position_ids) != len(slots):
        raise error
    insertions = list(
        m.PositionChange.objects.filter(project_id=revision.project_id, project_revision=revision.revision)
        .order_by("selected_order")
        .values_list(
            "position_id", "selected_order", "selected_arrangement_id", "event", "actor_id", "selected_active"
        )[: MAX_SLOTS + 1]
    )
    expected = [
        (UUID(position), slot.order, slot.arrangement_id, "INSERTED", receipt.creator_id, True)
        for position, slot in zip(receipt.position_ids, slots, strict=True)
    ]
    if insertions != expected:
        raise error


def confirm_import(project_id, proposal_id, decision_id, *, actor, expected_revision, token, decision_digest):
    """Bind retries to all original inputs, including actor, before stale checks.

    The first database statement in the transaction takes the project writer
    boundary without changing its revision. Revalidation MUST precede edit's
    revision increment. No archive/PDF mutation or filesystem operation occurs.
    """
    try:
        project_id, proposal_id, decision_id, token = (
            UUID(str(value)) for value in (project_id, proposal_id, decision_id, token)
        )
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(_("Ungültige Importkennung.")) from None
    if type(expected_revision) is not int or expected_revision < 1:
        raise services.ProjectConflict()
    if type(decision_digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", decision_digest):
        raise ValidationError(_("Ungültiger Entscheidungsnachweis."))
    with transaction.atomic():
        if not m.Project.objects.filter(pk=project_id).update(revision=F("revision")):
            raise services.ProjectConflict()
        user = services.reviewer(actor)
        receipts = list(
            m.NumberedImportReceipt.objects.filter(
                Q(token=token) | Q(decision_id=decision_id) | Q(proposal_id=proposal_id)
            ).select_related("proposal")
        )
        if receipts:
            receipt = receipts[0]
            if len(receipts) != 1 or (
                receipt.token != token
                or receipt.decision_id != decision_id
                or receipt.proposal_id != proposal_id
                or receipt.proposal.project_id != project_id
                or receipt.expected_revision != expected_revision
                or receipt.decision_digest != decision_digest
                or receipt.creator_id != user.pk
            ):
                raise ValidationError(_("Die Bestätigung stimmt nicht mit dem gespeicherten Import überein."))
            validate_receipt(receipt)
            return receipt
        try:
            decision = m.NumberedImportDecision.objects.select_related("proposal").get(
                pk=decision_id, proposal_id=proposal_id, proposal__project_id=project_id
            )
        except m.NumberedImportDecision.DoesNotExist:
            raise ValidationError(_("Die Entscheidung gehört nicht zu diesem Import.")) from None
        if expected_revision != decision.proposal.captured_project_revision:
            raise services.ProjectConflict()
        if decision_digest != decision.digest:
            raise ValidationError(_("Der Entscheidungsnachweis wurde geändert."))
        if m.ProjectPosition.objects.filter(project_id=project_id).exists():
            raise ValidationError(_("Import nur in ein Projekt ohne bisherige Stücklistenpositionen möglich."))
        compiled = validate_decision(decision.pk)
        with services.edit(project_id, expected_revision, actor=user, event="NUMBERED_IMPORT_CONFIRMED") as project:
            rows = []
            for slot in compiled.slots:
                row = m.ProjectPosition.objects.create(
                    project=project, order=slot.order, arrangement_id=slot.arrangement_id
                )
                list_services._history(project, row, user, "INSERTED")
                rows.append(row)
        revision = m.ProjectRevision.objects.get(project=project, revision=project.revision)
        return m.NumberedImportReceipt.objects.create(
            proposal=decision.proposal,
            decision=decision,
            token=token,
            creator=user,
            expected_revision=expected_revision,
            decision_digest=decision_digest,
            project_revision=revision,
            position_ids=[str(row.pk) for row in rows],
        )
