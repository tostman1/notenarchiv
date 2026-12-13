"""Read-only German library; catalog expectation editing reuses existing CRUD."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.http import QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import LibraryFilterPreference
from apps.archive import library_services as service
from apps.archive import models as m
from apps.archive.library_forms import (
    DEFAULT_FACETS,
    FACET_GROUPS,
    FACETS,
    LIBRARY_COLUMNS,
    LibraryFilters,
    LibraryVisibilityForm,
    library_query,
)
from apps.archive.music_viewer import published_editions
from apps.catalog.forms import TemplateApplyForm


def _library_url(query):
    suffix = query.urlencode()
    return reverse("archive_library") + ("?" + suffix if suffix else "")


def _chips(form, query):
    chips = []
    for key, selected in form.cleaned_data.items():
        if key == "sort" or not (raw := query.getlist(key)) or selected is None or selected is False or selected == "":
            continue
        field = form.fields[key]
        labels = dict(getattr(field, "choices", ())) if not hasattr(field, "queryset") else {}
        if hasattr(field, "queryset"):
            labels = {str(item.pk): field.label_from_instance(item) for item in selected}
        for value in dict.fromkeys(raw):
            remaining = query.copy()
            remaining.pop("page", None)
            remaining.setlist(key, [item for item in raw if item != value])
            if key == "tag" and not remaining.getlist("tag"):
                remaining.pop("all_tags", None)
            label = labels.get(value, value)
            if selected is True:
                label = field.label
            else:
                label = _("%(field)s · %(value)s") % {"field": field.label, "value": label}
            chips.append((label, _library_url(remaining)))
    return chips


@never_cache
@login_required
@require_GET
def library(request):
    form = LibraryFilters(request.GET)
    valid = form.is_valid()
    state = library_query(request.GET)
    saved = LibraryFilterPreference.objects.filter(user=request.user).first()
    preferred = set(saved.visible_facets if saved else DEFAULT_FACETS)
    columns = (
        saved.visible_columns if saved and saved.visible_columns is not None else [key for key, _ in LIBRARY_COLUMNS]
    )
    show_all = state.get("all_filters") == "1"
    visible = set(FACETS) if show_all or not valid else preferred
    groups = [
        (title, [form[field] for key, fields in group if key in visible for field in fields])
        for title, group in FACET_GROUPS
    ]
    hidden = [
        (field, value)
        for key, fields in FACETS.items()
        if key not in visible
        for field in fields
        for value in state.getlist(field)
    ]
    page = Paginator(service.search(form.cleaned_data) if valid else [], 25).get_page(request.GET.get("page"))
    selected_id = request.GET.get("selected")
    selected = None
    for arrangement in page:
        arrangement.completeness_label = service.LABELS[service.completeness(arrangement)]
        if str(arrangement.pk) == selected_id:
            selected = arrangement
    display_state = state.copy()
    if selected:
        display_state["selected"] = str(selected.pk)
    toggle = display_state.copy()
    if show_all:
        toggle.pop("all_filters", None)
    else:
        toggle["all_filters"] = "1"
    query = state.copy()
    query.pop("page", None)
    return render(
        request,
        "archive/library.html",
        {
            "form": form,
            "page": page,
            "selected": selected,
            "selection_unavailable": bool(selected_id and not selected),
            "list_url": _library_url(state),
            "columns": columns,
            "results_colspan": len(columns) + 1,
            "filters": query.urlencode(),
            "library_state": state.urlencode(),
            "chips": _chips(form, state) if valid else [],
            "groups": groups,
            "hidden_facets": hidden,
            "show_all": show_all,
            "toggle_url": _library_url(toggle),
            "visibility": LibraryVisibilityForm(
                initial={
                    "visible": sorted(preferred),
                    "columns": columns,
                    "columns_present": True,
                    "state": display_state.urlencode(),
                }
            ),
            "unresolved": service.pending_files()
            .filter(current_proposal__arrangement__isnull=True, arrangement__isnull=True)
            .count(),
        },
        status=200 if valid else 400,
    )


@never_cache
@login_required
@require_POST
def filter_visibility(request):
    form = LibraryVisibilityForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Die Filteranzeige konnte nicht gespeichert werden."))
        return redirect("archive_library")
    values = form.cleaned_data
    if values["action"] == "reset":
        LibraryFilterPreference.objects.filter(user=request.user).delete()
        messages.success(request, _("Die Standardanzeige wurde wiederhergestellt."))
    else:
        defaults = {"visible_facets": values["visible"]}
        if values["columns_present"]:
            defaults["visible_columns"] = values["columns"]
        LibraryFilterPreference.objects.update_or_create(user=request.user, defaults=defaults)
        messages.success(request, _("Die Filteranzeige wurde gespeichert."))
    return redirect(_library_url(library_query(QueryDict(values["state"]), include_selection=True)))


@never_cache
@login_required
@require_GET
def arrangement_detail(request, arrangement_id):
    arrangement = get_object_or_404(service.search({}), pk=arrangement_id)
    state = library_query(QueryDict(request.GET.get("library", "")))
    list_state = state.copy()
    from_selection = request.GET.get("from_selection") == "1"
    if from_selection:
        list_state["selected"] = str(arrangement.pk)
    rows = Paginator(service.part_rows(arrangement), 25).get_page(request.GET.get("page"))
    editions = Paginator(
        m.ArchiveFile.objects.usable()
        .filter(arrangement=arrangement, pk__in=m.ArchiveAssignment.objects.usable().values("archive_file_id"))
        .select_related("source_version__source_file")
        .prefetch_related(
            Prefetch(
                "assignments",
                queryset=m.ArchiveAssignment.objects.usable().select_related("part__instrument"),
                to_attr="usable_assignments",
            )
        )
        .order_by("pk"),
        10,
    ).get_page(request.GET.get("editions"))
    for file in editions:
        file.physically_verified = service.verify_file(file)
        file.material_label = (
            _("Bestätigt und hash-geprüft")
            if file.physically_verified
            else _("Kopie fehlt oder Hash stimmt nicht; nicht nutzbar")
        )
    bad = {file.pk for file in editions if not file.physically_verified}
    materials = {}
    for part_id, file_id in (
        m.ArchiveAssignment.objects.usable()
        .filter(archive_file__arrangement=arrangement)
        .values_list("part_id", "archive_file_id")
    ):
        materials.setdefault(part_id, set()).add(file_id)
    for row in rows:
        if row["state"] == "AVAILABLE" and materials.get(row["part"].pk, set()) <= bad:
            row["label"] = _("Bestätigte Kopie fehlt oder ist beschädigt; nicht nutzbar")
    return render(
        request,
        "archive/library_arrangement.html",
        {
            "arrangement": arrangement,
            "library_url": _library_url(list_state),
            "from_selection": from_selection,
            "library_state": state.urlencode(),
            "preview_state": urlencode(
                {
                    "from_library": "1",
                    "from_selection": int(from_selection),
                    "library": state.urlencode(),
                    "page": rows.number,
                    "editions": editions.number,
                }
            ),
            "classifications": arrangement.work.classifications.order_by("kind", "name_key", "pk"),
            "rows": rows,
            "editions": editions,
            "logical_editions": published_editions().filter(arrangement=arrangement)[:25],
            "memberships": arrangement.work.collection_memberships.filter(
                collection__active=True, withdrawal__isnull=True
            )
            .select_related("collection")
            .order_by("position", "pk")[:25],
            "completeness_label": service.LABELS[service.completeness(arrangement)],
            "pending_count": service.pending_files().filter(current_proposal__arrangement=arrangement).count(),
            "apply_form": TemplateApplyForm(initial={"expected_revision": arrangement.revision}),
            "aliases": arrangement.work.aliases.filter(active=True).order_by("alias_key")[:100],
        },
    )
