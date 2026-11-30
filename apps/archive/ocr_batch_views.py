"""Authenticated explicit OCR selection, separate from inspected batch approval."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.archive.ocr_batch_services import request_batch, request_folder


@never_cache
@login_required
@require_POST
def start(request):
    identifiers = request.POST.getlist("files")
    if request.POST.get("explicit") != "on":
        return render(
            request, "archive/ocr_batch_result.html", {"error": _("OCR-Auswahl ausdrücklich bestätigen.")}, status=400
        )
    try:
        if request.POST.get("folder"):
            if identifiers:
                raise ValidationError("Mixed OCR selection scopes.")
            result = request_folder(request.POST["folder"])
        else:
            result = request_batch(identifiers)
    except (ValidationError, Http404):
        return render(
            request,
            "archive/ocr_batch_result.html",
            {
                "error": _(
                    "Ungültige oder leere OCR-Auswahl; höchstens 100 Versionen auswählen. "
                    "Größere Ordner in der Prüfwarteschlange gezielt auswählen."
                )
            },
            status=400,
        )
    return render(request, "archive/ocr_batch_result.html", {"result": result})
