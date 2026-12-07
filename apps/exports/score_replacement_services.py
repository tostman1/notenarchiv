"""Validate typed conductor identities before physical insertion planning."""

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.utils.translation import gettext_lazy as _

from apps.archive.content_contract import confirmed_content_edition
from apps.exports.content_inputs import load_content


def _selection(snapshot, position, conductor_id):
    if snapshot.kind != "CONDUCTOR" or snapshot.payload.get("schema") != 4:
        raise ValidationError("Conductor replacement requires a retained score snapshot.")
    cell = next(
        row
        for row in snapshot.payload["cells"]
        if row["position_id"] == position["id"] and row["participant_id"] == conductor_id
    )
    if cell["status"] != "AVAILABLE" or not cell["content"]:
        raise ValidationError("A missing score cannot replace confirmed historical music.")
    content = load_content(cell["content"], verify=False)
    if content.part_id is not None or not content.score_metadata:
        raise ValidationError("An instrumental part cannot replace a conductor score.")
    if str(content.arrangement_id) != position["arrangement"]:
        raise ValidationError("The score does not match its pinned arrangement.")
    return content


def validate(original, replacement, number):
    """Return the updated occurrence only for an exact eligible score identity."""
    old, new = original.run.snapshot, replacement.run.snapshot
    try:
        if (
            original.variant != "PRINT"
            or replacement.variant != "PRINT"
            or replacement.created_at <= original.created_at
            or not old.project_id
            or old.project_id != new.project_id
            or not original.conductor_id
            or original.conductor_id != replacement.conductor_id
            or original.participant_id is not None
            or replacement.participant_id is not None
        ):
            raise ValidationError("Replacement requires the exact project and conductor.")
        old.full_clean()
        new.full_clean()
        person = str(original.conductor_id)
        position = next(row for row in old.payload["positions"] if row["order"] == number)
        updated = next(row for row in new.payload["positions"] if row["id"] == position["id"])
        previous = _selection(old, position, person)
        current = _selection(new, updated, person)
        eligible = confirmed_content_edition(current.edition_id)
        if eligible != current:
            raise ValidationError("The replacement revision is no longer the confirmed current revision.")
        incompatible = (
            previous.arrangement_id != current.arrangement_id
            or previous.score_metadata["role"] != current.score_metadata["role"]
            or previous.score_metadata["completeness"] != current.score_metadata["completeness"]
            or previous.score_metadata["pitch"] != current.score_metadata["pitch"]
        )
    except (KeyError, StopIteration, TypeError, ValueError, ObjectDoesNotExist, ValidationError, OSError):
        raise ValidationError(
            _("Partiturzuordnung oder bestätigte Fassung passen nicht. Wählen Sie einen separaten Auszug."),
            code="REPLACEMENT_INPUT_UNAVAILABLE",
        ) from None
    if incompatible:
        raise ValidationError(
            _(
                "Partiturfassung nicht einlegekompatibel. "
                "Wählen Sie einen separaten Auszug oder vollständigen Neudruck."
            ),
            code="REPLACEMENT_INCOMPATIBLE",
        )
    return updated
