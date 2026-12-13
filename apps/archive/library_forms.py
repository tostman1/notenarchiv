"""Typed library query parameters and independently configurable facet controls."""

from contextlib import suppress
from uuid import UUID

from django import forms
from django.db.models import Min
from django.http import QueryDict
from django.utils.translation import gettext_lazy as _

from apps.archive.models import SourceFolder
from apps.catalog.forms import BoundedMultipleChoice, DurationField
from apps.catalog.models import Arrangement, Classification, Collection, InstrumentVariant, Part, WorkRelationship

FACET_GROUPS = (
    (_("Klassifikation"), (("category", ("category",)), ("genre", ("genre",)), ("tag", ("tag", "all_tags")))),
    (
        _("Werk und Ausgabe"),
        (
            ("duration", ("duration_min", "duration_max", "duration_unknown")),
            ("publisher", ("publisher",)),
            ("year", ("year_min", "year_max", "year_unknown")),
        ),
    ),
    (
        _("Besetzung"),
        (
            ("arrangement", ("arrangement",)),
            ("instrument", ("instrument",)),
            ("part", ("part",)),
            ("clef", ("clef",)),
            ("transposition", ("transposition",)),
        ),
    ),
    (_("Archivstatus"), (("review", ("review",)), ("completeness", ("completeness",)))),
    (_("Dokumente"), (("document", ("document",)), ("folder", ("folder",)))),
    (_("Sammlung und Werkhierarchie"), (("collection", ("collection",)), ("relationship", ("relationship",)))),
)
FACETS = {key: fields for _, group in FACET_GROUPS for key, fields in group}
DEFAULT_FACETS = ("category", "genre", "tag", "duration", "arrangement", "instrument", "part", "review", "completeness")
FACET_LABELS = {"duration": _("Spieldauer"), "year": _("Erscheinungsjahr")}
REVIEW_CHOICES = [
    ("CONFIRMED", _("Bestätigte verfügbare Versionen")),
    ("PENDING", _("Ungeprüfte Versionen")),
    ("UNCERTAIN", _("Unklare oder widersprüchliche Erkennung")),
]
COMPLETENESS_CHOICES = [
    ("UNKNOWN", _("Erwartung unbekannt")),
    ("COMPLETE", _("Erforderliche Stimmen bestätigt")),
    ("INCOMPLETE", _("Erforderliche Stimmen fehlen oder sind ungeprüft")),
    ("NOT_REQUIRED", _("Keine erforderlichen Stimmen festgelegt")),
]


def _transpositions():
    return list(
        InstrumentVariant.objects.filter(active=True)
        .values("transposition_key")
        .annotate(label=Min("transposition"))
        .order_by("transposition_key")
        .values_list("transposition_key", "label")
    )


class LibraryFilters(forms.Form):
    q = forms.CharField(label=_("Titel oder Alias, Personen und Metadaten"), max_length=200, required=False)
    sort = forms.ChoiceField(
        label=_("Sortierung"),
        required=False,
        choices=[
            ("", _("Titel aufsteigend")),
            ("title_desc", _("Titel absteigend")),
            ("composer", _("Komponist/in")),
            ("duration_asc", _("Kürzeste Spieldauer")),
            ("duration_desc", _("Längste Spieldauer")),
        ],
    )
    category = BoundedMultipleChoice(label=_("Kategorien"), queryset=Classification.objects.none(), required=False)
    genre = BoundedMultipleChoice(label=_("Genres"), queryset=Classification.objects.none(), required=False)
    tag = BoundedMultipleChoice(label=_("Schlagwörter"), queryset=Classification.objects.none(), required=False)
    all_tags = forms.BooleanField(label=_("Alle gewählten Schlagwörter erforderlich"), required=False)
    duration_min = DurationField(label=_("Spieldauer ab (MM:SS)"), required=False)
    duration_max = DurationField(label=_("Spieldauer bis (MM:SS)"), required=False)
    duration_unknown = forms.BooleanField(
        label=_("Unbekannte Spieldauer einschließen"),
        required=False,
        help_text=_("Ohne Grenzen werden nur unbekannte Dauern gezeigt."),
    )
    publisher = forms.CharField(label=_("Verlag enthält"), max_length=160, required=False)
    year_min = forms.IntegerField(label=_("Erscheinungsjahr ab"), min_value=0, max_value=32767, required=False)
    year_max = forms.IntegerField(label=_("Erscheinungsjahr bis"), min_value=0, max_value=32767, required=False)
    year_unknown = forms.BooleanField(
        label=_("Unbekanntes Erscheinungsjahr einschließen"),
        required=False,
        help_text=_("Ohne Grenzen werden nur unbekannte Jahre gezeigt."),
    )
    arrangement = BoundedMultipleChoice(label=_("Arrangements"), queryset=Arrangement.objects.none(), required=False)
    instrument = BoundedMultipleChoice(
        label=_("Instrumentenvarianten"), queryset=InstrumentVariant.objects.none(), required=False
    )
    part = BoundedMultipleChoice(label=_("Stimmen"), queryset=Part.objects.none(), required=False)
    clef = forms.MultipleChoiceField(
        label=_("Notation / Schlüssel"), choices=InstrumentVariant.Clef.choices, required=False
    )
    transposition = forms.MultipleChoiceField(
        label=_("Stimmung / Transposition"), choices=_transpositions, required=False
    )
    review = forms.MultipleChoiceField(label=_("Archivmaterial"), choices=REVIEW_CHOICES, required=False)
    completeness = forms.MultipleChoiceField(
        label=_("Vollständigkeit laut Archivstatus"), choices=COMPLETENESS_CHOICES, required=False
    )
    document = forms.MultipleChoiceField(
        label=_("Dokumentart"),
        required=False,
        choices=[
            ("CLEAN", _("Archivkopie")),
            ("PROCESSED", _("Bearbeitete Fassung")),
        ],
    )
    folder = BoundedMultipleChoice(label=_("RAW-Quellordner"), queryset=SourceFolder.objects.none(), required=False)
    collection = BoundedMultipleChoice(label=_("Sammlungen"), queryset=Collection.objects.none(), required=False)
    relationship = forms.MultipleChoiceField(
        label=_("Werkbeziehung"), choices=WorkRelationship.Kind.choices, required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.data.get("transposition"):
            self.fields["transposition"].choices = _transpositions()
        for field in ("category", "genre", "tag"):
            self.fields[field].queryset = Classification.objects.filter(kind=field.upper()).order_by("name_key", "pk")
            self.fields[field].widget.attrs["data-option-search"] = _("Auswahl durchsuchen")
        self.fields["arrangement"].queryset = (
            Arrangement.objects.filter(active=True, work__active=True)
            .select_related("work")
            .order_by("work__title_key", "arranger_key", "edition_key", "pk")
        )
        self.fields["instrument"].queryset = InstrumentVariant.objects.filter(active=True).order_by(
            "name_key", "transposition_key", "clef", "pk"
        )
        self.fields["part"].queryset = (
            Part.objects.filter(active=True, instrument__active=True)
            .select_related("instrument")
            .order_by("instrument__name_key", "code_key", "pk")
        )
        self.fields["folder"].queryset = SourceFolder.objects.order_by("relative_path", "pk")
        self.fields["folder"].label_from_instance = lambda folder: folder.relative_path or _("RAW-Wurzel")
        self.fields["collection"].queryset = Collection.objects.filter(active=True).order_by("title_key", "pk")
        self.fields["collection"].label_from_instance = lambda collection: collection.title

    def clean(self):
        values = super().clean()
        for prefix in ("duration", "year"):
            lower, upper = values.get(prefix + "_min"), values.get(prefix + "_max")
            if lower is not None and upper is not None and lower > upper:
                self.add_error(prefix + "_max", _("Die Obergrenze muss mindestens der Untergrenze entsprechen."))
        if (
            values.get("instrument")
            and values.get("part")
            and not ({part.instrument_id for part in values["part"]} & {item.pk for item in values["instrument"]})
        ):
            raise forms.ValidationError(_("Keine ausgewählte Stimme gehört zu den gewählten Instrumentenvarianten."))
        return values


LIBRARY_COLUMNS = [
    ("duration", _("Spieldauer")),
    ("completeness", _("Vollständigkeit laut Archivstatus")),
    ("material", _("Archivmaterial")),
]


class LibraryVisibilityForm(forms.Form):
    visible = forms.MultipleChoiceField(
        label=_("Sichtbare Filter"), required=False, widget=forms.CheckboxSelectMultiple
    )
    columns = forms.MultipleChoiceField(
        label=_("Sichtbare Tabellenspalten"),
        choices=LIBRARY_COLUMNS,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    columns_present = forms.BooleanField(required=False, widget=forms.HiddenInput)
    state = forms.CharField(max_length=16384, required=False, widget=forms.HiddenInput)
    action = forms.ChoiceField(choices=[("save", "save"), ("reset", "reset")], widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["visible"].choices = [
            (key, FACET_LABELS.get(key, LibraryFilters.base_fields[fields[0]].label)) for key, fields in FACETS.items()
        ]


def library_query(data, *, include_selection=False):
    allowed = {*LibraryFilters.base_fields, "page", "all_filters"}
    result = QueryDict(mutable=True)
    for key, values in data.lists():
        if key in allowed:
            result.setlist(key, [value for value in values if value])
    if include_selection and (selected := data.get("selected")):
        with suppress(ValueError):
            result["selected"] = str(UUID(selected))
    return result
