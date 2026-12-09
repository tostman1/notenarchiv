"""Synthetic CAT-07 domain checks; no reports, music approval or physical acceptance."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, close_old_connections, connection, transaction
from django.db.models.deletion import Collector, ProtectedError
from django.test.utils import CaptureQueriesContext

from apps.archive.content_models import ContentEdition
from apps.catalog import physical_models, services
from apps.catalog.models import (
    Arrangement,
    InstrumentVariant,
    Part,
    PhysicalHierarchyLock,
    PhysicalLocation,
    PhysicalStockItem,
    Work,
)
from apps.catalog.physical_services import save_physical_record


def location(name="Synthetic room", kind="ROOM", parent=None):
    return services.save_record(PhysicalLocation(name=name, kind=kind, parent=parent))


@pytest.fixture
def inventory(db):
    # Other transaction tests may flush migration seed data between scenarios.
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    work = services.save_record(Work(title="Synthetic inventory work"))
    arrangement = services.save_record(Arrangement(work=work, edition="Synthetic edition"))
    instrument = services.save_record(InstrumentVariant(name="Synthetic instrument"))
    part = services.save_record(Part(instrument=instrument, code="1"))
    return {"work": work, "arrangement": arrangement, "part": part, "location": location()}


def stock(inventory, **values):
    return services.save_record(PhysicalStockItem(**(inventory | {"inventory_id": "SYN-1"} | values)))


@pytest.mark.parametrize("kind", PhysicalLocation.Kind.values)
def test_every_kind_can_be_root(db, kind):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    assert location(kind=kind).parent_id is None


def test_hierarchy_paths_skips_and_invalid_kind_changes(db):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    root = location("Synthetic building", "BUILDING")
    location("Synthetic room child", "ROOM", root)
    folder = location("Synthetic folder", "FOLDER", root)
    box = location("Synthetic box", "BOX", folder)
    assert box.display_path() == "Synthetic building / Synthetic folder / Synthetic box"
    with pytest.raises(ValidationError):
        location("Invalid building", "BUILDING", box)
    root.kind = "BOX"
    with pytest.raises(ValidationError):
        services.save_record(root, expected_revision=1)
    root.refresh_from_db()
    assert root.kind == "BUILDING"
    folder.kind = "ROOM"
    services.save_record(folder, expected_revision=1)
    folder.kind = "BUILDING"
    with pytest.raises(ValidationError):
        services.save_record(folder, expected_revision=2)


@pytest.mark.parametrize("parented", [False, True])
def test_unicode_root_and_sibling_unique_in_validation_and_database(db, parented):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    parent = location("Synthetic parent") if parented else None
    location(" Straße　Ａ ", "BOX", parent)
    with pytest.raises(ValidationError):
        location("STRASSE a", "BOX", parent)
    with pytest.raises(IntegrityError), transaction.atomic():
        PhysicalLocation.objects.create(name="STRASSE a", kind="BOX", parent=parent)
    other = location("Other root")
    assert location("STRASSE a", "BOX", other)


def test_cycle_ancestor_and_subtree_bounds(db, monkeypatch):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    root = location("Root", "BOX")
    child = location("Child", "BOX", root)
    leaf = location("Leaf", "FOLDER", child)
    root.parent = leaf
    with pytest.raises(ValidationError, match="Kreis"):
        services.save_record(root, expected_revision=1)
    root.refresh_from_db()
    monkeypatch.setattr(physical_models, "MAX_LOCATION_DEPTH", 3)
    with pytest.raises(ValidationError):
        location("Too deep", "BOX", leaf)
    extra = location("Extra", "BOX")
    root.parent = extra
    with pytest.raises(ValidationError):
        services.save_record(root, expected_revision=1)
    root.refresh_from_db()
    monkeypatch.setattr(physical_models, "MAX_LOCATION_SUBTREE", 2)
    with pytest.raises(ValidationError):
        services.save_record(root, expected_revision=1)
    # Deliberately corrupt via ORM to prove bounded fail-closed traversal.
    monkeypatch.setattr(physical_models, "MAX_LOCATION_DEPTH", 12)
    PhysicalLocation.objects.filter(pk=root.pk).update(parent=leaf)
    with pytest.raises(ValidationError, match="Kreis"):
        root.refresh_from_db()
        root.ancestors()


def test_deep_corrupt_ancestor_is_bounded(db, monkeypatch):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    root = location("Root", "BOX")
    child = location("Child", "BOX", root)
    leaf = location("Leaf", "BOX", child)
    monkeypatch.setattr(physical_models, "MAX_LOCATION_DEPTH", 2)
    with CaptureQueriesContext(connection) as queries, pytest.raises(ValidationError, match="tief"):
        leaf.ancestors()
    assert len(queries) == 1


def test_work_arrangement_part_and_physical_only_score(inventory):
    work_only = stock(inventory, arrangement=None, part=None)
    arrangement_only = stock(inventory, inventory_id="SYN-2", part=None)
    score = stock(inventory, inventory_id="SYN-3", part=None, score_role="DIRECTION", available_count=2)
    assert work_only.arrangement_id is None and arrangement_only.part_id is None
    assert score.content_edition_id is None and score.available_count == 2
    assert ContentEdition.objects.count() == 0


@pytest.mark.parametrize(
    "values", [{"arrangement": None}, {"score_role": "FULL"}, {"part": None, "score_role": "INVALID"}]
)
def test_invalid_identity_shape(inventory, values):
    with pytest.raises(ValidationError):
        stock(inventory, **values)
    with pytest.raises(IntegrityError), transaction.atomic():
        PhysicalStockItem.objects.create(**(inventory | {"inventory_id": "bad"} | values))


def test_current_work_arrangement_identity_not_cached(inventory):
    other = services.save_record(Work(title="Other synthetic work"))
    with pytest.raises(ValidationError):
        stock(inventory, work=other)
    draft = PhysicalStockItem(**inventory, inventory_id="SYN-1")
    draft.full_clean()
    Arrangement.objects.filter(pk=inventory["arrangement"].pk).update(work=other)
    with pytest.raises(ValidationError):
        save_physical_record(draft)


def test_content_association_exact_and_never_confirmation(inventory):
    edition = ContentEdition.objects.create(arrangement=inventory["arrangement"], part=inventory["part"])
    before = list(ContentEdition.objects.values())
    with CaptureQueriesContext(connection) as queries:
        item = stock(inventory, content_edition=edition)
    assert item.available_count == 0
    assert list(ContentEdition.objects.values()) == before
    assert not any(q["sql"].startswith(('UPDATE "archive_', 'INSERT INTO "archive_')) for q in queries)
    with pytest.raises(ProtectedError), transaction.atomic():
        Collector(using="default").collect([edition])
    score = ContentEdition.objects.create(arrangement=inventory["arrangement"], score_role="FULL")
    for values in (
        {"content_edition": score},
        {"content_edition": edition, "part": None},
        {"content_edition": score, "part": None, "score_role": "DIRECTION"},
        {"content_edition": edition, "arrangement": None, "part": None},
    ):
        with pytest.raises(ValidationError):
            stock(inventory, inventory_id="Mismatch", **values)
    second = services.save_record(Arrangement(work=inventory["work"], edition="Other"))
    with pytest.raises(ValidationError):
        stock(inventory, inventory_id="Mismatch", arrangement=second, content_edition=edition)
    assert stock(inventory, inventory_id="Score", part=None, score_role="FULL", content_edition=score)


@pytest.mark.parametrize("field", ["available_count", "missing_count", "damaged_count", "acquisition_cost"])
def test_negative_count_and_cost_validation_and_db(inventory, field):
    with pytest.raises(ValidationError):
        stock(inventory, **{field: -1})
    with pytest.raises(IntegrityError), transaction.atomic():
        PhysicalStockItem.objects.create(**inventory, inventory_id="Negative", **{field: -1})


def test_inventory_normalization_acquisition_and_explicit_correction(inventory):
    item = stock(
        inventory,
        inventory_id=" Straße Ａ ",
        acquisition_date=date(2026, 1, 2),
        acquisition_cost=Decimal("0.00"),
        missing_count=3,
        damaged_count=1,
    )
    assert item.content_edition_id is None and item.available_count == 0
    with pytest.raises(ValidationError):
        stock(inventory, inventory_id="STRASSE a")
    with pytest.raises(IntegrityError), transaction.atomic():
        PhysicalStockItem.objects.create(**inventory, inventory_id="STRASSE a")
    other = services.save_record(Work(title="Corrected synthetic identity"))
    item.work, item.arrangement, item.part = other, None, None
    item.inventory_id = "Corrected ID"
    services.save_record(item, expected_revision=1)
    item.refresh_from_db()
    assert item.work_id == other.pk and item.revision == 2
    assert item.acquisition_date == date(2026, 1, 2) and item.acquisition_cost == Decimal("0.00")
    assert (item.missing_count, item.damaged_count) == (3, 1)


def test_current_active_references_and_existing_inactive_acquisition_edit(inventory):
    item = stock(inventory)
    inventory["work"].active = False
    services.save_record(inventory["work"], expected_revision=1)
    item.notes = "Synthetic acquisition correction"
    services.save_record(item, expected_revision=1)
    with pytest.raises(ValidationError):
        stock(inventory, inventory_id="New inactive selection")
    inventory["work"].active = True
    services.save_record(inventory["work"], expected_revision=2)
    instrument = inventory["part"].instrument
    instrument.active = False
    services.save_record(instrument, expected_revision=1)
    with pytest.raises(ValidationError):
        stock(inventory, inventory_id="New inactive instrument")


def test_score_roles_track_archive_contract_and_unknown_cost_remains_unknown(inventory):
    assert ContentEdition.ScoreRole.values == physical_models.SCORE_ROLES
    item = stock(inventory)
    assert item.acquisition_date is None and item.acquisition_cost is None
    with pytest.raises(ValidationError):
        stock(inventory, inventory_id=" \t ")
    with pytest.raises(IntegrityError), transaction.atomic():
        PhysicalStockItem.objects.create(**inventory, inventory_id=" \t ")


def test_stale_stock_and_location_edits_do_not_overwrite(inventory):
    item = stock(inventory)
    stale = PhysicalStockItem.objects.get(pk=item.pk)
    item.available_count = 5
    services.save_record(item, expected_revision=1)
    stale.location = location("Other room")
    with pytest.raises(services.EditConflict):
        services.save_record(stale, expected_revision=1)
    item.refresh_from_db()
    assert item.available_count == 5 and item.location_id == inventory["location"].pk
    loc = inventory["location"]
    loc.name = "Updated room"
    services.save_record(loc, expected_revision=1)
    loc.name = "Stale room"
    with pytest.raises(services.EditConflict):
        services.save_record(loc, expected_revision=1)
    loc.refresh_from_db()
    assert loc.name == "Updated room" and loc.revision == 2


def test_protected_references(inventory):
    item = stock(inventory)
    for record in inventory.values():
        with pytest.raises(ProtectedError), transaction.atomic():
            record.delete()
    with pytest.raises(ValidationError):
        services.delete_record(inventory["location"], expected_revision=1)
    services.delete_record(item, expected_revision=1)
    services.delete_record(inventory["location"], expected_revision=1)


def test_persisted_lock_is_first_statement_and_missing_lock_fails_closed(db):
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    with CaptureQueriesContext(connection) as queries:
        location()
    statements = [q["sql"] for q in queries if not q["sql"].startswith(("SAVEPOINT", "RELEASE", "BEGIN", "COMMIT"))]
    assert statements[0].startswith('UPDATE "catalog_physicalhierarchylock"')
    PhysicalHierarchyLock.objects.all().delete()
    with pytest.raises(ValidationError, match="Sperre"):
        location("Missing lock")


@pytest.mark.django_db(transaction=True)
def test_competing_cycle_moves_fail_closed():
    # Transaction-test flushes remove data migrations; restore only the synthetic lock.
    PhysicalHierarchyLock.objects.get_or_create(pk=1)
    left, right = location("Left", "BOX"), location("Right", "BOX")
    barrier = Barrier(2)

    def move(pk, parent_id):
        close_old_connections()
        candidate = PhysicalLocation.objects.get(pk=pk)
        candidate.parent_id = parent_id
        barrier.wait(timeout=10)
        try:
            save_physical_record(candidate, expected_revision=1)
            return "saved"
        except ValidationError:
            return "rejected"
        except OperationalError as exc:
            # Shared in-memory SQLite may return busy instead of waiting. Never
            # retry automatically; caller must reload after this explicit failure.
            assert "locked" in str(exc).lower()
            return "busy"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda pair: move(*pair), [(left.pk, right.pk), (right.pk, left.pk)]))
    assert results.count("saved") == 1 and len(results) == 2
    left.refresh_from_db()
    right.refresh_from_db()
    assert not (left.parent_id == right.pk and right.parent_id == left.pk)
    loser, parent = (left, right) if left.parent_id is None else (right, left)
    loser.parent = parent
    with pytest.raises(ValidationError, match="Kreis"):
        save_physical_record(loser, expected_revision=1)
