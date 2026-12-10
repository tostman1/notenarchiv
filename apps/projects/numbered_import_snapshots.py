"""Durable, immutable capture of one WP-43 numbered import proposal.

``capture_proposal`` is the capture-only stage of WP-43: it freezes the
read-only evidence snapshot of one completed indexed inventory together with
the exact project revision that was observed, and persists header plus
bounded evidence rows atomically.  It never decides, confirms, approves or
mutates any list, archive or project state: the project revision is
explicitly not incremented, no history rows are written, and the returned
proposal is a durable capture, not a final confirmation.

The transaction first runs one conditional no-op ``UPDATE`` of the ACTIVE
project at the expected revision (mirroring the verified writer-lock pattern
of ``duplicate_project`` and ``snapshot_services.authorize``); a stale or
archived project fails closed before any row is fetched.  The evidence rows
are the strict bounded ``dataclasses.asdict(IndexReference)`` payloads in
deterministic canonical order, bounded by ``MAX_EVIDENCE_ROWS``.

``validate_current`` rechecks one persisted capture against the current
authoritative state and reports an explicit staleness classification instead
of silently updating the capture; it claims no final confirmation and
acquires no lock.
"""

from dataclasses import asdict
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F

from apps.archive.models import IndexEntry, IndexScan
from apps.projects import models as m
from apps.projects import numbered_import as ni
from apps.projects.numbered_import_models import MAX_EVIDENCE_ROWS, _uuid
from apps.projects.services import ProjectConflict, reviewer

OK = "OK"
STALE_PROJECT_REVISION = "STALE_PROJECT_REVISION"
PROJECT_ARCHIVED = "PROJECT_ARCHIVED"
SCAN_NOT_READY = "SCAN_NOT_READY"
CHANGED_SOURCE = "CHANGED_SOURCE"
CHANGED_INVENTORY = "CHANGED_INVENTORY"
CAPTURE_INVALID = "CAPTURE_INVALID"

STALE_REASONS = {
    STALE_PROJECT_REVISION,
    PROJECT_ARCHIVED,
    SCAN_NOT_READY,
    CHANGED_SOURCE,
    CHANGED_INVENTORY,
}


def sha256_snapshot(snapshot):
    """Canonical SHA-256 of the bounded snapshot evidence for later revalidation."""
    from apps.projects.preflight_services import fingerprint

    return fingerprint(
        {
            "scan_id": snapshot.scan_id,
            "selected_path": snapshot.selected_path,
            "subset": snapshot.subset,
            "entry_count": snapshot.entry_count,
            "complete_coverage": snapshot.complete_coverage,
            "entries": [asdict(entry) for entry in snapshot.entries],
        }
    )


def capture_proposal(project_id, scan_id, *, actor, expected_revision):
    """Capture the immutable evidence snapshot for one project and one scan.

    ``project_id`` and ``scan_id`` identify the capture scope; ``actor`` must
    be an active authenticated user; ``expected_revision`` is the exact
    positive project revision the reviewer observed.  The capture runs in one
    atomic transaction and returns the persisted proposal.  It performs no
    workflow transition, no list, archive or project revision change and no
    approval of any file or version.
    """
    if type(expected_revision) is not int or expected_revision < 1:
        raise ProjectConflict()
    with transaction.atomic():
        # One conditional no-op UPDATE obtains the SQLite writer lock while
        # asserting the project is still ACTIVE at the expected revision.
        if not m.Project.objects.filter(pk=project_id, revision=expected_revision, status="ACTIVE").update(
            revision=F("revision")
        ):
            raise ProjectConflict()
        user = reviewer(actor)
        project = m.Project.objects.get(pk=project_id)
        scan = _resolve_scan(scan_id)
        snapshot = ni.build_indexed_proposal(scan.pk)
        proposal = m.NumberedImportProposal.objects.create(
            project=project,
            index_scan=scan,
            creator=user,
            captured_project_revision=project.revision,
            selected_path=snapshot.selected_path,
            subset=snapshot.subset,
            entry_count=snapshot.entry_count,
            snapshot_sha256=sha256_snapshot(snapshot),
        )
        try:
            m.NumberedImportEvidence.objects.bulk_create(_evidence_rows(proposal, snapshot), batch_size=1000)
        except (ValidationError, IntegrityError) as error:
            raise ValidationError("Bounded evidence capture failed") from error
        return proposal


def _resolve_scan(scan_id):
    """Resolve the capture's scan identity before any snapshot read."""
    if not (isinstance(scan_id, UUID) or (type(scan_id) is int and scan_id > 0)):
        raise ni.ProposalError("A valid positive scan identifier is required")
    try:
        return IndexScan.objects.get(pk=scan_id)
    except (ValidationError, ValueError, OverflowError):
        raise ni.ProposalError("A valid positive scan identifier is required") from None
    except IndexScan.DoesNotExist:
        raise ni.ProposalError("Unknown index scan") from None


def _evidence_rows(proposal, snapshot):
    """Bounded evidence rows, one per canonical inventory row, strictly ordered."""
    entries = list(
        IndexEntry.objects.filter(scan=proposal.index_scan)
        .select_related("source_version__source_file")
        .order_by("relative_path")[: MAX_EVIDENCE_ROWS + 1]
    )
    if len(entries) != len(snapshot.entries):
        raise ValidationError("Inventory changed during capture")
    rows = []
    for ordinal, (entry, reference) in enumerate(zip(entries, snapshot.entries, strict=True)):
        version = entry.source_version
        row = m.NumberedImportEvidence(
            proposal=proposal,
            index_entry=entry,
            pinned_source_version=version,
            pinned_source_file=version.source_file if version is not None else None,
            ordinal=ordinal,
            payload=asdict(reference),
        )
        # The writer lock holds these fetched references stable. Dense ordinals
        # are generated here, then checked by the database during bulk insertion.
        # Keep payload and model validation while avoiding per-row FK and constraint queries.
        row.full_clean(
            exclude={"proposal", "index_entry", "pinned_source_version", "pinned_source_file"},
            validate_unique=False,
            validate_constraints=False,
        )
        rows.append(row)
    return rows


def validate_current(proposal_id):
    """Revalidate one persisted capture against the current authoritative state.

    Returns ``(OK, None)`` while the capture still matches, otherwise
    ``(reason, None)`` with one explicit staleness classification.  The
    capture itself is never modified: staleness is reported, not repaired.
    This reports review evidence only; it claims no final confirmation and
    acquires no lock.
    """
    proposal = m.NumberedImportProposal.objects.get(pk=proposal_id)
    stored = list(
        proposal.evidence.select_related("pinned_source_version", "pinned_source_file").order_by("ordinal")[
            : MAX_EVIDENCE_ROWS + 1
        ]
    )
    if len(stored) != proposal.entry_count or [row.ordinal for row in stored] != list(range(proposal.entry_count)):
        return CAPTURE_INVALID, None
    try:
        from apps.projects.numbered_import_models import validate_evidence_payload
        from apps.projects.preflight_services import fingerprint

        for row in stored:
            validate_evidence_payload(row.payload)
            if (
                _uuid(row.payload["index_entry_id"]) != row.index_entry_id
                or _uuid(row.payload["source_version_id"]) != row.pinned_source_version_id
                or _uuid(row.payload["source_file_id"]) != row.pinned_source_file_id
            ):
                return CAPTURE_INVALID, None
        captured_digest = fingerprint(
            {
                "scan_id": str(proposal.index_scan_id),
                "selected_path": proposal.selected_path,
                "subset": proposal.subset,
                "entry_count": proposal.entry_count,
                "complete_coverage": not proposal.subset,
                "entries": [row.payload for row in stored],
            }
        )
    except ValidationError:
        return CAPTURE_INVALID, None
    if captured_digest != proposal.snapshot_sha256:
        return CAPTURE_INVALID, None
    project = m.Project.objects.get(pk=proposal.project_id)
    if project.status != "ACTIVE":
        return PROJECT_ARCHIVED, None
    if project.revision != proposal.captured_project_revision:
        return STALE_PROJECT_REVISION, None
    scan = proposal.index_scan
    if not (scan.inventory_ready and scan.completed):
        return SCAN_NOT_READY, None
    try:
        current = ni.build_indexed_proposal(scan.pk)
    except ni.ProposalError:
        return CAPTURE_INVALID, None
    if len(current.entries) != proposal.entry_count:
        return CHANGED_INVENTORY, None
    if sha256_snapshot(current) == proposal.snapshot_sha256:
        return OK, None
    if any(_source_drift(row) for row in stored):
        return CHANGED_SOURCE, None
    return CHANGED_INVENTORY, None


def _source_drift(row):
    """True when the pinned source file/version no longer matches the payload."""
    if row.pinned_source_version_id is None:
        return row.payload["source_version_id"] is not None
    version = row.pinned_source_version
    source = row.pinned_source_file
    if version.pk != _uuid(row.payload["source_version_id"]) or version.sha256 != row.payload["source_sha256"]:
        return True
    if source is None or source.pk != _uuid(row.payload["source_file_id"]):
        return True
    if (
        source.current_version_id != version.pk
        or source.revision != row.payload["source_revision"]
        or source.presence != row.payload["presence"]
    ):
        return True
    return version.revision != row.payload["pinned_version_revision"]
