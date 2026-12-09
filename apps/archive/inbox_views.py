"""Authenticated watched-inbox screens: list, config editing and bounded history.

The inbox only feeds the existing INDEX_SCAN pipeline. Nothing here approves
music, copies files into CLEAN or cancels queued imports: disabling a watch
stops new observations while bound jobs keep their ordinary state.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.archive import inbox_forms as forms
from apps.archive import inbox_presentation as presentation
from apps.archive import models as m
from apps.archive import ocr_runtime
from apps.archive.inbox_config import is_enabled as inbox_is_enabled
from apps.jobs.presentation import ERRORS as JOB_ERRORS
from apps.jobs.presentation import describe
from apps.jobs.services.queue import worker_is_healthy


def _page_context():
    ocr_problem = ocr_runtime.problem()
    return {
        "inbox_enabled": inbox_is_enabled(),
        "worker_available": worker_is_healthy(),
        "ocr_problem": ocr_problem,
        "ocr_notice": JOB_ERRORS.get(ocr_problem),
    }


def _validation_message(failure):
    """Map the bounded model error set to fixed German user messages."""
    text = " ".join(failure.messages)
    mapping = (
        (
            "At most 32 watched locations",
            _("Höchstens 32 Standorte dürfen gleichzeitig aktiv sein. Einen anderen Standort zuerst deaktivieren."),
        ),
        (
            "already exists",
            _("Dieser Standort ist bereits eingerichtet. Die bestehende Einrichtung bearbeiten."),
        ),
    )
    for key, label in mapping:
        if key in text:
            return label
    return _("Eingaben prüfen und erneut speichern.")


_POLICY_CONFLICT_MESSAGE = _(
    "Die Einstellungen wurden in der Zwischenzeit geändert. Aktuelle Werte laden und Änderungen erneut anwenden."
)


def _lock_policy():
    """Take the existing SQLite write-first root lock before reading policies."""
    m.SourceFolder.objects.get_or_create(relative_path="")
    m.SourceFolder.objects.filter(relative_path="").update(revision=F("revision") + 1)


class _PolicyConflict(ValidationError):
    """Raised inside the save transaction when the policy token no longer matches."""

    def __init__(self):
        super().__init__("Policy changed by another user")


@never_cache
@login_required
@require_GET
def list_view(request):
    """Inbox entry point: watches, config actions and distinct blocking notices."""
    page = Paginator(m.InboxWatch.objects.order_by("relative_path", "id"), presentation.PAGE_SIZE).get_page(
        request.GET.get("page")
    )
    context = _page_context()
    for watch in page:
        watch.current_state_label = _("Aktiv") if watch.enabled else _("Deaktiviert")
        watch.scan_error_message = presentation.watch_scan_error(watch) if watch.last_scan_state == "FAILED" else ""
    context.update(
        page=page,
        max_watches=presentation.MAX_WATCHES,
        enabled_count=m.InboxWatch.objects.filter(enabled=True).count(),
    )
    return render(request, "archive/inbox_list.html", context)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def create(request):
    status = 200
    form = forms.CreateWatchForm()
    if request.method == "POST":
        form = forms.CreateWatchForm(request.POST)
        status = 400
        if form.is_valid():
            try:
                with transaction.atomic():
                    _lock_policy()
                    if form.cleaned_data["request_ocr"]:
                        ocr_runtime.require()
                    m.InboxWatch.objects.create(**form.cleaned_data)
            except IntegrityError:
                form.add_error("relative_path", forms._PATH_TAKEN_MESSAGE)
            except ValidationError as failure:
                form.add_error(None, _validation_message(failure))
            except ocr_runtime.Unavailable as failure:
                form.add_error("request_ocr", forms.ocr_error_message(failure))
            else:
                messages.success(request, _("Beobachtungsstandort angelegt. Die gespeicherten Einstellungen gelten."))
                return redirect("archive_inbox")
    context = _page_context()
    context.update(
        form=form,
        max_watches=presentation.MAX_WATCHES,
        enabled_count=m.InboxWatch.objects.filter(enabled=True).count(),
    )
    return render(request, "archive/inbox_create.html", context, status=status)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def update(request, watch_id):
    """Config editor with a signed optimistic policy token.

    The token covers only user-editable fields; the worker updates scan
    timestamps and cursors outside it, so worker ticks never stale-conflict.
    The save re-reads inside the same write-first root lock as the observer so
    a concurrent user edit is detected and reloaded, never silently dropped.
    """
    watch = get_object_or_404(m.InboxWatch, pk=watch_id)
    status = 200
    if request.method == "POST":
        form = forms.UpdateWatchForm(instance=watch, data=request.POST)
        status = 400
        if form.is_valid():
            try:
                with transaction.atomic():
                    # Same write-first serialization primitive as the observer
                    # tick and manual index selection (root SourceFolder row).
                    _lock_policy()
                    current = m.InboxWatch.objects.get(pk=watch.pk)
                    if not presentation.verify_policy_token(current, form.cleaned_data["policy_token"]):
                        raise _PolicyConflict()
                    current.enabled = form.cleaned_data["enabled"]
                    current.stability_seconds = form.cleaned_data["stability_seconds"]
                    current.stable_observations = form.cleaned_data["stable_observations"]
                    current.request_ocr = form.cleaned_data["request_ocr"]
                    if current.request_ocr:
                        ocr_runtime.require()
                    current.save()
            except _PolicyConflict:
                watch = current = m.InboxWatch.objects.get(pk=watch.pk)
                form = forms.UpdateWatchForm(
                    instance=current,
                    data={
                        **presentation.policy_payload(current),
                        "policy_token": presentation.policy_token(current),
                    },
                )
                form.is_valid()
                form.add_error(None, _POLICY_CONFLICT_MESSAGE)
                status = 409
            except ValidationError as failure:
                form.add_error(None, _validation_message(failure))
            except ocr_runtime.Unavailable as failure:
                form.add_error("request_ocr", forms.ocr_error_message(failure))
            else:
                messages.success(request, _("Standort-Einstellungen gespeichert."))
                return redirect("archive_inbox")
    else:
        form = forms.UpdateWatchForm(instance=watch, initial={"policy_token": presentation.policy_token(watch)})
    context = _page_context()
    context.update(watch=watch, form=form)
    return render(request, "archive/inbox_update.html", context, status=status)


@never_cache
@login_required
@require_GET
def history(request, watch_id):
    """Bounded observation history for one watch, including replaced versions."""
    watch = get_object_or_404(m.InboxWatch, pk=watch_id)
    rows = (
        m.InboxObservation.objects.filter(watch=watch)
        .select_related("bound_job", "source_version")
        .prefetch_related(
            Prefetch(
                "source_version__archive_files",
                queryset=m.ArchiveFile.objects.filter(kind="BASE").order_by("id"),
                to_attr="inbox_review_files",
            )
        )
        .order_by("-first_seen_at", "-id")
    )
    page = Paginator(rows, presentation.PAGE_SIZE).get_page(request.GET.get("page"))
    for row in page:
        row.state_label = presentation.observation_status(row)
        row.detail_message = presentation.observation_detail(row)
        if row.bound_job_id:
            describe(row.bound_job)
    context = _page_context()
    context.update(watch=watch, page=page)
    return render(request, "archive/inbox_history.html", context)
