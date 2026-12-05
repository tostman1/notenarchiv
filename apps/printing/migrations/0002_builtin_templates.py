from django.db import migrations


PRESETS = (
    ("A5 → A4 · 2 pro Seite", {}),
    ("A5 → A3 · 4 pro Seite", {"sheet_width": 420, "sheet_height": 297, "rows": 2, "page_width": 210, "page_height": 148}),
    ("A5 → A4 · 4 pro Blatt, beidseitig", {"sides": "DUPLEX", "pad": True}),
    ("A5 → A3 · 8 pro Blatt, beidseitig", {
        "sheet_width": 420, "sheet_height": 297, "rows": 2, "page_width": 210, "page_height": 148,
        "sides": "DUPLEX", "pad": True,
    }),
    ("A4 → A3 · 2 pro Seite", {"sheet_width": 420, "sheet_height": 297, "page_width": 210, "page_height": 297}),
    ("A3 → A3 · ganzes Blatt", {"sheet_width": 420, "sheet_height": 297, "page_width": 420, "page_height": 297, "columns": 1}),
    ("A5 → A5 · Originalfolge", {"sheet_width": 148, "sheet_height": 210, "columns": 1, "rotation": "SOURCE"}),
    ("A5 → A4 · Falzbroschüre", {"sides": "DUPLEX", "imposition": "BOOKLET", "binding": "LEFT", "pad": True}),
)

# Historical migration settings must not follow future planner defaults.
BASE = {
    "sheet_width": 297, "sheet_height": 210, "page_width": 148, "page_height": 210,
    "rows": 1, "columns": 2, "gap_x": 0, "gap_y": 0,
    "left": 0, "right": 0, "top": 0, "bottom": 0,
    "binding": "NONE", "clearance": 0, "punch": 0, "mirror": True,
    "sides": "SIMPLEX", "flip": "SHORT", "pad": False,
    "order": "ROW", "imposition": "SEQUENTIAL", "rotation": "AUTO",
    "scale": "FIT", "percentage": 100, "consistency": "PAGE",
    "align_x": "CENTER", "align_y": "CENTER", "cut_tolerance": 0, "cut_marks": False,
    "include_cover": True, "include_contents": True,
}


def install(apps, schema_editor):
    template = apps.get_model("printing", "PrintTemplate")
    template.objects.using(schema_editor.connection.alias).bulk_create(
        [template(name=name, name_key=name.casefold(), builtin=True, configuration=BASE | settings)
         for name, settings in PRESETS]
    )


def uninstall(apps, schema_editor):
    apps.get_model("printing", "PrintTemplate").objects.using(schema_editor.connection.alias).filter(builtin=True).delete()


class Migration(migrations.Migration):
    dependencies = [("printing", "0001_print_templates")]
    operations = [migrations.RunPython(install, uninstall)]
