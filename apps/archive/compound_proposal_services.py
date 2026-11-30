"""Read-only grouping observations from compatible whole-page OCR evidence."""

import json

from apps.archive import models as m
from apps.archive.compound_recognition import headings
from apps.archive.recognition import build_rule_set


def document_groups(file, *, using="default"):
    """Never bridge missing analysis, selected rectangles or runtime contexts."""
    from apps.archive.continuation_proposals import (
        PageObservation,
        instrument_context,
        propose_groups,
    )

    if file.kind != "BASE":
        return []
    rules = build_rule_set(using)
    # Bounded historical inspection: do not scan an unbounded evidence archive.
    evidence = (
        m.OcrPageEvidence.objects.using(using)
        .filter(source_version_id=file.source_version_id)
        .order_by("-created_at", "-pk")[:500]
    )
    pages = {}
    context = None
    consumed = 0
    # Each immutable JSON row is bounded individually, but loading 500 at once
    # could still exhaust the NAS. The processing budget includes the crossing
    # row, which is loaded/serialized before stopping; it is not a peak-RAM cap.
    for row in evidence.iterator(chunk_size=1):
        data = row.evidence
        consumed += len(json.dumps(data, ensure_ascii=True).encode("utf-8"))
        if consumed > 8 * 1024 * 1024:
            break
        if not isinstance(data, dict):
            continue
        if (
            data.get("rules") != rules.version
            or data.get("page") != row.page
            or data.get("display_box") != [0, 0, 1, 1]
            or data.get("sha256") != file.sha256
            or data.get("orientation") != 0
            or row.page >= len(file.source_version.page_info)
        ):
            continue
        current = (data.get("runtime"), data.get("profile"))
        if not current[0] or not isinstance(current[1], dict):
            continue
        if (context is not None and current != context) or row.page in pages:
            continue
        words = data.get("words")
        if not isinstance(words, list) or any(not isinstance(word, dict) or word.get("line") is None for word in words):
            continue
        try:
            found = tuple(headings(data, rules))
            instrument = instrument_context(
                {"words": words, "text_layer": data.get("text_layer")},
                rules,
                page=row.page,
                work_heading_present=bool(found),
                cover=row.page == 0,
            )
        except ValueError:
            # Invalid newer rows cannot reserve a page or runtime/profile context.
            continue
        if context is None:
            context = current
        # OCR silence is not evidence of a blank/cover page. Those classifications
        # require separate reviewed/detection evidence and are not wired here yet.
        pages[row.page] = PageObservation(row.page, found, "unknown", instrument)
    result = []
    run = []
    for page, observation in sorted(pages.items()):
        if run and page != run[-1].page + 1:
            result.extend(propose_groups(run))
            run = []
        run.append(observation)
    if run:
        result.extend(propose_groups(run))
    return result
