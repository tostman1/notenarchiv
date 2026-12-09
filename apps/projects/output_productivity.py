"""Advisory output freshness and exact recorded print-volume facts; no regeneration."""

from django.core.exceptions import ValidationError

from apps.exports.library_services import stale_reasons
from apps.exports.models import ExportArtifact


def recorded_sheet_count(manifest, variant):
    """Count recorded physical identities, never infer duplex from PDF parity."""
    if variant != "PRINT" or not isinstance(manifest, dict):
        return None
    plan = manifest.get("print_plan")
    if not isinstance(plan, dict):
        return None
    faces = plan.get("sheets")
    if not isinstance(faces, list) or not faces or len(faces) > 2000:
        return None
    if not all(isinstance(face, dict) for face in faces):
        return None
    if plan.get("schema") == 1:
        return len(faces)
    if plan.get("schema") == 2:
        numbers = [face.get("sheet_number") for face in faces]
        if all(type(number) is int and number > 0 for number in numbers):
            return len(set(numbers))
    return None


def output_advice(project_id):
    artifacts = list(
        ExportArtifact.objects.filter(run__snapshot__project_id=project_id, run__completion__isnull=False)
        .select_related("run__snapshot", "participant", "conductor")
        .order_by("-created_at", "pk")[:201]
    )
    if len(artifacts) > 200:
        raise ValidationError("Output comparison exceeds the bounded 200-artifact limit.")
    result = []
    for artifact in artifacts:
        reasons = stale_reasons(artifact)
        physical_sheets = recorded_sheet_count(artifact.manifest, artifact.variant)
        result.append(
            {
                "artifact_id": str(artifact.pk),
                "participant_id": str(artifact.participant_id) if artifact.participant_id else None,
                "conductor_id": str(artifact.conductor_id) if artifact.conductor_id else None,
                "name": artifact.manifest.get("participant_name", ""),
                "revision": artifact.run.snapshot.project_revision,
                "potentially_outdated": bool(reasons),
                "reasons": reasons,
                "physical_sheets": physical_sheets,
                "recommendation": "REVIEW_CURRENT_PREFLIGHT" if reasons else "RETAIN_HISTORICAL_OUTPUT",
            }
        )
    return result
