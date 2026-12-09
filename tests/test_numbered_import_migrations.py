"""Isolated fresh/upgrade coverage for additive durable import capture."""

from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.db.migrations.executor import MigrationExecutor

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


@pytest.mark.parametrize("existing", ["productivity", "numbered"])
def test_project_merge_preserves_both_populated_upgrade_paths(migration_database, existing):  # noqa: F811
    database = migration_database
    productivity = ("projects", "0016_projectrevisionstate_projecttemplate")
    numbered = ("projects", "0019_numberedimportdecision_catalog_pins")
    apps = _migrate(
        database,
        [productivity if existing == "productivity" else numbered, ("auth", "0012_alter_user_first_name_max_length")],
    )

    def records(apps, label):
        return apps.get_model(*label.split(".")).objects.using(database.alias)

    project = records(apps, "projects.Project").create(
        name="Synthetic retained project", name_key="synthetic", revision=2
    )
    user = records(apps, "auth.User").create(username="synthetic-migration-owner")
    revision = records(apps, "projects.ProjectRevision").create(
        project_id=project.pk, revision=2, actor_id=user.pk, event="NUMBERED_IMPORT_CONFIRMED"
    )
    position = records(apps, "projects.ProjectPosition").create(project_id=project.pk, order=1)
    labels = ["projects.Project", "projects.ProjectRevision", "projects.ProjectPosition"]
    if existing == "productivity":
        records(apps, "projects.ProjectRevisionState").create(
            project_id=project.pk, revision_id=revision.pk, revision_number=2, fingerprint="a" * 64
        )
        records(apps, "projects.ProjectTemplate").create(
            name="Synthetic retained template",
            configuration={"project": {"name": project.name}, "positions": [str(position.pk)]},
            source_project_id=project.pk,
            source_revision=2,
            actor_id=user.pk,
            fingerprint="a" * 64,
        )
        labels += ["projects.ProjectRevisionState", "projects.ProjectTemplate"]
    else:
        _seed_existing(apps, database)
        scan = records(apps, "archive.IndexScan").get()
        proposal = records(apps, "projects.NumberedImportProposal").create(
            project_id=project.pk,
            creator_id=user.pk,
            index_scan_id=scan.pk,
            captured_project_revision=1,
            selected_path="synthetic",
            subset=True,
            entry_count=1,
            snapshot_sha256="b" * 64,
        )
        decision = records(apps, "projects.NumberedImportDecision").create(
            proposal_id=proposal.pk,
            creator_id=user.pk,
            mode="PRESERVE",
            renumber_ack=False,
            conflict_acks=[],
            excluded_evidence_ids=[],
            digest="c" * 64,
            catalog_pins={"version": 1, "arrangements": []},
        )
        records(apps, "projects.NumberedImportDecisionSlot").create(
            decision_id=decision.pk, order=1, source_number=1, reserve=True
        )
        records(apps, "projects.NumberedImportReceipt").create(
            proposal_id=proposal.pk,
            decision_id=decision.pk,
            token=uuid4(),
            creator_id=user.pk,
            expected_revision=1,
            decision_digest=decision.digest,
            project_revision_id=revision.pk,
            position_ids=[str(position.pk)],
        )
        labels += [
            "projects.NumberedImportProposal",
            "projects.NumberedImportDecision",
            "projects.NumberedImportDecisionSlot",
            "projects.NumberedImportReceipt",
        ]
    before = {label: list(records(apps, label).values()) for label in labels}
    apps = _migrate(database)
    assert {label: list(records(apps, label).values()) for label in labels} == before
    executor = MigrationExecutor(database)
    assert executor.loader.graph.leaf_nodes("projects") == [
        ("projects", "0020_merge_project_productivity_numbered_import")
    ]
    assert {productivity, numbered} <= set(executor.loader.applied_migrations)
    with database.cursor() as cursor:
        assert cursor.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert cursor.execute("PRAGMA foreign_key_check").fetchall() == []
    if existing == "productivity":
        with (
            pytest.raises(IntegrityError, match="immutable project checkpoint"),
            transaction.atomic(using=database.alias),
        ):
            records(apps, "projects.ProjectTemplate").update(name="Synthetic rejected overwrite")
