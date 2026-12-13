"""Small functional conductor interface over the common project list."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive.content_models import ContentEdition
from apps.archive.services import ArchiveConflict
from apps.catalog.models import Arrangement
from apps.exports import conductor_export_services as exports
from apps.members.models import Member
from apps.projects import conductor_services as services
from apps.projects.models import Project, ProjectConductor, ProjectPosition

SCORE_STATUS_LABELS = {
    "AVAILABLE": _("Bestätigte Partitur verfügbar"),
    "AMBIGUOUS": _("Partiturausgabe auswählen"),
    "MISSING": _("Partitur fehlt"),
    "REVALIDATION_REQUIRED": _("Vorkommenswahl erneut prüfen"),
    "RESERVE": _("Reserve"),
    "UNAVAILABLE": _("Gewählte Partitur nicht verfügbar"),
}


class ConductorForm(forms.Form):
    display_name = forms.CharField(label=_("Name der musikalischen Leitung"), max_length=160)
    score_role = forms.ChoiceField(label=_("Gewünschter Partiturtyp"), choices=ContentEdition.ScoreRole.choices)
    revision = forms.IntegerField(widget=forms.HiddenInput)
    member = forms.ModelChoiceField(
        label=_("Bestehendes Mitglied (optional)"), queryset=Member.objects.none(), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member"].queryset = Member.objects.filter(active=True).order_by("name", "pk")


class ScoreChoiceForm(forms.Form):
    conductor = forms.ModelChoiceField(label=_("Musikalische Leitung"), queryset=ProjectConductor.objects.none())
    arrangement = forms.ModelChoiceField(label=_("Bearbeitung"), queryset=Arrangement.objects.none())
    position = forms.ModelChoiceField(
        label=_("Nur dieses Vorkommen (optional)"), queryset=ProjectPosition.objects.none(), required=False
    )
    score_role = forms.ChoiceField(
        label=_("Partiturtyp"),
        choices=[("", _("Gespeicherter Leitungstyp")), *ContentEdition.ScoreRole.choices],
        required=False,
    )
    edition = forms.ModelChoiceField(
        label=_("Explizite Inhaltsausgabe (optional)"), queryset=ContentEdition.objects.none(), required=False
    )
    revision = forms.IntegerField(widget=forms.HiddenInput)

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["conductor"].queryset = project.conductors.filter(active=True)
        self.fields["arrangement"].queryset = Arrangement.objects.filter(
            pk__in=project.positions.filter(active=True).values("arrangement_id"), active=True
        )
        self.fields["position"].queryset = project.positions.filter(active=True, arrangement__isnull=False)
        self.fields["edition"].queryset = ContentEdition.objects.filter(
            part__isnull=True, arrangement__in=self.fields["arrangement"].queryset
        ).order_by("arrangement_id", "score_role", "pk")
        self.fields["edition"].label_from_instance = lambda edition: (
            f"{edition.arrangement} · {edition.get_score_role_display()} · "
            f"{edition.get_notation_completeness_display()} · {edition.pk}"
        )


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def project_scores(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    form = ConductorForm(initial={"revision": project.revision})
    choice_form = ScoreChoiceForm(project=project, initial={"revision": project.revision})
    error, payload, authorization = "", None, None
    retry_conductor, output_variant = None, "READING"
    try:
        if request.method == "GET" and request.GET.get("conductor"):
            conductor = get_object_or_404(ProjectConductor, pk=request.GET["conductor"], project=project, active=True)
            output_variant = request.GET.get("variant", "READING")
            choice_form.initial["conductor"] = conductor.pk
            payload = exports.report(project.pk, conductor.pk)
            authorization = exports.token(payload, request.user)
        if request.method == "POST":
            action = request.POST.get("action")
            if action == "add":
                form = ConductorForm(request.POST)
                if form.is_valid():
                    services.add_conductor(
                        project.pk,
                        actor=request.user,
                        expected_revision=form.cleaned_data["revision"],
                        display_name=form.cleaned_data["display_name"],
                        score_role=form.cleaned_data["score_role"],
                        member_id=form.cleaned_data["member"].pk if form.cleaned_data["member"] else None,
                    )
                    return redirect("project_scores", project_id=project.pk)
            elif action == "clear_occurrence":
                conductor = get_object_or_404(
                    ProjectConductor, pk=request.POST.get("conductor"), project=project, active=True
                )
                services.clear_occurrence_choice(
                    conductor.pk,
                    request.POST.get("position"),
                    actor=request.user,
                    expected_revision=int(request.POST.get("revision", "")),
                )
                return redirect("project_scores", project_id=project.pk)
            elif action == "choose":
                choice_form = ScoreChoiceForm(request.POST, project=project)
                if choice_form.is_valid():
                    values = choice_form.cleaned_data
                    services.choose_score(
                        values["conductor"].pk,
                        values["arrangement"].pk,
                        actor=request.user,
                        expected_revision=values["revision"],
                        position_id=values["position"].pk if values["position"] else None,
                        score_role=values["score_role"],
                        edition_id=values["edition"].pk if values["edition"] else None,
                    )
                    return redirect("project_scores", project_id=project.pk)
            elif action in {"inspect", "authorize"}:
                conductor = ProjectConductor.objects.get(pk=request.POST.get("conductor"), project=project, active=True)
                retry_conductor = conductor.pk
                output_variant = request.POST.get("variant", "READING")
                if action == "authorize":
                    run = exports.authorize(
                        project.pk,
                        conductor.pk,
                        request.POST.get("token"),
                        actor=request.user,
                        acknowledgements=request.POST.getlist("acknowledgements"),
                        output_variant=output_variant,
                    )
                    return redirect("generation_detail", run_id=run.pk)
                payload = exports.report(project.pk, conductor.pk)
                authorization = exports.token(payload, request.user)
    except (ValidationError, ArchiveConflict, ObjectDoesNotExist, ValueError, TypeError, OSError) as exc:
        error = _("Partiturauswahl nicht verwendbar; bitte erneut prüfen: %(reason)s") % {"reason": str(exc)}
    rows = (
        [
            (position, cell, SCORE_STATUS_LABELS[cell["status"]])
            for position, cell in zip(payload["positions"], payload["cells"], strict=True)
        ]
        if payload
        else ()
    )
    return render(
        request,
        "exports/conductor_scores.html",
        {
            "project": project,
            "form": form,
            "choice_form": choice_form,
            "conductors": project.conductors.filter(active=True),
            "payload": payload,
            "score_rows": rows,
            "token": authorization,
            "error": error,
            "retry_conductor": retry_conductor,
            "variant": output_variant if output_variant in {"PRINT", "FORSCORE"} else "READING",
        },
        status=409 if error else 200,
    )
