"""German typed master-data forms; assignments always select real references."""

import re

from django import forms
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.catalog import models
from apps.catalog.duration import minutes_seconds


class DurationField(forms.Field):
    widget = forms.TextInput(attrs={"placeholder": "MM:SS", "maxlength": 11})

    def prepare_value(self, value):
        return minutes_seconds(value) if isinstance(value, int) else value

    def to_python(self, value):
        if not value:
            return None
        match = re.fullmatch(r"([0-9]{1,8}):([0-5][0-9])", value.strip())
        if match:
            minutes, seconds = map(int, match.groups())
            duration = minutes * 60 + seconds
            if duration <= 2_147_483_647:
                return duration
        raise forms.ValidationError(_("Geben Sie die Dauer als MM:SS ein, etwa 02:30 oder 125:00."))


class RecordForm(forms.ModelForm):
    expected_revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["expected_revision"].initial = 0 if self.instance._state.adding else self.instance.revision
        for name, field in self.fields.items():
            if isinstance(field, forms.ModelChoiceField):
                choices = field.queryset
                if choices.model is models.Part:
                    choices = choices.select_related("instrument").order_by(
                        "instrument__name_key", "instrument__transposition_key", "instrument__clef", "code_key", "pk"
                    )
                elif choices.model is models.Arrangement:
                    choices = choices.select_related("work").order_by(
                        "work__title_key", "arranger_key", "edition_key", "pk"
                    )
                else:
                    keys = list(getattr(choices.model, "normalized_fields", {}))
                    choices = choices.order_by(*(keys[:1] + ["pk"]))
                if hasattr(choices.model, "active"):
                    available = Q(active=True)
                    if choices.model is models.Part:
                        available &= Q(instrument__active=True)
                    current = getattr(self.instance, name + "_id", None)
                    if current and not self.instance._state.adding:
                        available |= Q(pk=current)
                    choices = choices.filter(available)
                field.queryset = choices
                field.empty_label = _("Bitte wählen")


class WorkForm(RecordForm):
    duration_seconds = DurationField(label=_("Spieldauer"), required=False, help_text=_("Leer bedeutet unbekannt."))

    class Meta:
        model = models.Work
        fields = ["title", "composer", "duration_seconds", "active"]


class ArrangementForm(RecordForm):
    reference_recording = forms.URLField(
        label=_("Adresse einer Referenzaufnahme"), required=False, assume_scheme="https"
    )
    duration_seconds = DurationField(
        label=_("Eigene Spieldauer"), required=False, help_text=_("Leer übernimmt die Spieldauer des Werks.")
    )

    class Meta:
        model = models.Arrangement
        fields = [
            "work",
            "arranger",
            "edition",
            "duration_seconds",
            "duration_unknown",
            "publisher",
            "publication_year",
            "difficulty",
            "identifier",
            "reference_recording",
            "notes",
            "expectations_defined",
            "active",
        ]

    def clean(self):
        values = super().clean()
        if values.get("duration_unknown") and values.get("duration_seconds") is not None:
            self.add_error("duration_seconds", _("Lassen Sie die Dauer leer, wenn sie ausdrücklich unbekannt ist."))
        return values


class ClassificationForm(RecordForm):
    class Meta:
        model = models.Classification
        fields = ["kind", "name"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].disabled = not self.instance._state.adding


class BoundedMultipleChoice(forms.ModelMultipleChoiceField):
    def __init__(self, *args, limit=25, **kwargs):
        super().__init__(*args, **kwargs)
        self.limit = limit

    def clean(self, value):
        if value and len(value) > self.limit:
            raise forms.ValidationError(_("Wählen Sie höchstens %(limit)d Einträge."), params={"limit": self.limit})
        return super().clean(value)


class ClassificationBatchForm(forms.Form):
    works = BoundedMultipleChoice(label=_("Werke"), queryset=models.Work.objects.none(), limit=100)
    classifications = BoundedMultipleChoice(
        label=_("Klassifikationen"),
        queryset=models.Classification.objects.none(),
        widget=forms.SelectMultiple(attrs={"data-option-search": _("Klassifikationen durchsuchen")}),
    )
    operation = forms.ChoiceField(label=_("Aktion"), choices=[("add", _("Zuordnen")), ("remove", _("Entfernen"))])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["works"].queryset = models.Work.objects.filter(active=True).order_by("title_key", "pk")
        self.fields["classifications"].queryset = models.Classification.objects.order_by("kind", "name_key", "pk")


class InstrumentForm(RecordForm):
    class Meta:
        model = models.InstrumentVariant
        fields = ["name", "family", "transposition", "clef", "active"]


class PartForm(RecordForm):
    class Meta:
        model = models.Part
        fields = ["instrument", "code", "label", "active"]


class WorkAliasForm(RecordForm):
    class Meta:
        model = models.WorkAlias
        fields = ["work", "alias", "active"]


class InstrumentAliasForm(RecordForm):
    class Meta:
        model = models.InstrumentAlias
        fields = ["alias", "instrument", "part", "active"]


class ExpectedPartForm(RecordForm):
    class Meta:
        model = models.ExpectedPart
        fields = ["arrangement", "part", "required"]


class TemplateForm(RecordForm):
    class Meta:
        model = models.InstrumentationTemplate
        fields = ["name", "active"]


class TemplatePartForm(RecordForm):
    class Meta:
        model = models.TemplatePart
        fields = ["template", "part", "required"]


class TemplateApplyForm(forms.Form):
    template = forms.ModelChoiceField(
        label=_("Besetzungsvorlage"), queryset=models.InstrumentationTemplate.objects.none()
    )
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    replace = forms.BooleanField(label=_("Bestehende Erwartungsliste ausdrücklich ersetzen"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["template"].queryset = models.InstrumentationTemplate.objects.filter(active=True).order_by(
            "name_key", "id"
        )


class DeleteForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    confirm = forms.BooleanField(label=_("Unbenutzten Datensatz endgültig löschen"))


class SearchForm(forms.Form):
    q = forms.CharField(label=_("Suchen"), max_length=200, required=False)
    active = forms.ChoiceField(
        label=_("Status"),
        choices=[("1", _("Aktive")), ("0", _("Inaktive")), ("all", _("Alle"))],
        required=False,
        initial="1",
    )
