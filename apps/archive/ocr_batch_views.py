"""Authenticated explicit OCR selection, separate from inspected batch approval."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.archive.ocr_batch_services import request_batch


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
        result = request_batch(identifiers)
    except ValidationError:
        return render(
            request,
            "archive/ocr_batch_result.html",
            {"error": _("Ungültige OCR-Auswahl; höchstens 100 Versionen auswählen.")},
            status=400,
        )
    return render(request, "archive/ocr_batch_result.html", {"result": result})
