"""Functional grouped preparation; explicit existing export routes remain authoritative."""

from urllib.parse import urlencode

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.catalog.models import InstrumentVariant
from apps.projects import models as m
from apps.projects.export_productivity import prepare_group
from apps.projects.output_productivity import output_advice


class GroupPreparationForm(forms.Form):
    instruments = forms.ModelMultipleChoiceField(
        queryset=InstrumentVariant.objects.none(),
        required=False,
        label=_("Instrumentgruppen (gespeicherte Standardstimme)"),
    )
    roles = forms.ModelMultipleChoiceField(
        queryset=m.ProjectRole.objects.none(), required=False, label=_("Ensemble-Rollen")
    )
    participants = forms.ModelMultipleChoiceField(
        queryset=m.ProjectParticipant.objects.none(), required=False, label=_("Instrumentalteilnehmende")
    )
    conductors = forms.ModelMultipleChoiceField(
        queryset=m.ProjectConductor.objects.none(), required=False, label=_("Musikalische Leitung")
    )

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instruments"].queryset = (
            InstrumentVariant.objects.filter(
                parts__project_defaults__project=project, parts__project_defaults__active=True
            )
            .distinct()
            .order_by("pk")
        )
        self.fields["roles"].queryset = project.roles.filter(active=True).order_by("label", "pk")
        self.fields["participants"].queryset = project.participants.filter(active=True).order_by("display_name", "pk")
        self.fields["conductors"].queryset = project.conductors.filter(active=True).order_by("display_name", "pk")
        for name in ("participants", "conductors"):
            self.fields[name].label_from_instance = lambda person: person.display_name

    def selected_participant_ids(self, project):
        """Union explicit recipients and saved project groups, never live member defaults."""
        from django.db.models import Q

        selection = Q(pk__in=self.cleaned_data["participants"])
        selection |= Q(default_part__instrument__in=self.cleaned_data["instruments"])
        selection |= Q(role__in=self.cleaned_data["roles"])
        return project.participants.filter(active=True).filter(selection).order_by("pk").values_list("pk", flat=True)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def group_preparation(request, project_id):
    project = get_object_or_404(m.Project, pk=project_id, status="ACTIVE")
    form = GroupPreparationForm(request.POST if request.method == "POST" else None, project=project)
    preparation, status = None, 200
    if request.method == "POST":
        if form.is_valid():
            try:
                preparation = prepare_group(
                    project.pk,
                    participant_ids=form.selected_participant_ids(project),
                    conductor_ids=form.cleaned_data["conductors"].values_list("pk", flat=True),
                )
            except (ValidationError, OSError, ValueError) as error:
                form.add_error(None, str(error))
                status = 409
        else:
            status = 400
    preflight_url, history_url = None, None
    if preparation:
        people = [row["recipient"]["id"] for row in preparation["recipients"] if row["kind"] == "PARTICIPANT"]
        if people:
            preflight_url = (
                reverse("project_preflight", args=[project.pk]) + "?" + urlencode({"participants": people}, doseq=True)
            )
            history_url = (
                reverse("export_library")
                + "?"
                + urlencode({"project": str(project.pk), "participants": people, "kind": "FULL"}, doseq=True)
            )
    return render(
        request,
        "projects/group_preparation.html",
        {
            "project": project,
            "form": form,
            "preparation": preparation,
            "preflight_url": preflight_url,
            "history_url": history_url,
        },
        status=status,
    )


@never_cache
@login_required
@require_http_methods(["GET"])
def outputs(request, project_id):
    project = get_object_or_404(m.Project, pk=project_id)
    try:
        advice = output_advice(project.pk)
    except ValidationError as error:
        return render(request, "projects/output_advice.html", {"project": project, "error": str(error)}, status=409)
    return render(request, "projects/output_advice.html", {"project": project, "advice": advice})
