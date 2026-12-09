"""Read-only numbered part-folder import proposal from an indexed inventory (WP-43).

This is the second, still review-only increment of WP-43.  It turns the
durable inventory of one completed :class:`archive.IndexScan` into a single
bounded, immutable evidence snapshot for the pure planner from
:mod:`core.numbered_folders`.  It performs no RAW or CLEAN reads or writes,
opens no files, runs no background job work and never decides automatically:
no approval, no confirmation, no catalog inference and no mutation of any
list, archive or database state.  The snapshot is read-only evidence, not a
durable final confirmation: a later persistence stage must revalidate every
pinned value against the authoritative database and project revision state
before any list mutation.

Eligibility mirrors the verified indexer semantics of
``apps.archive.indexing``: only ``FILE`` rows in state ``COPIED`` can be
eligible (a byte-verified, validated CLEAN copy with a pinned
``source_version``).  ``SKIPPED`` rows are non-PDF files the indexer never
copied; ``FAILED`` rows retain their ``error_code`` evidence; ``UNSAFE`` and
``PENDING`` rows remain visible.  A pinned source is eligible only when the
version's recorded ``sha256`` matches the entry, the owning
``source_file.relative_path`` matches the entry, the version is still the
source file's current version, the source file's presence is ``PRESENT`` and
the PDF state is ``VALID``; otherwise the row is explicit ``STALE_SOURCE``,
``MISMATCHED_SOURCE``, ``MISSING_SOURCE`` or ``INVALID_SOURCE`` evidence.

Path references are derived by safely stripping ``scan.selected_path`` from
the canonical ``IndexEntry.relative_path``.  Missing, empty, noncanonical or
outside-root references are ``REJECTED`` and remain visible; they are never
relabeled as legitimate candidates.  ``subset`` is exposed as explicit
coverage evidence (``complete_coverage``); a subset scan covers only the
selected rows and is never claimed as a complete folder import.
"""

from dataclasses import dataclass
from uuid import UUID

from core.numbered_folders import MAX_FILES, MAX_PATH_LENGTH, NumberedFolderProposal, plan_numbered_folders
from core.paths import relative_path

ELIGIBLE = "ELIGIBLE"
REJECTED = "REJECTED"

UNSAFE_PATH = "UNSAFE_PATH"
NONCANONICAL_PATH = "NONCANONICAL_PATH"
OUTSIDE_ROOT = "OUTSIDE_ROOT"
INCONSISTENT_ENTRY = "INCONSISTENT_ENTRY"
NON_PDF = "NON_PDF"
FAILED_ENTRY = "FAILED_ENTRY"
PENDING_ENTRY = "PENDING_ENTRY"
SOURCE_NOT_PINNED = "SOURCE_NOT_PINNED"
STALE_SOURCE = "STALE_SOURCE"
MISMATCHED_SOURCE = "MISMATCHED_SOURCE"
MISSING_SOURCE = "MISSING_SOURCE"
INVALID_SOURCE = "INVALID_SOURCE"

# Bounded before any inventory row is fetched: one scan may contribute at most
# the planner's MAX_FILES candidate references (checked on the row count).
MAX_CANDIDATE_REFERENCES = MAX_FILES

_SCAN_KINDS = {"FILE", "UNSAFE"}
_SCAN_STATES = {"PENDING", "COPIED", "SKIPPED", "FAILED"}


class ProposalError(ValueError):
    """Input, identity, readiness or boundedness violation; the proposal fails closed."""


class ScanNotReadyError(ProposalError):
    """The selected inventory is not a completed, usable scan."""


@dataclass(frozen=True)
class IndexReference:
    """One inventoried row: original index evidence plus pinned source evidence."""

    index_entry_id: str
    original_path: str
    state: str
    kind: str
    error_code: str
    source_version_id: str | None
    source_sha256: str
    source_file_id: str | None
    current_version_id: str | None
    source_revision: int | None
    pinned_version_revision: int | None
    presence: str
    reference: str
    status: str
    issues: tuple[str, ...]


@dataclass(frozen=True)
class IndexedProposal:
    """Immutable, review-only proposal snapshot for one selected inventory.

    ``complete_coverage`` is explicit evidence only: a subset scan covers just
    its selected rows and never claims a complete folder import.  This
    snapshot is read-only evidence; no durable confirmation is claimed.
    """

    scan_id: str
    selected_path: str
    subset: bool
    entry_count: int
    complete_coverage: bool
    entries: tuple[IndexReference, ...]
    proposal: NumberedFolderProposal


def _resolve_scan(scan_id, using):
    """Resolve the scan identity; invalid, unknown or not-ready scans fail closed.

    ``scan_id`` is a strictly positive integer (bool excluded) or the scan's
    UUID primary key; other types, zero, negatives, floats and strings are
    rejected before any database access.  Unknown identities fail closed as an
    error, never as an empty proposal.
    """
    from django.core.exceptions import ValidationError

    from apps.archive.models import IndexScan

    if not (isinstance(scan_id, UUID) or (type(scan_id) is int and scan_id > 0)):
        raise ProposalError("A valid positive scan identifier is required")
    try:
        return IndexScan.objects.using(using).select_related("job").get(pk=scan_id)
    except (ValidationError, ValueError, OverflowError):
        raise ProposalError("A valid positive scan identifier is required") from None
    except IndexScan.DoesNotExist:
        raise ProposalError("Unknown index scan") from None


def _reference(path, selected_path):
    """Safely strip the selected root; inconsistent references are never relabeled."""
    if not isinstance(path, str) or not path or "\\" in path or len(path) > MAX_PATH_LENGTH:
        return "", (UNSAFE_PATH,)
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return "", (NONCANONICAL_PATH,)
    try:
        relative_path(path)
        relative_path(selected_path, allow_root=True)
    except ValueError:
        return "", (UNSAFE_PATH,)
    if selected_path:
        prefix = selected_path.split("/")
        if len(prefix) > len(parts) or parts[: len(prefix)] != prefix:
            return "", (OUTSIDE_ROOT,)
        parts = parts[len(prefix) :]
    if not parts:
        return "", (INCONSISTENT_ENTRY,)
    return "/".join(parts), ()


def _source_problem(entry, source, version):
    """Explicit source-evidence problem for a COPIED row, or None when eligible."""
    if version is None:
        return SOURCE_NOT_PINNED
    if entry.sha256 != version.sha256 or source is None or source.relative_path != entry.relative_path:
        return MISMATCHED_SOURCE
    if source.current_version_id != version.pk:
        return STALE_SOURCE
    if source.presence != "PRESENT":
        return MISSING_SOURCE
    if version.pdf_state != "VALID":
        return INVALID_SOURCE
    return None


def _classify(entry, reference, structural, version):
    """Map verified indexer states to explicit review evidence, never auto-decisions."""
    if structural:
        return REJECTED, structural
    if entry.kind not in _SCAN_KINDS or entry.state not in _SCAN_STATES:
        return REJECTED, (INCONSISTENT_ENTRY,)
    if entry.kind != "FILE":
        if entry.state == "FAILED":
            return REJECTED, (FAILED_ENTRY,)
        return REJECTED, (INCONSISTENT_ENTRY,)
    if entry.state == "COPIED":
        problem = _source_problem(entry, version.source_file if version is not None else None, version)
        if problem is not None:
            return REJECTED, (problem,)
        if not reference.lower().endswith(".pdf"):
            # The indexer only copies PDFs; a non-PDF COPIED row is an
            # inconsistent inventory state and stays visible, never eligible.
            return REJECTED, (NON_PDF,)
        return ELIGIBLE, ()
    if entry.state == "SKIPPED":
        # The indexer skips non-PDF files; nothing was copied or validated.
        if reference.lower().endswith(".pdf"):
            return REJECTED, (INCONSISTENT_ENTRY,)
        return REJECTED, (NON_PDF,)
    if entry.state == "FAILED":
        return REJECTED, (FAILED_ENTRY,)
    return REJECTED, (PENDING_ENTRY,)


def build_indexed_proposal(scan_id, using="default"):
    """Build the immutable review-only evidence snapshot for one scan.

    ``scan_id`` identifies the scan (a UUID, the scan's primary key type, or a
    strictly positive integer); ``using`` selects the database alias honored by
    every read.  The selected scan must be a completed scan with a recorded
    inventory; its row count must stay within the planner's ``MAX_FILES``
    bound, checked before any row is fetched.  Deterministic ordering is by
    canonical ``relative_path``.  Returns an :class:`IndexedProposal`;
    invalid input, unknown or not-ready scans and bound exhaustion fail closed
    without partial results.  This function only reads: it never mutates the
    database, lists, archive state or the filesystem and never decides
    automatically.  A later persisted confirmation must revalidate this
    snapshot.
    """
    from apps.archive.models import IndexEntry

    scan = _resolve_scan(scan_id, using)
    if not (scan.inventory_ready and scan.completed):
        raise ScanNotReadyError("The selected inventory is not a completed scan")
    try:
        relative_path(scan.selected_path, allow_root=True)
    except ValueError:
        raise ProposalError("Invalid selected inventory root") from None

    entries_qs = IndexEntry.objects.using(using).filter(scan=scan)
    if entries_qs.count() > MAX_CANDIDATE_REFERENCES:
        raise ProposalError(f"inventory exceeds the {MAX_CANDIDATE_REFERENCES} candidate reference bound")
    entries = list(
        entries_qs.select_related("source_version", "source_version__source_file").order_by("relative_path")[
            : MAX_CANDIDATE_REFERENCES + 1
        ]
    )
    if len(entries) > MAX_CANDIDATE_REFERENCES:
        raise ProposalError("Inventory changed beyond the candidate reference bound")

    selected = scan.selected_path
    references = []
    planner_input = []
    for entry in entries:
        reference, structural = _reference(entry.relative_path, selected)
        status, issues = _classify(entry, reference, structural, entry.source_version)
        references.append((entry, reference, status, issues))
        if status == ELIGIBLE:
            planner_input.append(reference)

    try:
        proposal = plan_numbered_folders(planner_input)
    except ValueError as error:
        # The planner failed closed on whole-input or gap exhaustion; never
        # return a partial proposal.
        raise ProposalError(str(error)) from None

    entries_out = []
    for entry, reference, status, issues in references:
        version = entry.source_version
        source = version.source_file if version is not None else None
        entries_out.append(
            IndexReference(
                index_entry_id=str(entry.pk),
                original_path=entry.relative_path,
                state=entry.state,
                kind=entry.kind,
                error_code=entry.error_code,
                source_version_id=str(version.pk) if version is not None else None,
                source_sha256=version.sha256 if version is not None else "",
                source_file_id=str(source.pk) if source is not None else None,
                current_version_id=str(source.current_version_id)
                if source is not None and source.current_version_id is not None
                else None,
                source_revision=source.revision if source is not None else None,
                pinned_version_revision=version.revision if version is not None else None,
                presence=source.presence if source is not None else "",
                reference=reference,
                status=status,
                issues=issues,
            )
        )

    return IndexedProposal(
        scan_id=str(scan.pk),
        selected_path=scan.selected_path,
        subset=scan.subset,
        entry_count=len(entries_out),
        complete_coverage=not scan.subset,
        entries=tuple(entries_out),
        proposal=proposal,
    )
