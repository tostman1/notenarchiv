from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("jobs", "0004_alter_job_kind"),
    ]

    operations = [
        migrations.AddField(
            model_name="operationintent",
            name="native_evidence",
            field=models.JSONField(default=dict, blank=True),
        ),
    ]
