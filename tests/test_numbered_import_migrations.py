"""Isolated fresh/upgrade coverage for additive durable import capture."""

from uuid import uuid4

import pytest

from tests.test_inbox_assessment_migrations import _migrate, _seed_existing, migration_database  # noqa: F401


@pytest.mark.parametrize("upgrade", [False, True])
def test_capture_migration_is_additive_and_preserves_project(migration_database, upgrade):  # noqa: F811
    database = migration_database
    project_id = uuid4()
    if upgrade:
        apps = _migrate(database, [("projects", "0015_conductorscorechoice_active")])
        apps.get_model("projects", "Project").objects.using(database.alias).create(
            id=project_id, name="Synthetic historical project", name_key="synthetic historical project", revision=7
        )
    apps = _migrate(database)
    for name in ("NumberedImportProposal", "NumberedImportEvidence"):
        assert not apps.get_model("projects", name).objects.using(database.alias).exists()
    if upgrade:
        project = apps.get_model("projects", "Project").objects.using(database.alias).get(pk=project_id)
        assert project.name == "Synthetic historical project"
        assert project.revision == 7
    with database.cursor() as cursor:
        cursor.execute("PRAGMA foreign_key_check")
        assert cursor.fetchall() == []
    _migrate(database)


def test_catalog_pin_migration_preserves_legacy_decisions_without_backfill(migration_database):  # noqa: F811
    database = migration_database
    apps = _migrate(database, [("projects", "0018_numberedimportreceipt")])
    _seed_existing(apps, database)

    def create(app_label, model_name, **values):
        return apps.get_model(app_label, model_name).objects.using(database.alias).create(**values)

    project = create("projects", "Project", name="Synthetic", name_key="synthetic", revision=7)
    actor = create("auth", "User", username="synthetic-legacy-reviewer")
    scan = apps.get_model("archive", "IndexScan").objects.using(database.alias).get()
    proposal = create(
        "projects",
        "NumberedImportProposal",
        project_id=project.pk,
        creator_id=actor.pk,
        index_scan_id=scan.pk,
        captured_project_revision=7,
        selected_path="synthetic",
        subset=True,
        entry_count=1,
        snapshot_sha256="a" * 64,
    )
    decision = create(
        "projects",
        "NumberedImportDecision",
        proposal_id=proposal.pk,
        creator_id=actor.pk,
        mode="PRESERVE",
        renumber_ack=False,
        conflict_acks=[],
        excluded_evidence_ids=[],
        digest="b" * 64,
    )
    arrangement = apps.get_model("catalog", "Arrangement").objects.using(database.alias).get()
    slot = create(
        "projects",
        "NumberedImportDecisionSlot",
        decision_id=decision.pk,
        arrangement_id=arrangement.pk,
        order=1,
        source_number=1,
        reserve=False,
    )
    apps = _migrate(database)
    retained = apps.get_model("projects", "NumberedImportDecision").objects.using(database.alias).get(pk=decision.pk)
    assert retained.catalog_pins is None
    assert retained.digest == "b" * 64
    assert retained.proposal_id == proposal.pk
    retained_slot = (
        apps.get_model("projects", "NumberedImportDecisionSlot").objects.using(database.alias).get(pk=slot.pk)
    )
    assert retained_slot.arrangement_id == arrangement.pk
    assert retained_slot.source_number == 1
    assert apps.get_model("projects", "Project").objects.using(database.alias).get(pk=project.pk).revision == 7
    with database.cursor() as cursor:
        cursor.execute("PRAGMA foreign_key_check")
        assert cursor.fetchall() == []
