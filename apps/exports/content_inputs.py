"""Versioned content authorization inputs; historical reads never select a newer edition."""

from dataclasses import asdict
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive.content_contract import ResolvedContentEdition, confirmed_content_edition, reference_input
from apps.archive.content_manifest import manifest_fingerprint
from apps.archive.content_models import ContentConfirmation, ContentEdition, ContentEditionRevision
from apps.archive.content_services import _latest
from apps.archive.library_services import verify_processed_publication, verify_publication
from apps.catalog.models import Arrangement

SCHEMA = "confirmed-content-inputs-v1"
SCORE_SCHEMA = "confirmed-score-inputs-v1"
PROCESSED_SCHEMA = "confirmed-content-inputs-v2"
PROCESSED_SCORE_SCHEMA = "confirmed-score-inputs-v2"


def _entry(item):
    entry = asdict(item)
    if item.processed_selection_id is None:
        entry.pop("processed_selection_id")
    return {
        key: str(value) if isinstance(value, UUID) else list(value) if isinstance(value, tuple) else value
        for key, value in entry.items()
    }


def _schema(inputs, *, score):
    if any(item.processed_selection_id is not None for item in inputs):
        return PROCESSED_SCORE_SCHEMA if score else PROCESSED_SCHEMA
    return SCORE_SCHEMA if score else SCHEMA


def capture_content(edition_id, *, using="default", verify=True):
    """Verify outside the writer lock, then pin the exact confirmation and ordered inputs."""
    resolved = confirmed_content_edition(edition_id, using=using, verify=verify)
    with transaction.atomic(using=using):
        if (
            not Arrangement.objects.using(using)
            .filter(pk__in=ContentEdition.objects.using(using).filter(pk=edition_id).values("arrangement_id"))
            .update(revision=F("revision"))
        ):
            raise ValidationError("Content edition is unavailable.")
        current = confirmed_content_edition(edition_id, using=using, verify=False)
        if current != resolved:
            raise ValidationError("Content changed during authorization.")
        revision = ContentEditionRevision.objects.using(using).filter(edition_id=edition_id).order_by("-number").first()
        if revision is None:
            raise ValidationError("Content revision is unavailable.")
        _latest(revision, using)
        confirmation = (
            ContentConfirmation.objects.using(using)
            .filter(inspection__revision=revision)
            .order_by("created_at", "id")
            .first()
        )
        if confirmation is None:
            raise ValidationError("Exact content confirmation is required.")
        payload = {
            "schema": _schema(resolved.inputs, score=resolved.score_metadata is not None),
            "edition_id": str(resolved.edition_id),
            "arrangement_id": str(resolved.arrangement_id),
            "part_id": str(resolved.part_id) if resolved.part_id is not None else None,
            "revision_id": str(revision.pk),
            "fingerprint": revision.fingerprint,
            "confirmation_id": str(confirmation.pk),
            "inputs": [_entry(item) for item in resolved.inputs],
        }
        if resolved.score_metadata is not None:
            payload["score_metadata"] = resolved.score_metadata
        return payload


def load_content(payload, *, using="default", verify=True, verify_source=None):
    """Validate historical relational evidence and bytes without latest-revision eligibility."""
    keys = {
        "schema",
        "edition_id",
        "arrangement_id",
        "part_id",
        "revision_id",
        "fingerprint",
        "confirmation_id",
        "inputs",
    }
    score = isinstance(payload, dict) and payload.get("schema") in (SCORE_SCHEMA, PROCESSED_SCORE_SCHEMA)
    if score:
        keys.add("score_metadata")
    if (
        not isinstance(payload, dict)
        or set(payload) != keys
        or payload["schema"]
        not in (
            SCHEMA,
            SCORE_SCHEMA,
            PROCESSED_SCHEMA,
            PROCESSED_SCORE_SCHEMA,
        )
    ):
        raise ValidationError("Invalid content input schema.")
    confirmation = (
        ContentConfirmation.objects.using(using)
        .select_related("inspection__revision__edition")
        .filter(pk=payload["confirmation_id"])
        .first()
    )
    if confirmation is None:
        raise ValidationError("Historical content confirmation is unavailable.")
    revision = confirmation.inspection.revision
    edition = revision.edition
    if (
        str(revision.pk) != payload["revision_id"]
        or revision.fingerprint != payload["fingerprint"]
        or confirmation.inspection.fingerprint != revision.fingerprint
        or confirmation.inspection.visually_reviewed is not True
        or confirmation.actor_id != confirmation.inspection.reviewer_id
        or manifest_fingerprint(revision.manifest) != revision.fingerprint
        or str(edition.pk) != payload["edition_id"]
        or str(edition.arrangement_id) != payload["arrangement_id"]
        or (str(edition.part_id) if edition.part_id is not None else None) != payload["part_id"]
        or score != bool(edition.score_role)
        or (score and payload["score_metadata"] != edition.score_metadata)
    ):
        raise ValidationError("Historical content identity mismatch.")
    references = list(
        revision.references.select_related(
            "archive_file",
            "logical_page_revision__source_page",
            "logical_page_revision__region_revision__region__source_page",
            "logical_page_revision__processed_selection",
        ).order_by("sequence")
    )
    if not isinstance(payload["inputs"], list) or not references or len(references) != len(payload["inputs"]):
        raise ValidationError("Historical content inventory mismatch.")
    inputs = []
    verified = set()
    for sequence, (reference, entry) in enumerate(zip(references, payload["inputs"], strict=True)):
        reference.validate_input(historical=True)
        file = reference.archive_file
        item = reference_input(reference)
        if reference.sequence != sequence or entry != _entry(item):
            raise ValidationError("Historical ordered input mismatch.")
        selection = getattr(reference.logical_page_revision, "processed_selection", None)
        operation = selection.page.publication if selection is not None else None
        key = (file.pk, operation.pk if operation is not None else None)
        if verify and key not in verified:
            if operation is not None:
                available = (
                    verify_source(file, operation=operation)
                    if verify_source
                    else verify_processed_publication(file, operation)
                )
                if not available:
                    raise ValidationError(
                        "Historical processed derivative is missing or failed integrity verification."
                    )
            elif not (verify_source or verify_publication)(file):
                raise ValidationError("Historical publication integrity failed.")
            verified.add(key)
        inputs.append(item)
    if payload["schema"] != _schema(inputs, score=score):
        raise ValidationError("Historical coordinate-space schema mismatch.")
    return ResolvedContentEdition(
        edition.pk, edition.arrangement_id, edition.part_id, tuple(inputs), score_metadata=edition.score_metadata
    )
