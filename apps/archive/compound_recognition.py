"""Conservative compound-heading observations; never segmentation or approval."""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from apps.archive.recognition import WORK_AMBIGUOUS, match_work
from core.recognition import normalize

MAX_WORDS = 2048
MAX_HEADINGS = 128
MAX_TITLES = 128
MAX_TEXT_LAYER = 16384
NUMBERED_HEADING = re.compile(r"^(?:(?:Nr\.|No\.)\s*)?([0-9]{1,4})[.)]?\s+(.+)$", re.IGNORECASE)
# Unknown titles require an explicit label: ``Titel:``/``Title:`` or an
# explicit ``Nr.``/``No.`` printed number followed by a title remainder.
# Bare numeric prefixes ("1812 Overture") never infer an unknown title.
TITLE_LABEL = re.compile(r"^(?:Titel|Title)\s*:\s*(\S.{0,255})\Z", re.IGNORECASE)
NUMBERED_TITLE = re.compile(r"^(?:Nr\.|No\.)\s*([0-9]{1,4})[.)]?\s+(\S.{0,255})\Z", re.IGNORECASE)
PROVENANCE_OCR = "ocr"
PROVENANCE_PDF_TEXT = "pdf_text"


@dataclass(frozen=True)
class Heading:
    text: str
    work_id: UUID | None
    ambiguous: bool
    page: int
    box: tuple
    printed_number: str | None = None


@dataclass(frozen=True)
class PrintedTitleObservation:
    """One explicitly printed title the catalog does not know.

    ``box`` is rendered-selection pixel geometry (``None`` for independent
    PDF text, which has no selection image), never source-PDF coordinates.
    The value is unverified hint material: it never creates catalog works,
    assigns music, approves anything or forms a group boundary.
    """

    title: str
    number: str | None
    page: int
    provenance: str
    box: tuple | None


def _grouped_lines(evidence):
    """Validate bounded evidence and group native OCR words into printed lines.

    Returns ``(page, [(joined text, word boxes), ...])``. The same strict
    word/line/geometry validation the heading observations use applies
    unchanged: legacy words without native line identities are ignored, never
    reguessed, and malformed geometry fails closed.
    """
    if not isinstance(evidence, Mapping):
        raise ValueError("Invalid compound evidence")
    words = evidence.get("words", [])
    if not isinstance(words, list) or len(words) > MAX_WORDS:
        raise ValueError("Invalid compound evidence size")
    page = evidence.get("page")
    if type(page) is not int or not 0 <= page < 500:
        raise ValueError("Invalid compound evidence page")
    lines = []
    for word in words:
        # Immutable OCR evidence can predate native line identities. Do not
        # guess grouping for those rows: the ordinary evidence stays visible.
        if not isinstance(word, dict):
            raise ValueError("Invalid compound word")
        identity = word.get("line")
        if identity is None:
            continue
        box = word.get("box")
        text = word.get("text")
        if (
            not isinstance(identity, list)
            or len(identity) != 4
            or any(type(value) is not int or not 0 <= value <= 100000 for value in identity)
            or not isinstance(text, str)
            or len(text) > 512
            or not isinstance(box, list)
            or len(box) != 4
            or any(
                type(value) not in (int, float) or not 0 <= value <= 100000 or not math.isfinite(value) for value in box
            )
            or box[0] >= box[2]
            or box[1] >= box[3]
        ):
            raise ValueError("Invalid compound word geometry")
        if not lines or lines[-1][0] != identity:
            lines.append([identity, [], []])
        lines[-1][1].append(word["text"])
        lines[-1][2].append(word["box"])
    return page, [(" ".join(texts), boxes) for _, texts, boxes in lines]


def headings(evidence, rules):
    """Find exact catalog headings with their rendered-selection pixel locations.

    Locations are NOT source-PDF rectangles: they refer to the OCR selection's
    rendered image, including its rotation. Repeated headings remain distinct.
    No continuation, blank, page-size or musical boundary is inferred here.
    """
    page, lines = _grouped_lines(evidence)
    found = []
    for text, boxes in lines:
        key = normalize(text)
        printed_number = None
        # Exact complete titles always win: e.g. "1812 Overture" must not lose
        # its actual title number. Only strip a prefix when the remainder is an
        # independently known exact catalog title or alias.
        if key not in rules.works and key not in rules.work_aliases:
            numbered = NUMBERED_HEADING.fullmatch(text)
            if numbered:
                remainder_key = normalize(numbered[2])
                if remainder_key in rules.works or remainder_key in rules.work_aliases:
                    printed_number, key = numbered[1], remainder_key
        if key not in rules.works and key not in rules.work_aliases:
            continue
        work_id, exact = match_work(key, rules)
        ambiguous = work_id == WORK_AMBIGUOUS
        if not exact and not ambiguous:
            continue
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        found.append(Heading(text, None if ambiguous else work_id, ambiguous, page, box, printed_number))
        if len(found) == MAX_HEADINGS:
            break
    return found


def printed_title_observations(evidence, rules):
    """Separate, read-only hints for printed titles the catalog does not know.

    Only explicit printed title evidence produces a hint: a ``Titel:``/
    ``Title:`` label or an explicit ``Nr.``/``No.`` printed number with a title
    remainder. A bare numeric prefix alone ("1812 Overture") is not an unknown
    title, and lines that resolve to a known exact catalog title or alias
    (including a known remainder behind a numbered prefix) stay with the
    existing heading observations and are never duplicated here.

    The value is unverified hint material: nothing is created, assigned,
    approved or grouped, and no region or catalog row is touched. OCR words
    keep rendered-selection pixel boxes; independent PDF text lines have no
    selection image and carry ``provenance='pdf_text'`` with a ``None`` box.
    Repeated occurrences remain distinct observations.
    """
    page, lines = _grouped_lines(evidence)
    text_layer = evidence.get("text_layer", "")
    if not isinstance(text_layer, str) or len(text_layer) > MAX_TEXT_LAYER:
        raise ValueError("Invalid compound evidence text layer")
    found = []
    for text, boxes in lines:
        parsed = _unknown_title(text, rules)
        if parsed:
            title, number = parsed
            found.append(PrintedTitleObservation(title, number, page, PROVENANCE_OCR, _bounding_box(boxes)))
            if len(found) == MAX_TITLES:
                return found
    for line in text_layer.splitlines():
        if len(line) > 1024:
            continue
        parsed = _unknown_title(line.strip(), rules)
        if parsed:
            title, number = parsed
            found.append(PrintedTitleObservation(title, number, page, PROVENANCE_PDF_TEXT, None))
            if len(found) == MAX_TITLES:
                return found
    return found


def _unknown_title(text, rules):
    # Complete catalog identities take precedence, even when their spelling
    # itself starts with a title label or printed number. Apply the same exact
    # exclusion to both independent sources and to labelled/numbered remainders.
    key = normalize(text)
    if key in rules.works or key in rules.work_aliases:
        return None
    label = TITLE_LABEL.fullmatch(text)
    numbered = NUMBERED_TITLE.fullmatch(text) if not label else None
    if not label and not numbered:
        return None
    title, number = (label[1], None) if label else (numbered[2], numbered[1])
    key = normalize(title)
    if key in rules.works or key in rules.work_aliases:
        return None
    return title, number


def _bounding_box(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
