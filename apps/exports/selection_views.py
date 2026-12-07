"""Authenticated contents/history selection; no project assignment mutations."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.exports.models import GenerationSnapshot
from apps.exports.selection_services import authorize_selection, contents_report, historical_report, selection_token
from apps.projects.models import Project


class HistoricalSelection(forms.Form):
    participants = forms.MultipleChoiceField(label=_("Historische Personen"), widget=forms.CheckboxSelectMultiple)
    positions = forms.MultipleChoiceField(label=_("Historische Positionen"), widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, snapshot, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participants"].choices = [(p["id"], p["name"]) for p in snapshot.payload["participants"]]
        self.fields["positions"].choices = [
            (p["id"], f"{p['order']}. {p['title']}") for p in snapshot.payload["positions"]
        ]


@never_cache
@login_required
@require_GET
def project_runs(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    from django.urls import reverse

    return redirect(reverse("export_library") + "?project=" + str(project.pk))


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def contents(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    context, status = {"project": project, "contents_only": True}, 200
    try:
        report = contents_report(project.pk)
        context.update(report=report, token=selection_token(report, request.user))
        if request.method == "POST":
            run = authorize_selection(report, request.POST.get("token", ""), [], request.user)
            return redirect("generation_detail", run.pk)
    except (ValidationError, OSError) as exc:
        context["error"] = (
            " ".join(exc.messages) if isinstance(exc, ValidationError) else _("Eingaben nicht verfügbar.")
        )
        status = 409
    return render(request, "exports/selection.html", context, status=status)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def historical(request, snapshot_id):
    snapshot = get_object_or_404(GenerationSnapshot, pk=snapshot_id, kind__in=["FULL", "EXCERPT"])
    selection = HistoricalSelection(request.POST if request.method == "POST" else None, snapshot=snapshot)
    context, status = {"source": snapshot, "selection": selection}, 200
    if request.method == "POST" and selection.is_valid():
        try:
            report = historical_report(
                snapshot.pk, selection.cleaned_data["participants"], selection.cleaned_data["positions"]
            )
            people = dict(selection.fields["participants"].choices)
            positions = dict(selection.fields["positions"].choices)
            acknowledgements = []
            for key in report.missing:
                position, person = key.split(":")
                acknowledgements.append((key, positions[position], people[person]))
            context.update(report=report, token=selection_token(report, request.user), missing=acknowledgements)
            if request.POST.get("action") == "authorize":
                run = authorize_selection(
                    report, request.POST.get("token", ""), request.POST.getlist("acknowledgements"), request.user
                )
                return redirect("generation_detail", run.pk)
        except (ValidationError, OSError) as exc:
            context["error"] = (
                " ".join(exc.messages)
                if isinstance(exc, ValidationError)
                else _("Historische Eingaben nicht verfügbar.")
            )
            status = 409
    elif request.method == "POST":
        status = 400
    return render(request, "exports/selection.html", context, status=status)


class ReplacementSelection(forms.Form):
    position = forms.TypedChoiceField(label=_("Stückposition im ursprünglichen Drucksatz"), coerce=int)
    replacement = forms.ChoiceField(label=_("Neuere Druck-PDF derselben Person"))

    def __init__(self, *args, positions, outputs, **kwargs):
        from django.utils.formats import date_format
        from django.utils.timezone import localtime

        super().__init__(*args, **kwargs)
        self.fields["position"].choices = [("", _("Stückposition auswählen"))] + [
            (p.number, f"{p.number}. {p.title}") for p in positions
        ]
        self.fields["replacement"].choices = [("", _("Druck-PDF auswählen"))] + [
            (
                key,
                date_format(localtime(artifact.created_at), "d.m.Y H:i:s")
                + " · "
                + (artifact.run.snapshot.payload.get("print_template", {}).get("name") or _("Standardformat")),
            )
            for key, artifact in outputs.items()
        ]


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def replacement_sheets(request, artifact_id):
    from io import BytesIO

    from django.db.models import Q
    from django.http import FileResponse

    from apps.archive.preview_views import preview_headers
    from apps.exports import reprint
    from apps.exports.generation import verified_complete
    from apps.exports.models import ExportArtifact

    artifact = get_object_or_404(
        ExportArtifact.objects.select_related("run__job", "run__snapshot"),
        Q(participant__isnull=False) | Q(conductor__isnull=False),
        pk=artifact_id,
        variant="PRINT",
        run__snapshot__project__isnull=False,
    )
    if not verified_complete(artifact.run):
        raise Http404
    snapshot = artifact.run.snapshot
    recipient = (
        {"conductor_id": artifact.conductor_id, "participant__isnull": True}
        if artifact.conductor_id
        else {"participant_id": artifact.participant_id, "conductor__isnull": True}
    )
    outputs = {
        str(output.pk): output
        for output in ExportArtifact.objects.select_related("run__job", "run__snapshot")
        .filter(
            variant="PRINT",
            **recipient,
            run__snapshot__project_id=snapshot.project_id,
            run__job__status="SUCCEEDED",
            run__completion__isnull=False,
            created_at__gt=artifact.created_at,
        )
        .order_by("-created_at", "-pk")[:25]
    }
    if artifact.conductor_id:
        from types import SimpleNamespace

        positions = [
            SimpleNamespace(number=row["order"], title=row["title"])
            for row in snapshot.payload["positions"]
            if row["arrangement"] is not None
        ]
    else:
        positions = snapshot.positions.exclude(arrangement__isnull=True).order_by("number")
    form = ReplacementSelection(
        request.POST if request.method == "POST" else None,
        positions=positions,
        outputs=outputs,
    )
    context = {"artifact": artifact, "form": form, "outputs": outputs}
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            candidate = outputs[form.cleaned_data["replacement"]]
            if not verified_complete(candidate.run):
                raise Http404
            try:
                pages = reprint.replacement_for(artifact, candidate, form.cleaned_data["position"])
                data = reprint.extract(candidate, pages)
            except ValidationError as error:
                context["error"] = " ".join(error.messages)
                if getattr(error, "code", None) != "REPLACEMENT_INPUT_UNAVAILABLE":
                    context["candidate"] = candidate
                status = 409
            except (OSError, ValueError):
                raise Http404 from None
            else:
                response = FileResponse(
                    BytesIO(data), as_attachment=True, filename="Einlegeblaetter.pdf", content_type="application/pdf"
                )
                response["Content-Security-Policy"] = "sandbox; default-src 'none'"
                return preview_headers(response)
    return render(request, "exports/replacement.html", context, status=status)
