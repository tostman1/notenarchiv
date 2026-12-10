"""Name exact region revisions and derivative selections."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("archive", "0022_processed_content_guards")]
    operations = [
        migrations.AddField(
            model_name="pageregionrevision",
            name="name",
            field=models.CharField(blank=True, max_length=80, null=True),
        ),
        migrations.AddField(
            model_name="processedselection",
            name="name",
            field=models.CharField(blank=True, max_length=80, null=True),
        ),
    ]
