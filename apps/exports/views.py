"""Authenticated complete-run downloads, verified into private temporary bytes."""

from io import BytesIO
from uuid import UUID

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.archive.preview_views import preview_headers
from apps.exports import print_services, reprint
from apps.exports.generation import verified_complete
from apps.exports.models import ExportArtifact, GenerationRun
from apps.exports.presentation import SCOPE_LABELS, VARIANT_LABELS
from apps.printing.forms import geometry_message
from apps.printing.models import PrintTemplate
from apps.printing.views import diagrams
from core import preview
from core.pdf.layout import LayoutError


@never_cache
@login_required
@require_GET
def detail(request, run_id):
    run = get_object_or_404(GenerationRun.objects.select_related("job", "snapshot"), pk=run_id)
    complete = verified_complete(run)
    variant = run.snapshot.payload.get("output_variant", "READING")
    reading = complete and variant == "READING"
    options = run.snapshot.payload["options"]
    marchbook = options["layout"] == "MARCHBOOK"
    templates = PrintTemplate.objects.all() if reading else ()
    project_return = None
    if run.snapshot.project_id:
        route = "project_scores" if run.snapshot.kind == "CONDUCTOR" else "project_detail"
        project_return = reverse(route, args=[run.snapshot.project_id])
    return render(
        request,
        "exports/detail.html",
        {
            "run": run,
            "variant": variant,
            "scope_label": SCOPE_LABELS[run.snapshot.kind],
            "variant_label": VARIANT_LABELS[variant],
            "project_return": project_return,
            "complete": complete,
            "participants": run.snapshot.payload["participants"],
            "artifacts": list(run.artifacts.all()) if complete else [],
            "job_status": run.job.get_status_display(),
            "library_url": "/exports/"
            + ("?project=" + str(run.snapshot.project_id) if run.snapshot.project_id else "?kind=ARCHIVE_NOTES"),
            "print_token": print_services.token(run.snapshot, request.user) if reading and not marchbook else None,
            "marchbook_token": print_services.token(run.snapshot, request.user, marchbook=True)
            if reading and marchbook
            else None,
            "reprint_token": print_services.token(run.snapshot, request.user, reprint=True)
            if complete
            and variant == "PRINT"
            and (
                run.snapshot.payload.get("print_template")
                or run.snapshot.payload.get("score_print_policy") == "ORIGINAL"
            )
            else None,
            "print_templates": [
                (template, print_services.token(run.snapshot, request.user, template))
                for template in templates
                if not marchbook
                or (template.configuration["page_width"], template.configuration["page_height"])
                == (options["width_mm"], options["height_mm"])
            ],
        },
    )


@never_cache
@login_required
@require_GET
def download(request, artifact_id):
    artifact = get_object_or_404(ExportArtifact.objects.select_related("run__job", "run__snapshot"), pk=artifact_id)
    run = artifact.run
    if request.GET.get("project") and str(run.snapshot.project_id) != request.GET["project"]:
        raise Http404
    if not verified_complete(run):
        raise Http404
    try:
        data = preview.snapshot(
            settings.EXPORT_DIR,
            artifact.relative_path,
            maximum=104_857_600,
            sha256=artifact.sha256,
            size=artifact.byte_size,
        )
    except (OSError, ValueError):
        raise Http404 from None
    filename = (
        "Inhaltsverzeichnis.pdf"
        if run.snapshot.kind == "CONTENTS"
        else "Auszug.pdf"
        if run.snapshot.kind == "EXCERPT"
        else "Lese-PDF.pdf"
    )
    content_type = "application/pdf"
    if artifact.variant == "FORSCORE":
        filename = "Notenarchiv-forScore.zip"
        content_type = "application/zip"
    elif artifact.variant == "PRINT":
        filename = "Druck-PDF.pdf"
    response = FileResponse(BytesIO(data), as_attachment=True, filename=filename, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@require_GET
def forscore_compare(request, artifact_id):
    from core.forscore import compare

    packages = ExportArtifact.objects.filter(variant="FORSCORE").select_related("run__snapshot", "run__job")
    current = get_object_or_404(packages, pk=artifact_id)
    if not verified_complete(current.run):
        raise Http404
    earlier = packages.filter(
        run__snapshot__project_id=current.run.snapshot.project_id,
        run__job__status="SUCCEEDED",
        participant_id=current.participant_id,
        conductor_id=current.conductor_id,
        created_at__lt=current.created_at,
    )
    previous, changes = None, None
    if reference := request.GET.get("previous"):
        try:
            previous_id = UUID(reference)
        except ValueError:
            raise Http404 from None
        previous = get_object_or_404(earlier, pk=previous_id)
        if not verified_complete(previous.run):
            raise Http404
        try:
            changes = compare(previous.manifest, current.manifest)
        except ValueError:
            return HttpResponse(_("Die Paketmanifeste widersprechen einander."), status=409)
    return render(
        request,
        "exports/forscore_compare.html",
        {
            "current": current,
            "previous": previous,
            "earlier": earlier.order_by("-created_at")[:100],
            "changes": changes,
        },
    )


@never_cache
@login_required
@require_POST
def print_run(request, run_id):
    from django.shortcuts import redirect

    run = get_object_or_404(GenerationRun.objects.select_related("snapshot"), pk=run_id)
    try:
        target = print_services.authorize_print(run.snapshot_id, request.POST.get("token", ""), request.user)
    except LayoutError as exc:
        return HttpResponse(str(geometry_message(exc)), status=409, content_type="text/plain; charset=utf-8")
    except (ValidationError, ValueError, OSError):
        return HttpResponse(_("Druck-PDF nicht freigegeben; Eingaben erneut prüfen."), status=409)
    return redirect("generation_detail", target.pk)


@never_cache
@login_required
@require_POST
def print_preview(request, run_id):
    run = get_object_or_404(GenerationRun.objects.select_related("snapshot"), pk=run_id)
    authorization = request.POST.get("token", "")
    try:
        pin, artifacts, artifact, plan = print_services.preview_print(
            run.snapshot,
            authorization,
            request.user,
            request.POST.get("artifact"),
        )
    except LayoutError as exc:
        return HttpResponse(str(geometry_message(exc)), status=409, content_type="text/plain; charset=utf-8")
    except (ValidationError, ValueError, OSError):
        return HttpResponse(_("Druckvorschau nicht verfügbar. Bitte Eingaben und Druckvorlage prüfen."), status=409)
    return render(
        request,
        "printing/export_preview.html",
        {
            "run": run,
            "pin": pin,
            "token": authorization,
            "artifacts": artifacts,
            "artifact": artifact,
            "faces": diagrams(plan),
            "logical_count": artifact.manifest["page_count"],
        },
    )


@never_cache
@login_required
@require_GET
def viewer(request, artifact_id):
    artifact = get_object_or_404(ExportArtifact.objects.select_related("run__snapshot", "run__job"), pk=artifact_id)
    if artifact.variant == "FORSCORE" or not verified_complete(artifact.run):
        raise Http404
    response = render(
        request,
        "exports/preview.html",
        {
            "artifact": artifact,
            "export_document_url": reverse("generation_download", args=[artifact.pk]),
            "reviewed_score_movements": list(artifact.score_movements.order_by("created_at", "pk")[:100]),
            "more_score_movements": artifact.score_movements.count() > 100,
            "position_links": preview_positions(artifact.manifest, variant=artifact.variant),
            "can_reprint_sheets": artifact.variant == "PRINT"
            and (artifact.manifest.get("print_plan") or {}).get("schema") in {1, 2},
        },
    )
    return preview_headers(response)


@never_cache
@login_required
@require_POST
def reprint_sheets(request, artifact_id):
    artifact = get_object_or_404(
        ExportArtifact.objects.select_related("run__job", "run__snapshot"), pk=artifact_id, variant="PRINT"
    )
    if not verified_complete(artifact.run):
        raise Http404
    raw = request.POST.getlist("position")
    if not 1 <= len(raw) <= 500 or any(not v.isascii() or not v.isdecimal() or len(v) > 4 for v in raw):
        return HttpResponse(_("Bitte mindestens ein Stück auswählen."), status=400)
    text_selections = request.POST.getlist("pages")
    if (
        request.POST.getlist("movement")
        or request.POST.getlist("page")
        or len(text_selections) > 1
        or any(value.strip() for value in text_selections)
    ):
        return HttpResponse(_("Bitte eine einzige Auswahlart pro Download verwenden."), status=400)
    try:
        pages = reprint.sheet_pages(
            artifact.manifest, [int(v) for v in raw], include_shared=request.POST.get("include_shared") == "on"
        )
        data = reprint.extract(artifact, pages)
    except ValidationError as exc:
        return HttpResponse(" ".join(exc.messages), status=409, content_type="text/plain; charset=utf-8")
    except (OSError, ValueError):
        raise Http404 from None
    response = FileResponse(
        BytesIO(data), as_attachment=True, filename="Historische-Druckblaetter.pdf", content_type="application/pdf"
    )
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return preview_headers(response)


@never_cache
@login_required
@require_POST
def record_score_movement(request, artifact_id):
    artifact = get_object_or_404(
        ExportArtifact.objects.select_related("run__job", "run__snapshot"),
        pk=artifact_id,
        run__snapshot__kind="CONDUCTOR",
        variant="READING",
    )
    if not verified_complete(artifact.run):
        raise Http404
    from apps.exports.score_movement_services import record

    if len(request.POST.getlist("pages")) != 1:
        return HttpResponse(_("Bitte eine einzige Auswahlart pro Download verwenden."), status=400)
    text = request.POST.get("pages", "")
    raw = text.split() if len(text) <= 5000 else []
    if not 1 <= len(raw) <= 1000 or any(
        not value.isascii() or not value.isdecimal() or len(value) > 4 for value in raw
    ):
        return HttpResponse(_("Satzseiten ausdrücklich in Originalreihenfolge auswählen."), status=400)
    try:
        record(
            artifact.pk,
            actor=request.user,
            label=request.POST.get("label", ""),
            pages=[int(value) for value in raw],
            visually_reviewed=request.POST.get("visually_reviewed") == "on",
        )
    except ValidationError as exc:
        return HttpResponse(" ".join(exc.messages), status=409, content_type="text/plain; charset=utf-8")
    except (OSError, ValueError):
        raise Http404 from None
    return redirect("generation_detail", run_id=artifact.run_id)


@never_cache
@login_required
@require_POST
def historical_score_excerpt(request, artifact_id):
    artifact = get_object_or_404(
        ExportArtifact.objects.select_related("run__job", "run__snapshot"),
        pk=artifact_id,
        run__snapshot__kind="CONDUCTOR",
    )
    if not verified_complete(artifact.run):
        raise Http404
    if request.POST.getlist("position") or request.POST.getlist("include_shared"):
        return HttpResponse(_("Physische Blätter verwenden Sie über die gesonderte Blattauswahl."), status=400)
    movement_ids = request.POST.getlist("movement")
    page_ids = request.POST.getlist("page")
    text_selections = request.POST.getlist("pages")
    if len(text_selections) > 1:
        return HttpResponse(_("Bitte eine einzige Auswahlart pro Download verwenden."), status=400)
    pages_text = text_selections[0] if text_selections else ""
    scopes = (1 if movement_ids else 0) + (1 if page_ids else 0) + (1 if pages_text.strip() else 0)
    if scopes != 1:
        return HttpResponse(_("Bitte eine einzige Auswahlart pro Download verwenden."), status=400)
    if movement_ids:
        from apps.exports.score_movement_services import select

        try:
            data = reprint.extract(artifact, select(artifact.pk, movement_ids))
        except ValidationError as exc:
            return HttpResponse(" ".join(exc.messages), status=409, content_type="text/plain; charset=utf-8")
        except (OSError, ValueError):
            raise Http404 from None
        response = FileResponse(BytesIO(data), as_attachment=True, filename="Historische-Partitursaetze.pdf")
        response["Content-Security-Policy"] = "sandbox; default-src 'none'"
        return preview_headers(response)
    raw = page_ids
    if not raw:
        text = request.POST.get("pages", "")
        if len(text) > 5000:
            return HttpResponse(_("Die Seitenauswahl ist zu lang."), status=400)
        raw = text.split()
    if not 1 <= len(raw) <= 1000 or any(
        not value.isascii() or not value.isdecimal() or len(value) > 4 for value in raw
    ):
        return HttpResponse(_("Historische Seiten ausdrücklich auswählen."), status=400)
    try:
        pages = reprint.historical_score_pages(artifact.manifest, (int(value) for value in raw))
        data = reprint.extract(artifact, pages)
    except ValidationError as exc:
        return HttpResponse(" ".join(exc.messages), status=409, content_type="text/plain; charset=utf-8")
    except (OSError, ValueError):
        raise Http404 from None
    response = FileResponse(BytesIO(data), as_attachment=True, filename="Historischer-Partiturausschnitt.pdf")
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return preview_headers(response)


def preview_positions(manifest, *, variant):
    """Resolve each occurrence to its first logical page, even on reordered sheets."""
    starts = {}
    if variant == "PRINT":
        for face, sheet in enumerate(manifest.get("print_plan", {}).get("sheets", ()), start=1):
            for placement in sheet["placements"]:
                identity = placement["piece"]
                match = (placement["page"], face)
                starts[identity] = min(match, starts.get(identity, match))
    else:
        starts = {
            entry["identity"]: (entry["pages"][0], entry["pages"][0] + 1)
            for entry in manifest.get("origins", ())
            if entry["pages"]
        }
    return [
        {"number": row["number"], "title": row["title"], "page": starts[identity][1]}
        for row in manifest.get("positions", ())
        if (identity := f"position:{row['number']}") in starts
    ]
