"""Authenticated collection navigation and bounded confirmed-content preview."""

from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q, Subquery
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.archive.content_contract import confirmed_content_edition
from apps.archive.models import ContentConfirmation, ContentEdition, ContentEditionRevision
from apps.archive.preview_views import preview_headers
from apps.catalog.models import Collection
from apps.exports.content_generation import render_editions
from core.locking import ProcessLock
from core.pdf import Limits, Processor


def published_editions():
    latest = ContentEditionRevision.objects.filter(edition_id=OuterRef("pk")).order_by("-number")
    return (
        ContentEdition.objects.filter(
            Q(part__isnull=True) | Q(part__active=True, part__instrument__active=True),
            arrangement__active=True,
            arrangement__work__active=True,
        )
        .annotate(view_revision=Subquery(latest.values("pk")[:1]))
        .filter(Exists(ContentConfirmation.objects.filter(inspection__revision_id=OuterRef("view_revision"))))
        .select_related("arrangement__work", "part__instrument")
        .order_by("part__instrument__name", "part__code", "pk")
    )


def _unavailable(request):
    return preview_headers(render(request, "archive/music_unavailable.html", status=404))


@never_cache
@login_required
@require_GET
def confirmed(request, edition_id, revision_id=None):
    edition = published_editions().filter(pk=edition_id).first()
    if edition is None or (revision_id is not None and revision_id != edition.view_revision):
        return _unavailable(request)
    try:
        resolved = confirmed_content_edition(edition.pk, expected_revision_id=edition.view_revision, verify=False)
    except (ValidationError, ContentEdition.DoesNotExist):
        return _unavailable(request)
    document_url = reverse("archive_preview:confirmed_document", args=(edition.pk, edition.view_revision))
    return preview_headers(
        render(
            request,
            "archive/music_viewer.html",
            {
                "edition": edition,
                "export_document_url": document_url,
                "sources": list(dict.fromkeys((item.file_id, item.page_index + 1) for item in resolved.inputs))[:25],
            },
        )
    )


@never_cache
@login_required
@require_GET
def confirmed_document(request, edition_id, revision_id):
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    try:
        with ProcessLock(root / "preview-render.lock"):
            resolved = confirmed_content_edition(edition_id, expected_revision_id=revision_id)
            maximum = min(settings.PDF_MAX_BYTES, 104_857_600)
            scratch = root / "preview-scratch"
            scratch.mkdir(mode=0o700, exist_ok=True)
            processor = Processor(scratch, limits=Limits(max_bytes=maximum, max_output_bytes=maximum))
            pdf = render_editions([resolved], [""], processor)[0]["data"]
            if resolved != confirmed_content_edition(edition_id, expected_revision_id=revision_id, verify=False):
                raise ValidationError("Confirmed content changed during preview.")
    except (OSError, ValueError, ValidationError, ContentEdition.DoesNotExist):
        raise Http404 from None
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="Noten-Inhaltsausgabe.pdf"'
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return preview_headers(response)


@never_cache
@login_required
@require_GET
def collection(request, collection_id):
    collection = get_object_or_404(Collection, pk=collection_id, active=True)
    number = request.GET.get("nummer", "").strip()[:80]
    query = collection.memberships.filter(withdrawal__isnull=True, work__active=True).select_related("work")
    if number:
        lookup = Q(original_song_number__iexact=number)
        if number.isascii() and number.isdigit() and len(number) <= 9:
            lookup |= Q(position=int(number))
        query = query.filter(lookup)
    page = Paginator(query.order_by("position", "pk"), 25).get_page(request.GET.get("seite"))
    entries = {}
    editions = published_editions().filter(arrangement__work_id__in={item.work_id for item in page})
    if collection.instrument_id:
        editions = editions.filter(part__instrument_id=collection.instrument_id)
    for edition in editions[:250]:
        entries.setdefault(edition.arrangement.work_id, []).append(edition)
    return render(
        request,
        "archive/music_collection.html",
        {
            "collection": collection,
            "number": number,
            "page": page,
            "entries": [(item, entries.get(item.work_id, [])) for item in page],
        },
    )
