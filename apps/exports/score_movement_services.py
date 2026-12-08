"""Reviewed historical boundaries, never inferred from OCR movement labels."""

from itertools import islice

from django.core.exceptions import ValidationError

from apps.exports.models import ExportArtifact, ScoreMovementBoundary
from apps.exports.reprint import extract, historical_score_pages


def record(artifact_id, *, actor, label, pages, visually_reviewed):
    artifact = ExportArtifact.objects.select_related("run__snapshot").get(pk=artifact_id)
    indices = historical_score_pages(artifact.manifest, pages)
    boundary = ScoreMovementBoundary(
        artifact=artifact,
        actor=actor,
        label=label,
        pages=[index + 1 for index in indices],
        artifact_sha256=artifact.sha256,
        visually_reviewed=visually_reviewed,
    )
    boundary.full_clean()
    # Verify exact historical output bytes outside the short metadata write.
    extract(artifact, indices)
    boundary.save()
    return boundary


def select(artifact_id, movement_ids):
    ids = list(islice(movement_ids, 101))
    if not 1 <= len(ids) <= 100 or len(set(ids)) != len(ids):
        raise ValidationError("Select bounded distinct reviewed movements.")
    boundaries = list(ScoreMovementBoundary.objects.filter(artifact_id=artifact_id, pk__in=ids))
    if len(boundaries) != len(ids):
        raise ValidationError("Movement selection must belong to this exact historical artifact.")
    pages = []
    for boundary in boundaries:
        boundary.full_clean()
        pages.extend(boundary.pages)
    if len(pages) != len(set(pages)):
        raise ValidationError("Selected movement boundaries overlap; review the exact page selection.")
    artifact = ExportArtifact.objects.get(pk=artifact_id)
    return historical_score_pages(artifact.manifest, sorted(pages))
