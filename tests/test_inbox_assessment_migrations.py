"""Isolated SQLite upgrade coverage for the assessment/inbox merge and physical archive."""

import copy
from pathlib import Path

import pytest
from django.apps import apps as live_apps
from django.db import connections
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.state import ProjectState
from django.utils.translation import override

BASE_ARCHIVE = ("archive", "0018_scorepreference")
BASE_CATALOG = ("catalog", "0006_wp60a_metadata")
ASSESSMENT = ("archive", "0019_pageassessment")
INBOX = ("archive", "0019_watched_inbox")
MERGE = ("archive", "0020_merge_assessment_inbox")
PHYSICAL = ("catalog", "0007_physical_archive")
PROCESSED_MODELS = ("archive", "0021_processedpage_processedselection_and_more")
PROCESSED_GUARDS = ("archive", "0022_processed_content_guards")


@pytest.fixture
def migration_database(tmp_path, django_db_blocker):
    """Never rewind the default test database or its migration recorder."""
    alias = "inbox_assessment_migrations"
    assert alias not in connections.databases
    configuration = copy.deepcopy(connections["default"].settings_dict)
    configuration.update(NAME=str(tmp_path / "migration.sqlite3"), OPTIONS={}, TEST={})
    connections.databases[alias] = configuration
    with django_db_blocker.unblock():
        try:
            yield connections[alias]
        finally:
            connections[alias].close()
            del connections[alias]
            del connections.databases[alias]


def _migrate(database, targets=None):
    executor = MigrationExecutor(database)
    targets = executor.loader.graph.leaf_nodes() if targets is None else targets
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


def _rows(apps, database, label):
    app_label, model_name = label
    return list(apps.get_model(app_label, model_name).objects.using(database.alias).order_by("pk").values())


def _seed_existing(apps, database):
    def create(app_label, model_name, **values):
        return apps.get_model(app_label, model_name).objects.using(database.alias).create(**values)

    work = create(
        "catalog", "Work", title="Synthetic migration work", title_key="synthetic migration work", duration_seconds=123
    )
    arrangement = create(
        "catalog",
        "Arrangement",
        work_id=work.pk,
        edition="Synthetic edition",
        edition_key="synthetic edition",
        publisher="Synthetic publisher",
        publisher_key="synthetic publisher",
        notes="Synthetic retained metadata",
    )
    folder = create("archive", "SourceFolder", relative_path="synthetic", revision=7)
    source = create(
        "archive",
        "SourceFile",
        folder_id=folder.pk,
        relative_path="synthetic/score.pdf",
        observed_size=128,
        observed_mtime_ns=123456,
        revision=4,
    )
    version = create(
        "archive", "SourceVersion", source_file_id=source.pk, sha256="a" * 64, byte_size=128, source_mtime_ns=123456
    )
    apps.get_model("archive", "SourceFile").objects.using(database.alias).filter(pk=source.pk).update(
        current_version_id=version.pk
    )
    create("archive", "FolderArrangementProposal", folder_id=folder.pk, arrangement_id=arrangement.pk)
    job = create("jobs", "Job", kind="INDEX_SCAN", payload={"path": "synthetic", "ocr": False})
    create("archive", "IndexScan", job_id=job.pk, selected_path="synthetic", completed=True)
    return version, job, work


def _assert_final_schema(apps, database):
    executor = MigrationExecutor(database)
    assert not executor.loader.detect_conflicts()
    leaf = executor.loader.graph.leaf_nodes("archive")
    assert len(leaf) == 1
    assert {MERGE, PROCESSED_MODELS, PROCESSED_GUARDS} <= set(executor.loader.graph.forwards_plan(leaf[0]))
    assert {BASE_ARCHIVE, ASSESSMENT, INBOX, MERGE, PHYSICAL, PROCESSED_MODELS, PROCESSED_GUARDS} <= set(
        executor.loader.applied_migrations
    )
    merge = executor.loader.get_migration(*MERGE)
    assert set(merge.dependencies) == {ASSESSMENT, INBOX}
    assert merge.operations == []
    for label in (
        ("archive", "PageAssessment"),
        ("archive", "InboxWatch"),
        ("archive", "InboxObservation"),
        ("archive", "ProcessedPage"),
        ("archive", "ProcessedSelection"),
        ("catalog", "PhysicalLocation"),
        ("catalog", "PhysicalStockItem"),
    ):
        historical = apps.get_model(*label)
        current = live_apps.get_model(*label)
        assert historical._meta.db_table == current._meta.db_table
        # Query the actual live schema, not only the migration's in-memory state.
        list(current.objects.using(database.alias).values()[:1])
    assert list(
        apps.get_model("catalog", "PhysicalHierarchyLock").objects.using(database.alias).values_list("pk", flat=True)
    ) == [1]
    assert live_apps.get_model("archive", "IndexScan")._meta.get_field("subset").default is False
    with database.cursor() as cursor:
        assert cursor.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert cursor.execute("PRAGMA foreign_key_check").fetchall() == []
        assert cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND name='archive_bound_processed_publication'"
        ).fetchone()


def test_fresh_install_combines_assessment_inbox_and_physical_archive(migration_database):
    database = migration_database
    apps = _migrate(database)
    _assert_final_schema(apps, database)
    assert not MigrationExecutor(database).migration_plan(MigrationExecutor(database).loader.graph.leaf_nodes())
    _migrate(database)  # Repeated deployment must not duplicate the seeded singleton.
    _assert_final_schema(apps, database)


@pytest.mark.parametrize(
    "archive_target", [BASE_ARCHIVE, ASSESSMENT, INBOX, MERGE], ids=["0018", "assessment", "inbox", "stage3"]
)
def test_upgrade_preserves_existing_records_and_both_branch_models(migration_database, archive_target):
    database = migration_database
    stage3 = archive_target == MERGE
    apps = _migrate(database, [archive_target, PHYSICAL if stage3 else BASE_CATALOG])
    version, job, work = _seed_existing(apps, database)
    labels = [
        ("catalog", "Work"),
        ("catalog", "Arrangement"),
        ("archive", "SourceFolder"),
        ("archive", "SourceFile"),
        ("archive", "SourceVersion"),
        ("archive", "FolderArrangementProposal"),
        ("jobs", "Job"),
        ("archive", "IndexScan"),
    ]
    if archive_target in (ASSESSMENT, MERGE):
        apps.get_model("archive", "PageAssessment").objects.using(database.alias).create(
            source_version_id=version.pk,
            algorithm="synthetic-v1",
            page=0,
            measurements={"contrast": 0.75, "bounds": [1, 2, 3, 4]},
            warnings=["SYNTHETIC_WARNING"],
            fingerprint=b"\x00\x01\xfe\xff",
            aspect_bucket=12,
            vertical_bucket=8,
        )
        labels.append(("archive", "PageAssessment"))
    if archive_target in (INBOX, MERGE):
        watch = (
            apps.get_model("archive", "InboxWatch")
            .objects.using(database.alias)
            .create(
                relative_path="synthetic",
                enabled=True,
                stability_seconds=60,
                stable_observations=4,
                request_ocr=True,
                cycle=9,
                traversal=[["synthetic/nested", 3]],
                last_scan_state="OBSERVING",
            )
        )
        for current, state in ((False, "CHANGED"), (True, "PROCESSED")):
            apps.get_model("archive", "InboxObservation").objects.using(database.alias).create(
                watch_id=watch.pk,
                relative_path="synthetic/score.pdf",
                fingerprint=[1, 2, 128, 123456, 123456],
                current=current,
                state=state,
                seen_cycle=8,
                observation_count=5,
                attempts=1,
                bound_job_id=job.pk,
                source_version_id=version.pk,
            )
        subset_job = (
            apps.get_model("jobs", "Job")
            .objects.using(database.alias)
            .create(kind="INDEX_SCAN", payload={"path": "synthetic", "ocr": False})
        )
        apps.get_model("archive", "IndexScan").objects.using(database.alias).create(
            job_id=subset_job.pk, selected_path="synthetic", inventory_ready=True, subset=True
        )
        labels.extend([("archive", "InboxWatch"), ("archive", "InboxObservation")])
    if stage3:
        location = (
            apps.get_model("catalog", "PhysicalLocation")
            .objects.using(database.alias)
            .create(kind="BUILDING", name="Synthetic archive", name_key="synthetic archive")
        )
        apps.get_model("catalog", "PhysicalStockItem").objects.using(database.alias).create(
            inventory_id="Fixture-01",
            inventory_key="fixture-01",
            available_count=3,
            location_id=location.pk,
            work_id=work.pk,
        )
        labels.extend([("catalog", "PhysicalLocation"), ("catalog", "PhysicalStockItem")])
    before = {label: _rows(apps, database, label) for label in labels}
    applied_before = set(MigrationExecutor(database).loader.applied_migrations)
    assert {PROCESSED_MODELS, PROCESSED_GUARDS}.isdisjoint(applied_before)
    if stage3:
        assert {ASSESSMENT, INBOX, MERGE, PHYSICAL} <= applied_before
    elif archive_target != BASE_ARCHIVE:
        assert archive_target in applied_before
        assert ({ASSESSMENT, INBOX} - {archive_target}).isdisjoint(applied_before)

    final_apps = _migrate(database)
    _assert_final_schema(final_apps, database)
    for label, expected in before.items():
        actual = _rows(final_apps, database, label)
        if label == ("archive", "IndexScan") and archive_target not in (INBOX, MERGE):
            expected = [dict(row, subset=False) for row in expected]
        assert actual == expected, label
    after = {label: _rows(final_apps, database, label) for label in labels}
    _migrate(database)
    _assert_final_schema(final_apps, database)
    assert {label: _rows(final_apps, database, label) for label in labels} == after


def test_combined_migration_graph_has_no_model_drift(migration_database):
    executor = MigrationExecutor(migration_database)
    assert not executor.loader.detect_conflicts()
    # Django's built-in migrations serialize English labels; the German UI
    # locale must not appear as spurious auth/contenttypes/session schema drift.
    with override("en"):
        detector = MigrationAutodetector(executor.loader.project_state(), ProjectState.from_apps(live_apps))
        assert detector.changes(graph=executor.loader.graph) == {}


def test_startup_registers_assessment_and_idle_coordinator_reads_migrated_inbox(
    migration_database, settings, monkeypatch
):
    from apps.archive import assessment_services, inbox, indexing
    from apps.jobs.models import Job, WorkerLease
    from apps.jobs.services import queue, worker

    database = migration_database
    _migrate(database)
    assert queue.HANDLERS[Job.Kind.SCAN_ASSESS].run is assessment_services.run
    assert queue.HANDLERS[Job.Kind.INDEX_SCAN].run is indexing.run
    settings.INBOX_ENABLED = False
    calls = []
    original_tick = inbox.Observer.tick

    def tick(observer, *, using="default", **kwargs):
        calls.append(using)
        return original_tick(observer, using=using, **kwargs)

    monkeypatch.setattr(inbox.Observer, "tick", tick)
    lock_path = database.settings_dict["NAME"]
    for _restart in range(2):
        worker.run_worker(Path(lock_path).parent / "worker.lock", once=True, using=database.alias)
    assert calls == [database.alias, database.alias]
    lease = WorkerLease.objects.using(database.alias).get(pk=1)
    assert lease.owner is None and lease.generation == 2
    assert not Job.objects.using(database.alias).exists()
