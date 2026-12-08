"""Read-only inspection preview pinned to a saved region-content manifest."""

from django.http import Http404

from apps.archive import models as m
from apps.archive.content_manifest import manifest_fingerprint
from apps.archive.preview_services import mixed_logical_sequence, region_sequence, whole_page_sequence
from apps.archive.processed_content_services import MAX_PROCESSED_OCCURRENCES


def proposal_context(file, revision_id):
    """Validate the persisted single-publication region manifest without rendering."""
    if file.kind not in ("BASE", "DERIVATIVE"):
        raise Http404
    revision = m.ContentEditionRevision.objects.filter(pk=revision_id).first()
    if revision is None or revision.fingerprint != manifest_fingerprint(revision.manifest):
        raise Http404
    maximum = MAX_PROCESSED_OCCURRENCES if file.kind == "DERIVATIVE" else 500
    references = list(
        revision.references.select_related(
            "logical_page_revision__region_revision", "logical_page_revision__source_page"
        ).order_by("sequence")[: maximum + 1]
    )
    if not 1 <= len(references) <= maximum or len(references) != len(revision.manifest):
        raise Http404
    identifiers = []
    for reference in references:
        reference.validate_input()
        logical = reference.logical_page_revision
        if (
            reference.archive_file_id != file.pk
            or reference.file_revision != file.revision
            or logical.orientation not in (0, 90, 180, 270)
        ):
            raise Http404
        if file.kind == "DERIVATIVE":
            identifiers.append(logical.processed_selection.pk)
        elif logical.region_revision_id:
            if logical.content_bounds_points != logical.region_revision.bounds_points:
                raise Http404
            identifiers.append(logical.region_revision_id)
        elif logical.source_page_id and logical.content_bounds_points == [
            float(value) * logical.source_page.user_unit for value in logical.source_page.effective_crop_box
        ]:
            identifiers.append(None)
        else:
            raise Http404
    if file.kind == "BASE" and any(identifier is not None for identifier in identifiers) and len(identifiers) > 16:
        raise Http404
    return revision, identifiers


def proposal_preview(file, revision_id):
    """Render the stored occurrence order, never a newly submitted selection."""
    revision, identifiers = proposal_context(file, revision_id)
    if file.kind == "DERIVATIVE":
        from apps.archive.preview_services import preview_bytes
        from apps.archive.processed_content_services import preview_processor

        with preview_processor() as processor:
            data = preview_bytes(file)
            selections = [
                {"input": 0, "page": page, "bounds": bounds, "orientation": orientation}
                for page, bounds, orientation in revision.references.order_by("sequence").values_list(
                    "logical_page_revision__processed_selection__page__source_page__page_index",
                    "logical_page_revision__processed_selection__bounds_points",
                    "logical_page_revision__orientation",
                )
            ]
            return processor.logical_pages([data], selections)
    orientations = list(
        revision.references.order_by("sequence").values_list("logical_page_revision__orientation", flat=True)[:500]
    )
    if any(identifier is None for identifier in identifiers) and any(
        identifier is not None for identifier in identifiers
    ):
        logical_revisions = [
            reference.logical_page_revision
            for reference in revision.references.select_related(
                "logical_page_revision__source_page", "logical_page_revision__region_revision__region__source_page"
            ).order_by("sequence")[:16]
        ]
        return mixed_logical_sequence(file, logical_revisions)
    if all(identifier is None for identifier in identifiers):
        indices = list(
            revision.references.order_by("sequence").values_list(
                "logical_page_revision__source_page__page_index", flat=True
            )[:500]
        )
        return whole_page_sequence(file, indices, orientations=orientations)
    return region_sequence(file, identifiers, orientations=orientations)
