"""Historical schema-3 cell reader; never consult current edition preferences."""

from django.core.exceptions import ValidationError

from apps.exports.content_inputs import load_content


def load_project_content_pins(
    snapshot, *, checkpoint=lambda: None, position_ids=None, participant_ids=None, verify_source=None
):
    from apps.projects.preflight_services import fingerprint

    snapshot.full_clean()
    if snapshot.sha256 != fingerprint(snapshot.payload) or snapshot.preflight_sha256 != snapshot.sha256:
        raise ValidationError("Project content snapshot fingerprint mismatch.")
    if snapshot.payload.get("schema") != 3 or snapshot.kind not in {"FULL", "EXCERPT"}:
        raise ValidationError("Unsupported project content snapshot schema.")
    pins = snapshot.project_content_inputs.select_related(
        "confirmation__inspection__revision", "position", "participant"
    )
    if position_ids is not None:
        position_ids = {str(value) for value in position_ids}
        pins = pins.filter(position_id__in=position_ids)
    if participant_ids is not None:
        participant_ids = {str(value) for value in participant_ids}
        pins = pins.filter(participant_id__in=participant_ids)
    expected = set()
    for cell in snapshot.payload.get("cells", []):
        if "content" not in cell:
            continue
        key = (cell["position_id"], cell["participant_id"])
        if (position_ids is not None and key[0] not in position_ids) or (
            participant_ids is not None and key[1] not in participant_ids
        ):
            continue
        if key in expected:
            raise ValidationError("Duplicate project content cell.")
        expected.add(key)
    pins = list(pins[:5001])
    if len(pins) != len(expected) or len(pins) > 5000:
        raise ValidationError("Project content pin inventory mismatch.")
    resolved = {}
    for pin in pins:
        checkpoint()
        key = (str(pin.position_id), str(pin.participant_id))
        if key not in expected or key in resolved:
            raise ValidationError("Unexpected project content cell pin.")
        pin.full_clean()
        resolved[key] = load_content(pin.payload, using=snapshot._state.db or "default", verify_source=verify_source)
        checkpoint()
    return resolved
