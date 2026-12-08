"""Typed forms for the optional watched inbox; paths stay RAW-relative."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.archive import inbox_presentation as presentation
from core.paths import relative_path


class _InboxPolicyForm(forms.Form):
    """Editable stability policy shared by create and update; path is separate."""

    enabled = forms.BooleanField(
        label=_("Beobachtung aktivieren"),
        required=False,
        initial=False,
        help_text=_("Ohne Aktivierung wird nichts beobachtet und kein Auftrag eingereiht."),
    )
    stability_seconds = forms.IntegerField(
        label=_("Stabilitätsfenster in Sekunden"),
        min_value=1,
        max_value=2_592_000,
        initial=30,
        help_text=_(
            "Eine Datei muss mindestens so lange unverändert bleiben, bis sie eingereiht wird (mind. 1 Sekunde)."
        ),
    )
    stable_observations = forms.IntegerField(
        label=_("Anzahl gleichbleibender Beobachtungen"),
        min_value=2,
        max_value=10_000,
        initial=3,
        help_text=_("Erst nach mindestens zwei gleichbleibenden Beobachtungen ist eine Datei stabil."),
    )
    request_ocr = forms.BooleanField(
        label=_("Stabile neue und geänderte PDFs anschließend lokal mit OCR analysieren"),
        required=False,
        initial=False,
        help_text=presentation.ocr_message(),
    )

    def clean(self):
        data = super().clean()
        if data.get("request_ocr"):
            from apps.archive import ocr_runtime

            try:
                ocr_runtime.require()
            except ocr_runtime.Unavailable as failure:
                self.add_error("request_ocr", ocr_error_message(failure))
        return data


class CreateWatchForm(_InboxPolicyForm):
    relative_path = forms.CharField(
        label=_("RAW-Unterordner beobachten"),
        max_length=1024,
        required=False,
        strip=False,
        help_text=(
            _(
                "Kanonischer Ordner relativ zur unveränderlichen RAW-Quelle, z. B. Eingang/Marsch. "
                "Leer bedeutet gesamtes RAW-Archiv. Keine absoluten Pfade. Der Ordner wird nur gelesen."
            )
        ),
    )

    def clean_relative_path(self):
        try:
            path = relative_path(self.cleaned_data["relative_path"], allow_root=True)
        except ValueError:
            raise forms.ValidationError(_PATH_MESSAGE) from None
        from apps.archive import models as m

        if m.InboxWatch.objects.filter(relative_path=path).exists():
            raise forms.ValidationError(_PATH_TAKEN_MESSAGE)
        return path


class UpdateWatchForm(_InboxPolicyForm):
    """Policy editor for an existing watch; its configured location is fixed."""

    policy_token = forms.CharField(widget=forms.HiddenInput(), required=False, max_length=2048)

    def __init__(self, *args, instance=None, **kwargs):
        self.instance = instance
        initial = kwargs.pop("initial", {})
        if instance is not None:
            initial.setdefault("enabled", instance.enabled)
            initial.setdefault("stability_seconds", instance.stability_seconds)
            initial.setdefault("stable_observations", instance.stable_observations)
            initial.setdefault("request_ocr", instance.request_ocr)
        super().__init__(*args, initial=initial, **kwargs)


def ocr_error_message(failure):
    from apps.jobs.presentation import ERRORS

    return ERRORS.get(failure.code, _("OCR ist derzeit nicht verfügbar."))


_PATH_MESSAGE = _(
    "Bitte einen gültigen, kanonischen RAW-relativen Ordner ohne absolute Pfade, "
    "Rückwärtsreferenzen (..) oder Pfadumleitungen wählen."
)
_PATH_TAKEN_MESSAGE = _("Dieser Standort ist bereits eingerichtet. Die bestehende Einrichtung bearbeiten.")
