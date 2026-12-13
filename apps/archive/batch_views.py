"""POST-only explicit batch approval, using individually inspected signed versions."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.archive.batch_review import approve_batch
from apps.archive.index_presentation import review_scope


@never_cache
@login_required
@require_POST
def approve(request):
    try:
        jobs = approve_batch(
            request.POST.getlist("versions"), actor=request.user, explicit=request.POST.get("confirm") == "on"
        )
    except (ValueError, ValidationError, OSError):
        messages.error(
            request,
            _(
                "Stapel nicht freigegeben: Auswahl veraltet, ungeprüft, geändert oder widersprüchlich. "
                "Neu laden und jede Version einzeln prüfen. Es wurde kein Teilstapel beauftragt."
            ),
        )
    else:
        messages.success(
            request,
            _("Freigabeaufträge erstellt: %(count)s. Nutzbar erst nach erfolgreicher Publikation.")
            % {"count": len(jobs)},
        )
    try:
        _files, state = review_scope(request.GET)
    except Http404:
        # A stale or malformed folder should not hide the submission result.
        _files, state = review_scope({"recognition": request.GET.get("recognition")})
    if (page := request.GET.get("page", "")).isascii() and page.isdecimal() and len(page) <= 8:
        state["page"] = page
    return redirect(reverse("archive_review_queue", query=state))
