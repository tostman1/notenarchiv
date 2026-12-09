"""Isolated fresh/upgrade coverage for additive durable import capture."""

from uuid import uuid4

import pytest

from tests.test_inbox_assessment_migrations import _migrate, migration_database  # noqa: F401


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
