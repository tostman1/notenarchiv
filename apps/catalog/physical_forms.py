"""Typed German physical-inventory forms; no document approval actions."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.catalog.forms import RecordForm
from apps.catalog.models import Arrangement, PhysicalLocation, PhysicalStockItem
from apps.catalog.physical_reports import ReportKind


class LocationForm(RecordForm):
    class Meta:
        model = PhysicalLocation
        fields = ["kind", "name", "parent"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Domain validation under the persisted write lock remains authoritative:
        # filtering this choice cannot prevent concurrent parent changes.
        self.fields["parent"].queryset = self.fields["parent"].queryset.exclude(pk=self.instance.pk)
        self.fields["parent"].help_text = _(
            "Leer bedeutet oberste Ebene. Kreise und ungültige Einordnungen sind unzulässig."
        )


class StockForm(RecordForm):
    class Meta:
        model = PhysicalStockItem
        fields = [
            "inventory_id",
            "location",
            "work",
            "arrangement",
            "part",
            "score_role",
            "content_edition",
            "available_count",
            "missing_count",
            "damaged_count",
            "condition",
            "acquisition_date",
            "acquisition_cost",
            "notes",
        ]
        widgets = {"acquisition_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content_edition"].queryset = self.fields["content_edition"].queryset.select_related(
            "arrangement__work", "part__instrument"
        )
        self.fields["arrangement"].help_text = _("Optional; muss zum gewählten Werk gehören.")
        self.fields["part"].help_text = _(
            "Eine spielbare Stimme braucht ein Arrangement. Keine Stimme für Partituren erfinden."
        )
        self.fields["score_role"].help_text = _(
            "Nur für Partiturmaterial; nicht zusammen mit einer spielbaren Stimme wählen."
        )
        self.fields["content_edition"].help_text = _(
            "Optionaler exakter Bezug. Er erzeugt weder eine digitale Freigabe noch physische Kopien."
        )
        self.fields["acquisition_cost"].help_text = _("Leer bedeutet unbekannt; 0,00 bedeutet ausdrücklich kostenfrei.")


class PhysicalSearchForm(forms.Form):
    q = forms.CharField(label=_("Werk, Inventarnummer oder Standort suchen"), required=False, max_length=200)
    location = forms.ModelChoiceField(
        label=_("Standort einschließlich Unterorte"), queryset=PhysicalLocation.objects.none(), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].queryset = PhysicalLocation.objects.order_by("name_key", "pk")


REPORT_CHOICES = [
    (ReportKind.INVENTORY, _("Gesamtes Inventar")),
    (ReportKind.LOCATIONS, _("Standorte und Bestand")),
    (ReportKind.MISSING_DAMAGED, _("Fehlende und beschädigte Stimmen")),
    (ReportKind.ABSENT_DIGITAL, _("Ohne verfügbare digitale Fassung")),
    (ReportKind.DIGITAL_INCOMPLETE, _("Digitale Unvollständigkeit")),
    (ReportKind.ACQUISITION_HISTORY, _("Erwerbungshistorie")),
    (ReportKind.PHYSICAL_COMPLETENESS, _("Physische Vollständigkeit")),
]


class PhysicalReportForm(PhysicalSearchForm):
    arrangement = forms.ModelChoiceField(label=_("Arrangement"), queryset=Arrangement.objects.none(), required=False)
    kind = forms.ChoiceField(label=_("Bericht"), choices=REPORT_CHOICES)
    output = forms.ChoiceField(
        label=_("Ausgabe"),
        choices=[("stock", _("Berichtszeilen")), ("locations", _("Standortverzeichnis (auch leere Standorte)"))],
    )
    format = forms.ChoiceField(
        label=_("Darstellung"), choices=[("html", _("Bildschirm")), ("csv", _("CSV")), ("print", _("Druckansicht"))]
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["arrangement"].queryset = Arrangement.objects.select_related("work").order_by(
            "work__title_key", "edition_key", "pk"
        )

    def clean(self):
        values = super().clean()
        if values.get("output") == "locations" and values.get("kind") != ReportKind.LOCATIONS:
            self.add_error("output", _("Das Standortverzeichnis ist nur im Standortbericht verfügbar."))
        return values
