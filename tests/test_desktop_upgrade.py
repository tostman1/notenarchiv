"""Verify quiescent SQLite replacement and symmetric rollback with real files."""

import sqlite3
from contextlib import closing

import pytest

from config.desktop_upgrade import check_database, read_backup, replace_database


@pytest.fixture
def desktop_database(tmp_path):
    database = tmp_path / "archive.sqlite3"
    recovery = tmp_path / "recovery"
    recovery.mkdir()
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("CREATE TABLE synthetic (content TEXT)")
        connection.execute("INSERT INTO synthetic VALUES ('original')")
    return database, recovery


def rows(path):
    with closing(sqlite3.connect(path)) as connection:
        check_database(connection)
        return connection.execute("SELECT content FROM synthetic").fetchall()


def updated(path):
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE synthetic SET content='upgraded'")


def test_upgrade_preserves_prior_snapshot_and_can_restore_it(desktop_database):
    database, recovery = desktop_database
    before_id = replace_database(database, recovery, updated)
    assert rows(read_backup(recovery, before_id)) == [("original",)]
    assert rows(database) == [("upgraded",)]
    after_id = replace_database(database, recovery, rows, restore_id=before_id)
    assert rows(read_backup(recovery, after_id)) == [("upgraded",)]
    assert rows(database) == [("original",)]


def test_failure_during_candidate_validation_keeps_exact_live_bytes(desktop_database):
    database, recovery = desktop_database
    original = database.read_bytes()

    def rejected(path):
        updated(path)
        raise ValueError("Synthetic schema failure")

    with pytest.raises(ValueError, match="Synthetic schema failure"):
        replace_database(database, recovery, rejected)
    assert database.read_bytes() == original and not list(recovery.iterdir())
    assert not list(database.parent.glob("desktop-db-*"))


def test_corrupt_backup_and_open_sqlite_sidecar_leave_current_data_unchanged(desktop_database):
    database, recovery = desktop_database
    backup_id = replace_database(database, recovery, updated)
    before = database.read_bytes()
    (recovery / backup_id / "archive.sqlite3").write_bytes(b"synthetic damaged backup")
    with pytest.raises(ValueError, match="did not match"):
        replace_database(database, recovery, rows, restore_id=backup_id)
    database.with_name(database.name + "-journal").touch()
    with pytest.raises(ValueError, match="sidecars"):
        replace_database(database, recovery, updated)
    assert database.read_bytes() == before and list(recovery.iterdir()) == [recovery / backup_id]
