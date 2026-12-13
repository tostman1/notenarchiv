"""Thin read-only preview endpoints; errors never contain paths/parser output."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse, QueryDict
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from apps.archive import preview_services as services
from apps.archive.library_forms import library_query
from core.files import FileError
from core.pdf.types import PdfError


def protected_preview(view):
    @login_required
    @require_GET
    @wraps(view)
    def endpoint(request, file_id, **kwargs):
        try:
            file = services.preview_file(file_id)
            response = view(request, file, **kwargs)
        except (Http404, FileError, PdfError, OSError, ValueError, ValidationError):
            response = HttpResponse(_("Die PDF-Vorschau ist nicht verfügbar."), status=404, content_type="text/plain")
        return preview_headers(response)

    return endpoint


def preview_headers(response):
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "same-origin"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    response.setdefault(
        "Content-Security-Policy",
        (
            "default-src 'none'; script-src 'self'; worker-src 'self'; "
            "connect-src 'self'; style-src 'self'; img-src 'self' blob: data:; "
            "font-src 'self' blob:; object-src 'none'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'"
        ),
    )
    return response


@protected_preview
def viewer(request, file):
    library_return = None
    if file.arrangement_id and request.GET.get("from_library") == "1":
        state = library_query(QueryDict(request.GET.get("library", "")))
        query = {key: request.GET[key] for key in ("from_selection", "page", "editions") if key in request.GET}
        query["library"] = state.urlencode()
        library_return = reverse("archive_library_arrangement", args=[file.arrangement_id], query=query)
    return render(request, "archive/preview.html", {"file": file, "library_return": library_return})


@protected_preview
def document(request, file):
    response = HttpResponse(services.preview_bytes(file), content_type="application/pdf")
    # Never hand original active PDF content to a browser plugin inline. The
    # custom PDF.js canvas viewer fetches it as bytes and exposes no actions.
    response["Content-Disposition"] = f'attachment; filename="preview-{file.pk}.pdf"'
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response


@protected_preview
def thumbnail(request, file, page):
    return HttpResponse(services.thumbnail(file, page), content_type="image/png")


@protected_preview
def ocr_excerpt(request, file, evidence_id):
    return HttpResponse(services.ocr_excerpt(file, evidence_id), content_type="image/png")


@protected_preview
def region_excerpt(request, file, revision_id):
    return HttpResponse(services.region_excerpt(file, revision_id), content_type="image/png")


def _sequence_ids(request):
    return _sequence_selection(request)[0]


def _sequence_selection(request):
    values = request.GET.getlist("region")
    if len(values) > 16 or any(len(value) > 36 for value in values):
        raise Http404
    rotations = request.GET.getlist("orientation")
    if rotations and len(rotations) != len(values):
        raise Http404
    selected = []
    orientations = []
    for index, value in enumerate(values):
        if value:
            rotation = rotations[index] if rotations else "0"
            if rotation not in ("0", "90", "180", "270"):
                raise Http404
            selected.append(value)
            orientations.append(int(rotation))
    return selected, orientations


@protected_preview
def region_sequence_viewer(request, file):
    from urllib.parse import urlencode
    from uuid import UUID

    from apps.archive.models import PageRegionRevision

    values, orientations = _sequence_selection(request)
    try:
        identifiers = [UUID(value) for value in values]
    except ValueError:
        raise Http404 from None
    if not identifiers or file.kind != "BASE":
        raise Http404
    found = PageRegionRevision.objects.filter(
        pk__in=identifiers,
        region__source_page__source_version_id=file.source_version_id,
    ).count()
    if found != len(set(identifiers)):
        raise Http404
    document_url = reverse("archive_preview:region_sequence_document", args=[file.pk])
    return render(
        request,
        "archive/region_sequence_preview.html",
        {
            "file": file,
            "export_document_url": document_url
            + "?"
            + urlencode([("region", value) for value in values] + [("orientation", value) for value in orientations]),
            "sequence_count": len(values),
        },
    )


@protected_preview
def content_proposal_viewer(request, file, revision_id):
    from apps.archive.content_preview_services import proposal_context
    from apps.archive.content_review_forms import ContentConfirmationForm, ContentInspectionForm

    revision, identifiers = proposal_context(file, revision_id)
    inspection = revision.inspections.filter(reviewer=request.user).order_by("-created_at", "-pk").first()
    ordered_names = [
        processed or original
        for processed, original in revision.references.order_by("sequence").values_list(
            "logical_page_revision__processed_selection__name", "logical_page_revision__region_revision__name"
        )
    ]
    return render(
        request,
        "archive/content_proposal_preview.html",
        {
            "file": file,
            "proposal": revision,
            "sequence_count": len(identifiers),
            "ordered_names": ordered_names if any(ordered_names) else [],
            "inspection_form": ContentInspectionForm(initial={"fingerprint": revision.fingerprint}),
            "content_inspection": inspection,
            "confirmation_form": ContentConfirmationForm(initial={"inspection_id": inspection.pk})
            if inspection
            else None,
            "export_document_url": reverse("archive_preview:content_proposal_document", args=[file.pk, revision.pk]),
        },
    )


@login_required
@require_POST
def content_proposal_inspect(request, file_id, revision_id):
    from django.contrib import messages

    from apps.archive.content_preview_services import proposal_context
    from apps.archive.content_review_forms import ContentInspectionForm
    from apps.archive.content_services import inspect_content

    form = ContentInspectionForm(request.POST)
    try:
        file = services.preview_file(file_id)
        revision, identifiers = proposal_context(file, revision_id)
        if not form.is_valid():
            raise ValidationError("Explicit inspection attestation is required.")
        inspect_content(
            revision.pk,
            actor=request.user,
            expected_fingerprint=form.cleaned_data["fingerprint"],
            visually_reviewed=form.cleaned_data["visually_reviewed"],
        )
    except (Http404, FileError, PdfError, OSError, ValueError, ValidationError):
        messages.error(
            request, _("Sichtprüfung nicht gespeichert. Quelle, Revision und ausdrückliche Bestätigung prüfen.")
        )
    else:
        messages.success(
            request, _("Sichtprüfung dieser Inhaltsrevision gespeichert; noch keine musikalische Freigabe.")
        )
    response = redirect("archive_preview:content_proposal_viewer", file_id=file_id, revision_id=revision_id)
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def content_proposal_confirm(request, file_id, revision_id):
    from django.contrib import messages

    from apps.archive.content_preview_services import proposal_context
    from apps.archive.content_review_forms import ContentConfirmationForm
    from apps.archive.content_services import confirm_content

    form = ContentConfirmationForm(request.POST)
    try:
        file = services.preview_file(file_id)
        revision, identifiers = proposal_context(file, revision_id)
        if not form.is_valid():
            raise ValidationError("Explicit confirmation is required.")
        inspection = revision.inspections.filter(pk=form.cleaned_data["inspection_id"], reviewer=request.user).first()
        if inspection is None:
            raise ValidationError("Inspection does not belong to this revision and reviewer.")
        confirm_content(inspection.pk, actor=request.user)
    except (Http404, FileError, PdfError, OSError, ValueError, ValidationError):
        messages.error(
            request, _("Inhaltsfreigabe nicht gespeichert. Eigene Sichtprüfung, Quelle und Revision prüfen.")
        )
    else:
        messages.success(request, _("Genau diese geprüfte Inhaltsrevision ist musikalisch freigegeben."))
    response = redirect("archive_preview:content_proposal_viewer", file_id=file_id, revision_id=revision_id)
    response["Cache-Control"] = "private, no-store"
    return response


@protected_preview
def content_proposal_document(request, file, revision_id):
    from apps.archive.content_preview_services import proposal_preview

    response = HttpResponse(proposal_preview(file, revision_id), content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="unconfirmed-content-inspection.pdf"'
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response


@protected_preview
def region_sequence_document(request, file):
    values, orientations = _sequence_selection(request)
    output = services.region_sequence(file, values, orientations=orientations)
    response = HttpResponse(output, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="unconfirmed-inspection-preview.pdf"'
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response
