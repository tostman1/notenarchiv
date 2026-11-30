"""Read-only grouping observations from compatible whole-page OCR evidence."""

from apps.archive.raster_review import selected_rows


def document_groups(file, *, using="default"):
    """Never bridge missing analysis, selected rectangles or runtime contexts."""
    from apps.archive.continuation_proposals import propose_groups

    selected = selected_rows(file, using=using)
    result = []
    run = []
    for row in selected:
        if run and row.page != run[-1].page + 1:
            result.extend(propose_groups(run))
            run = []
        run.append(row.observation)
    if run:
        result.extend(propose_groups(run))
    return result
