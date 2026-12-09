"""Join the independently released project productivity and numbered-import paths."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0016_projectrevisionstate_projecttemplate"),
        ("projects", "0019_numberedimportdecision_catalog_pins"),
    ]
    operations = []
