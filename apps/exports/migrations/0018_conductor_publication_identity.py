"""Add typed conductor outputs without dropping SQLite history protection."""

from importlib import import_module

import django.db.models.deletion
from django.db import migrations, models


def remove_guards(apps, schema_editor):
    import_module("apps.exports.migrations.0007_artifact_guards").remove(apps, schema_editor)


def install_guards(apps, schema_editor):
    import_module("apps.exports.migrations.0007_artifact_guards").install(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [
        ("exports", "0017_conductor_pin_guards"),
        ("projects", "0013_projectconductor_conductorscorechoice_and_more"),
    ]

    operations = [
        migrations.RunPython(remove_guards, install_guards),
        migrations.AddField(
            model_name="exportartifact",
            name="conductor",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="projects.projectconductor"
            ),
        ),
        migrations.AddField(
            model_name="exportpublication",
            name="conductor",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="projects.projectconductor"
            ),
        ),
        migrations.RemoveConstraint(model_name="exportartifact", name="exports_unique_contents_artifact"),
        migrations.RemoveConstraint(model_name="exportpublication", name="exports_unique_contents_publication"),
        migrations.AddConstraint(
            model_name="exportartifact",
            constraint=models.UniqueConstraint(fields=("run", "conductor"), name="exports_unique_conductor_artifact"),
        ),
        migrations.AddConstraint(
            model_name="exportpublication",
            constraint=models.UniqueConstraint(
                fields=("run", "conductor"), name="exports_unique_conductor_publication"
            ),
        ),
        migrations.AddConstraint(
            model_name="exportartifact",
            constraint=models.CheckConstraint(
                condition=models.Q(participant__isnull=True) | models.Q(conductor__isnull=True),
                name="exports_artifact_exclusive_recipient",
            ),
        ),
        migrations.AddConstraint(
            model_name="exportpublication",
            constraint=models.CheckConstraint(
                condition=models.Q(participant__isnull=True) | models.Q(conductor__isnull=True),
                name="exports_publication_exclusive_recipient",
            ),
        ),
        migrations.AddConstraint(
            model_name="exportartifact",
            constraint=models.UniqueConstraint(
                fields=("run",),
                condition=models.Q(participant__isnull=True, conductor__isnull=True),
                name="exports_unique_contents_artifact",
            ),
        ),
        migrations.AddConstraint(
            model_name="exportpublication",
            constraint=models.UniqueConstraint(
                fields=("run",),
                condition=models.Q(participant__isnull=True, conductor__isnull=True),
                name="exports_unique_contents_publication",
            ),
        ),
        migrations.RunPython(install_guards, remove_guards),
    ]
