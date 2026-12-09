"""Authenticated physical inventory adapters over bounded read and serialized write APIs."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.catalog.models import PhysicalLocation, PhysicalStockItem
from apps.catalog.physical_forms import REPORT_CHOICES, LocationForm, PhysicalReportForm, PhysicalSearchForm, StockForm
from apps.catalog.physical_models import SCORE_CHOICES
from apps.catalog.physical_reports import ReportFilters, ReportKind, ReportLimitError, build_report, export_csv
from apps.catalog.services import EditConflict, save_record
from apps.catalog.views import add_errors

SCOPE_LABELS = {
    "EXACT_EDITION": _("Exakte digitale Fassung (kein Ersatz)"),
    "PART": _("Spielbare Stimme"),
    "SCORE_ROLE": _("Partiturrolle"),
    "ARRANGEMENT_PRESENCE": _("Arrangement: irgendein digitales Material"),
    "WORK_PRESENCE": _("Werk: irgendein digitales Material"),
    "REQUIRED_PARTS": _("Pflichtstimmen"),
}
STATE_LABELS = {"UNKNOWN": _("Unbekannt"), "COMPLETE": _("Vollständig"), "INCOMPLETE": _("Unvollständig")}


def _value(value):
    return _("Unbekannt") if value is None else value


def _add_errors(form, error):
    # Constraint identifiers belong in technical diagnostics, not archivist feedback.
    if any("constraint" in message.casefold() or "catalog_" in message for message in error.messages):
        form.add_error(None, _("Speichern nicht möglich. Prüfen Sie doppelte Einträge und gültige Referenzen."))
    else:
        add_errors(form, error)


def _safe_form_errors(form):
    for field, errors in form.errors.items():
        form.errors[field] = form.error_class(
            [
                _("Mengen und Kosten dürfen nicht negativ sein. Prüfen Sie auch die gewählten Referenzen.")
                if "constraint" in message.casefold() or "catalog_" in message
                else message
                for message in errors
            ]
        )


def _display(row):
    return {
        "id": row.stock_id,
        "cells": [
            row.inventory_id or _("Kein Inventareintrag"),
            row.work,
            row.arrangement or "—",
            row.part or dict(SCORE_CHOICES).get(row.score_role, "—"),
            row.location_path or "—",
            _value(row.available_count),
            _value(row.missing_count),
            _value(row.damaged_count),
            row.condition or "—",
            _value(row.acquisition_date),
            _value(row.acquisition_cost),
            _("Ja") if row.digital_available else (_("Nein") if row.digital_available is False else _("Unbekannt")),
            SCOPE_LABELS.get(row.digital_scope, "—"),
            STATE_LABELS.get(row.physical_completeness, "—"),
            STATE_LABELS.get(row.digital_completeness, "—"),
            " · ".join(row.missing_parts) or "—",
            _("Pflichtstimme ohne verfügbare physische Kopie") if row.reason else "—",
            row.notes or "—",
        ],
    }


HEADINGS = [
    _("Inventarnummer"),
    _("Werk"),
    _("Arrangement"),
    _("Stimme / Partitur"),
    _("Standortpfad"),
    _("Physisch verfügbar"),
    _("Physisch fehlend"),
    _("Physisch beschädigt"),
    _("Zustand"),
    _("Erwerbungsdatum"),
    _("Erwerbskosten"),
    _("Digital verfügbar (Datenbankstatus)"),
    _("Digitale Deckungsart"),
    _("Physische Vollständigkeit"),
    _("Digitale Vollständigkeit"),
    _("Fehlende Pflichtstimmen"),
    _("Grund"),
    _("Notizen"),
]


def _filters(values):
    return ReportFilters(
        text=values["q"],
        location_id=values["location"].pk if values["location"] else None,
        arrangement_id=values.get("arrangement").pk if values.get("arrangement") else None,
    )


def _listing(request, *, directory=False):
    form = PhysicalSearchForm(request.GET)
    context = {"form": form, "directory": directory, "title": _("Standorte") if directory else _("Physisches Inventar")}
    if not form.is_valid():
        return render(request, "catalog/physical_list.html", context, status=400)
    try:
        report = build_report(
            ReportKind.LOCATIONS if directory else ReportKind.INVENTORY, filters=_filters(form.cleaned_data)
        )
    except ValidationError as error:
        add_errors(form, error)
        return render(request, "catalog/physical_list.html", context, status=400)
    page = Paginator(report.locations if directory else report.rows, 25).get_page(request.GET.get("page"))
    context.update(
        page=page,
        rows=page.object_list if directory else [_display(row) for row in page],
        headings=HEADINGS,
        notice=report.status_notice,
        filters=urlencode({"q": form.cleaned_data["q"], "location": report.filters.location_id or ""}),
    )
    return render(request, "catalog/physical_list.html", context)


@never_cache
@login_required
@require_GET
def inventory(request):
    return _listing(request)


@never_cache
@login_required
@require_GET
def locations(request):
    return _listing(request, directory=True)


def _edit(request, model, form_class, record_id):
    record = get_object_or_404(model, pk=record_id) if record_id else None
    form = form_class(request.POST if request.method == "POST" else None, instance=record)
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                save_record(form.save(commit=False), expected_revision=form.cleaned_data["expected_revision"])
            except EditConflict:
                if record_id is None:
                    form.add_error(None, _("Bitte öffnen Sie das Formular zum Anlegen erneut."))
                    return render(
                        request,
                        "catalog/physical_form.html",
                        {
                            "form": form,
                            "directory": model is PhysicalLocation,
                            "title": _("Eintrag anlegen"),
                        },
                        status=400,
                    )
                current = get_object_or_404(model, pk=record_id)
                data = form.data.copy()
                data["expected_revision"] = str(current.revision)
                form.data = data
                form.add_error(
                    None,
                    _(
                        "Der Eintrag wurde inzwischen geändert. Ihre Eingaben sind erhalten. "
                        "Vergleichen Sie den aktuellen Eintrag in einem neuen Fenster, bevor Sie erneut speichern."
                    ),
                )
                status = 409
            except ValidationError as error:
                _add_errors(form, error)
            else:
                messages.success(request, _("Der Eintrag wurde gespeichert. Die digitale Freigabe bleibt unverändert."))
                return redirect("physical_locations" if model is PhysicalLocation else "physical_inventory")
    _safe_form_errors(form)
    return render(
        request,
        "catalog/physical_form.html",
        {
            "form": form,
            "record": record,
            "directory": model is PhysicalLocation,
            "title": _("Standort bearbeiten") if model is PhysicalLocation else _("Inventareintrag bearbeiten"),
        },
        status=status,
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def location_edit(request, record_id=None):
    return _edit(request, PhysicalLocation, LocationForm, record_id)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def stock_edit(request, record_id=None):
    return _edit(request, PhysicalStockItem, StockForm, record_id)


@never_cache
@login_required
@require_GET
def reports(request):
    params = request.GET.copy()
    for key, value in {"kind": ReportKind.INVENTORY, "output": "stock", "format": "html"}.items():
        params.setdefault(key, value)
    form = PhysicalReportForm(params)
    context = {"form": form, "title": _("Berichte zum physischen Archiv"), "headings": HEADINGS}
    if not form.is_valid():
        return render(request, "catalog/physical_report.html", context, status=400)
    values = form.cleaned_data
    try:
        report = build_report(values["kind"], filters=_filters(values))
        directory = values["output"] == "locations"
        if values["format"] == "csv":
            response = HttpResponse(export_csv(report, locations=directory), content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="physical-{report.kind}-{values["output"]}.csv"'
            return response
    except ReportLimitError as error:
        add_errors(form, error)
        return render(request, "catalog/physical_report.html", context, status=400)
    except ValidationError as error:
        add_errors(form, error)
        return render(request, "catalog/physical_report.html", context, status=400)
    stable = {
        "q": values["q"],
        "location": report.filters.location_id or "",
        "arrangement": report.filters.arrangement_id or "",
        "kind": values["kind"],
        "output": values["output"],
    }
    page = Paginator(report.locations if directory else report.rows, 25).get_page(request.GET.get("page"))
    printing = values["format"] == "print"
    # The print view includes the complete bounded result, never just this page.
    output = (report.locations if directory else report.rows) if printing else page.object_list
    context.update(
        page=None if printing else page,
        rows=output if directory else [_display(row) for row in output],
        directory=directory,
        notice=report.status_notice,
        printing=printing,
        report_title=dict(REPORT_CHOICES)[ReportKind(values["kind"])],
        filters=urlencode({**stable, "format": "html"}),
        csv_filters=urlencode({**stable, "format": "csv"}),
        print_filters=urlencode({**stable, "format": "print"}),
        total=len(output) if printing else page.paginator.count,
    )
    return render(request, "catalog/physical_report.html", context)
