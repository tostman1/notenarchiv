"""Upgrade a retained legacy content identity without reinterpreting its part."""

import pytest
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.exports.content_inputs import capture_content, load_content
from tests.test_content_confirmation import edition
from tests.test_editions import edition_inputs as legacy_inputs

edition_inputs = legacy_inputs


@pytest.mark.django_db(transaction=True)
def test_score_upgrade_retains_legacy_identity_and_history_guards(edition_inputs):
    identity, _, logical, file = edition(edition_inputs)
    proposal = propose_content(identity.pk, expected_number=0, inputs=[(logical.pk, file.pk)] * 2)
    inspection = inspect_content(
        proposal.pk, actor=edition_inputs[0], expected_fingerprint=proposal.fingerprint, visually_reviewed=True
    )
    confirmation = confirm_content(inspection.pk, actor=edition_inputs[0])
    historical = capture_content(identity.pk)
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
        restored = load_content(historical)
        assert restored.part_id == identity.part_id
        assert restored.score_metadata is None
        assert len(restored.inputs) == 2
        assert len({item.occurrence_id for item in restored.inputs}) == 2
        assert historical["confirmation_id"] == str(confirmation.pk)
        with (
            pytest.raises(DatabaseError, match="immutable content history"),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute("UPDATE archive_contentedition SET score_role = 'FULL' WHERE id = %s", [identity.pk.hex])
    finally:
        MigrationExecutor(connection).migrate(latest)
