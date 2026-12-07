"""Shared read-only selection of compatible whole-page OCR evidence rows.

One helper backs both the automatic grouping adapter and the raster-review
presentation, so the bounded evidence archive is scanned once per review
request with identical compatibility, provenance and budget semantics. A row is
selected only when its stored identity matches the exact current context;
anything else fails closed to no evidence and leaves a coverage gap.
"""

import json
from dataclasses import dataclass

from apps.archive import models as m
from apps.archive.compound_recognition import headings
from apps.archive.continuation_proposals import (
    CLASSIFICATION_BLANK,
    CLASSIFICATION_UNKNOWN,
    PageObservation,
    instrument_context,
)
from apps.archive.raster_observations import RasterObservation, raster_observation
from apps.archive.recognition import build_rule_set
from apps.archive.score_observations import score_page

#: Maximum serialized evidence bytes processed per request. The crossing row is
#: loaded/serialized before stopping; this budget is not a hard peak-RAM cap.
EVIDENCE_BUDGET_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class RasterReviewRow:
    """One selected whole-page observation with its immutable raster hint.

    ``evidence_row`` is the exact immutable OCR evidence row that produced the
    observation (``None`` for synthetic/test rows), so callers can pin the
    evidence identity without re-scanning the bounded archive.
    """

    page: int
    observation: PageObservation
    raster: RasterObservation | None
    evidence_row: m.OcrPageEvidence | None = None


def selected_rows(file, *, using="default"):
    """Stream the newest compatible whole-page rows, one bounded row at a time.

    Selection requires the exact current rule version, whole-page display box,
    matching source hash, upright orientation, a valid page index, a present
    runtime identity and profile dict, consistent page provenance and valid
    word evidence. The first valid row fixes the runtime/profile context; later
    rows must match it exactly, and each page is kept at most once (newest row
    wins). Invalid ordinary evidence never reserves its page or its context,
    so a valid older compatible row still selects. Invalid raster metadata alone
    removes the raster hint, not an otherwise valid musical observation. Blank pages classify only
    from a validated white raster without any text conflict; contradictory and
    unsupported rasters stay ``unknown``. No database writes occur.
    """
    if file.kind != "BASE":
        return []
    rules = build_rule_set(using)
    # Bounded historical inspection: do not scan an unbounded evidence archive.
    evidence = (
        m.OcrPageEvidence.objects.using(using)
        .filter(source_version_id=file.source_version_id)
        .order_by("-created_at", "-pk")[:500]
    )
    rows = []
    pages = set()
    context = None
    consumed = 0
    for row in evidence.iterator(chunk_size=1):
        data = row.evidence
        consumed += len(json.dumps(data, ensure_ascii=True).encode("utf-8"))
        if consumed > EVIDENCE_BUDGET_BYTES:
            break
        if not isinstance(data, dict):
            continue
        page = data.get("page")
        box = data.get("display_box")
        if (
            type(page) is not int
            or type(row.page) is not int
            or not 0 <= page < min(500, len(file.source_version.page_info))
            or page != row.page
            or page in pages
            or data.get("rules") != rules.version
            or not isinstance(box, list)
            or any(type(value) not in (int, float) for value in box)
            or box != [0, 0, 1, 1]
            or data.get("sha256") != file.sha256
            or type(data.get("orientation")) is not int
            or data.get("orientation") != 0
        ):
            continue
        current = (data.get("runtime"), data.get("profile"))
        if not isinstance(current[0], str) or not current[0].strip() or not isinstance(current[1], dict):
            continue
        if context is not None and current != context:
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
            if score_page(data, rules)["proposal"]["suppress_part_assignment"]:
                instrument = None
        except ValueError:
            # Invalid newer rows cannot reserve a page or runtime/profile context.
            continue
        # A validated white raster without any text/OCR conflict is the only
        # blank classification here; contradictory rasters keep ordinary
        # unknown/instrument/work evidence and are never suppressed.
        raster = raster_observation(data)
        classification = (
            CLASSIFICATION_BLANK
            if raster is not None and raster.blank_candidate and not raster.conflict
            else CLASSIFICATION_UNKNOWN
        )
        if context is None:
            context = current
        pages.add(row.page)
        rows.append(
            RasterReviewRow(
                row.page, PageObservation(row.page, found, classification, instrument), raster, evidence_row=row
            )
        )
    return sorted(rows, key=lambda row: row.page)
