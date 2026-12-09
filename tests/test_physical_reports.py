"""Read-only synthetic physical reports with real archive eligibility services."""

import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.archive import models as m
from apps.archive import services as archive_services
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.catalog import models as c
from apps.catalog.physical_reports import (
    CSV_HEADINGS,
    PhysicalReport,
    ReportFilters,
    ReportKind,
    ReportLimitError,
    ReportRow,
    build_report,
    build_reports,
    csv_cell,
    export_csv,
)
from tests.test_content_confirmation import edition
from tests.test_editions import edition_inputs

__all__ = ["edition_inputs"]


def location(name="Synthetic room", parent=None):
    return c.PhysicalLocation.objects.get_or_create(name=name, kind="BOX", parent=parent)[0]


def stock(arrangement, *, inventory_id="SYN-1", place=None, **values):
    return c.PhysicalStockItem.objects.create(
        work=arrangement.work,
        arrangement=arrangement,
        inventory_id=inventory_id,
        location=place or location(),
        **values,
    )


def confirmed(fixture, *, score_role=""):
    identity, logical, revision, file = edition(fixture)
    if score_role:
        identity = m.ContentEdition.objects.create(arrangement=fixture[1], part=None, score_role=score_role)
    proposal = propose_content(identity.pk, expected_number=0, inputs=[(revision.pk, file.pk)])
    inspection = inspect_content(
        proposal.pk, actor=fixture[0], expected_fingerprint=proposal.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=fixture[0])
    return identity, logical, revision, file


def test_seven_reports_read_only_independent_presence_and_empty_locations(edition_inputs):
    _, arrangement, parts, *_ = edition_inputs
    c.Arrangement.objects.filter(pk=arrangement.pk).update(expectations_defined=True)
    c.ExpectedPart.objects.create(arrangement=arrangement, part=parts[0])
    c.ExpectedPart.objects.create(arrangement=arrangement, part=parts[1])
    empty = location("Empty")
    recorded = stock(arrangement, part=parts[1], available_count=2, missing_count=1, damaged_count=3)
    with CaptureQueriesContext(connection) as queries:
        reports = build_reports()
    assert set(reports) == set(ReportKind)
    assert not any(query["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")) for query in queries)
    inventory = reports[ReportKind.INVENTORY].rows
    assert len(inventory) == 1 and inventory[0].stock_id == recorded.pk
    assert inventory[0].available_count == 2 and not inventory[0].digital_available
    assert [row.stock_id for row in reports[ReportKind.ABSENT_DIGITAL].rows] == [recorded.pk]
    missing = reports[ReportKind.MISSING_DAMAGED].rows
    assert len(missing) == 2
    synthetic = next(row for row in missing if row.reason)
    assert synthetic.part_id == parts[0].pk and synthetic.stock_id is None
    assert synthetic.available_count is None and synthetic.missing_count is None
    assert synthetic.acquisition_date is None and synthetic.digital_available
    digital = reports[ReportKind.DIGITAL_INCOMPLETE].rows[0]
    assert digital.digital_completeness == "INCOMPLETE" and len(digital.missing_parts) == 1
    assert reports[ReportKind.PHYSICAL_COMPLETENESS].rows[0].physical_completeness == "INCOMPLETE"
    assert next(row for row in reports[ReportKind.LOCATIONS].locations if row.location_id == empty.pk).stock_rows == 0
    assert reports[ReportKind.ACQUISITION_HISTORY].rows[0].acquisition_cost is None
    assert c.PhysicalStockItem.objects.count() == 1


def test_required_parts_without_stock_optional_and_unknown(db):
    work = c.Work.objects.create(title="Synthetic expectations")
    instrument = c.InstrumentVariant.objects.create(name="Flöte")
    part = c.Part.objects.create(instrument=instrument, code="1")
    required = c.Arrangement.objects.create(work=work, edition="Required", expectations_defined=True)
    optional = c.Arrangement.objects.create(work=work, edition="Optional", expectations_defined=True)
    empty = c.Arrangement.objects.create(work=work, edition="Empty", expectations_defined=True)
    unknown = c.Arrangement.objects.create(work=work, edition="Unknown")
    c.ExpectedPart.objects.create(arrangement=required, part=part)
    c.ExpectedPart.objects.create(arrangement=optional, part=part, required=False)
    reports = build_reports()
    assert len(reports[ReportKind.INVENTORY].rows) == 0
    assert [row.arrangement_id for row in reports[ReportKind.MISSING_DAMAGED].rows] == [required.pk]
    statuses = {row.arrangement_id: row.physical_completeness for row in reports[ReportKind.PHYSICAL_COMPLETENESS].rows}
    assert statuses == {required.pk: "INCOMPLETE", optional.pk: "COMPLETE", empty.pk: "COMPLETE", unknown.pk: "UNKNOWN"}
    assert {row.arrangement_id for row in reports[ReportKind.DIGITAL_INCOMPLETE].rows} == {required.pk, unknown.pk}


def test_work_arrangement_and_score_never_cover_required_physical_parts(edition_inputs):
    arrangement, part = edition_inputs[1], edition_inputs[2][0]
    c.Arrangement.objects.filter(pk=arrangement.pk).update(expectations_defined=True)
    c.ExpectedPart.objects.create(arrangement=arrangement, part=part)
    stock(arrangement, inventory_id="folder", available_count=10)
    work_only = c.PhysicalStockItem.objects.create(
        work=arrangement.work, inventory_id="work", location=location(), available_count=10
    )
    stock(arrangement, inventory_id="score", score_role="FULL", available_count=10)
    reports = build_reports()
    assert len(reports[ReportKind.MISSING_DAMAGED].rows) == 1
    assert reports[ReportKind.PHYSICAL_COMPLETENESS].rows[0].physical_completeness == "INCOMPLETE"
    rows = {row.inventory_id: row for row in reports[ReportKind.INVENTORY].rows}
    assert rows["folder"].digital_available and rows["folder"].digital_scope == "ARRANGEMENT_PRESENCE"
    assert rows[work_only.inventory_id].digital_available and rows["work"].digital_scope == "WORK_PRESENCE"
    assert not rows["score"].digital_available


@pytest.mark.parametrize("change", ["new_revision", "withdrawn", "stale_logical", "missing_publication", "inactive"])
def test_exact_content_unavailable_never_falls_back_to_eligible_legacy(edition_inputs, change):
    identity, logical, revision, file = confirmed(edition_inputs)
    stock(edition_inputs[1], part=edition_inputs[2][0], content_edition=identity)
    if change == "new_revision":
        propose_content(identity.pk, expected_number=1, inputs=[(revision.pk, file.pk)])
    elif change == "withdrawn":
        archive_services.withdraw(file.pk, actor=edition_inputs[0], expected_revision=file.revision)
    elif change == "stale_logical":
        m.LogicalPageRevision.objects.create(
            logical_page=logical, number=2, source_page=revision.source_page, orientation=90
        )
    elif change == "missing_publication":
        m.ArchiveFile.objects.filter(pk=file.pk).update(publication_state="MISSING")
    else:
        c.Part.objects.filter(pk=identity.part_id).update(active=False)
    assert len(build_report(ReportKind.ABSENT_DIGITAL).rows) == 1
    c.PhysicalStockItem.objects.update(content_edition=None)
    if change != "inactive":
        assert not build_report(ReportKind.ABSENT_DIGITAL).rows  # other legacy file is eligible


def test_confirmed_score_exact_role_and_no_integrity_probe(edition_inputs, settings):
    identity, _, _, file = confirmed(edition_inputs, score_role="FULL")
    stock(edition_inputs[1], inventory_id="full", score_role="FULL", content_edition=identity)
    stock(edition_inputs[1], inventory_id="role", score_role="FULL")
    stock(edition_inputs[1], inventory_id="other", score_role="CONDENSED")
    # Reports intentionally describe DB eligibility, not a hash check.
    (settings.CURATED_DIR / file.relative_path).write_bytes(b"synthetic changed bytes")
    reports = build_reports()
    assert [row.inventory_id for row in reports[ReportKind.ABSENT_DIGITAL].rows] == ["other"]
    assert "Dateiintegritätsprüfung" in reports[ReportKind.INVENTORY].status_notice
    assert all(row.available_count == 0 for row in reports[ReportKind.INVENTORY].rows)


def test_unconfirmed_content_has_no_coverage(edition_inputs):
    identity, _, revision, file = edition(edition_inputs)
    propose_content(identity.pk, expected_number=0, inputs=[(revision.pk, file.pk)])
    stock(edition_inputs[1], part=edition_inputs[2][0], content_edition=identity)
    assert len(build_report("absent_digital").rows) == 1


def test_content_only_digital_coverage_and_score_not_instrumental(edition_inputs):
    identity, _, _, _ = confirmed(edition_inputs)
    confirmed(edition_inputs, score_role="FULL")
    m.ArchiveAssignment.objects.all().delete()
    arrangement, parts = edition_inputs[1:3]
    c.Arrangement.objects.filter(pk=arrangement.pk).update(expectations_defined=True)
    c.ExpectedPart.objects.create(arrangement=arrangement, part=parts[0])
    reports = build_reports()
    assert not reports[ReportKind.INVENTORY].rows  # digital never creates stock
    assert not reports[ReportKind.DIGITAL_INCOMPLETE].rows
    assert reports[ReportKind.MISSING_DAMAGED].rows[0].part_id == identity.part_id
    assert reports[ReportKind.PHYSICAL_COMPLETENESS].rows[0].physical_completeness == "INCOMPLETE"
    # A confirmed full score alone never asserts coverage of a playable part.
    current = identity.revisions.get()
    reference = current.references.get()
    propose_content(
        identity.pk, expected_number=1, inputs=[(reference.logical_page_revision_id, reference.archive_file_id)]
    )
    assert build_report("digital_incomplete").rows[0].digital_completeness == "INCOMPLETE"


def test_eligibility_cached_across_stock_rows(edition_inputs):
    confirmed(edition_inputs)
    arrangement, part = edition_inputs[1], edition_inputs[2][0]
    place = location()
    stock(arrangement, part=part, place=place)
    with CaptureQueriesContext(connection) as first:
        build_reports()
    for number in range(10):
        stock(arrangement, part=part, place=place, inventory_id=f"extra-{number}")
    with CaptureQueriesContext(connection) as second:
        reports = build_reports()
    assert len(reports[ReportKind.INVENTORY].rows) == 11
    assert len(first) == len(second)


def test_hierarchy_normalized_filters_paths_and_no_ancestor_n_plus_one(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic Straße"))
    root, unrelated = location("Ａrchiv"), location("Unrelated")
    child = location("Child", root)
    for number in range(12):
        stock(arrangement, inventory_id=f"SYN-{number}", place=child)
    stock(arrangement, inventory_id="other", place=unrelated)
    filters = ReportFilters(text=" ａｒｃｈｉｖ ", location_id=str(root.pk), arrangement_id=str(arrangement.pk))
    with CaptureQueriesContext(connection) as queries:
        report = build_report("locations", filters=filters)
    assert report.filters == filters and filters.text == "archiv"
    assert len(report.rows) == 12 and len(report.locations) == 2
    assert all(row.location_path == "Ａrchiv / Child" for row in report.rows)
    assert len(queries) < 20
    assert len(build_report("inventory", filters=ReportFilters(text="STRASSE")).rows) == 13
    assert not build_report("inventory", filters=ReportFilters(text="absent")).rows


def test_acquisition_order_unknown_distinct_from_zero_and_csv(edition_inputs):
    arrangement = edition_inputs[1]
    stock(arrangement, inventory_id="unknown")
    stock(arrangement, inventory_id="zero", acquisition_date=date(2020, 1, 1), acquisition_cost=Decimal("0"))
    stock(
        arrangement,
        inventory_id="older",
        acquisition_date=date(2019, 1, 1),
        acquisition_cost=Decimal("12.50"),
        notes="\t=SUM(1)",
    )
    report = build_report("acquisition_history")
    assert [row.inventory_id for row in report.rows] == ["older", "zero", "unknown"]
    data = export_csv(report)
    assert b"\r\n" in data
    parsed = list(csv.reader(io.StringIO(data.decode("utf-8")), delimiter=";"))
    assert tuple(parsed[0]) == CSV_HEADINGS
    assert parsed[1][18] == "'\t=SUM(1)"
    assert parsed[2][17] == "0.00" and parsed[3][17] == "unbekannt"
    locations = build_report("locations")
    assert "Standortpfad" in export_csv(locations, locations=True).decode("utf-8")


@pytest.mark.parametrize("text", ["=1", "+1", "-1", "@SUM(1)", "  =1", "\t+1", "\r-1", "\x00@1", "\u200b=1", "＝1"])
def test_formula_escape(text):
    assert csv_cell(text) == "'" + text
    assert csv_cell("Märsche; Straße") == "Märsche; Straße"
    assert csv_cell(None) == "unbekannt" and csv_cell(0) == "0"


@pytest.mark.parametrize(
    "entity",
    [
        "stocks",
        "locations",
        "arrangements",
        "expectations",
        "editions",
        "assignments",
        "revisions",
        "references",
        "source_pages",
    ],
)
def test_explicit_entity_bounds(edition_inputs, entity):
    arrangement = edition_inputs[1]
    # Isolate the desired limit category from the fixture's two assignments.
    if entity not in {"assignments", "source_pages"}:
        m.ArchiveAssignment.objects.all().delete()
    if entity == "stocks":
        place = location()
        for number in range(3):
            stock(arrangement, place=place, inventory_id=str(number))
    elif entity == "locations":
        for number in range(3):
            location(str(number))
    elif entity == "arrangements":
        for _number in range(2):
            c.Arrangement.objects.create(work=arrangement.work)
    elif entity == "expectations":
        for number in range(3):
            part = c.Part.objects.create(instrument=edition_inputs[2][0].instrument, code=str(number + 10))
            c.ExpectedPart.objects.create(arrangement=arrangement, part=part)
    elif entity == "editions":
        for _number in range(3):
            edition(edition_inputs)
    elif entity in {"revisions", "references"}:
        identity, _, logical, file = edition(edition_inputs)
        if entity == "revisions":
            for number in range(3):
                propose_content(identity.pk, expected_number=number, inputs=[(logical.pk, file.pk)])
            # Historical revisions are not read by current eligibility adapters.
            assert set(build_reports(limit=2)) == set(ReportKind)
            return
        propose_content(identity.pk, expected_number=0, inputs=[(logical.pk, file.pk)] * 3)
    elif entity == "source_pages":
        page = edition_inputs[3].source_version.pages.get()
        # Deliberate recovered extra row: bounds fail before adapting page inventory.
        m.SourcePage.objects.bulk_create(
            [
                m.SourcePage(
                    source_version=page.source_version,
                    page_index=1,
                    media_box=page.media_box,
                    effective_crop_box=page.effective_crop_box,
                    rotation=page.rotation,
                    user_unit=page.user_unit,
                    geometry_fingerprint=page.geometry_fingerprint,
                )
            ]
        )
    else:
        edition_inputs[-1](3)
    with pytest.raises(ReportLimitError, match="Grenze"):
        build_reports(limit=2)


def test_synthesized_output_bound_and_validation(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic"), expectations_defined=True)
    instrument = c.InstrumentVariant.objects.create(name="Synthetic")
    part = c.Part.objects.create(instrument=instrument, code="1")
    c.ExpectedPart.objects.create(arrangement=arrangement, part=part)
    stock(arrangement, part=part, missing_count=1)
    with pytest.raises(ReportLimitError, match="Zeilen"):
        build_reports(limit=1)
    with pytest.raises(ValidationError):
        ReportFilters(location_id="bad")
    with pytest.raises(ValidationError):
        ReportFilters(text="x" * 201)
    with pytest.raises(ValidationError):
        build_reports(limit=5001)
    with pytest.raises(ValidationError):
        build_report("not-a-report")
    with pytest.raises(ValidationError):
        build_reports(filters=ReportFilters(location_id="00000000-0000-0000-0000-000000000001"))
    with pytest.raises(ReportLimitError):
        export_csv(PhysicalReport(ReportKind.INVENTORY, ReportFilters(), (ReportRow(),) * 5001))


@pytest.mark.parametrize("kind", list(ReportKind))
def test_filtered_report_recovers_above_global_location_and_arrangement_limit(db, kind):
    work = c.Work.objects.create(title="Synthetic selected")
    arrangement = c.Arrangement.objects.create(work=work, expectations_defined=True)
    root = location("Selected root")
    child = location("Selected child", root)
    recorded = stock(arrangement, place=child)
    for number in range(3):
        other = c.Arrangement.objects.create(work=c.Work.objects.create(title=f"Unrelated {number}"))
        stock(other, inventory_id=f"OTHER-{number}", place=location(f"Unrelated {number}"))
    with pytest.raises(ReportLimitError):
        build_reports(limit=2)
    report = build_report(kind, filters=ReportFilters(location_id=child.pk, arrangement_id=arrangement.pk), limit=2)
    if kind in {ReportKind.MISSING_DAMAGED, ReportKind.DIGITAL_INCOMPLETE}:
        assert report.rows == ()
    elif kind == ReportKind.PHYSICAL_COMPLETENESS:
        assert report.rows[0].physical_completeness == "COMPLETE"
    else:
        assert [row.stock_id for row in report.rows] == [recorded.pk]
        assert report.rows[0].location_path == "Selected root / Selected child"
    if kind == ReportKind.LOCATIONS:
        assert [row.location_id for row in report.locations] == [child.pk]


def test_unrelated_synthesized_report_limit_does_not_block_inventory(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic"), expectations_defined=True)
    part = c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Synthetic"), code="1")
    c.ExpectedPart.objects.create(arrangement=arrangement, part=part)
    recorded = stock(arrangement, part=part, missing_count=1)
    with pytest.raises(ReportLimitError, match="Zeilen"):
        build_report("missing_damaged", limit=1)
    assert build_report("inventory", limit=1).rows[0].stock_id == recorded.pk


def test_inventory_arrangement_filter_does_not_materialize_entire_location_subtree(db):
    work = c.Work.objects.create(title="Synthetic")
    selected = c.Arrangement.objects.create(work=work)
    unrelated = c.Arrangement.objects.create(work=work)
    root = location("Root")
    recorded = stock(selected, place=root)
    for number in range(4):
        stock(unrelated, inventory_id=f"OTHER-{number}", place=location(str(number), root))
    report = build_report("inventory", filters=ReportFilters(location_id=root.pk, arrangement_id=selected.pk), limit=1)
    assert [row.stock_id for row in report.rows] == [recorded.pk]


def test_unrelated_expectations_do_not_block_selected_stock_report(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic"))
    instrument = c.InstrumentVariant.objects.create(name="Synthetic")
    for number in range(3):
        c.ExpectedPart.objects.create(
            arrangement=arrangement, part=c.Part.objects.create(instrument=instrument, code=str(number))
        )
    recorded = stock(arrangement)
    assert build_report("inventory", limit=2).rows[0].stock_id == recorded.pk
    with pytest.raises(ReportLimitError, match="Erwartete Stimmen"):
        build_report("physical_completeness", limit=2)


def test_exact_edition_ignores_unrelated_digital_candidates_and_old_history(edition_inputs):
    identity, _, logical, file = confirmed(edition_inputs)
    recorded = stock(edition_inputs[1], part=edition_inputs[2][0], content_edition=identity)
    for number in range(1, 4):
        proposal = propose_content(identity.pk, expected_number=number, inputs=[(logical.pk, file.pk)])
        inspection = inspect_content(
            proposal.pk, actor=edition_inputs[0], expected_fingerprint=proposal.fingerprint, visually_reviewed=True
        )
        confirm_content(inspection.pk, actor=edition_inputs[0])
        edition(edition_inputs)  # unrelated, unconfirmed digital identities
    report = build_report("inventory", limit=1)
    assert report.rows[0].stock_id == recorded.pk and report.rows[0].digital_available
    assert not build_report("absent_digital", limit=1).rows
    propose_content(identity.pk, expected_number=4, inputs=[(logical.pk, file.pk)])
    assert build_report("absent_digital", limit=1).rows[0].stock_id == recorded.pk


def test_physical_completeness_does_not_read_unrelated_digital_dependencies(edition_inputs):
    for _number in range(3):
        edition(edition_inputs)
    report = build_report("physical_completeness", limit=1)
    assert report.rows[0].physical_completeness == "UNKNOWN"


def test_digital_incompleteness_does_not_read_location_stock_for_coverage(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic"), expectations_defined=True)
    place = location()
    for number in range(3):
        stock(arrangement, inventory_id=str(number), place=place)
    assert build_report("digital_incomplete", filters=ReportFilters(location_id=place.pk), limit=1).rows == ()


def test_needed_dependency_limit_is_actionable_not_silent_text_truncation(db):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic"))
    for number in range(3):
        stock(arrangement, inventory_id=str(number))
    with pytest.raises(ReportLimitError, match="Suchtext"):
        build_report("inventory", filters=ReportFilters(text="0", arrangement_id=arrangement.pk), limit=2)


@pytest.mark.parametrize("has_required", [True, False])
def test_digital_incompleteness_ignores_scores_and_nonrequired_parts(db, has_required):
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Coverage"), expectations_defined=True)
    instrument = c.InstrumentVariant.objects.create(name="Synthetic flute")
    required = c.Part.objects.create(instrument=instrument, code="required")
    optional = c.Part.objects.create(instrument=instrument, code="optional")
    if has_required:
        c.ExpectedPart.objects.create(arrangement=arrangement, part=required)
    for role in (m.ContentEdition.ScoreRole.FULL, m.ContentEdition.ScoreRole.STUDY):
        m.ContentEdition.objects.create(arrangement=arrangement, score_role=role)
    m.ContentEdition.objects.create(arrangement=arrangement, part=optional)
    report = build_report("digital_incomplete", filters=ReportFilters(arrangement_id=arrangement.pk), limit=1)
    if has_required:
        assert len(report.rows) == 1
        assert report.rows[0].digital_completeness == "INCOMPLETE"
        assert len(report.rows[0].missing_parts) == 1
    else:
        assert report.rows == ()
