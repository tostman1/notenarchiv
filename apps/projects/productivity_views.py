"""Functional grouped preparation; explicit existing export routes remain authoritative."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.projects import models as m
from apps.projects.export_productivity import prepare_group
from apps.projects.output_productivity import output_advice


class GroupPreparationForm(forms.Form):
    participants = forms.ModelMultipleChoiceField(
        queryset=m.ProjectParticipant.objects.none(), required=False, label=_("Instrumentalteilnehmende")
    )
    conductors = forms.ModelMultipleChoiceField(
        queryset=m.ProjectConductor.objects.none(), required=False, label=_("Musikalische Leitung")
    )

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participants"].queryset = project.participants.filter(active=True).order_by("display_name", "pk")
        self.fields["conductors"].queryset = project.conductors.filter(active=True).order_by("display_name", "pk")
        for name in ("participants", "conductors"):
            self.fields[name].label_from_instance = lambda person: person.display_name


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
                    participant_ids=form.cleaned_data["participants"].values_list("pk", flat=True),
                    conductor_ids=form.cleaned_data["conductors"].values_list("pk", flat=True),
                )
            except (ValidationError, OSError, ValueError) as error:
                form.add_error(None, str(error))
                status = 409
        else:
            status = 400
    return render(
        request,
        "projects/group_preparation.html",
        {"project": project, "form": form, "preparation": preparation},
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
