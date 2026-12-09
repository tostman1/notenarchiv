"""Immutable durable capture of a WP-43 numbered import proposal.

This module registers only the append-only persistence models for the
capture stage of WP-43.  A :class:`NumberedImportProposal` is one frozen
evidence snapshot: it pins the capturing project revision, the exact indexed
inventory, the capturing actor and the canonical snapshot digest.  Each
:class:`NumberedImportEvidence` row stores the strict bounded
``dataclasses.asdict(IndexReference)`` payload of exactly one inventory row.

Capture is deliberately capture-only: no workflow state, no confirmation,
no list or archive mutation.  The models deny every update and delete so the
captured evidence stays historical; FK targets are PROTECT so referenced
histories are retained.
"""

import re
from dataclasses import fields
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.archive.validation import bounded_json, path_value
from apps.projects.models import Record

MAX_EVIDENCE_ROWS = 10_000
MAX_ISSUE_CODES = 16
MAX_ISSUE_CODE_LENGTH = 64

# (type, max length, nullable, required non-empty) for every captured
# IndexReference field; the payload must match this fixed shape exactly.
_EVIDENCE_FIELDS = {
    "index_entry_id": (str, 64, False, True),
    "original_path": (str, 1024, False, True),
    "state": (str, 16, False, True),
    "kind": (str, 16, False, True),
    "error_code": (str, 40, False, False),
    "source_version_id": (str, 64, True, False),
    "source_sha256": (str, 64, False, False),
    "source_file_id": (str, 64, True, False),
    "current_version_id": (str, 64, True, False),
    "source_revision": (int, None, True, False),
    "pinned_version_revision": (int, None, True, False),
    "presence": (str, 16, False, False),
    "reference": (str, 1024, False, False),
    "status": (str, 16, False, True),
    "issues": (tuple, None, False, False),
}


def _reference_fields():
    """Return the adapter's IndexReference; its field set is the single source."""
    from apps.projects.numbered_import import IndexReference

    return IndexReference


def _uuid(value):
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def validate_evidence_payload(value):
    """Strict bounded validation for one captured ``IndexReference`` payload.

    The payload must be exactly the ``dataclasses.asdict(IndexReference)``
    mapping: fixed fields, fixed types, bounded lengths, a bounded issue code
    list and a bounded overall JSON size.  It is validated before any row is
    written so one corrupted or oversized row fails the capture instead of
    persisting.  ``issues`` accepts tuple and list so validation stays strict
    across the JSON round-trip.
    """
    if type(value) is not dict:
        raise ValidationError("Evidence payload must be one bounded object.")
    expected = {field.name for field in fields(_reference_fields())}
    if set(value) != expected:
        raise ValidationError("Evidence payload must match the captured index reference fields.")
    bounded_json(value)
    for name, (type_, length, nullable, nonempty) in _EVIDENCE_FIELDS.items():
        item = value[name]
        if type_ is tuple:
            if (
                type(item) not in (tuple, list)
                or len(item) > MAX_ISSUE_CODES
                or any(type(code) is not str or not code or len(code) > MAX_ISSUE_CODE_LENGTH for code in item)
            ):
                raise ValidationError(f"Evidence field {name} is invalid.")
            continue
        if item is None:
            if not nullable:
                raise ValidationError(f"Evidence field {name} is invalid.")
            continue
        if type(item) is not type_:
            raise ValidationError(f"Evidence field {name} is invalid.")
        if length is not None and len(item) > length:
            raise ValidationError(f"Evidence field {name} exceeds its bound.")
        if type_ is int and item < 0:
            raise ValidationError(f"Evidence field {name} is invalid.")
        if type_ is str and nonempty and not item:
            raise ValidationError(f"Evidence field {name} is invalid.")
        if name.endswith("_id") and _uuid(item) is None:
            raise ValidationError(f"Evidence field {name} is invalid.")


class NumberedImportProposal(Record):
    """Immutable capture of one indexed numbered-folder import proposal."""

    project = models.ForeignKey("projects.Project", on_delete=models.PROTECT, related_name="numbered_imports")
    index_scan = models.ForeignKey("archive.IndexScan", on_delete=models.PROTECT, related_name="import_proposals")
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="numbered_imports")
    captured_project_revision = models.PositiveBigIntegerField()
    selected_path = models.CharField(max_length=1024, blank=True)
    subset = models.BooleanField()
    entry_count = models.PositiveIntegerField()
    snapshot_sha256 = models.CharField(max_length=64)

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Numbered import capture is append-only.")
        path_value(self.selected_path, allow_root=True)
        if not re.fullmatch(r"[0-9a-f]{64}", self.snapshot_sha256 or ""):
            raise ValidationError("Snapshot digest is required.")

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(captured_project_revision__gte=1), name="projects_capture_revision"),
            models.CheckConstraint(
                condition=Q(entry_count__gt=0, entry_count__lte=MAX_EVIDENCE_ROWS), name="projects_capture_bounded"
            ),
        ]

    def __str__(self):
        return f"Numbered import capture · {str(self.pk)[:8]}"


class NumberedImportEvidence(Record):
    """One captured inventory row, frozen as a bounded strict payload."""

    proposal = models.ForeignKey(NumberedImportProposal, on_delete=models.PROTECT, related_name="evidence")
    index_entry = models.ForeignKey("archive.IndexEntry", on_delete=models.PROTECT, related_name="import_evidence")
    pinned_source_version = models.ForeignKey(
        "archive.SourceVersion", on_delete=models.PROTECT, null=True, blank=True, related_name="import_evidence"
    )
    pinned_source_file = models.ForeignKey(
        "archive.SourceFile", on_delete=models.PROTECT, null=True, blank=True, related_name="import_evidence"
    )
    ordinal = models.PositiveIntegerField()
    payload = models.JSONField()

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Numbered import evidence is append-only.")
        validate_evidence_payload(self.payload)
        if self.index_entry_id and self.index_entry.scan_id != self.proposal.index_scan_id:
            raise ValidationError("Evidence entry belongs to another scan.")
        if self.index_entry_id and self.payload.get("index_entry_id") != str(self.index_entry_id):
            raise ValidationError("Evidence payload identifies another index entry.")
        payload_version = _uuid(self.payload.get("source_version_id"))
        if payload_version != self.pinned_source_version_id:
            raise ValidationError("Pinned source version does not match the payload.")
        if _uuid(self.payload.get("source_file_id")) != self.pinned_source_file_id:
            raise ValidationError("Pinned source file does not match the payload.")
        if self.pinned_source_version_id:
            version = self.pinned_source_version
            if payload_version is None or version.pk != payload_version:
                raise ValidationError("Pinned source version does not match the payload.")
            if self.pinned_source_file_id and version.source_file_id != self.pinned_source_file_id:
                raise ValidationError("Pinned source file does not match the pinned source version.")
        elif self.pinned_source_file_id:
            raise ValidationError("A pinned source file requires the pinned source version.")

    class Meta:
        ordering = ["ordinal", "id"]
        constraints = [
            models.UniqueConstraint(fields=["proposal", "ordinal"], name="projects_capture_evidence_once"),
            models.CheckConstraint(
                condition=Q(ordinal__gte=0, ordinal__lt=MAX_EVIDENCE_ROWS), name="projects_capture_ordinal"
            ),
        ]

    def __str__(self):
        return f"Numbered import evidence · {self.ordinal} · {str(self.pk)[:8]}"
