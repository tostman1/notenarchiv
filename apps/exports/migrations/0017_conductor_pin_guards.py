from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for action in ("UPDATE", "DELETE"):
            schema_editor.execute(
                f"CREATE TRIGGER exports_snapshotconductorinput_{action.lower()}_guard "
                f"BEFORE {action} ON exports_snapshotconductorinput "
                "BEGIN SELECT RAISE(ABORT, 'immutable conductor input history'); END"
            )


def remove(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for action in ("update", "delete"):
            schema_editor.execute(f"DROP TRIGGER IF EXISTS exports_snapshotconductorinput_{action}_guard")


class Migration(migrations.Migration):
    dependencies = [("exports", "0016_alter_generationsnapshot_kind_snapshotconductorinput")]
    operations = [migrations.RunPython(install, remove)]
