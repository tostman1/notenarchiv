"""German review forms bound to a file version, proposal and optimistic revision."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Arrangement, InstrumentVariant, Part


class ProposalDismissalForm(forms.Form):
    fingerprint = forms.RegexField(r"\Adismissal1-[0-9a-f]{64}\Z", widget=forms.HiddenInput)
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)
    explicit = forms.BooleanField(
        label=_(
            "Alle aktuellen automatischen Gruppen- und Regionsvorschläge ausdrücklich verwerfen. "
            "Originalseiten, gespeicherte Inhalte und Freigaben bleiben unverändert."
        ),
        initial=False,
    )


class RegionProposalForm(forms.Form):
    fingerprint = forms.RegexField(r"\Aregion1-[0-9a-f]{64}\Z", widget=forms.HiddenInput)
    page = forms.IntegerField(min_value=1, max_value=500, widget=forms.HiddenInput)
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)
    explicit = forms.BooleanField(
        label=_(
            "Ich habe alle vorgeschlagenen Grenzen auf dieser Quellseite visuell geprüft. "
            "Nur unbestätigte geometrische Regionen anlegen; keine musikalische Reihenfolge oder Freigabe."
        ),
        initial=False,
    )


class RegionSplitForm(forms.Form):
    # These controls share the OCR/region form. Only the split action validates
    # them server-side; browser-required attributes would block unrelated actions.
    use_required_attribute = False

    split_axis = forms.ChoiceField(
        label=_("Teilungsrichtung"),
        choices=(("horizontal", _("Horizontal: oben / unten")), ("vertical", _("Vertikal: links / rechts"))),
    )
    split_percent = forms.FloatField(
        label=_("Teilungsposition innerhalb des ausgewählten Bereichs (%)"),
        min_value=0.01,
        max_value=99.99,
        initial=50,
    )
    split_acknowledged = forms.BooleanField(
        label=_("Zwei neue Bereiche anlegen; bestehende Bereiche und musikalische Zuordnungen bleiben unverändert."),
    )


class RegionMergeForm(forms.Form):
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)
    first_region = forms.UUIDField(label=_("Erste Regionsversion"))
    second_region = forms.UUIDField(label=_("Zweite Regionsversion"))
    merge_acknowledged = forms.BooleanField(
        label=_("Eine neue Region anlegen; beide bisherigen Regionen und Freigaben bleiben erhalten.")
    )

    def clean(self):
        values = super().clean()
        if values.get("first_region") and values.get("first_region") == values.get("second_region"):
            raise forms.ValidationError(_("Zwei unterschiedliche Regionsversionen auswählen."))
        return values


class VersionForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version = forms.UUIDField(widget=forms.HiddenInput)
    sha256 = forms.RegexField(r"\A[0-9a-f]{64}\Z", widget=forms.HiddenInput)
    proposal = forms.UUIDField(required=False, widget=forms.HiddenInput)


class CorrectionForm(VersionForm):
    arrangement = forms.ModelChoiceField(label=_("Arrangement / Ausgabe"), queryset=Arrangement.objects.none())
    instruments = forms.ModelMultipleChoiceField(
        label=_("Instrumentenvarianten (Mehrfachauswahl)"),
        queryset=InstrumentVariant.objects.none(),
        help_text=_("Stimmung und Notation beachten. Für kombinierte PDFs mehrere Varianten wählen."),
    )
    parts = forms.ModelMultipleChoiceField(
        label=_("Musikalische Stimmen (Mehrfachauswahl)"),
        queryset=Part.objects.none(),
        help_text=_("Alle enthaltenen Stimmen auswählen. Eine kombinierte PDF wird nicht geteilt."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["arrangement"].queryset = (
            Arrangement.objects.filter(active=True, work__active=True)
            .select_related("work")
            .order_by("work__title_key", "arranger_key", "edition_key", "pk")
        )
        self.fields["instruments"].queryset = InstrumentVariant.objects.filter(active=True).order_by(
            "name_key", "transposition_key", "clef", "pk"
        )
        self.fields["parts"].queryset = (
            Part.objects.filter(active=True, instrument__active=True)
            .select_related("instrument")
            .order_by("instrument__name_key", "instrument__transposition_key", "instrument__clef", "code_key")
        )

    def clean(self):
        cleaned = super().clean()
        if "instruments" in cleaned and "parts" in cleaned:
            selected = {instrument.pk for instrument in cleaned["instruments"]}
            actual = {part.instrument_id for part in cleaned["parts"]}
            if selected != actual:
                raise forms.ValidationError(
                    _("Die gewählten Stimmen müssen genau zu den gewählten Instrumentenvarianten gehören.")
                )
        return cleaned


class RegionRevisionForm(forms.Form):
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)
    region_id = forms.UUIDField(required=False, widget=forms.HiddenInput)
    expected_region_number = forms.IntegerField(min_value=0, widget=forms.HiddenInput, initial=0)
    region_name = forms.CharField(label=_("Regionsname"), required=False, max_length=80)

    def clean_region_name(self):
        if self.add_prefix("region_name") in self.data:
            return self.cleaned_data["region_name"]
        return None


class ContentEditionCreationForm(forms.Form):
    arrangement = forms.ModelChoiceField(label=_("Arrangement / Ausgabe"), queryset=Arrangement.objects.none())
    part = forms.ModelChoiceField(label=_("Musikalische Stimme"), queryset=Part.objects.none(), required=False)
    score_role = forms.TypedChoiceField(
        label=_("Art des Notenmaterials (Stimme oder Notentext, nicht beides)"),
        choices=[],
        required=False,
    )
    notation_completeness = forms.TypedChoiceField(
        label=_("Notenvollständigkeit"),
        choices=[
            ("FULL", _("Vollständige Notation")),
            ("REDUCED", _("Reduzierte Notation")),
            ("UNKNOWN", _("Unbekannt")),
        ],
        initial="UNKNOWN",
        required=False,
    )
    score_pitch = forms.TypedChoiceField(
        label=_("Tonhöhenlage"),
        choices=[
            ("CONCERT", _("Klingende Notation / Konzerttonhöhe")),
            ("TRANSPOSING", _("Transponierende Lage")),
            ("UNKNOWN", _("Unbekannt")),
        ],
        initial="UNKNOWN",
        required=False,
    )
    intended_usage = forms.CharField(label=_("Verwendungszweck"), max_length=120, required=False)
    original_designation = forms.CharField(label=_("Originalbezeichnung (gedruckt)"), max_length=256, required=False)
    movement_coverage = forms.CharField(
        label=_("Sätze / Abschnitte, in dieser Reihenfolge durch Kommas getrennt"),
        max_length=2000,
        required=False,
        help_text=_(
            "Bis zu 100 kurze, nicht leere Bezeichnungen durch Kommas trennen. "
            "Bleibt bei unbekannter Bewegungszuordnung leer."
        ),
    )
    explicit = forms.BooleanField(
        label=(
            "Neue eigenständige Inhaltsausgabe für dieses Arrangement ausdrücklich anlegen. "
            "Nur genau eine Stimme oder genau ein Notentexttyp wird festgelegt; "
            "keine Inhalte, keine Inspektion und keine Freigabe."
        )
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.archive import models as m

        self.fields["arrangement"].queryset = (
            Arrangement.objects.filter(active=True, work__active=True)
            .select_related("work")
            .order_by("work__title_key", "arranger_key", "edition_key", "pk")
        )
        self.fields["part"].queryset = (
            Part.objects.filter(active=True, instrument__active=True)
            .select_related("instrument")
            .order_by("instrument__name_key", "instrument__transposition_key", "instrument__clef", "code_key")
        )
        self.fields["part"].empty_label = _("Keine Stimme: Notentext / Dirigat anlegen")
        self.fields["score_role"].choices = [("", _("—"))] + [
            (value, label) for value, label in m.ContentEdition.ScoreRole.choices
        ]
        self.fields["score_role"].empty_label = None

    def clean(self):
        cleaned = super().clean()
        part = cleaned.get("part")
        role = cleaned.get("score_role")
        if part and role:
            raise forms.ValidationError(_("Genau eine Stimme oder genau ein Notentexttyp auswählen, nicht beides."))
        if not part and not role:
            raise forms.ValidationError(
                _("Entweder eine spielbare Stimme oder ausdrücklich ein Notentexttyp auswählen.")
            )
        if role:
            if cleaned.get("notation_completeness") not in ("FULL", "REDUCED", "UNKNOWN"):
                raise forms.ValidationError(_("Notenvollständigkeit ausdrücklich auswählen."))
            if cleaned.get("score_pitch") not in ("CONCERT", "TRANSPOSING", "UNKNOWN"):
                raise forms.ValidationError(_("Tonhöhenlage ausdrücklich auswählen."))
            movements = []
            raw = (cleaned.get("movement_coverage") or "").strip()
            if raw:
                movements = [item.strip() for item in raw.split(",")]
                if not 1 <= len(movements) <= 100 or any(not item or len(item) > 256 for item in movements):
                    raise forms.ValidationError(
                        _("Bis zu 100 kurze, nicht leere Bewegungsbezeichnungen durch Kommas trennen.")
                    )
            cleaned["movement_coverage"] = movements
        else:
            if (
                (cleaned.get("notation_completeness") or "UNKNOWN") != "UNKNOWN"
                or (cleaned.get("score_pitch") or "UNKNOWN") != "UNKNOWN"
                or (cleaned.get("intended_usage") or "").strip()
                or (cleaned.get("original_designation") or "").strip()
                or (cleaned.get("movement_coverage") or "").strip()
            ):
                raise forms.ValidationError(
                    _("Spielbare Stimmen erhalten keine Notentext-Metadaten; diese Felder bleiben leer.")
                )
            cleaned["movement_coverage"] = []
        return cleaned


class RegionContentForm(forms.Form):
    edition = forms.ModelChoiceField(label=_("Musikalische Inhaltsausgabe"), queryset=Arrangement.objects.none())
    expected_edition_number = forms.IntegerField(
        label=_("Aktuelle Vorschlagsrevision (0 bei neuer Ausgabe)"), min_value=0, initial=0
    )
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.db.models import Max, Q

        from apps.archive import models as m

        self.fields["edition"].queryset = (
            m.ContentEdition.objects.filter(
                arrangement__active=True,
                arrangement__work__active=True,
            )
            .filter(Q(part=None) | Q(part__active=True, part__instrument__active=True))
            .select_related("arrangement__work", "part__instrument")
            .annotate(current_number=Max("revisions__number"))
            .order_by("arrangement__work__title_key", "pk")
        )
        self.fields["edition"].label_from_instance = lambda edition: (
            f"{edition.arrangement} / {edition.part if edition.part_id else edition.get_score_role_display()} "
            f"(Revision {edition.current_number or 0})"
        )


class GroupContentForm(RegionContentForm):
    fingerprint = forms.RegexField(r"\Awp56g1-[0-9a-f]{64}\Z", widget=forms.HiddenInput)
    explicit = forms.BooleanField(
        label=_(
            "Alle angezeigten Gruppenseiten unverändert als unbestätigten Vorschlag für die gewählte Ausgabe speichern"
        )
    )


class MixedContentForm(RegionContentForm):
    def clean(self):
        from uuid import UUID

        values = super().clean()
        selections = self.data.getlist("selection")
        orientations = self.data.getlist("mixed_orientation")
        if not 1 <= len(selections) <= 16 or len(orientations) != len(selections):
            raise forms.ValidationError(_("Eine bis 16 explizite Inhaltspositionen auswählen."))
        occurrences = []
        for selection, orientation in zip(selections, orientations, strict=True):
            if not selection:
                continue
            if orientation not in ("0", "90", "180", "270") or len(selection) > 43:
                raise forms.ValidationError(_("Ungültige Inhaltsposition oder Drehung."))
            kind, separator, identifier = selection.partition(":")
            if separator and kind == "page" and identifier.isascii() and identifier.isdigit() and len(identifier) <= 3:
                page = int(identifier)
                if not 1 <= page <= 500:
                    raise forms.ValidationError(_("Originalseite muss zwischen 1 und 500 liegen."))
                item = {"page": page - 1}
            elif separator and kind == "region":
                try:
                    item = {"region": UUID(identifier)}
                except ValueError as exc:
                    raise forms.ValidationError(_("Ungültige Regionsversion.")) from exc
            else:
                raise forms.ValidationError(_("Originalseite oder Regionsversion ausdrücklich auswählen."))
            occurrences.append({**item, "orientation": int(orientation)})
        if not occurrences:
            raise forms.ValidationError(_("Mindestens eine Inhaltsposition auswählen."))
        values["occurrences"] = occurrences
        return values


class WholePageContentForm(RegionContentForm):
    page_numbers = forms.CharField(
        label=_("Originalseiten in gewünschter Reihenfolge"),
        max_length=2000,
        help_text=_(
            "Seiten oder aufsteigende Bereiche durch Kommas trennen, z. B. 1-25,27,27. Wiederholungen bleiben erhalten."
        ),
    )
    orientation = forms.TypedChoiceField(
        label=_("Drehung aller ausgewählten Seiten im Uhrzeigersinn"),
        choices=[(str(value), f"{value}°") for value in (0, 90, 180, 270)],
        coerce=int,
        initial=0,
    )

    def clean_page_numbers(self):
        tokens = self.cleaned_data["page_numbers"].split(",")
        if not 1 <= len(tokens) <= 500:
            raise forms.ValidationError(_("Eine bis 500 explizite Seitennummern angeben."))
        numbers = []
        for token in tokens:
            endpoints = [value.strip() for value in token.strip().split("-")]
            if len(endpoints) not in (1, 2) or any(
                not value.isascii() or not value.isdigit() or len(value) > 3 for value in endpoints
            ):
                raise forms.ValidationError(_("Explizite Seiten oder aufsteigende Seitenbereiche angeben."))
            start, end = int(endpoints[0]), int(endpoints[-1])
            if not 1 <= start <= end <= 500 or len(numbers) + end - start + 1 > 500:
                raise forms.ValidationError(_("Eine bis 500 Seiten zwischen 1 und 500 auswählen."))
            numbers.extend(range(start, end + 1))
        return [number - 1 for number in numbers]


class InspectionForm(VersionForm):
    explicit = forms.BooleanField(
        label=_("Ich habe alle Seiten dieser Version visuell geprüft und die gespeicherte Zuordnung kontrolliert")
    )


class ApprovalForm(VersionForm):
    explicit = forms.BooleanField(label=_("Diese von mir visuell geprüfte Zuordnung ausdrücklich freigeben"))


class RejectionForm(VersionForm):
    explicit = forms.BooleanField(
        label=_("Gespeicherten Zuordnungsvorschlag verwerfen (PDF und Historie bleiben erhalten)")
    )


class PageClassificationForm(forms.Form):
    """Explicit manual blank/content state of one exact source page.

    A separate, acknowledged decision. OCR hints are read-only evidence; they
    neither fill this form nor approve or omit anything automatically.
    """

    page = forms.IntegerField(min_value=0, max_value=499, widget=forms.HiddenInput)
    classification = forms.ChoiceField(
        label=_("Manuelle Seitenklassifikation"),
        choices=(
            ("UNKNOWN", _("Unbekannt: keine Aussage, Seite bleibt vollständig enthalten")),
            ("BLANK", _("Leerseite: visuell geprüft und bewusst als leere Seite klassifiziert")),
            ("CONTENT", _("Musikalischer Inhalt: visuell geprüft, Seite enthält Notation")),
        ),
    )
    expected_file_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    source_version_id = forms.UUIDField(widget=forms.HiddenInput)
    explicit = forms.BooleanField(
        label=_(
            "Ich habe die ausgewählte Quellseite dieser Version visuell geprüft. "
            "Die Klassifikation ist eine manuelle Notiz in der Prüfgeschichte; "
            "sie ändert keine Quelle, keine Ausgabe, keine Freigabe und lässt nichts aus."
        ),
        initial=False,
    )


class OcrSelectionForm(forms.Form):
    """Optional localized OCR region as percentages of the displayed page.

    This is evidence collection only; it never approves or reassigns a version.
    """

    page = forms.IntegerField(
        label=_("Seite (1 = erste Seite)"),
        min_value=1,
        max_value=500,
        initial=1,
        help_text=_("Seitennummer der PDF, auf der der markierte Bereich liegt."),
        widget=forms.NumberInput(attrs={"min": "1", "max": "500", "step": "1"}),
    )
    left = forms.FloatField(
        label=_("Linke Kante"),
        min_value=0,
        max_value=100,
        initial=0,
        help_text=_("Linke Kante in % der Seitenbreite (0–100), kleiner als rechte Kante."),
        widget=forms.NumberInput(attrs={"min": "0", "max": "100", "step": "any"}),
    )
    top = forms.FloatField(
        label=_("Obere Kante"),
        min_value=0,
        max_value=100,
        initial=0,
        help_text=_("Obere Kante in % der Seitenhöhe (0–100), kleiner als untere Kante."),
        widget=forms.NumberInput(attrs={"min": "0", "max": "100", "step": "any"}),
    )
    right = forms.FloatField(
        label=_("Rechte Kante"),
        min_value=0,
        max_value=100,
        initial=100,
        help_text=_("Rechte Kante in % der Seitenbreite (0–100), größer als linke Kante."),
        widget=forms.NumberInput(attrs={"min": "0", "max": "100", "step": "any"}),
    )
    bottom = forms.FloatField(
        label=_("Untere Kante"),
        min_value=0,
        max_value=100,
        initial=100,
        help_text=_("Untere Kante in % der Seitenhöhe (0–100), größer als obere Kante."),
        widget=forms.NumberInput(attrs={"min": "0", "max": "100", "step": "any"}),
    )

    def clean(self):
        cleaned = super().clean()
        left, right = cleaned.get("left"), cleaned.get("right")
        top, bottom = cleaned.get("top"), cleaned.get("bottom")
        if left is not None and right is not None and left >= right:
            raise forms.ValidationError(_("Die linke Kante muss kleiner als die rechte Kante sein."))
        if top is not None and bottom is not None and top >= bottom:
            raise forms.ValidationError(_("Die obere Kante muss kleiner als die untere Kante sein."))
        return cleaned
