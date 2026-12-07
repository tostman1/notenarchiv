from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for action in ("UPDATE", "DELETE"):
            schema_editor.execute(
                f"CREATE TRIGGER exports_scoremovementboundary_{action.lower()}_guard "
                f"BEFORE {action} ON exports_scoremovementboundary "
                "BEGIN SELECT RAISE(ABORT, 'immutable score movement history'); END"
            )


def remove(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for action in ("update", "delete"):
            schema_editor.execute(f"DROP TRIGGER IF EXISTS exports_scoremovementboundary_{action}_guard")


class Migration(migrations.Migration):
    dependencies = [("exports", "0019_scoremovementboundary")]
    operations = [migrations.RunPython(install, remove)]
