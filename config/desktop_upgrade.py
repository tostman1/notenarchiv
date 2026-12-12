"""Quiescent SQLite upgrade and recovery for the desktop application."""

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_database(connection):
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("The desktop database failed its integrity check")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("The desktop database has invalid foreign keys")


def copy_database(source, destination):
    with source.open("rb") as original, destination.open("xb") as copy:
        shutil.copyfileobj(original, copy, length=1024**2)
        copy.flush()
        os.fsync(copy.fileno())
    with closing(sqlite3.connect(destination.as_uri() + "?mode=ro", uri=True)) as connection:
        check_database(connection)


def validate_quiescent(path):
    info = path.lstat()
    if not regular_file(info):
        raise ValueError("An existing local desktop database is required")
    if any(os.path.lexists(path.with_name(path.name + suffix)) for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("The desktop database has open or recoverable SQLite sidecars")


def regular_file(info):
    return (
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def preserve_database(database, recovery):
    folder = recovery / uuid4().hex
    folder.mkdir()
    snapshot = folder / "archive.sqlite3"
    copy_database(database, snapshot)
    record = {"schema": 1, "bytes": snapshot.stat().st_size, "sha256": digest(snapshot)}
    with (folder / "manifest.json").open("x", encoding="utf-8") as manifest:
        json.dump(record, manifest, sort_keys=True)
        manifest.flush()
        os.fsync(manifest.fileno())
    return folder.name


def read_backup(recovery, backup_id):
    folder = recovery / backup_id
    snapshot = folder / "archive.sqlite3"
    manifest = folder / "manifest.json"
    folder_state = folder.lstat()
    if (
        not stat.S_ISDIR(folder_state.st_mode)
        or getattr(folder_state, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError("The desktop recovery directory is unsafe")
    manifest_state = manifest.lstat()
    if not regular_file(manifest_state) or manifest_state.st_size > 512:
        raise ValueError("The desktop recovery manifest is unavailable")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    validate_quiescent(snapshot)
    if record != {"schema": 1, "bytes": snapshot.stat().st_size, "sha256": digest(snapshot)}:
        raise ValueError("The desktop database backup did not match its saved manifest")
    return snapshot


@contextmanager
def temporary_connection(path):
    from django.db import connections

    alias = "desktop_migration"
    connections.databases[alias] = {**connections.databases["default"], "NAME": path}
    try:
        yield connections[alias]
    finally:
        connections[alias].close()
        del connections[alias]
        del connections.databases[alias]


def prepare_database(path, *, migrate):
    from django.core.management import call_command
    from django.db.migrations.executor import MigrationExecutor

    with temporary_connection(path) as connection:
        executor = MigrationExecutor(connection)
        graph = executor.loader.graph
        if set(executor.loader.applied_migrations) - set(graph.nodes):
            raise ValueError("Use the earlier compatible installer for this database version")
        if migrate:
            call_command("migrate", database=connection.alias, interactive=False, verbosity=0)
            executor = MigrationExecutor(connection)
        if executor.migration_plan(executor.loader.graph.leaf_nodes()):
            raise ValueError("This database does not match the installed schema")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        check_database(connection)


def replace_database(database, recovery, validate, *, restore_id=None):
    """Keep the live database intact until a complete second copy has passed."""
    validate_quiescent(database)
    original_digest = digest(database)
    source = database
    if restore_id is not None:
        if len(restore_id) != 32 or any(char not in "0123456789abcdef" for char in restore_id):
            raise ValueError("Invalid desktop backup identifier")
        source = read_backup(recovery, restore_id)
    if (
        shutil.disk_usage(database.parent).free
        < (3 * max(database.stat().st_size, source.stat().st_size)) + 10 * 1024**2
    ):
        raise ValueError("Insufficient free space for the desktop database recovery")
    with tempfile.TemporaryDirectory(prefix="desktop-db-", dir=database.parent) as scratch:
        staged = Path(scratch) / "archive.sqlite3"
        copy_database(source, staged)
        validate(staged)
        validate_quiescent(staged)
        if digest(database) != original_digest:
            raise ValueError("The desktop database changed during recovery")
        backup_id = preserve_database(database, recovery)
        if digest(database) != original_digest:
            raise ValueError("The desktop database changed before replacement")
        os.replace(staged, database)
    return backup_id
