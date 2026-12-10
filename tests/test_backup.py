"""Real SQLite and physical synthetic file backups; never production/NAS data."""

import io
import json
import os
import shutil
import sqlite3
from contextlib import closing
from zipfile import ZipFile

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.jobs.services import backup
from config.env import parse_env
from core import backup as b
from core.files import FileError, Root
from core.locking import ProcessLock
from tests.test_archive_publication import Installation
from tests.test_generation_publication import export_action

IMAGE = "ghcr.io/tostman1/notenarchiv@sha256:" + "a" * 64
posix = pytest.mark.skipif(os.name != "posix", reason="Backup requires Linux no-follow/dir-fd APIs")


@pytest.fixture
def backup_install(tmp_path):
    install = Installation(tmp_path / "installation")
    identities = install.action("setup")
    install.worker()
    identities = install.action("review", identities)
    install.worker()
    approved = install.action("check-approved", identities)
    (install.root / "processed" / "synthetic-copy.pdf").write_bytes((install.root / "raw" / "correct.pdf").read_bytes())
    (install.root / "status" / "state.json").write_text('{"synthetic":true}')
    (install.root / "data" / "non-regenerable.dat").write_bytes(b"synthetic durable state")
    config = tmp_path / "config"
    config.mkdir()
    (config / "configuration.yaml").write_text("# Synthetic private config\nimage: " + IMAGE)
    raw_backup = tmp_path / "independent-raw"
    shutil.copytree(install.root / "raw", raw_backup)
    env = parse_env(install.environment)
    return install, env, config, raw_backup, identities, approved


def capture(fixture, path, **options):
    _install, env, config, raw, _identities, _approved = fixture
    return backup.create(env, path, config_dir=config, raw_backup=raw, image=IMAGE, **options)


@posix
@pytest.mark.parametrize("wal", [False, True])
def test_actual_files_and_confirmed_assignments_restore_together(backup_install, tmp_path, wal):
    install, env, _config, _raw, identities, approved = backup_install
    with closing(sqlite3.connect(env.database_path)) as database:
        if wal:
            assert database.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        destination = tmp_path / "backup"
        seal = capture(backup_install, destination)
        restored = tmp_path / "restored"
        assert backup.restore(env, destination, restored, expected_manifest=seal) == seal
    manifest, _seal = b.verify_bundle(restored, expected_manifest=seal)
    assert manifest["raw"] == {"verified": True, "files": 1}
    assert not (restored / "raw").exists()
    assert (restored / "clean" / approved["path"]).read_bytes() == (install.root / "raw" / "correct.pdf").read_bytes()
    assert (restored / "processed" / "synthetic-copy.pdf").exists()
    assert (restored / "status" / "state.json").exists()
    assert (restored / "data" / "non-regenerable.dat").exists()
    assert (restored / "secrets" / "django.key").read_bytes() == env.secret_key_file.read_bytes()
    with closing(sqlite3.connect(restored / "data" / "database.sqlite3")) as db:
        assert db.execute(
            "SELECT review_state FROM archive_archivefile WHERE id=?", (identities["file"].replace("-", ""),)
        ).fetchone() == ("CONFIRMED",)
        assert db.execute("SELECT COUNT(*) FROM archive_archiveassignment WHERE state='CONFIRMED'").fetchone()[0] == 2
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    for path in restored.rglob("*"):
        assert path.stat().st_mode & 0o077 == 0


@posix
def test_forscore_backup_restores_exact_zip_and_manifest(backup_install, tmp_path):
    installation, env, _config, _raw, identities, _approved = backup_install
    inputs = export_action(installation, "setup", {**identities, "variant": "FORSCORE"})
    installation.worker()
    published = export_action(installation, "check", inputs)["inventory"]
    destination = tmp_path / "with-forscore"
    restored = tmp_path / "restored-forscore"
    seal = capture(backup_install, destination, include_exports=True)
    assert backup.restore(env, destination, restored, expected_manifest=seal) == seal
    with closing(sqlite3.connect(restored / "data" / "database.sqlite3")) as database:
        rows = database.execute(
            "SELECT relative_path, sha256, manifest FROM exports_exportartifact WHERE variant='FORSCORE'"
        ).fetchall()
    assert len(rows) == len(published) == 2
    for path, digest, manifest in rows:
        assert any(row["path"] == path and row["sha256"] == digest for row in published)
        recovered = restored / "export" / path
        assert recovered.read_bytes() == (env.export_dir / path).read_bytes()
        with ZipFile(recovered) as bundle:
            assert bundle.testzip() is None
            assert json.loads(bundle.read("manifest.json")) == json.loads(manifest)


@posix
@pytest.mark.parametrize("lock", [".maintenance.lock", "worker.lock"])
def test_active_service_blocks_backup_without_destination(backup_install, tmp_path, lock):
    _install, env, *_other = backup_install
    with ProcessLock(env.database_path.parent / lock), pytest.raises(OSError):
        capture(backup_install, tmp_path / "blocked")
    assert not (tmp_path / "blocked").exists()


@posix
@pytest.mark.parametrize("target", ["raw", "clean", "data"])
def test_never_overwrites_live_roots(backup_install, tmp_path, target):
    install, env, *_other = backup_install
    seal = capture(backup_install, tmp_path / "backup")
    with pytest.raises((b.BackupError, FileError, FileExistsError)):
        backup.restore(env, tmp_path / "backup", install.root / target / "restore", expected_manifest=seal)
    assert not (install.root / target / "restore").exists()


@posix
@pytest.mark.parametrize("change", ["missing", "corrupt", "extra", "manifest", "manifest-only", "symlink"])
def test_incomplete_or_tampered_bundle_is_rejected(backup_install, tmp_path, change):
    destination = tmp_path / "backup"
    seal = capture(backup_install, destination)
    manifest = json.loads((destination / "manifest.json").read_bytes())
    file = destination / next(entry["path"] for entry in manifest["files"] if entry["path"].startswith("clean/"))
    if change == "missing":
        file.unlink()
    elif change == "corrupt":
        file.write_bytes(b"different")
    elif change == "extra":
        (destination / "clean" / "extra.pdf").write_bytes(b"unlisted")
    elif change == "manifest":
        (destination / "manifest.json").write_bytes(b"{}")
    elif change == "manifest-only":
        for entry in manifest["files"]:
            (destination / entry["path"]).unlink()
    else:
        file.unlink()
        file.symlink_to(backup_install[0].root / "raw" / "correct.pdf")
    with pytest.raises((b.BackupError, FileError, OSError)):
        backup.restore(backup_install[1], destination, tmp_path / "bad-restore", expected_manifest=seal)
    assert not (tmp_path / "bad-restore").exists()


@posix
@pytest.mark.parametrize("raw_change", ["missing", "corrupt", "not-independent"])
def test_independent_raw_backup_required(backup_install, tmp_path, raw_change):
    _install, env, config, independent, *_other = backup_install
    if raw_change == "not-independent":
        independent = env.source_dir
    elif raw_change == "missing":
        (independent / "correct.pdf").unlink()
    else:
        (independent / "correct.pdf").write_bytes(b"corrupt")
    with pytest.raises(b.BackupError):
        backup.create(env, tmp_path / "backup", config_dir=config, raw_backup=independent, image=IMAGE)
    assert not (tmp_path / "backup").exists()


@posix
def test_sqlite_barrier_blocks_concurrent_writer_during_file_capture(backup_install, tmp_path, monkeypatch):
    _install, env, *_other = backup_install
    original = b.copy
    attempts = []

    def checked_copy(*args, **kwargs):
        with (
            closing(sqlite3.connect(env.database_path, timeout=0.01)) as writer,
            pytest.raises(sqlite3.OperationalError, match="locked"),
        ):
            writer.execute("UPDATE catalog_work SET title='unexpected'")
        attempts.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(b, "copy", checked_copy)
    capture(backup_install, tmp_path / "backup")
    assert attempts


@posix
def test_retained_historical_copy_must_match_publication_receipt(backup_install, tmp_path):
    install, env, *_other = backup_install
    with closing(sqlite3.connect(env.database_path)) as db:
        old_path = db.execute(
            "SELECT target_path FROM archive_fileoperation WHERE kind='COPY' AND state='APPLIED'"
        ).fetchone()[0]
    historical = install.root / "clean" / old_path
    assert historical.stat().st_mode & 0o222 == 0
    # Deliberately replace only this disposable synthetic inode, as an external
    # corruption scenario; do not weaken publication's read-only file modes.
    historical.unlink()
    historical.write_bytes(b"corrupt retained history")
    with pytest.raises(b.BackupError, match="ARCHIVE_INTEGRITY"):
        capture(backup_install, tmp_path / "backup")


@posix
@pytest.mark.parametrize("status", ["RUNNING", "PENDING", "REVIEW_REQUIRED"])
def test_unsettled_operations_require_recovery(backup_install, tmp_path, status):
    _install, env, *_other = backup_install
    with closing(sqlite3.connect(env.database_path)) as db:
        if status == "RUNNING":
            db.execute(
                "UPDATE jobs_job SET status='RUNNING', lease_owner=?, lease_expires_at=? "
                "WHERE id=(SELECT id FROM jobs_job LIMIT 1)",
                ("a" * 32, "2099-01-01 00:00:00"),
            )
            assert db.execute("SELECT COUNT(*) FROM jobs_job WHERE status='RUNNING'").fetchone()[0] == 1
        else:
            db.execute("UPDATE jobs_operationintent SET state=?", (status,))
        db.commit()
    with pytest.raises(b.BackupError, match="RECOVERY_REQUIRED"):
        capture(backup_install, tmp_path / "backup")
    assert not (tmp_path / "backup").exists()


@posix
def test_bounds_exports_and_immutable_destinations(backup_install, tmp_path):
    export = backup_install[1].export_dir / "synthetic.pdf"
    export.write_bytes(b"synthetic optional artifact")
    with pytest.raises(b.BackupError, match="LIMIT"):
        capture(backup_install, tmp_path / "limited", limits=b.Limits(bytes=1))
    seal = capture(backup_install, tmp_path / "backup", include_exports=True)
    manifest, _ = b.verify_bundle(tmp_path / "backup", expected_manifest=seal)
    assert any(entry["path"] == "export/synthetic.pdf" for entry in manifest["files"])
    with pytest.raises(FileExistsError):
        capture(backup_install, tmp_path / "backup")


@posix
def test_retained_generated_output_restores_and_requires_exact_bytes(backup_install, tmp_path, monkeypatch):
    install, env, _config, raw_copy, identities, approved = backup_install
    install.code(
        "from django.contrib.auth import get_user_model\n"
        "from apps.archive.models import ArchiveFile\n"
        "from apps.exports import archive_services as service\n"
        "file = ArchiveFile.objects.get(relative_path=data['path'])\n"
        "actor = get_user_model().objects.get(pk=data['actor'])\n"
        "identifiers = [str(file.pk)]\n"
        "authorization = service.token(service.report(identifiers), actor, 'READING')\n"
        "service.authorize(identifiers, authorization, actor, variant='READING')",
        {"actor": identities["actor"], "path": approved["path"]},
    )
    install.worker()
    with closing(sqlite3.connect(env.database_path)) as database:
        (relative,) = database.execute("SELECT relative_path FROM exports_exportartifact").fetchone()
    original = env.export_dir / relative
    expected = original.read_bytes()
    destination, restored = tmp_path / "backup", tmp_path / "restore"
    seal = capture(backup_install, destination, include_exports=True)
    assert backup.restore(env, destination, restored, expected_manifest=seal) == seal
    assert (restored / "export" / relative).read_bytes() == expected
    local_secret = restored / "secret.key"
    local_secret.write_bytes((restored / "secrets" / "django.key").read_bytes())
    local_secret.chmod(0o600)
    with monkeypatch.context() as environment:
        for key, path in {
            "NOTENARCHIV_LOCAL_ROOT": restored,
            "DATABASE_PATH": restored / "data" / "database.sqlite3",
            "SOURCE_DIR": raw_copy,
            "CURATED_DIR": restored / "clean",
            "PROCESSED_DIR": restored / "processed",
            "STATUS_DIR": restored / "status",
            "EXPORT_DIR": restored / "export",
            "NOTENARCHIV_SERVICE": "web",
        }.items():
            environment.setitem(install.environment, key, str(path))
        install.code(
            "import hashlib\n"
            "from django.contrib.auth import get_user_model\n"
            "from django.test import Client\n"
            "from django.urls import reverse\n"
            "from apps.exports.models import ExportArtifact\n"
            "artifact = ExportArtifact.objects.get(relative_path=data['artifact'])\n"
            "client = Client(HTTP_HOST='localhost')\n"
            "url = reverse('generation_download', kwargs={'artifact_id': artifact.pk})\n"
            "assert client.get(url).status_code == 302\n"
            "client.force_login(get_user_model().objects.get(pk=data['actor']))\n"
            "response = client.get(url)\n"
            "assert response.status_code == 200\n"
            "assert hashlib.sha256(b''.join(response.streaming_content)).hexdigest() == artifact.sha256",
            {"actor": identities["actor"], "artifact": relative},
        )

    original.unlink()
    with pytest.raises(b.BackupError, match="EXPORT_INTEGRITY"):
        capture(backup_install, tmp_path / "missing-output", include_exports=True)
    original.write_bytes(expected + b"corruption")
    with pytest.raises(b.BackupError, match="EXPORT_INTEGRITY"):
        capture(backup_install, tmp_path / "changed-output", include_exports=True)
    capture(backup_install, tmp_path / "without-outputs")


def test_limits_validate_and_unsupported_platform_fails_closed(tmp_path):
    with pytest.raises(b.BackupError):
        b.Limits(files=0)
    if os.name != "posix":
        with pytest.raises(FileError, match="UNSUPPORTED_FILESYSTEM_API"), Root(tmp_path):
            pass


def test_export_check_accepts_pre_artifact_schema_but_rejects_missing_migrated_table():
    with closing(sqlite3.connect(":memory:")) as database:
        database.execute("CREATE TABLE django_migrations (app text, name text)")
        b.export_check(database, [])
        database.execute("INSERT INTO django_migrations VALUES ('exports', '0005_exportartifact')")
        with pytest.raises(b.BackupError, match="EXPORT_SCHEMA_INCOMPLETE"):
            b.export_check(database, [])


@posix
def test_data_inside_raw_rejected_before_any_lock_or_destination_write(backup_install, tmp_path):
    from dataclasses import replace

    _install, env, config, independent, *_other = backup_install
    invalid = replace(env, database_path=env.source_dir / "unexpected.sqlite3")
    with pytest.raises(b.BackupError, match="LIVE_ROOT_OVERLAP"):
        backup.create(invalid, tmp_path / "backup", config_dir=config, raw_backup=independent, image=IMAGE)
    assert not (env.source_dir / ".maintenance.lock").exists()
    assert not (env.source_dir / "worker.lock").exists()
    assert not (tmp_path / "backup").exists()


@posix
def test_raw_hardlink_is_not_an_independent_backup(backup_install, tmp_path):
    _install, env, config, independent, *_other = backup_install
    copied = independent / "correct.pdf"
    copied.unlink()
    os.link(env.source_dir / "correct.pdf", copied)
    with pytest.raises(b.BackupError, match="RAW_BACKUP_NOT_INDEPENDENT"):
        backup.create(env, tmp_path / "backup", config_dir=config, raw_backup=independent, image=IMAGE)
    assert not (tmp_path / "backup").exists()


@pytest.mark.parametrize("command", ["backup_installation", "restore_installation"])
def test_commands_use_central_environment_and_sanitize_errors(command, monkeypatch, tmp_path):
    import importlib

    module = importlib.import_module("apps.jobs.management.commands." + command)
    central = importlib.import_module("config.env").env
    seen = []

    def reject(environment, *args, **kwargs):
        seen.append(environment)
        raise sqlite3.OperationalError("synthetic-private-database-content")

    monkeypatch.setattr(module, "create" if command == "backup_installation" else "restore", reject)
    args = [str(tmp_path / "bundle")]
    kwargs = {"stdout": io.StringIO(), "skip_checks": True}
    if command == "backup_installation":
        kwargs.update(config_dir=str(tmp_path / "config"), raw_backup=str(tmp_path / "raw-copy"), image=IMAGE)
    else:
        args.append(str(tmp_path / "restored"))
        kwargs["manifest_sha256"] = "a" * 64
    with pytest.raises(CommandError) as error:
        call_command(command, *args, **kwargs)
    assert seen == [central]
    assert str(error.value) == ("BACKUP_REJECTED" if command == "backup_installation" else "RESTORE_REJECTED")


@posix
def test_real_management_commands_capture_and_restore(backup_install, tmp_path):
    install, _env, config, raw, *_other = backup_install
    destination = tmp_path / "cli-bundle"
    result = install.run(
        "manage.py",
        "backup_installation",
        str(destination),
        "--config-dir",
        str(config),
        "--raw-backup",
        str(raw),
        "--image",
        IMAGE,
    )
    seal = (destination / "manifest.sha256").read_text()
    assert seal in result.stdout
    restored = tmp_path / "cli-restore"
    result = install.run(
        "manage.py",
        "restore_installation",
        str(destination),
        str(restored),
        "--manifest-sha256",
        seal,
    )
    assert "Isolated restore verified" in result.stdout
    b.verify_bundle(restored, expected_manifest=seal)
