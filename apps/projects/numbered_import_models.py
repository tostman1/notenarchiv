"""Immutable durable capture of a WP-43 numbered import proposal and its decisions.

This module registers the append-only persistence models for WP-43.
A :class:`NumberedImportProposal` is one frozen
evidence snapshot: it pins the capturing project revision, the exact indexed
inventory, the capturing actor and the canonical snapshot digest.  Each
:class:`NumberedImportEvidence` row stores the strict bounded
``dataclasses.asdict(IndexReference)`` payload of exactly one inventory row.

A :class:`NumberedImportDecision` references one immutable proposal and
records the explicit, caller-compiled decisions for the single shared list:
mode, renumber acknowledgement, conflict acknowledgements, the explicit
excluded-evidence acknowledgement, frozen catalog pins and the canonical
decision digest. Each
:class:`NumberedImportDecisionSlot` freezes one dense position of that
compiled list.  Decision capture is still decision capture only: no
confirmation, no PDF approval, no list, archive or project revision mutation.

The receipt pins exactly one committed confirmation and its resulting revision
and position identities. Capture records alone cause no list or archive mutation.
Instance saves deny updates and deletes so the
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
from core.numbered_folder_decisions import MAX_SLOTS, MODE_PRESERVE, MODE_RENUMBER

MAX_EVIDENCE_ROWS = 10_000
MAX_ISSUE_CODES = 16
MAX_ISSUE_CODE_LENGTH = 64
MAX_CAPTURE_IDS = 10_000

# Canonical UUID form shared with the pure decision compiler.
UUID_PATTERN = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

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


def validate_catalog_pins(value):
    """Strict versioned catalog evidence; NULL legacy captures fail closed."""
    if type(value) is not dict or set(value) != {"version", "arrangements"}:
        raise ValidationError("Trustworthy catalog pins are required.")
    if type(value["version"]) is not int or value["version"] != 1:
        raise ValidationError("Catalog pins have an invalid schema version.")
    rows = value["arrangements"]
    if type(rows) is not list or len(rows) > MAX_SLOTS:
        raise ValidationError("Catalog pins must contain bounded arrangement evidence.")
    bounded_json(value, maximum=2_097_152)
    names = {
        "arrangement_id",
        "arrangement_revision",
        "work_id",
        "work_revision",
        "title",
        "composer",
        "arranger",
        "edition",
    }
    ids = []
    for row in rows:
        if type(row) is not dict or set(row) != names:
            raise ValidationError("Catalog pin fields are invalid.")
        for name in ("arrangement_id", "work_id"):
            item = row[name]
            if type(item) is not str or UUID_PATTERN.fullmatch(item) is None or str(UUID(item)) != item:
                raise ValidationError("Catalog pin identities must be canonical UUID strings.")
        for name in ("arrangement_revision", "work_revision"):
            if type(row[name]) is not int or not 1 <= row[name] <= 2_147_483_647:
                raise ValidationError("Catalog pin revisions are invalid.")
        for name, maximum in (("title", 200), ("composer", 160), ("arranger", 160), ("edition", 160)):
            if type(row[name]) is not str or len(row[name]) > maximum:
                raise ValidationError("Catalog pin identifying fields are invalid.")
        if not row["title"]:
            raise ValidationError("Catalog pin title is required.")
        ids.append(row["arrangement_id"])
    if ids != sorted(set(ids)):
        raise ValidationError("Catalog pins must contain unique arrangements in canonical order.")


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


class NumberedImportDecision(Record):
    """Append-only durable capture of the explicit decisions for one proposal.

    The capture references one immutable proposal and its capturing actor;
    ``mode``, ``renumber_ack``, ``conflict_acks`` and
    ``excluded_evidence_ids`` are the bounded JSON fields the pure compiler
    and the catalog service already validated.  ``digest`` is the canonical
    fingerprint of every decision field plus the proposal's snapshot digest.
    ``catalog_pins`` freezes selected arrangement/work revisions and identifying
    fields; NULL is retained only for legacy rows and is never trustworthy.
    """

    proposal = models.ForeignKey(NumberedImportProposal, on_delete=models.PROTECT, related_name="decisions")
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="import_decisions")
    mode = models.CharField(max_length=16)
    renumber_ack = models.BooleanField()
    conflict_acks = models.JSONField(default=list, blank=True)
    excluded_evidence_ids = models.JSONField(default=list, blank=True)
    catalog_pins = models.JSONField(null=True, default=None)
    digest = models.CharField(max_length=64)

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Numbered import decisions are append-only.")
        if self.mode not in (MODE_PRESERVE, MODE_RENUMBER):
            raise ValidationError("Decision mode must be PRESERVE or RENUMBER.")
        if type(self.renumber_ack) is not bool or self.renumber_ack != (self.mode == MODE_RENUMBER):
            raise ValidationError("Decision mode and renumber acknowledgement must match.")
        if not re.fullmatch(r"[0-9a-f]{64}", self.digest or ""):
            raise ValidationError("Decision digest is required.")
        _number_list(self.conflict_acks, "conflict_acks")
        _id_list(self.excluded_evidence_ids, "excluded_evidence_ids")
        validate_catalog_pins(self.catalog_pins)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(mode__in=[MODE_PRESERVE, MODE_RENUMBER]), name="projects_decision_valid_mode"
            ),
            models.CheckConstraint(
                condition=Q(mode=MODE_RENUMBER, renumber_ack=True) | Q(mode=MODE_PRESERVE, renumber_ack=False),
                name="projects_decision_renumber_ack",
            ),
        ]

    def __str__(self):
        return f"Numbered import decisions · {str(self.pk)[:8]}"


class NumberedImportDecisionSlot(Record):
    """One dense frozen position of a captured compiled shared list."""

    decision = models.ForeignKey(NumberedImportDecision, on_delete=models.PROTECT, related_name="slots")
    arrangement = models.ForeignKey(
        "catalog.Arrangement", on_delete=models.PROTECT, null=True, blank=True, related_name="import_decision_slots"
    )
    order = models.PositiveIntegerField()
    source_number = models.PositiveIntegerField()
    reserve = models.BooleanField()

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Numbered import decision slots are append-only.")
        arrangement_id = self.arrangement_id
        if arrangement_id is not None and (
            type(arrangement_id) is not UUID or UUID_PATTERN.fullmatch(str(arrangement_id)) is None
        ):
            raise ValidationError("Slot arrangement must be a canonical catalog arrangement identity.")
        if self.reserve != (arrangement_id is None):
            raise ValidationError("A slot is either an explicit reserve or one selected arrangement.")
        if self.order is None or self.order < 1 or self.source_number is None or self.source_number < 1:
            raise ValidationError("Slot order and source number must be positive.")

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["decision", "order"], name="projects_decision_slot_once"),
            models.CheckConstraint(
                condition=Q(order__gte=1, order__lte=MAX_SLOTS, source_number__gte=1, source_number__lte=MAX_SLOTS),
                name="projects_decision_slot_bounded",
            ),
            models.CheckConstraint(
                condition=Q(reserve=True, arrangement__isnull=True) | Q(reserve=False, arrangement__isnull=False),
                name="projects_decision_slot_reserve",
            ),
        ]

    def __str__(self):
        return f"Numbered import decision slot · {self.order} · {str(self.pk)[:8]}"


class NumberedImportReceipt(Record):
    """Immutable exactly-once confirmation, bound to the complete request."""

    proposal = models.OneToOneField(NumberedImportProposal, on_delete=models.PROTECT, related_name="receipt")
    decision = models.OneToOneField(NumberedImportDecision, on_delete=models.PROTECT, related_name="receipt")
    token = models.UUIDField(unique=True)
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    expected_revision = models.PositiveBigIntegerField()
    decision_digest = models.CharField(max_length=64)
    project_revision = models.OneToOneField("projects.ProjectRevision", on_delete=models.PROTECT)
    position_ids = models.JSONField()

    def clean(self):
        if not self._state.adding:
            raise ValidationError("Numbered import receipts are append-only.")
        if self.decision.proposal_id != self.proposal_id or self.decision.digest != self.decision_digest:
            raise ValidationError("Receipt must match the exact proposal and decision.")
        if (
            self.expected_revision != self.proposal.captured_project_revision
            or self.project_revision.project_id != self.proposal.project_id
            or self.project_revision.revision != self.expected_revision + 1
        ):
            raise ValidationError("Receipt must pin the exact project revision.")
        _id_list(self.position_ids, "position_ids")
        if not 1 <= len(self.position_ids) <= MAX_SLOTS:
            raise ValidationError("Receipt positions must be bounded and nonempty.")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(expected_revision__gte=1), name="projects_receipt_revision"),
        ]


def _number_list(value, name):
    """Bounded JSON conflict-ack list: unique positive position numbers, no duplicates."""
    if type(value) is not list:
        raise ValidationError(f"{name} must be a bounded JSON list.")
    if len(value) > MAX_SLOTS:
        raise ValidationError(f"{name} exceeds its bound.")
    seen = set()
    for item in value:
        if type(item) is not int or not 1 <= item <= MAX_SLOTS or item in seen:
            raise ValidationError(f"{name} must contain unique position numbers only.")
        seen.add(item)


def _id_list(value, name):
    """Bounded JSON acknowledgement list: strict canonical UUID strings, no duplicates."""
    if type(value) is not list:
        raise ValidationError(f"{name} must be a bounded JSON list.")
    if len(value) > MAX_CAPTURE_IDS:
        raise ValidationError(f"{name} exceeds its bound.")
    seen = set()
    for item in value:
        if type(item) is not str or UUID_PATTERN.fullmatch(item) is None or item in seen:
            raise ValidationError(f"{name} must contain unique canonical identifiers only.")
        seen.add(item)
