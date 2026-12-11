"""Authenticated assessment request and read-only review evidence."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive import assessment_review, assessment_services
from apps.archive.duplicate_observations import exact_source_matches
from apps.archive.index_presentation import review_page_value, review_scope
from apps.archive.preview_services import preview_file
from core.document_assessment import MAX_PAGES, WINDOW_PAGES


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def detail(request, file_id):
    file = preview_file(file_id)
    if file.kind != "BASE":
        raise Http404
    raw = request.GET.get("start", "0")
    if len(raw) > 3 or not raw.isascii() or not raw.isdecimal():
        raise Http404
    start = int(raw)
    total = min(MAX_PAGES, len(file.source_version.page_info))
    if not 0 <= start < total or start % WINDOW_PAGES:
        raise Http404
    _files, state = review_scope(request.GET)
    if page := review_page_value(request.GET.get("page")):
        state["page"] = page
    if request.method == "POST":
        try:
            job = assessment_services.enqueue(file_id, actor=request.user, start=start)
        except ValidationError:
            messages.error(request, _("Analyse nicht gestartet. Bitte den aktuellen Quellstand prüfen."))
        else:
            if job:
                return redirect("job_detail", job_id=job.pk)
            messages.info(request, _("Die Analyse für diese Quellversion liegt bereits vor."))
        return redirect(reverse("archive_assessment", args=[file.pk], query={**state, "start": start}))
    windows = [
        {"start": offset, "first": offset + 1, "end": min(offset + WINDOW_PAGES, total), "active": offset == start}
        for offset in range(0, total, WINDOW_PAGES)
    ]
    return render(
        request,
        "archive/assessment.html",
        {
            "file": file,
            "report": assessment_review.review(file, start=start),
            "exact_sources": exact_source_matches(file),
            "windows": windows,
            "review_query": urlencode(state),
        },
    )
