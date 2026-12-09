"""Pure proposal planner for optional numbered part-folder imports (SC-04, WP-43).

The caller supplies candidate PDF references as relative path strings in the
documented layout ``<part-folder>/<number>_<title>.pdf`` (example:
``"Altsax-1/01_Radetzkymarsch.pdf"``).  This module performs no filesystem,
database, catalog or OCR access.  Folder names and file names are untrusted
hints only: they are never catalog identities and never cause automatic
approval, assignment or overwriting.

The result is one bounded, immutable, review-only proposal for a single
shared numbered project list.  The planner never produces independent lists
per part or per participant, never fills gaps and never invents missing
positions.  Number gaps, observed part coverage, duplicates, conflicts,
malformed entries and unsafe paths remain explicit reviewable evidence;
review and confirmation stay mandatory for the later persistence/UI stages.

Documented bounds (the planner fails closed on exhaustion, without partial
results):

- at most ``MAX_FILES`` candidate references per run,
- path length limited as in :func:`core.paths.relative_path`
  (``MAX_PATH_LENGTH`` characters; longer or otherwise invalid paths are
  reported as ``UNSAFE_PATH`` evidence for that entry),
- position numbers are integers from 1 to ``MAX_NUMBER``,
  matching the existing shared project's 1000-position limit,
- titles are at most ``MAX_TITLE_LENGTH`` characters.
- at most ``MAX_GAPS`` missing-part/number evidence records; exhaustion rejects
  the whole proposal before allocating the gap records.

Entry issue codes: ``UNSAFE_PATH``, ``UNEXPECTED_DEPTH``, ``NOT_PDF``,
``MALFORMED_NAME``, ``OUT_OF_RANGE_NUMBER``, ``MISSING_TITLE``,
``TITLE_TOO_LONG``, ``DUPLICATE_PATH``, ``DUPLICATE_POSITION``,
``NUMBER_TITLE_CONFLICT``, ``TITLE_NUMBER_CONFLICT``.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath

from core.paths import relative_path

MAX_FILES = 10_000
MAX_PATH_LENGTH = 1024
MAX_NUMBER = 1000
MAX_TITLE_LENGTH = 512
MAX_GAPS = 10_000

UNSAFE_PATH = "UNSAFE_PATH"
UNEXPECTED_DEPTH = "UNEXPECTED_DEPTH"
NOT_PDF = "NOT_PDF"
MALFORMED_NAME = "MALFORMED_NAME"
OUT_OF_RANGE_NUMBER = "OUT_OF_RANGE_NUMBER"
MISSING_TITLE = "MISSING_TITLE"
TITLE_TOO_LONG = "TITLE_TOO_LONG"
DUPLICATE_PATH = "DUPLICATE_PATH"
DUPLICATE_POSITION = "DUPLICATE_POSITION"
NUMBER_TITLE_CONFLICT = "NUMBER_TITLE_CONFLICT"
TITLE_NUMBER_CONFLICT = "TITLE_NUMBER_CONFLICT"

CANDIDATE = "CANDIDATE"
REJECTED = "REJECTED"

# <number>[<separator>[<title>]]: the separator run is whitespace, underscore,
# hyphen or en/em dash.  The title keeps any further separators as ordinary
# text; a bare number has no title.
_FILENAME = re.compile(r"^(\d+)(?:[\s_\-\u2010-\u2015]+(.*))?$")


@dataclass(frozen=True)
class NumberedFolderEntry:
    """One candidate reference; original path/label and normalized title hint."""

    path: str
    part_label: str | None
    number: int | None
    title: str | None
    title_key: str | None
    status: str
    issues: tuple[str, ...]


@dataclass(frozen=True)
class NumberedFolderGap:
    """A position number absent from an observed part folder (evidence only)."""

    part_label: str
    number: int


@dataclass(frozen=True)
class NumberedFolderPosition:
    """One position of the single shared list proposed for the whole input."""

    number: int
    titles: tuple[str, ...]
    parts: tuple[str, ...]
    conflict: bool


@dataclass(frozen=True)
class NumberedFolderProposal:
    """Bounded, immutable, review-only proposal for one shared numbered list."""

    entries: tuple[NumberedFolderEntry, ...]
    parts: tuple[str, ...]
    gaps: tuple[NumberedFolderGap, ...]
    positions: tuple[NumberedFolderPosition, ...]


@dataclass
class _Record:
    path: str
    part_label: str | None
    number: int | None
    title: str | None
    title_key: str | None
    status: str
    issues: list[str]


def title_key(title):
    """Normalized comparison key for a title hint.

    NFKC normalization, whitespace collapsing and casefolding are used only
    for comparison; this function does not alter file identity. Two equal
    keys are a hint, not proof that two files hold the same arrangement.
    """
    normalized = unicodedata.normalize("NFKC", title)
    return " ".join(normalized.split()).casefold()


def _parse_filename(stem):
    """Parse ``number_title``; returns ``(number, title, issue_code)``.

    The stem is NFKC-normalized before matching so equivalent spellings and
    Unicode digits parse identically (project naming convention); the display
    title is the normalized title text.  The original candidate label stays
    preserved in the entry's ``path``.
    """
    normalized = unicodedata.normalize("NFKC", stem).strip()
    match = _FILENAME.match(normalized)
    if match is None:
        return None, None, MALFORMED_NAME
    number = int(match.group(1))
    title = (match.group(2) or "").strip()
    if number == 0 or number > MAX_NUMBER:
        return None, None, OUT_OF_RANGE_NUMBER
    if not title:
        return None, None, MISSING_TITLE
    if len(title) > MAX_TITLE_LENGTH:
        return None, None, TITLE_TOO_LONG
    return number, title, None


def _plan_entry(path):
    """Validate and parse one candidate reference; entry problems never raise."""
    record = _Record(path, None, None, None, None, REJECTED, [])
    try:
        relative_path(path)
    except ValueError:
        record.issues.append(UNSAFE_PATH)
        return record
    components = PurePosixPath(path).parts
    if len(components) != 2:
        record.issues.append(UNEXPECTED_DEPTH)
        return record
    record.part_label, filename = components
    if not filename.lower().endswith(".pdf"):
        record.issues.append(NOT_PDF)
        return record
    number, title, code = _parse_filename(filename[:-4])
    if code is not None:
        record.issues.append(code)
        return record
    record.number = number
    record.title = title
    record.title_key = title_key(title)
    record.status = CANDIDATE
    return record


def plan_numbered_folders(candidates):
    """Plan one shared numbered list from candidate part-folder PDF references.

    ``candidates`` is a list or tuple of caller-supplied relative PDF path
    strings.  Entries keep the caller's input order; all aggregates (parts,
    gaps, positions) are sorted deterministically.  Structural problems per
    entry become issue codes instead of exceptions.  ``ValueError`` is raised
    only when the input as a whole violates the documented bounds (fail
    closed, no partial planning).  Per-part gaps are computed from the
    highest number observed in that part, so they never expand into a huge
    range.
    """
    if not isinstance(candidates, (list, tuple)) or len(candidates) > MAX_FILES:
        raise ValueError(f"candidates must be a list or tuple of at most {MAX_FILES} relative path strings")

    records = []
    claims = {}  # (part_label, number) -> number of candidate claims
    number_titles = {}  # number -> {title_key: deterministic display title}
    title_numbers = {}  # title_key -> set of numbers
    number_parts = {}

    for path in candidates:
        if not isinstance(path, str):
            raise ValueError("candidate paths must be strings")
        record = _plan_entry(path)
        if record.status == CANDIDATE:
            claim = (record.part_label, record.number)
            claims[claim] = claims.get(claim, 0) + 1
            titles = number_titles.setdefault(record.number, {})
            titles[record.title_key] = min(titles.get(record.title_key, record.title), record.title)
            title_numbers.setdefault(record.title_key, set()).add(record.number)
            number_parts.setdefault(record.number, set()).add(record.part_label)
        records.append(record)

    conflict_numbers = {number for number, titles in number_titles.items() if len(titles) > 1}
    conflict_titles = {key for key, numbers in title_numbers.items() if len(numbers) > 1}

    seen_paths = set()
    for record in records:
        if record.number is not None and claims[(record.part_label, record.number)] > 1:
            record.issues.append(DUPLICATE_POSITION)
        if record.path in seen_paths:
            # An exact duplicate is still evidence of its position's claim; the
            # second copy is only additionally flagged, never merged away.
            record.issues.append(DUPLICATE_PATH)
            record.status = REJECTED
        seen_paths.add(record.path)
        if record.number is None:
            continue
        if record.number in conflict_numbers:
            record.issues.append(NUMBER_TITLE_CONFLICT)
        if record.title_key in conflict_titles:
            record.issues.append(TITLE_NUMBER_CONFLICT)

    part_numbers = {}
    for part_label, number in claims:
        part_numbers.setdefault(part_label, set()).add(number)

    gap_count = sum(max(numbers) - len(numbers) for numbers in part_numbers.values())
    if gap_count > MAX_GAPS:
        raise ValueError(f"proposal exceeds {MAX_GAPS} gap evidence records")

    # Gaps are per part, bounded by that part's own highest observed number:
    # cross-part consistency stays visible through each position's parts tuple,
    # and no part's stray high number can expand the range for every other part.
    gaps = tuple(
        NumberedFolderGap(part_label, number)
        for part_label in sorted(part_numbers)
        for number in range(1, max(part_numbers[part_label]) + 1)
        if number not in part_numbers[part_label]
    )
    positions = tuple(
        NumberedFolderPosition(
            number,
            tuple(number_titles[number][key] for key in sorted(number_titles[number])),
            tuple(sorted(number_parts[number])),
            number in conflict_numbers
            or any(key in conflict_titles for key in number_titles[number])
            or any(claims[(part, number)] > 1 for part in number_parts[number]),
        )
        for number in sorted(number_titles)
    )
    entries = tuple(
        NumberedFolderEntry(
            record.path,
            record.part_label,
            record.number,
            record.title,
            record.title_key,
            record.status,
            tuple(record.issues),
        )
        for record in records
    )
    return NumberedFolderProposal(
        entries=entries,
        parts=tuple(sorted(part_numbers)),
        gaps=gaps,
        positions=positions,
    )
