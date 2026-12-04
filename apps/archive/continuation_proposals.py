"""Conservative page grouping proposals for OCR compound workflows (AR19/AR22/AR25, SC06, WP-56).

Pure, deterministic and read-only: these are recognition *proposals* only.
No database access, no approvals, no source or archive writes, no dimension
splits (e.g. A3), no coordinate inference, no part assignment and no Django
models are involved. Every returned group is ``uncertain=True``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from uuid import UUID

from apps.archive.compound_recognition import Heading
from apps.archive.recognition import MAX_TEXT_LINES, match_instrument, ocr_lines
from core.recognition import is_uncertain_instrument_label

MAX_PAGES = 500
MAX_HEADINGS_PER_PAGE = 128
MAX_PART_CODES = 16
MAX_INSTRUMENT_WORDS = 2048
MAX_TEXT_LAYER = 16384

CLASSIFICATION_UNKNOWN = "unknown"
CLASSIFICATION_MUSIC = "music"
CLASSIFICATION_BLANK = "blank"
CLASSIFICATION_COVER = "cover"
ALLOWED_CLASSIFICATIONS = (CLASSIFICATION_UNKNOWN, CLASSIFICATION_MUSIC, CLASSIFICATION_BLANK, CLASSIFICATION_COVER)

REASON_WORK_HEADING = "work_heading"
REASON_CONTINUATION_WITHOUT_HEADING = "continuation_without_heading"
REASON_CONTINUATION_UNCERTAIN = "continuation_uncertain"
REASON_PART_CONTEXT_CONFLICT = "part_context_conflict"
REASON_REPEATED_WORK_HEADING = "repeated_work_heading"
REASON_UNIDENTIFIED_PAGE = "unidentified_page"
REASON_COMPOUND_OR_AMBIGUOUS_PAGE = "compound_or_ambiguous_page"
REASON_BLANK_PAGE = "blank_page"
REASON_COVER_PAGE = "cover_page"


@dataclass(frozen=True)
class InstrumentContext:
    """Bounded per-page instrument observation, never a musical assignment.

    ``variant_id`` and ``part_ids`` come from the catalog rule set (or ``None``
    when the label only has provenance text). ``exact`` distinguishes an exact
    catalog identity from an ambiguous name/pitch reading. Opposing known
    variants or parts are a *conflict*, never merged into one identity.
    Provenance is one of ``"ocr"``, ``"pdf_text"`` or ``"cover_hint"``.
    """

    label: str
    variant_id: UUID | None
    part_ids: tuple[UUID, ...] = ()
    exact: bool = False
    conflict: bool = False
    provenance: str = "ocr"
    page: int | None = None

    @property
    def identity(self) -> tuple:
        """(variant_id, frozen part ids): one identity per instrument+part tuple.

        A combined label such as ``II/III`` resolves to several part ids and is
        exactly one identity; it never splits a group.
        """
        return (self.variant_id, self.part_ids)


@dataclass(frozen=True)
class PageObservation:
    """One observed page: its index, matched headings, classification and
    optional instrument/part context observation (always uncertain context)."""

    page: int
    headings: tuple[Heading, ...] = ()
    classification: str = CLASSIFICATION_UNKNOWN
    instrument: InstrumentContext | None = None


@dataclass(frozen=True)
class GroupProposal:
    """A proposed consecutive page group; always an unconfirmed proposal.

    ``instrument``/``conflict``/``part_labels`` are optional part-aware
    attributes with backward-compatible defaults; they never change the
    uncertainty of the group or carry assignments.
    """

    pages: tuple[int, ...]
    work_id: UUID | None
    reasons: tuple[str, ...]
    uncertain: bool = True
    instrument: InstrumentContext | None = None
    conflict: bool = False
    part_labels: tuple[str, ...] = ()


def instrument_context(
    evidence,
    rules,
    *,
    page: int,
    provenance: str = "ocr",
    work_heading_present: bool = False,
    cover: bool = False,
) -> InstrumentContext | None:
    """Bounded, read-only instrument/part observation from one page's lines.

    Independent OCR lines and the PDF text layer are matched separately with
    ``recognition.match_instrument`` and combined conservatively:

    - One known instrument from any source resolves to one context; an
      instrument-only line can agree with an explicit part label.
    - Opposing known variants or different nonempty part sets are a
      *conflict* (``variant_id=None``, ``conflict=True``); nothing is merged
      or narrowed silently.
    - Ambiguous catalog matches remain unresolved; combined with a resolved
      observation they retain a conflict rather than silently narrowing it.
      Unmatched ordinary text contributes no instrument identity.
    - On the leading page (``cover=True``) an instrument without a work
      heading is recorded with ``cover_hint`` provenance so the review UI can
      show a separate document-level hint; it never classifies the page as a
      cover and never overwrites explicit page values.

    Returns ``None`` when no instrument evidence exists. Never mutates
    ``evidence`` and never approves anything.
    """
    if type(page) is not int or not 0 <= page < MAX_PAGES:
        raise ValueError("invalid instrument page")
    if type(cover) is not bool or type(work_heading_present) is not bool:
        raise ValueError("invalid instrument context flags")
    if provenance not in ("ocr", "pdf_text", "cover_hint"):
        raise ValueError("invalid instrument provenance")
    if not isinstance(evidence, dict):
        raise ValueError("instrument evidence must be a dict")
    words = evidence.get("words")
    text_layer = evidence.get("text_layer")
    if words is not None and (not isinstance(words, list) or len(words) > MAX_INSTRUMENT_WORDS):
        raise ValueError("too many instrument evidence words")
    if text_layer is not None and (not isinstance(text_layer, str) or len(text_layer) > MAX_TEXT_LAYER):
        raise ValueError("instrument text layer too large")

    ocr_words = []
    if words is not None:
        for word in words:
            if not isinstance(word, dict):
                raise ValueError("invalid instrument word")
            text = word.get("text")
            box = word.get("box")
            line = word.get("line")
            if (
                not isinstance(text, str)
                or not 0 < len(text) <= 512
                or not isinstance(box, list)
                or len(box) != 4
                or any(type(value) is not int or not 0 <= value <= 100000 for value in box)
                or box[2] < box[0]
                or box[3] < box[1]
                or not isinstance(line, list)
                or len(line) != 4
                or any(type(value) is not int or value < 0 for value in line)
            ):
                raise ValueError("invalid instrument word geometry or line")
            ocr_words.append(word)
    ocr_lines_list = ocr_lines(ocr_words) if ocr_words else []
    layer_lines = text_layer.splitlines()[:MAX_TEXT_LINES] if text_layer else []
    combined = [(line, "ocr") for line in ocr_lines_list] + [(line, "pdf_text") for line in layer_lines]

    def hint_provenance(source) -> str:
        # Only the document's leading page turns an instrument without a work
        # heading into a cover-level hint; other pages keep OCR provenance.
        if cover and not work_heading_present:
            return "cover_hint"
        return source

    resolved = None
    ambiguous = None
    for line, source in combined:
        if not line.strip() or len(line) > 256:
            continue
        variant_candidates, part_candidates, _exact = match_instrument(line, rules)
        if not variant_candidates and not part_candidates and not is_uncertain_instrument_label(line):
            continue
        if len(variant_candidates) == 1:
            candidate = variant_candidates[0]
            parts = tuple(sorted(set(part_candidates), key=str))
            if len(parts) > MAX_PART_CODES:
                raise ValueError("too many instrument parts")
            current = InstrumentContext(line.strip(), candidate, parts, _exact, False, hint_provenance(source), page)
            if resolved is not None:
                if candidate != resolved.variant_id or (parts and resolved.part_ids and parts != resolved.part_ids):
                    return InstrumentContext(
                        f"{resolved.label} / {line}"[:256],
                        None,
                        conflict=True,
                        provenance=hint_provenance(source),
                        page=page,
                    )
                if parts and not resolved.part_ids:
                    resolved = current
            else:
                resolved = current
        else:
            # Unresolved label (ambiguous catalog name or a configured-less
            # abbreviation such as "Pos. 2"): visible uncertain observation,
            # never an automatic instrument guess (AR-10).
            label = f"{ambiguous.label} / {line.strip()}"[:256] if ambiguous else line.strip()
            ambiguous = InstrumentContext(label, None, provenance=hint_provenance(source), page=page)
    if ambiguous is not None and resolved is not None:
        return InstrumentContext(
            f"{resolved.label} / {ambiguous.label}"[:256],
            None,
            conflict=True,
            provenance=ambiguous.provenance,
            page=page,
        )
    return ambiguous or resolved


def _validate_observations(observations: object) -> None:
    """Reject malformed inputs: type, bounds, gaps, order and heading mismatches."""
    if not isinstance(observations, (list, tuple)):
        raise ValueError("observations must be a list or tuple of PageObservation")
    if len(observations) > MAX_PAGES:
        raise ValueError("too many observed pages")
    expected: int | None = None
    for obs in observations:
        if not isinstance(obs, PageObservation):
            raise ValueError("each observation must be a PageObservation")
        if type(obs.page) is not int:  # bool is rejected explicitly
            raise ValueError("page must be an int, not a bool or other type")
        if not 0 <= obs.page < MAX_PAGES:
            raise ValueError("page index out of range")
        if expected is not None and obs.page != expected:
            raise ValueError("observed pages must be exact consecutive indices without gaps")
        expected = obs.page + 1
        if obs.classification not in ALLOWED_CLASSIFICATIONS:
            raise ValueError(f"invalid page classification: {obs.classification!r}")
        if not isinstance(obs.headings, tuple):
            raise ValueError("headings must be a tuple")
        if len(obs.headings) > MAX_HEADINGS_PER_PAGE:
            raise ValueError("too many headings on one page")
        for heading in obs.headings:
            if not isinstance(heading, Heading):
                raise ValueError("each heading must be a Heading")
            if type(heading.page) is not int or heading.page != obs.page:
                raise ValueError("heading page does not match its observation page")
            if type(heading.ambiguous) is not bool:
                raise ValueError("heading ambiguity must be a bool")
            if heading.provenance not in ("ocr", "pdf_text"):
                raise ValueError("invalid heading provenance")
            if heading.ambiguous:
                if heading.work_id is not None:
                    raise ValueError("ambiguous heading must not carry a work_id")
            elif not isinstance(heading.work_id, UUID):
                raise ValueError("unambiguous heading must carry a known work_id")
        instrument = obs.instrument
        if instrument is not None:
            if not isinstance(instrument, InstrumentContext):
                raise ValueError("instrument must be an InstrumentContext")
            if not isinstance(instrument.label, str) or not instrument.label or len(instrument.label) > 256:
                raise ValueError("instrument label must be a bounded non-empty string")
            if instrument.variant_id is not None and not isinstance(instrument.variant_id, UUID):
                raise ValueError("instrument variant_id must be a UUID or None")
            if not isinstance(instrument.part_ids, tuple) or len(instrument.part_ids) > MAX_PART_CODES:
                raise ValueError("instrument part_ids must be a bounded tuple")
            for part_id in instrument.part_ids:
                if not isinstance(part_id, UUID):
                    raise ValueError("each part id must be a UUID")
            if instrument.variant_id is None and instrument.part_ids:
                raise ValueError("part ids require a resolved instrument variant")
            if len(set(instrument.part_ids)) != len(instrument.part_ids):
                raise ValueError("duplicate instrument parts")
            if instrument.page is not None and (type(instrument.page) is not int or instrument.page != obs.page):
                raise ValueError("instrument page must match observation")
            if type(instrument.exact) is not bool or type(instrument.conflict) is not bool:
                raise ValueError("instrument exact/conflict must be bools")
            if instrument.provenance not in ("ocr", "pdf_text", "cover_hint"):
                raise ValueError("invalid instrument provenance")
            if instrument.conflict and instrument.variant_id is not None:
                raise ValueError("conflicting instrument must not resolve a variant identity")
            if instrument.conflict and instrument.part_ids:
                raise ValueError("conflicting instrument must not resolve part ids")


def _sole_heading(headings):
    """One known occurrence, or one resolved agreement pair across sources.

    Keep all producer observations intact. Only exactly one OCR and one PDF
    text observation of the same resolved work and printed number can describe
    a sole heading. Same-source repeats, differing numbers and all unresolved
    ambiguities remain compound/ambiguous, without guessing candidate sets or
    matching multiple occurrences across sources.
    """
    if len(headings) == 1 and not headings[0].ambiguous:
        return headings[0]
    if len(headings) == 2:
        first, second = headings
        if (
            not first.ambiguous
            and not second.ambiguous
            and first.work_id == second.work_id
            and first.printed_number == second.printed_number
            and {first.provenance, second.provenance} == {"ocr", "pdf_text"}
        ):
            return first
    return None


def propose_groups(observations: list[PageObservation]) -> tuple[GroupProposal, ...]:
    """Group consecutive observed pages into conservative work proposals.

    Rules (conservative; a proposal is never an approval):

    - A single unambiguous sole work heading starts a new group.
    - Following heading-less ``unknown``/``music`` pages attach to the active
      group as uncertain continuation (``continuation_without_heading``).
    - A repeated sole heading of the same work continues the group
      (``repeated_work_heading``); this stays a proposal, not musical proof.
    - A different known sole work heading starts a new group.
    - ``blank``/``cover`` pages break the prior group and form a standalone
      ``work_id=None`` group with an explicit classification reason.
    - One resolved OCR/PDF agreement pair with the same printed number counts
      as a sole heading, retaining both source observations. Other multiple
      headings (even the same work repeated) or any ambiguous heading form a
      standalone ``work_id=None`` uncertain
      group (``compound_or_ambiguous_page``) and breaks the prior group; no
      full-page musical boundary is inferred.
    - An initial heading-less page is a standalone uncertain
      ``unidentified_page`` group; consecutive heading-less pages form one
      unidentified group, but never attach across blank/cover/compound pages.

    Instrument/part context (AR-19/AR-25, SC-06) is always *uncertain* and
    never overwrites explicit page evidence:

    - A heading page whose instrument context matches the active group's
      context continues it; a different context (same work, other
      instrument/part) starts a new group even when the work is identical.
    - A heading-less page without instrument context continues an active
      group as ``continuation_uncertain`` when the group already carries a
      part context (the repeated heading/instrument is missing), otherwise as
      ``continuation_without_heading``.
    - A heading-less page whose context matches the active group continues it
      and contributes its label to the group's part labels.
    - A page carrying contradictory observations breaks the group and forms
      a standalone conflict group. A new explicit part starts a fresh uncertain
      group without inheriting the previous work on a heading-less page.
    - A combined label (e.g. ``II/III``) is one identity tuple and never
      splits the group.

    Returns a bounded (<= 500) immutable tuple of immutable ``GroupProposal``
    objects, all with ``uncertain=True``.
    """
    _validate_observations(observations)
    groups: list[GroupProposal] = []
    pages: list[int] = []
    work_id: UUID | None = None
    reasons: list[str] = []
    context: InstrumentContext | None = None
    identity: tuple | None = None
    labels: set[str] = set()

    def flush() -> None:
        nonlocal pages, work_id, reasons, context, identity, labels
        if pages:
            groups.append(
                GroupProposal(tuple(pages), work_id, tuple(reasons), True, context, False, tuple(sorted(labels)))
            )
        pages, work_id, reasons, context, identity, labels = [], None, [], None, None, set()

    def compatible(instrument):
        return context is None or (
            instrument.variant_id == context.variant_id
            and (not instrument.part_ids or not context.part_ids or instrument.part_ids == context.part_ids)
        )

    def promote(instrument):
        nonlocal context, identity
        # Explicit page evidence supersedes inherited provenance; an omitted part
        # designation never erases the already observed compatible part set.
        parts = instrument.part_ids or (context.part_ids if context is not None else ())
        context = replace(instrument, part_ids=parts)
        identity = context.identity

    for obs in observations:
        instrument = obs.instrument
        heading = _sole_heading(obs.headings)
        if obs.classification in (CLASSIFICATION_BLANK, CLASSIFICATION_COVER):
            flush()
            reason = REASON_BLANK_PAGE if obs.classification == CLASSIFICATION_BLANK else REASON_COVER_PAGE
            groups.append(GroupProposal((obs.page,), None, (reason,), True))
            continue
        if obs.headings and heading is None:
            flush()
            groups.append(GroupProposal((obs.page,), None, (REASON_COMPOUND_OR_AMBIGUOUS_PAGE,), True))
            continue
        if instrument is not None and instrument.conflict:
            # Opposing known variants/parts are a conflict, never a merged
            # identity. The page breaks the group and stands alone; an
            # explicit work heading on it still shows that work.
            flush()
            work = heading.work_id if heading is not None and not heading.ambiguous else None
            reason = REASON_WORK_HEADING if work is not None else REASON_PART_CONTEXT_CONFLICT
            groups.append(GroupProposal((obs.page,), work, (reason,), True, None, True, (instrument.label,)))
            continue
        if instrument is not None and instrument.variant_id is None and context is not None:
            # An ambiguous explicit label is not absence of evidence. Without
            # candidate compatibility proof it must not inherit the active part.
            flush()
            work = heading.work_id if heading else None
            groups.append(
                GroupProposal((obs.page,), work, (REASON_PART_CONTEXT_CONFLICT,), True, None, True, (instrument.label,))
            )
            continue
        if heading is not None:
            resolved = instrument is not None and instrument.variant_id is not None
            if pages and heading.work_id == work_id:
                # Same work continues only while the instrument/part context is
                # unknown on this page, the group has no context yet, or it
                # still matches the group's context.
                same_context = not resolved or compatible(instrument)
                if not same_context:
                    # A new explicit part is a new group, not contradictory
                    # evidence within this page. Its following pages can continue.
                    flush()
                    pages, work_id, reasons = [obs.page], heading.work_id, [REASON_WORK_HEADING]
                    context, identity, labels = instrument, instrument.identity, {instrument.label}
                    continue
                pages.append(obs.page)
                reasons.append(REASON_REPEATED_WORK_HEADING)
                if resolved:
                    promote(instrument)
                if instrument is not None:
                    labels.add(instrument.label)
            elif pages and work_id is None and identity is not None and (not resolved or compatible(instrument)):
                # The heading names the work of the part context the group
                # already carries; the uncertain group gains its work.
                pages.append(obs.page)
                work_id = heading.work_id
                reasons.append(REASON_WORK_HEADING)
                if resolved:
                    promote(instrument)
                if instrument is not None:
                    labels.add(instrument.label)
            else:
                inherited = context if context is not None and context.provenance == "cover_hint" else None
                flush()
                pages, work_id, reasons = [obs.page], heading.work_id, [REASON_WORK_HEADING]
                if resolved:
                    context, identity, labels = instrument, instrument.identity, {instrument.label}
                elif instrument is not None:
                    labels.add(instrument.label)
                elif inherited is not None:
                    context, identity, labels = inherited, inherited.identity, {inherited.label}
        elif instrument is not None and instrument.variant_id is not None:
            # Heading-less page carrying a resolved instrument/part context.
            if pages:
                if identity is not None and not compatible(instrument):
                    flush()
                    pages, work_id, reasons = [obs.page], None, [REASON_UNIDENTIFIED_PAGE]
                    context, identity, labels = instrument, instrument.identity, {instrument.label}
                    continue
                pages.append(obs.page)
                reasons.append(REASON_CONTINUATION_UNCERTAIN)
                labels.add(instrument.label)
                promote(instrument)
            else:
                pages, work_id, reasons = [obs.page], None, [REASON_UNIDENTIFIED_PAGE]
                context, identity, labels = instrument, instrument.identity, {instrument.label}
        elif instrument is not None:
            # Unresolved label: a provenance hint only. It never creates an
            # identity, never conflicts and never splits an active group.
            if pages:
                pages.append(obs.page)
                reasons.append(REASON_CONTINUATION_UNCERTAIN)
                labels.add(instrument.label)
            else:
                pages, work_id, reasons = [obs.page], None, [REASON_UNIDENTIFIED_PAGE]
                labels.add(instrument.label)
        elif pages:
            pages.append(obs.page)
            if work_id is not None and context is None:
                reasons.append(REASON_CONTINUATION_WITHOUT_HEADING)
            elif work_id is not None or context is not None:
                reasons.append(REASON_CONTINUATION_UNCERTAIN)
        else:
            pages, work_id, reasons = [obs.page], None, [REASON_UNIDENTIFIED_PAGE]
    flush()
    return tuple(groups)
