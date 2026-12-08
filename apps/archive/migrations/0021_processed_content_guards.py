"""Protect processed selections and their enhancement provenance in SQLite."""

from django.db import migrations

TABLES = ("archive_processedpage", "archive_processedselection")
GUARDS = {
    "archive_processed_selection_fresh": (
        "INSERT",
        "archive_processedselection",
        "EXISTS (SELECT 1 FROM archive_contentreference WHERE logical_page_revision_id=NEW.logical_revision_id)",
    ),
    "archive_bound_enhancement_result": (
        "UPDATE",
        "archive_enhancementresult",
        "EXISTS (SELECT 1 FROM archive_processedpage WHERE enhancement_id=OLD.id)",
    ),
    "archive_bound_enhancement_request": (
        "UPDATE",
        "archive_enhancementrequest",
        "EXISTS (SELECT 1 FROM archive_processedpage p JOIN archive_enhancementresult r "
        "ON p.enhancement_id=r.id WHERE r.request_id=OLD.id)",
    ),
    "archive_bound_processed_publication": (
        "UPDATE",
        "archive_fileoperation",
        "EXISTS (SELECT 1 FROM archive_processedpage WHERE publication_id=OLD.id) AND ("
        "NEW.target_path IS NOT OLD.target_path OR NEW.target_root IS NOT OLD.target_root OR "
        "NEW.expected_sha256 IS NOT OLD.expected_sha256 OR NEW.expected_size IS NOT OLD.expected_size OR "
        "NEW.archive_file_id IS NOT OLD.archive_file_id OR NEW.intent_id IS NOT OLD.intent_id OR "
        "NEW.state IS NOT OLD.state OR NEW.job_id IS NOT OLD.job_id OR NEW.attempt IS NOT OLD.attempt OR "
        "NEW.attempt_record_id IS NOT OLD.attempt_record_id OR NEW.staged_path IS NOT OLD.staged_path OR "
        "NEW.kind IS NOT OLD.kind OR NEW.proposal_id IS NOT OLD.proposal_id)",
    ),
}


def install(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        raise RuntimeError("Processed content requires the approved SQLite backend.")
    for table in TABLES:
        for action in ("UPDATE", "DELETE"):
            schema_editor.execute(
                f"CREATE TRIGGER {table}_{action.lower()}_guard BEFORE {action} ON {table} "
                "BEGIN SELECT RAISE(ABORT, 'immutable processed content'); END"
            )
    for name, (action, table, condition) in GUARDS.items():
        schema_editor.execute(
            f"CREATE TRIGGER {name} BEFORE {action} ON {table} WHEN {condition} "
            "BEGIN SELECT RAISE(ABORT, 'immutable processed content binding'); END"
        )


def remove(apps, schema_editor):
    for name in (*GUARDS, *(f"{table}_{action}_guard" for table in TABLES for action in ("update", "delete"))):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {name}")


class Migration(migrations.Migration):
    dependencies = [("archive", "0020_processedpage_processedselection_and_more")]
    operations = [migrations.RunPython(install, remove)]
