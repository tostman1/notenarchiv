"""Authentication views (WP-03).

German UI (UI-02). All business views require authentication (OP-03);
login and logout are the only public entry points. Login is rate-limited
per (username, client IP) pair before any password check is performed.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.forms import GermanAuthenticationForm
from apps.accounts.models import WorkspacePreference
from apps.accounts.services import login_throttled, record_login_failure, record_login_success
from apps.archive.index_presentation import review_files
from apps.jobs.models import Job
from apps.jobs.presentation import describe
from apps.projects.models import Project


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect(reverse("home"))
    destination = _safe_next(request)
    if request.method == "POST":
        peer = request.META["REMOTE_ADDR"]
        username = (request.POST.get("username") or "").strip()
        if login_throttled(username, peer):
            messages.error(request, _("Zu viele fehlgeschlagene Anmeldeversuche. Bitte warten Sie einige Minuten."))
            form = GermanAuthenticationForm(initial={"username": username})
            return render(request, "accounts/login.html", {"form": form, "next": destination})
        form = GermanAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            record_login_success(username, peer)
            login(request, form.get_user())
            return redirect(destination)
        record_login_failure(username, peer)
    else:
        form = GermanAuthenticationForm()
    return render(request, "accounts/login.html", {"form": form, "next": destination})


def _safe_next(request: HttpRequest) -> str:
    """Return a safe post-login destination, guarding against open redirect.

    Only relative paths or URLs on the allowed hosts are accepted; anything
    else falls back to the home page (OP-03).
    """
    next_url = request.GET.get("next") or request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return next_url
    return reverse("home")


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    messages.info(request, _("Sie wurden abgemeldet."))
    return redirect(reverse("login"))


@login_required
@require_GET
def home_view(request: HttpRequest) -> HttpResponse:
    review = review_files().aggregate(
        open=Count("pk"),
        uncertain=Count("pk", filter=Q(candidate_state__in=["UNKNOWN", "CONFLICT"])),
    )
    active_jobs = Job.objects.filter(status__in=[Job.Status.RUNNING, Job.Status.QUEUED])
    return render(
        request,
        "home.html",
        {
            "review": review,
            "active_job": next(
                (describe(job) for job in active_jobs.defer("payload").order_by("-status", "created_at")[:1]), None
            ),
            "failed_jobs": Job.objects.filter(status=Job.Status.FAILED).count(),
            "recent_projects": Project.objects.filter(status="ACTIVE").order_by("-updated_at", "-pk")[:5],
        },
    )


@login_required
@require_GET
def workspace_settings(request: HttpRequest) -> HttpResponse:
    return render(request, "accounts/settings.html")


@login_required
@require_POST
def workspace_experience(request: HttpRequest) -> HttpResponse:
    value = request.POST.get("experience")
    if value not in WorkspacePreference.Experience.values:
        return HttpResponseBadRequest(_("Ungültige Arbeitsansicht."))
    WorkspacePreference.objects.update_or_create(user=request.user, defaults={"experience": value})
    if request.headers.get("Accept") == "application/json":
        return HttpResponse(status=204)
    return redirect(_safe_next(request))
