"""Read-only score-aware observations over validated, provenance-bearing pages."""

import re
from itertools import islice

from django.utils.translation import gettext_lazy as _

from apps.archive.compound_recognition import _bounding_box, _grouped_lines, headings
from apps.archive.recognition import match_instrument
from core.score_recognition import propose_score_role

REASON_LABELS = {
    "possible_score_system": _("Möglicherweise vertikal angeordnete Partitursysteme."),
    "score_context_not_individual_parts": _("Partiturhinweis: Instrumentnamen sind keine verfügbaren Einzelstimmen."),
    "document_role_change_review": _("Wechsel der gedruckten Dokumentrolle prüfen."),
    "possible_score_to_part_transition": _("Möglicher Übergang von Partitur zu Einzelstimme; Grenze manuell prüfen."),
    "repeated_work_header_not_new_work": _("Wiederholter Werktitel ist keine neue Werkzuordnung."),
    "contradictory_page_numbers": _("Widersprüchliche gedruckte Seitenzahlen prüfen."),
    "possible_duplicate_printed_page": _("Wiederholte Seitenzahl: mögliche Dublette oder Nummerierungsneustart."),
    "page_continuity_review": _("Lücke, Reihenfolge oder Nummerierungsneustart prüfen."),
}


def score_page(evidence, rules):
    """Keep spatial labels as evidence, never staff extraction or boundaries.

    OCR boxes are selection pixels, not source PDF regions. PDF text has no
    invented coordinates. Repeated titles and movements never create works.
    """
    page, lines = _grouped_lines(evidence)
    labels = []
    for text, boxes, provenance in lines:
        variant, _, exact = match_instrument(text, rules)
        if variant and exact:
            labels.append(
                {
                    "text": text[:256],
                    "instrument": str(variant),
                    "provenance": provenance,
                    "box": None if boxes is None else _bounding_box(boxes),
                }
            )
            if len(labels) == 40:
                break
    proposal = propose_score_role((), instrument_ids=(label["instrument"] for label in labels))
    # Grouped evidence is already bounded; inspect every provenance, not only
    # the first OCR chunk that could hide independent PDF-text role labels.
    roles, printed_labels = set(), set()
    for start in range(0, len(lines), 40):
        chunk = propose_score_role(line[0] for line in lines[start : start + 40])
        roles.update(chunk["roles"])
        printed_labels.update(chunk["printed_labels"])
    proposal["roles"] = sorted(roles)
    proposal["printed_labels"] = sorted(printed_labels)
    if roles:
        proposal.update(state="UNCERTAIN", suppress_part_assignment=True, requires_visual_review=True)
    spatial = [label for label in labels if label["box"] is not None]
    # Aligned left labels at distinct vertical locations are only a review hint.
    aligned = False
    if len({label["instrument"] for label in spatial}) >= 3:
        lefts = [label["box"][0] for label in spatial]
        widths = [label["box"][2] - label["box"][0] for label in spatial]
        aligned = max(lefts) - min(lefts) <= max(widths) and len({label["box"][1] for label in spatial}) >= 3
    numbers = []
    movements = []
    for text, _boxes, provenance in lines:
        number = re.fullmatch(r"(?:Page|Seite|S\.)\s*(\d{1,4})", text, re.IGNORECASE)
        movement = re.fullmatch(r"(?:Movement|Satz|Section|Abschnitt)\s*[:.]?\s*(\S.{0,120})", text, re.IGNORECASE)
        if number and len(numbers) < 16:
            numbers.append({"number": int(number[1]), "provenance": provenance})
        if movement and len(movements) < 16:
            movements.append({"label": movement[1], "provenance": provenance})
    return {
        "page": page,
        "proposal": proposal,
        "instrument_labels": labels,
        "vertically_aligned_labels": aligned,
        "page_numbers": numbers,
        "movements": movements,
        "headings": [
            {"work": str(h.work_id) if h.work_id else None, "text": h.text, "provenance": h.provenance}
            for h in headings(evidence, rules)
        ],
    }


def score_sequence(evidence_pages, rules):
    """Bounded ordered hints; never reorder, discard or infer missing music."""
    pages = list(islice(evidence_pages, 501))
    if len(pages) > 500:
        raise ValueError("Too many score evidence pages")
    result = []
    previous = None
    seen_numbers = set()
    for evidence in pages:
        current = score_page(evidence, rules)
        reasons = []
        if current["vertically_aligned_labels"]:
            reasons.append("possible_score_system")
        if current["proposal"]["suppress_part_assignment"]:
            reasons.append("score_context_not_individual_parts")
        if previous:
            old_roles, roles = previous["proposal"]["roles"], current["proposal"]["roles"]
            if old_roles and roles and old_roles != roles:
                reasons.append("document_role_change_review")
            elif old_roles and not roles and len(current["instrument_labels"]) == 1:
                reasons.append("possible_score_to_part_transition")
            old_work = {h["work"] for h in previous["headings"] if h["work"]}
            work = {h["work"] for h in current["headings"] if h["work"]}
            if old_work & work:
                reasons.append("repeated_work_header_not_new_work")
        numbers = {item["number"] for item in current["page_numbers"]}
        if len(numbers) > 1:
            reasons.append("contradictory_page_numbers")
        if len(numbers) == 1:
            number = next(iter(numbers))
            if number in seen_numbers:
                reasons.append("possible_duplicate_printed_page")
            old = {item["number"] for item in previous["page_numbers"]} if previous else set()
            if len(old) == 1 and number != next(iter(old)) + 1:
                reasons.append("page_continuity_review")
            seen_numbers.add(number)
        current["reasons"] = reasons
        current["reason_labels"] = [REASON_LABELS[reason] for reason in reasons]
        current["uncertain"] = True
        result.append(current)
        previous = current
    return result
