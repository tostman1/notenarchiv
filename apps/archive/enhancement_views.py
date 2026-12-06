"""Authenticated per-page comparisons and explicit enhancement requests."""

import base64
import os
from io import BytesIO
from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.archive import enhancement_services as services
from apps.archive.models import ArchiveFile, EnhancementProfile
from apps.archive.preview_services import preview_bytes
from apps.archive.preview_views import preview_headers
from core.locking import ProcessLock
from core.pdf import Limits, Processor
from core.pdf.enhancement import page
from core.scan_enhancement import DEFAULTS, validate

WARNINGS = {
    "SKEW_UNCERTAIN": _("Keine ausreichend eindeutige Schräglage erkannt. Ausrichtung beibehalten."),
    "CROP_NO_CONTENT": _("Kein Inhalt erkannt. Seitenrand beibehalten."),
    "REVIEW_BACKGROUND_ADJUSTMENTS": _(
        "Hintergrund angepasst. Helle Markierungen und Handschrift mit dem Original vergleichen."
    ),
}


class EnhancementForm(forms.Form):
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    page_number = forms.IntegerField(label=_("Vorschauseite"), min_value=1, max_value=500, initial=1)
    name = forms.CharField(label=_("Name für neues Profil"), required=False, max_length=80)
    deskew = forms.BooleanField(label=_("Notensysteme geraderichten"), required=False)
    max_skew = forms.FloatField(label=_("Maximale Korrektur (Grad)"), min_value=0.5, max_value=5)
    noise = forms.BooleanField(label=_("Helle einzelne Störpixel abschwächen"), required=False)
    shadow = forms.BooleanField(label=_("Helle Hintergrundschatten mindern"), required=False)
    contrast = forms.BooleanField(label=_("Kontrast im hellen Hintergrund erhöhen"), required=False)
    strength = forms.IntegerField(label=_("Stärke der Hintergrundkorrektur (%)"), min_value=1, max_value=50)
    crop = forms.BooleanField(label=_("Rein weiße Ränder kürzen"), required=False)
    padding_mm = forms.FloatField(label=_("Rand beim Beschnitt (mm)"), min_value=0, max_value=30)
    width_mm = forms.FloatField(label=_("Optionale Zielbreite (mm)"), required=False, min_value=30, max_value=600)
    height_mm = forms.FloatField(label=_("Optionale Zielhöhe (mm)"), required=False, min_value=30, max_value=600)

    def clean(self):
        data = super().clean()
        if DEFAULTS.keys() <= data.keys():
            try:
                data["configuration"] = validate({key: data[key] for key in DEFAULTS})
            except ValueError as exc:
                raise ValidationError(_("Breite und Höhe gemeinsam angeben und die Grenzwerte prüfen.")) from exc
        return data


@never_cache
@login_required
@require_GET
def listing(request):
    files = (
        ArchiveFile.objects.filter(
            kind="BASE",
            publication_state="AVAILABLE",
            review_state__in=["PENDING", "APPROVAL_REQUESTED", "CONFIRMED"],
        )
        .select_related("source_version__source_file")
        .order_by("-created_at", "pk")[:50]
    )
    return render(request, "archive/enhancement_list.html", {"files": files})


def _compare(file, number, configuration):
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(scratch, limits=Limits(max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600)))
        source = preview_bytes(file)
        geometry = processor.inspect(source).pages
        if not 1 <= number <= len(geometry):
            raise ValidationError("Preview page is unavailable.")
        original, result = page(processor, source, geometry[number - 1], number - 1, configuration)
        output = BytesIO()
        result.image.save(output, format="PNG")
        return {
            "before": base64.b64encode(original).decode("ascii"),
            "after": base64.b64encode(output.getvalue()).decode("ascii"),
            "warnings": [WARNINGS[code] for code in result.warnings],
            "correction": result.correction,
        }


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def editor(request, file_id):
    try:
        file = services.source_file(file_id)
    except (ArchiveFile.DoesNotExist, ValidationError):
        raise Http404 from None
    chosen = None
    if request.GET.get("profile"):
        try:
            chosen = get_object_or_404(EnhancementProfile, pk=request.GET["profile"])
        except ValidationError:
            raise Http404 from None
    form = EnhancementForm(
        request.POST if request.method == "POST" else None,
        initial=(chosen.configuration if chosen else DEFAULTS) | {"revision": file.revision},
    )
    compare = None
    if request.method == "POST" and form.is_valid():
        action, data = request.POST.get("action"), form.cleaned_data
        try:
            if data["revision"] != file.revision:
                raise ValidationError("Source changed.")
            if action == "profile" and data["name"].strip():
                profile = EnhancementProfile.objects.create(
                    name=data["name"].strip(), configuration=data["configuration"]
                )
                response = redirect("archive_enhancement", file_id=file.pk)
                response["Location"] += f"?profile={profile.pk}"
                return response
            if action == "compare":
                compare = _compare(file, data["page_number"], data["configuration"])
            elif action == "create":
                name = chosen.name if chosen and chosen.configuration == data["configuration"] else "Custom"
                job = services.enqueue(file, data["configuration"], name, actor=request.user)
                return redirect("job_detail", job.pk)
            else:
                form.add_error("name", _("Bitte einen Namen für das Profil eingeben."))
        except (ValidationError, OSError, ValueError, IntegrityError):
            form.add_error(
                None, _("Aufbereitung nicht verfügbar. Dateistand, Seite, Profilname oder Archiv-Worker prüfen.")
            )
    return preview_headers(
        render(
            request,
            "archive/enhancement.html",
            {
                "file": file,
                "form": form,
                "compare": compare,
                "publication_supported": os.name == "posix",
                "profiles": EnhancementProfile.objects.order_by("name", "pk")[:50],
                "profile": chosen,
            },
        )
    )
