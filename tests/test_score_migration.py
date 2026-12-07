"""Upgrade a retained legacy content identity without reinterpreting its part."""

import pytest
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor

from tests.test_content_confirmation import edition
from tests.test_editions import edition_inputs as legacy_inputs

edition_inputs = legacy_inputs


@pytest.mark.django_db(transaction=True)
def test_score_upgrade_retains_legacy_identity_and_history_guards(edition_inputs):
    identity, _, _, _ = edition(edition_inputs)
    expected = (str(identity.pk), str(identity.arrangement_id), str(identity.part_id))
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    # Reverse dependent score additions together; no score data exists in this fixture.
    previous = [(app, name) for app, name in latest if app not in {"archive", "projects", "exports"}] + [
        ("archive", "0015_scan_enhancement"),
        ("projects", "0012_marchbook_position_layout"),
        ("exports", "0015_project_content_pin_guards"),
    ]
    try:
        executor.migrate(previous)
        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, arrangement_id, part_id, score_role FROM archive_contentedition WHERE id = %s",
                [identity.pk.hex],
            )
            row = cursor.fetchone()
        assert tuple(value.replace("-", "") for value in expected) == row[:3]
        assert row[3] == ""
        with pytest.raises(DatabaseError, match="immutable content history"), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("UPDATE archive_contentedition SET score_role = 'FULL' WHERE id = %s", [identity.pk.hex])
    finally:
        MigrationExecutor(connection).migrate(latest)
