"""Bounded CAT-07 database-status reports; no approval, file verification or writes.

Build one snapshot for navigation/export: filters are validated and retained,
ancestor paths and digital eligibility are cached once. Adapter internals retain
their authoritative revision/publication checks. Inventory is not completeness.
"""

import csv
import io
import unicodedata
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from apps.archive import models as archive
from apps.archive.content_contract import confirmed_content_edition, legacy_content_edition
from apps.archive.services import ArchiveConflict
from apps.catalog.models import Arrangement, ExpectedPart, PhysicalLocation, PhysicalStockItem
from apps.catalog.physical_models import MAX_LOCATION_DEPTH

MAX_REPORT_RECORDS = 5000
STATUS_NOTICE = "Datenbank-Archivstatus; keine aktuelle Dateiintegritätsprüfung."


class ReportLimitError(ValidationError):
    """An incomplete snapshot/export must never masquerade as a complete report."""


class ReportKind(StrEnum):
    INVENTORY = "inventory"
    LOCATIONS = "locations"
    MISSING_DAMAGED = "missing_damaged"
    ABSENT_DIGITAL = "absent_digital"
    DIGITAL_INCOMPLETE = "digital_incomplete"
    ACQUISITION_HISTORY = "acquisition_history"
    PHYSICAL_COMPLETENESS = "physical_completeness"


def _normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


@dataclass(frozen=True)
class ReportFilters:
    text: str = ""
    location_id: UUID | None = None
    arrangement_id: UUID | None = None

    def __post_init__(self):
        if not isinstance(self.text, str) or len(self.text) > 200:
            raise ValidationError(_("Der Suchtext darf höchstens 200 Zeichen enthalten."))
        object.__setattr__(self, "text", _normalize(self.text))
        for name in ("location_id", "arrangement_id"):
            value = getattr(self, name)
            if value is not None:
                try:
                    object.__setattr__(self, name, UUID(str(value)))
                except (ValueError, TypeError, AttributeError):
                    raise ValidationError(_("Bitte wählen Sie einen gültigen Standort bzw. ein Arrangement.")) from None


@dataclass(frozen=True)
class ReportRow:
    """Stable export/UI fields. None quantities mean unknown, never zero copies."""

    stock_id: UUID | None = None
    inventory_id: str = ""
    work_id: UUID | None = None
    work: str = ""
    arrangement_id: UUID | None = None
    arrangement: str = ""
    part_id: UUID | None = None
    part: str = ""
    score_role: str = ""
    content_edition_id: UUID | None = None
    location_id: UUID | None = None
    location_path: str = ""
    available_count: int | None = None
    missing_count: int | None = None
    damaged_count: int | None = None
    condition: str = ""
    acquisition_date: date | None = None
    acquisition_cost: Decimal | None = None
    notes: str = ""
    digital_available: bool | None = None
    digital_scope: str = ""
    physical_completeness: str = ""
    digital_completeness: str = ""
    missing_parts: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class LocationRow:
    location_id: UUID
    name: str
    kind: str
    path: str
    parent_id: UUID | None
    stock_rows: int


@dataclass(frozen=True)
class PhysicalReport:
    kind: ReportKind
    filters: ReportFilters
    rows: tuple[ReportRow, ...]
    locations: tuple[LocationRow, ...] = ()
    status_notice: str = STATUS_NOTICE


def _bounded(queryset, label, limit):
    rows = list(queryset[: limit + 1])
    if len(rows) > limit:
        raise ReportLimitError(
            _(
                "Der Bericht überschreitet die Grenze von %(limit)s Einträgen (%(label)s). "
                "Bitte grenzen Sie die Auswahl ein; es wurden keine Zeilen ausgelassen."
            )
            % {"limit": limit, "label": label}
        )
    return rows


def _part_label(part):
    return " · ".join(
        value
        for value in (
            part.instrument.name,
            part.instrument.transposition,
            part.instrument.get_clef_display(),
            part.code,
            part.label,
        )
        if value
    )


class _Snapshot:
    def __init__(self, filters, using, limit):
        self.filters = filters
        self.using = using
        self.limit = limit
        self.locations = {
            row.pk: row for row in _bounded(PhysicalLocation.objects.using(using).order_by("pk"), "Standorte", limit)
        }
        self.paths, self.ancestors = {}, {}
        for pk in self.locations:
            self._path(pk)
        if filters.location_id is not None and filters.location_id not in self.locations:
            raise ValidationError(_("Der gewählte Standort ist nicht mehr vorhanden."))
        arrangements = Arrangement.objects.using(using).select_related("work").order_by("pk")
        if filters.arrangement_id is not None:
            arrangements = arrangements.filter(pk=filters.arrangement_id)
        self.arrangements = {row.pk: row for row in _bounded(arrangements, "Arrangements", limit)}
        if filters.arrangement_id is not None and not self.arrangements:
            raise ValidationError(_("Das gewählte Arrangement ist nicht mehr vorhanden."))
        stock = (
            PhysicalStockItem.objects.using(using)
            .select_related("work", "arrangement", "part__instrument")
            .order_by("inventory_key", "pk")
        )
        if filters.arrangement_id is not None:
            stock = stock.filter(arrangement_id=filters.arrangement_id)
        if filters.location_id is not None:
            stock = stock.filter(
                location_id__in=[pk for pk, chain in self.ancestors.items() if filters.location_id in chain]
            )
        # Bounds apply before free-text matching; do not load an unbounded candidate set.
        self.stock = _bounded(stock, "Inventar", limit)
        expected = (
            ExpectedPart.objects.using(using)
            .filter(arrangement_id__in=self.arrangements)
            .select_related("part__instrument")
            .order_by("pk")
        )
        self.expected = _bounded(expected, "Erwartete Stimmen", limit)
        self.digital_ids, self.digital_parts, self.digital_scores = set(), set(), set()
        self.digital_arrangements = set()
        self._digital()
        self.digital_works = {self.arrangements[pk].work_id for pk in self.digital_arrangements}
        self.stock_arrangements = {item.arrangement_id for item in self.stock}

    def _path(self, pk):
        if pk in self.paths:
            return self.paths[pk]
        chain, current = [], pk
        while current is not None:
            if current in chain or len(chain) >= MAX_LOCATION_DEPTH or current not in self.locations:
                raise ValidationError(_("Die Standorthierarchie ist ungültig. Bitte korrigieren Sie sie zuerst."))
            chain.append(current)
            current = self.locations[current].parent_id
        for index, node in enumerate(chain):
            ancestors = tuple(reversed(chain[index:]))
            self.ancestors[node] = ancestors
            self.paths[node] = " / ".join(self.locations[item].name for item in ancestors)
        return self.paths[pk]

    def _digital(self):
        using, limit = self.using, self.limit
        # The adapters load nested occurrences/pages. Preflight those DB rows too,
        # so even adversarial/recovered data cannot escape the snapshot read bound.
        editions = _bounded(
            archive.ContentEdition.objects.using(using).filter(arrangement_id__in=self.arrangements).order_by("pk"),
            "Digitale Fassungen",
            limit,
        )
        assignments = _bounded(
            archive.ArchiveAssignment.objects.using(using)
            .usable()
            .filter(archive_file__arrangement_id__in=self.arrangements)
            .select_related("archive_file")
            .order_by("pk"),
            "Ganzdatei-Zuordnungen",
            limit,
        )
        edition_ids = [edition.pk for edition in editions]
        file_ids = [assignment.archive_file_id for assignment in assignments]
        for model, query, label in (
            (archive.ContentEditionRevision, {"edition_id__in": edition_ids}, "Fassungsrevisionen"),
            (archive.ContentReference, {"revision__edition_id__in": edition_ids}, "Seitenzuordnungen"),
            (archive.SourcePage, {"source_version__archive_files__pk__in": file_ids}, "Quellseiten"),
        ):
            _bounded(model.objects.using(using).filter(**query).values_list("pk", flat=True).distinct(), label, limit)
        # Presence is not selection: multiple eligible editions still mean available.
        # Use legacy_content_edition directly; resolve_legacy_content additionally
        # hashes via edition_services.resolve and is unsuitable for DB-status reports.
        for identity in [*editions, *assignments]:
            try:
                resolved = (
                    confirmed_content_edition(identity.pk, using=using, verify=False)
                    if isinstance(identity, archive.ContentEdition)
                    else legacy_content_edition(identity.pk, using=using, verify=False)
                )
            except (ValidationError, ArchiveConflict, ObjectDoesNotExist):
                continue
            if not resolved.inputs:
                continue
            self.digital_ids.add(identity.pk)
            self.digital_arrangements.add(resolved.arrangement_id)
            if resolved.part_id is not None:
                self.digital_parts.add((resolved.arrangement_id, resolved.part_id))
            elif isinstance(identity, archive.ContentEdition):
                self.digital_scores.add((resolved.arrangement_id, identity.score_role))

    def matches(self, row):
        needle = self.filters.text
        return not needle or needle in _normalize(
            " ".join(
                (
                    row.inventory_id,
                    row.work,
                    row.arrangement,
                    row.part,
                    row.score_role,
                    row.location_path,
                    row.condition,
                    row.notes,
                )
            )
        )

    def stock_row(self, item):
        if item.content_edition_id is not None:
            available, scope = item.content_edition_id in self.digital_ids, "EXACT_EDITION"
        elif item.part_id is not None:
            available, scope = (item.arrangement_id, item.part_id) in self.digital_parts, "PART"
        elif item.score_role:
            available, scope = (item.arrangement_id, item.score_role) in self.digital_scores, "SCORE_ROLE"
        elif item.arrangement_id is not None:
            available, scope = item.arrangement_id in self.digital_arrangements, "ARRANGEMENT_PRESENCE"
        else:
            available = item.work_id in self.digital_works
            scope = "WORK_PRESENCE"
        return ReportRow(
            stock_id=item.pk,
            inventory_id=item.inventory_id,
            work_id=item.work_id,
            work=item.work.title,
            arrangement_id=item.arrangement_id,
            arrangement=item.arrangement.edition if item.arrangement_id else "",
            part_id=item.part_id,
            part=_part_label(item.part) if item.part_id else "",
            score_role=item.score_role,
            content_edition_id=item.content_edition_id,
            location_id=item.location_id,
            location_path=self.paths[item.location_id],
            available_count=item.available_count,
            missing_count=item.missing_count,
            damaged_count=item.damaged_count,
            condition=item.condition,
            acquisition_date=item.acquisition_date,
            acquisition_cost=item.acquisition_cost,
            notes=item.notes,
            digital_available=available,
            digital_scope=scope,
        )

    def completeness(self):
        physical = {
            (item.arrangement_id, item.part_id) for item in self.stock if item.part_id and item.available_count > 0
        }
        expected = {}
        for item in self.expected:
            if item.required:
                expected.setdefault(item.arrangement_id, []).append(item.part)
        for arrangement in self.arrangements.values():
            # With a location filter, include editions represented in the subtree
            # (or the explicitly selected edition). Digital coverage remains global.
            if (
                self.filters.location_id
                and self.filters.arrangement_id is None
                and arrangement.pk not in self.stock_arrangements
            ):
                continue
            required = sorted(
                expected.get(arrangement.pk, []), key=lambda part: (_normalize(_part_label(part)), str(part.pk))
            )
            missing_physical = [part for part in required if (arrangement.pk, part.pk) not in physical]
            missing_digital = [part for part in required if (arrangement.pk, part.pk) not in self.digital_parts]

            def state(missing, defined=arrangement.expectations_defined):
                if not defined:
                    return "UNKNOWN"
                return "INCOMPLETE" if missing else "COMPLETE"

            yield (
                arrangement,
                required,
                missing_physical,
                missing_digital,
                state(missing_physical),
                state(missing_digital),
            )


def build_reports(*, filters=None, using="default", limit=MAX_REPORT_RECORDS):
    """Return all seven reports from one bounded, transaction-consistent DB snapshot.

    ``limit`` may lower, never raise, the 5000-row per-entity/output ceiling.
    A location filter scopes physical coverage to that subtree, not digital
    eligibility. Text selects displayed rows, not the stock used for coverage.
    """
    filters = ReportFilters() if filters is None else filters
    if not isinstance(filters, ReportFilters):
        raise TypeError("filters must be ReportFilters")
    if type(limit) is not int or not 1 <= limit <= MAX_REPORT_RECORDS:
        raise ValidationError(_("Die Berichtsgrenze muss zwischen 1 und 5000 liegen."))
    with transaction.atomic(using=using):
        snapshot = _Snapshot(filters, using, limit)
        rows = tuple(row for item in snapshot.stock if snapshot.matches(row := snapshot.stock_row(item)))
        missing = [row for row in rows if row.missing_count or row.damaged_count]
        physical, digital = [], []
        for (
            arrangement,
            _required,
            missing_physical,
            missing_digital,
            physical_state,
            digital_state,
        ) in snapshot.completeness():
            base = dict(
                work_id=arrangement.work_id,
                work=arrangement.work.title,
                arrangement_id=arrangement.pk,
                arrangement=arrangement.edition,
            )
            summary = ReportRow(
                **base,
                physical_completeness=physical_state,
                digital_completeness=digital_state,
                digital_scope="REQUIRED_PARTS",
                digital_available=arrangement.pk in snapshot.digital_arrangements,
            )
            if snapshot.matches(summary):
                physical.append(
                    ReportRow(
                        **base,
                        physical_completeness=physical_state,
                        missing_parts=tuple(_part_label(part) for part in missing_physical),
                    )
                )
                if digital_state != "COMPLETE":
                    digital.append(
                        ReportRow(
                            **base,
                            digital_completeness=digital_state,
                            missing_parts=tuple(_part_label(part) for part in missing_digital),
                        )
                    )
            if arrangement.expectations_defined:
                for part in missing_physical:
                    row = ReportRow(
                        **base,
                        part_id=part.pk,
                        part=_part_label(part),
                        reason="REQUIRED_PART_MISSING",
                        digital_available=(arrangement.pk, part.pk) in snapshot.digital_parts,
                        digital_scope="PART",
                    )
                    if snapshot.matches(row):
                        missing.append(row)
        stock_counts = {}
        for item in snapshot.stock:
            stock_counts[item.location_id] = stock_counts.get(item.location_id, 0) + 1
        locations = tuple(
            LocationRow(
                pk, location.name, location.kind, snapshot.paths[pk], location.parent_id, stock_counts.get(pk, 0)
            )
            for pk, location in sorted(
                snapshot.locations.items(), key=lambda pair: (_normalize(snapshot.paths[pair[0]]), str(pair[0]))
            )
            if (filters.location_id is None or filters.location_id in snapshot.ancestors[pk])
            and (not filters.text or filters.text in _normalize(snapshot.paths[pk]))
        )
        acquisition = tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.acquisition_date is None,
                    row.acquisition_date or date.max,
                    _normalize(row.inventory_id),
                    str(row.stock_id),
                ),
            )
        )
        report_rows = {
            ReportKind.INVENTORY: rows,
            ReportKind.LOCATIONS: rows,
            ReportKind.MISSING_DAMAGED: tuple(missing),
            ReportKind.ABSENT_DIGITAL: tuple(row for row in rows if not row.digital_available),
            ReportKind.DIGITAL_INCOMPLETE: tuple(digital),
            ReportKind.ACQUISITION_HISTORY: acquisition,
            ReportKind.PHYSICAL_COMPLETENESS: tuple(physical),
        }
        reports = {}
        for kind, output in report_rows.items():
            if len(output) > limit:
                raise ReportLimitError(
                    _("Der Bericht enthält mehr als %(limit)s Zeilen. Bitte grenzen Sie die Auswahl ein.")
                    % {"limit": limit}
                )
            reports[kind] = PhysicalReport(kind, filters, output, locations if kind == ReportKind.LOCATIONS else ())
        return reports


def build_report(kind, *, filters=None, using="default", limit=MAX_REPORT_RECORDS):
    """Single-report convenience API; use build_reports to reuse one snapshot."""
    try:
        kind = ReportKind(kind)
    except ValueError:
        raise ValidationError(_("Bitte wählen Sie einen gültigen Bericht.")) from None
    return build_reports(filters=filters, using=using, limit=limit)[kind]


CSV_HEADINGS = (
    "Datensatz-ID",
    "Inventarnummer",
    "Werk-ID",
    "Werk",
    "Arrangement-ID",
    "Arrangement",
    "Stimmen-ID",
    "Stimme",
    "Partiturrolle",
    "Digitale Fassung-ID",
    "Standort-ID",
    "Standortpfad",
    "Verfügbare Kopien",
    "Fehlende Kopien",
    "Beschädigte Kopien",
    "Zustand",
    "Erwerbungsdatum",
    "Erwerbskosten",
    "Notizen",
    "Digital verfügbar (Datenbankstatus)",
    "Digitale Deckungsart",
    "Physische Vollständigkeit",
    "Digitale Vollständigkeit",
    "Fehlende Pflichtstimmen",
    "Grund",
)


def csv_cell(value):
    """Neutralize formulas, including compatibility and whitespace/control prefixes."""
    if value is None:
        return "unbekannt"
    if isinstance(value, bool):
        return "ja" if value else "nein"
    if isinstance(value, tuple):
        value = " | ".join(value)
    text = str(value)
    normalized = unicodedata.normalize("NFKC", text)
    probe = normalized.lstrip()
    if (probe and probe[0] in "=+-@") or any(unicodedata.category(char).startswith("C") for char in normalized[:1]):
        return "'" + text
    # Also strip arbitrary leading control/format characters before probing.
    probe = normalized
    while probe and (probe[0].isspace() or unicodedata.category(probe[0]).startswith("C")):
        probe = probe[1:]
    return "'" + text if probe and probe[0] in "=+-@" else text


def export_csv(report, *, locations=False):
    """UTF-8 semicolon CSV with CRLF rows, fixed German headings and safe cells.

    ``locations=True`` exports the location directory, including empty locations.
    Unknown numeric/date values are explicit; zero stays zero.
    """
    if not isinstance(report, PhysicalReport):
        raise TypeError("report must be PhysicalReport")
    output_rows = report.locations if locations else report.rows
    if len(output_rows) > MAX_REPORT_RECORDS:
        raise ReportLimitError(_("Der CSV-Export überschreitet 5000 Zeilen. Bitte grenzen Sie die Auswahl ein."))
    if locations and report.kind != ReportKind.LOCATIONS:
        raise ValidationError(_("Die Standortliste ist nur im Standortbericht verfügbar."))
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";", lineterminator="\r\n")
    writer.writerow(
        ("Standort-ID", "Bezeichnung", "Art", "Standortpfad", "Übergeordnet-ID", "Inventarzeilen")
        if locations
        else CSV_HEADINGS
    )
    for row in output_rows:
        writer.writerow(csv_cell(getattr(row, field.name)) for field in fields(row))
    return stream.getvalue().encode("utf-8")
