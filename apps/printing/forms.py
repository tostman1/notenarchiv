"""German form controls for the shared, millimetre-based print settings."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.printing.models import normalized_name
from core.pdf.layout import LayoutError
from core.pdf.template_settings import BOOLEAN, CHOICES, DEFAULTS, DIMENSIONS, DISTANCES, validate

GROUPS = (
    (_("Papier und Endformat"), (*DIMENSIONS, "rows", "columns", "gap_x", "gap_y")),
    (_("Druck- und Bindungsränder"), ("left", "right", "top", "bottom", "binding", "clearance", "punch", "mirror")),
    (
        _("Seitenfolge und Wendung"),
        ("sides", "flip", "imposition", "order", "pad", "include_cover", "include_contents"),
    ),
    (
        _("Ausrichtung, Skalierung und Zuschnitt"),
        (
            "rotation",
            "scale",
            "percentage",
            "consistency",
            "align_x",
            "align_y",
            "cut_tolerance",
            "cut_marks",
        ),
    ),
)

LABELS = {
    "sheet_width": _("Blattbreite (mm)"),
    "sheet_height": _("Blatthöhe (mm)"),
    "page_width": _("Endseitenbreite (mm)"),
    "page_height": _("Endseitenhöhe (mm)"),
    "rows": _("Zeilen"),
    "columns": _("Spalten"),
    "gap_x": _("Spaltenabstand (mm)"),
    "gap_y": _("Zeilenabstand (mm)"),
    "left": _("Linker Rand (mm)"),
    "right": _("Rechter Rand (mm)"),
    "top": _("Oberer Rand (mm)"),
    "bottom": _("Unterer Rand (mm)"),
    "binding": _("Bindungskante"),
    "clearance": _("Bindungsfreiraum (mm)"),
    "punch": _("Loch- und Ringzone ab Bindungskante (mm)"),
    "mirror": _("Bindungsfreiraum bei geraden Endseiten spiegeln"),
    "sides": _("Blattseiten"),
    "flip": _("Wendekante bei Duplex"),
    "imposition": _("Anordnung"),
    "order": _("Reihenfolge der Plätze"),
    "pad": _("Letzte Rückseite leer ergänzen, falls unbenutzt"),
    "rotation": _("Drehung des Inhalts"),
    "scale": _("Skalierung"),
    "percentage": _("Feste Skalierung (%)"),
    "consistency": _("Einheitlicher Maßstab"),
    "align_x": _("Horizontal ausrichten"),
    "align_y": _("Vertikal ausrichten"),
    "cut_tolerance": _("Sicherheitsabstand zum Schnitt (mm)"),
    "cut_marks": _("Schnittmarken in die PDF aufnehmen"),
    "include_cover": _("Vorhandenes Deckblatt übernehmen"),
    "include_contents": _("Vorhandenes Inhaltsverzeichnis übernehmen"),
}

OPTIONS = {
    "NONE": _("Keine"),
    "LEFT": _("Links"),
    "RIGHT": _("Rechts"),
    "TOP": _("Oben"),
    "BOTTOM": _("Unten"),
    "CENTER": _("Mittig"),
    "SIMPLEX": _("Einseitig"),
    "DUPLEX": _("Beidseitig"),
    "LONG": _("Lange Kante"),
    "SHORT": _("Kurze Kante"),
    "ROW": _("Zeilenweise"),
    "COLUMN": _("Spaltenweise"),
    "SEQUENTIAL": _("Fortlaufend"),
    "CUT_STACK": _("Schneiden und stapeln"),
    "BOOKLET": _("Falzbroschüre"),
    "AUTO": _("Größtmögliche Passung"),
    "SOURCE": _("Ausrichtung beibehalten"),
    "CLOCKWISE": _("90° im Uhrzeigersinn"),
    "FIT": _("Maximal passend"),
    "ORIGINAL": _("Originalgröße"),
    "FIXED": _("Fester Prozentwert"),
    "PAGE": _("Je Endseite"),
    "PIECE": _("Je Stückposition"),
    "OUTPUT": _("Für die gesamte PDF"),
}

GEOMETRY_ERRORS = {
    "INVALID_BOOKLET": _(
        "Für eine Falzbroschüre benötigen Sie zwei Spalten ohne Abstand, gleiche Seitenränder, eine Zeile, "
        "Duplex mit seitlicher Wendung, linke oder rechte Bindung, Spiegelung und Leerblätter."
    ),
    "PRINTABLE_OVERFLOW": _("Endseiten und Abstände passen nicht in das Blatt innerhalb der Druckränder."),
    "BINDING_OVERFLOW": _("Bindungs-, Loch- oder Schnittabstände lassen keinen Platz für den Inhalt."),
    "FIXED_SCALE_OVERFLOW": _("Die gewählte Skalierung passt bei mindestens einer Seite nicht in den Druckbereich."),
    "LIMIT_EXCEEDED": _("Die Anordnung überschreitet die zulässige Seitenzahl."),
}


class TemplateForm(forms.Form):
    name = forms.CharField(label=_("Name"), max_length=100)
    revision = forms.IntegerField(widget=forms.HiddenInput, required=False, min_value=1)

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        for key in DEFAULTS:
            options = {"label": LABELS[key]}
            if key in CHOICES:
                field = forms.ChoiceField(choices=[(choice, OPTIONS[choice]) for choice in CHOICES[key]], **options)
            elif key in BOOLEAN:
                field = forms.BooleanField(required=False, **options)
            elif key in ("rows", "columns"):
                field = forms.IntegerField(min_value=1, max_value=8, **options)
            else:
                low, high = (30, 1200) if key in DIMENSIONS else (0, 300) if key in DISTANCES else (1, 400)
                field = forms.FloatField(min_value=low, max_value=high, **options)
            self.fields[key] = field

    @property
    def sections(self):
        return [(label, [self[key] for key in keys]) for label, keys in GROUPS]

    def clean_name(self):
        name = normalized_name(self.cleaned_data["name"])
        if not 1 <= len(name) <= 100:
            raise forms.ValidationError(_("Bitte einen Namen mit höchstens 100 Zeichen eingeben."))
        return name

    def clean(self):
        data = super().clean()
        if DEFAULTS.keys() <= data.keys():
            try:
                data["configuration"] = validate({key: data[key] for key in DEFAULTS})
            except LayoutError as exc:
                raise forms.ValidationError(geometry_message(exc)) from exc
        return data


def geometry_message(exc):
    return GEOMETRY_ERRORS.get(
        exc.code, _("Ungültige Druckeinstellungen. Bitte Bindung, Lochzone und Schnittmarken prüfen.")
    )
