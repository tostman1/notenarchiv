"""Add catalog evidence without inventing pins for historical decisions."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0018_numberedimportreceipt")]

    operations = [
        migrations.AddField(
            model_name="numberedimportdecision",
            name="catalog_pins",
            field=models.JSONField(default=None, null=True),
        ),
    ]
