"""Bounded explicit German numbered import choices, never filename inference."""

from uuid import UUID

from django import forms
from django.utils.translation import gettext_lazy as _

from core.numbered_folder_decisions import MAX_SLOTS


class CaptureForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    scan = forms.UUIDField(label=_("Abgeschlossener Indexlauf"))


class ConfirmationForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    token = forms.UUIDField(widget=forms.HiddenInput)
    decision_digest = forms.RegexField(r"^[0-9a-f]{64}$", max_length=64, widget=forms.HiddenInput)
    acknowledge = forms.BooleanField(label=_("Die gemeinsame Stückliste verbindlich übernehmen (keine PDF-Freigabe)."))


class DecisionForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    mode = forms.ChoiceField(
        label=_("Gemeinsame Nummerierung"),
        choices=[
            ("PRESERVE", _("Nummern beibehalten; Lücken ausdrücklich reservieren")),
            ("RENUMBER", _("Gemeinsam neu nummerieren")),
        ],
    )
    renumber_ack = forms.BooleanField(required=False, label=_("Gemeinsame Neunummerierung ausdrücklich geprüft."))
    choices_text = forms.CharField(
        max_length=50_000,
        widget=forms.Textarea,
        label=_("Explizite gemeinsame Entscheidungen"),
        help_text=_(
            "Eine Zeile je Nummer: Nummer=Arrangement-UUID oder Nummer=RESERVE. Keine automatische Zuordnung. "
            "Beim Beibehalten jede globale Lücke ausdrücklich als RESERVE erfassen."
        ),
    )
    conflicts_text = forms.CharField(
        required=False,
        max_length=5000,
        label=_("Geprüfte Konfliktnummern"),
        help_text=_("Alle angezeigten Konfliktnummern, durch Leerzeichen getrennt."),
    )
    excluded_text = forms.CharField(
        required=False,
        max_length=370_000,
        widget=forms.Textarea,
        label=_("Ausgeschlossene Inventareinträge ausdrücklich bestätigen"),
        help_text=_("Alle unten genannten ausgeschlossenen Eintrags-UUIDs, durch Leerzeichen getrennt."),
    )

    def __init__(self, *args, planner, excluded, **kwargs):
        super().__init__(*args, **kwargs)
        self.observed = {position.number for position in planner.positions}
        if not self.observed or max(self.observed) > MAX_SLOTS:
            raise forms.ValidationError(_("Keine begrenzte gemeinsame Stückliste ableitbar."))
        self.conflicts = {position.number for position in planner.positions if position.conflict}
        self.excluded_choices = excluded
        self.excluded_ids = {identifier for identifier, _path in excluded}

    def clean(self):
        data = super().clean()
        decisions = {}
        try:
            for line in data.get("choices_text", "").splitlines():
                number_text, choice = line.strip().split("=")
                number = int(number_text)
                if not 1 <= number <= MAX_SLOTS or number in decisions:
                    raise ValueError()
                decisions[number] = None if choice.strip() == "RESERVE" else str(UUID(choice.strip()))
            conflicts = [int(value) for value in data.get("conflicts_text", "").split()]
            excluded = [str(UUID(value)) for value in data.get("excluded_text", "").split()]
            if len(conflicts) != len(set(conflicts)) or set(conflicts) != self.conflicts:
                raise ValueError()
            if len(excluded) != len(set(excluded)) or set(excluded) != self.excluded_ids:
                raise ValueError()
        except (ValueError, TypeError):
            raise forms.ValidationError(
                _("Entscheidungen und Bestätigungen müssen die angezeigten Nummern und Ausschlüsse genau abdecken.")
            ) from None
        data["decisions"] = decisions
        data["conflict_acks"] = set(conflicts)
        data["excluded"] = set(excluded)
        return data
