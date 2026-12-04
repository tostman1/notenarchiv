import uuid

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

TABLE = "archive_automaticproposaldismissal"


def install(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        raise RuntimeError("Automatic proposal dismissal history requires the approved SQLite backend.")
    for action in ("UPDATE", "DELETE"):
        schema_editor.execute(
            f"CREATE TRIGGER {TABLE}_{action.lower()}_guard BEFORE {action} ON {TABLE} "
            "BEGIN SELECT RAISE(ABORT, 'immutable automatic proposal dismissal history'); END"
        )


def remove(apps, schema_editor):
    for action in ("update", "delete"):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {TABLE}_{action}_guard")


class Migration(migrations.Migration):
    dependencies = [
        ("archive", "0013_sourcepageclassification"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AutomaticProposalDismissal",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("file_revision", models.PositiveBigIntegerField()),
                (
                    "source_sha256",
                    models.CharField(
                        max_length=64,
                        validators=[django.core.validators.RegexValidator(r"\A[0-9a-f]{64}\Z", "A lowercase SHA-256 is required.")],
                    ),
                ),
                (
                    "fingerprint",
                    models.CharField(
                        max_length=75,
                        validators=[django.core.validators.RegexValidator(r"\Adismissal1-[0-9a-f]{64}\Z")],
                    ),
                ),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                (
                    "archive_file",
                    models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="proposal_dismissals", to="archive.archivefile"),
                ),
                ("source_version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="archive.sourceversion")),
            ],
            options={
                "ordering": ["created_at", "id"],
                "constraints": [
                    models.UniqueConstraint(fields=("archive_file", "fingerprint"), name="archive_dismissal_exact_set"),
                    models.CheckConstraint(condition=models.Q(file_revision__gt=0), name="archive_dismissal_positive_revision"),
                ],
            },
        ),
        migrations.RunPython(install, remove),
    ]
