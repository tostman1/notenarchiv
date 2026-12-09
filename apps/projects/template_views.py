"""Small authenticated interfaces for explicit frozen template inheritance."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.projects.models import Project
from apps.projects.template_models import ProjectTemplate
from apps.projects.template_services import freeze, instantiate

GROUP_LABELS = [
    ("layout", _("Layout und Deckblatt")),
    ("positions", _("Gemeinsame Stückliste und Reserven")),
    ("participants", _("Instrumentalteilnehmende und gespeicherte Stimmen")),
    ("conductors", _("Musikalische Leitung")),
    ("ensemble", _("Ensemblerollen und Zuordnungen")),
    ("preferences", _("Notationsauswahl und persönliche Ausnahmen (benötigt alle Zuordnungen)")),
]


class FreezeForm(forms.Form):
    name = forms.CharField(max_length=200, label=_("Vorlagenname"))
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)


class InstantiateForm(forms.Form):
    template = forms.ModelChoiceField(queryset=ProjectTemplate.objects.none(), label=_("Vorlage"))
    name = forms.CharField(max_length=200, label=_("Neuer Projektname"))
    groups = forms.MultipleChoiceField(choices=GROUP_LABELS, widget=forms.CheckboxSelectMultiple, label=_("Übernehmen"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        identifiers = ProjectTemplate.objects.order_by("name", "pk").values("pk")[:500]
        self.fields["template"].queryset = ProjectTemplate.objects.filter(pk__in=identifiers).order_by("name", "pk")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def templates(request, project_id):
    project = get_object_or_404(Project, pk=project_id, status="ACTIVE")
    freezing = request.method == "POST" and request.POST.get("action") == "freeze"
    freeze_form = FreezeForm(
        request.POST if freezing else None, initial={"revision": project.revision}, auto_id="id_freeze_%s"
    )
    creation_form = InstantiateForm(
        request.POST if request.method == "POST" and not freezing else None, auto_id="id_instantiate_%s"
    )
    status = 200
    if request.method == "POST":
        form = freeze_form if freezing else creation_form
        if not form.is_valid():
            status = 400
        else:
            try:
                if freezing:
                    freeze(
                        project.pk,
                        name=form.cleaned_data["name"],
                        actor=request.user,
                        expected_revision=form.cleaned_data["revision"],
                    )
                    return redirect("project_templates", project_id=project.pk)
                created = instantiate(
                    form.cleaned_data["template"].pk,
                    name=form.cleaned_data["name"],
                    groups=form.cleaned_data["groups"],
                    actor=request.user,
                )
                return redirect("project_detail", project_id=created.pk)
            except (ValidationError, ValueError, OSError) as error:
                form.add_error(None, str(error))
                status = 409
    return render(
        request,
        "projects/templates.html",
        {
            "project": project,
            "freeze_form": freeze_form,
            "creation_form": creation_form,
        },
        status=status,
    )
