from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("exports", "0020_score_movement_guards")]

    operations = [
        migrations.AlterField(
            model_name="exportartifact",
            name="variant",
            field=models.CharField(
                choices=[("READING", "READING"), ("PRINT", "PRINT"), ("FORSCORE", "FORSCORE")],
                default="READING",
                max_length=8,
            ),
        ),
    ]
