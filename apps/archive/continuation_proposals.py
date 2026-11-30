"""Conservative page grouping proposals for OCR compound workflows (AR19/AR22/AR25, SC06, WP-56).

Pure, deterministic and read-only: these are recognition *proposals* only.
No database access, no approvals, no source or archive writes, no dimension
splits (e.g. A3), no coordinate inference, no part assignment and no Django
models are involved. Every returned group is ``uncertain=True``.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from apps.archive.compound_recognition import Heading

MAX_PAGES = 500
MAX_HEADINGS_PER_PAGE = 128

CLASSIFICATION_UNKNOWN = "unknown"
CLASSIFICATION_MUSIC = "music"
CLASSIFICATION_BLANK = "blank"
CLASSIFICATION_COVER = "cover"
ALLOWED_CLASSIFICATIONS = (CLASSIFICATION_UNKNOWN, CLASSIFICATION_MUSIC, CLASSIFICATION_BLANK, CLASSIFICATION_COVER)

REASON_WORK_HEADING = "work_heading"
REASON_CONTINUATION_WITHOUT_HEADING = "continuation_without_heading"
REASON_REPEATED_WORK_HEADING = "repeated_work_heading"
REASON_UNIDENTIFIED_PAGE = "unidentified_page"
REASON_COMPOUND_OR_AMBIGUOUS_PAGE = "compound_or_ambiguous_page"
REASON_BLANK_PAGE = "blank_page"
REASON_COVER_PAGE = "cover_page"


@dataclass(frozen=True)
class PageObservation:
    """One observed page: its index, matched headings and page classification."""

    page: int
    headings: tuple[Heading, ...] = ()
    classification: str = CLASSIFICATION_UNKNOWN


@dataclass(frozen=True)
class GroupProposal:
    """A proposed consecutive page group; always an unconfirmed proposal."""

    pages: tuple[int, ...]
    work_id: UUID | None
    reasons: tuple[str, ...]
    uncertain: bool = True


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
            if heading.ambiguous:
                if heading.work_id is not None:
                    raise ValueError("ambiguous heading must not carry a work_id")
            elif not isinstance(heading.work_id, UUID):
                raise ValueError("unambiguous heading must carry a known work_id")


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
    - A page with multiple headings (even the same work repeated) or an
      ambiguous sole heading forms a standalone ``work_id=None`` uncertain
      group (``compound_or_ambiguous_page``) and breaks the prior group; no
      full-page musical boundary is inferred.
    - An initial heading-less page is a standalone uncertain
      ``unidentified_page`` group; consecutive heading-less pages form one
      unidentified group, but never attach across blank/cover/compound pages.

    Returns a bounded (<= 500) immutable tuple of immutable ``GroupProposal``
    objects, all with ``uncertain=True``.
    """
    _validate_observations(observations)
    groups: list[GroupProposal] = []
    pages: list[int] = []
    work_id: UUID | None = None
    reasons: list[str] = []

    def flush() -> None:
        nonlocal pages, work_id, reasons
        if pages:
            groups.append(GroupProposal(tuple(pages), work_id, tuple(reasons), True))
            pages, work_id, reasons = [], None, []

    for obs in observations:
        if obs.classification in (CLASSIFICATION_BLANK, CLASSIFICATION_COVER):
            flush()
            reason = REASON_BLANK_PAGE if obs.classification == CLASSIFICATION_BLANK else REASON_COVER_PAGE
            groups.append(GroupProposal((obs.page,), None, (reason,), True))
            continue
        if len(obs.headings) >= 2 or (obs.headings and obs.headings[0].ambiguous):
            flush()
            groups.append(GroupProposal((obs.page,), None, (REASON_COMPOUND_OR_AMBIGUOUS_PAGE,), True))
            continue
        if obs.headings:
            heading = obs.headings[0]
            if heading.work_id == work_id and pages:
                pages.append(obs.page)
                reasons.append(REASON_REPEATED_WORK_HEADING)
            else:
                flush()
                pages, work_id, reasons = [obs.page], heading.work_id, [REASON_WORK_HEADING]
        elif pages:
            pages.append(obs.page)
            if work_id is not None:
                reasons.append(REASON_CONTINUATION_WITHOUT_HEADING)
        else:
            pages, work_id, reasons = [obs.page], None, [REASON_UNIDENTIFIED_PAGE]
    flush()
    return tuple(groups)
