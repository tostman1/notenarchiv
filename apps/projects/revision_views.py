"""Read-only comparison of explicitly captured project revisions."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.projects import models as m
from apps.projects.revision_comparison import compare_revisions

CHANGE_LABELS = {
    "ADDED": _("Hinzugefügt"),
    "REMOVED": _("Entfernt"),
    "CHANGED": _("Geändert"),
    "REPLACED": _("Ersetzt"),
    "REORDERED": _("Umgeordnet"),
}
MODEL_LABELS = {
    "ProjectPosition": _("Gemeinsame Stückliste"),
    "ProjectParticipant": _("Instrumentalteilnehmende"),
    "ProjectConductor": _("Musikalische Leitung"),
    "ProjectRole": _("Ensemble-Rollen"),
    "EnsembleMapping": _("Ensemble-Zuordnungen"),
    "ConductorScoreChoice": _("Partiturauswahl"),
    "PartOverride": _("Persönliche Zuordnung"),
    "ProjectEditionPreference": _("Projektweite Ausgabepräferenz"),
    "PositionEditionPreference": _("Ausgabepräferenz der Position"),
    "ReplacementRule": _("Ersatzregel"),
    "ParticipantAssignment": _("Wirksame Stimmenzuordnung"),
}


class ComparisonForm(forms.Form):
    before = forms.IntegerField(min_value=1, label=_("Ausgangsrevision"))
    after = forms.IntegerField(min_value=1, label=_("Vergleichsrevision"))


@never_cache
@login_required
@require_GET
def comparison(request, project_id):
    project = get_object_or_404(m.Project, pk=project_id)
    form = ComparisonForm(request.GET or None)
    difference, status = None, 200
    if form.is_bound:
        if form.is_valid():
            try:
                difference = compare_revisions(project.pk, form.cleaned_data["before"], form.cleaned_data["after"])
            except ValidationError:
                form.add_error(None, _("Diese Revisionen sind nicht vergleichbar. Gespeicherte Prüfstände auswählen."))
                status = 409
        else:
            status = 400
    people = {str(key): name for key, name in project.participants.values_list("pk", "display_name")}
    conductors = {str(key): name for key, name in project.conductors.values_list("pk", "display_name")}
    affected_people = []
    affected_conductors = []
    if difference:
        affected_people = [(key, people.get(key, key)) for key in difference.affected_participant_ids]
        affected_conductors = [(key, conductors.get(key, key)) for key in difference.affected_conductor_ids]
    return render(
        request,
        "projects/revision_comparison.html",
        {
            "project": project,
            "form": form,
            "difference": difference,
            "history": project.history.order_by("-revision")[:100],
            "affected_people": affected_people,
            "affected_conductors": affected_conductors,
            "changes": [
                {
                    "label": CHANGE_LABELS.get(change.kind, _("Geändert")),
                    "model_label": MODEL_LABELS.get(change.model, _("Projektkonfiguration")),
                    "change": change,
                }
                for change in difference.row_changes
            ]
            if difference
            else [],
        },
        status=status,
    )
