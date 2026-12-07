"""Authenticated explicit selection of already inspected musical content."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive.content_services import ArchiveConflict
from apps.archive.models import ContentEdition
from apps.exports import content_export_services
from apps.exports.content_policy import plan


class ContentSelection(forms.Form):
    editions = forms.MultipleChoiceField(label=_("Inhaltsausgaben"), widget=forms.CheckboxSelectMultiple)
    variant = forms.ChoiceField(
        label=_("PDF-Ausgabeart"), choices=[("READING", _("Lese-PDF")), ("PRINT", _("Druck-PDF"))]
    )
    policy = forms.ChoiceField(
        label=_("Gemeinsame Quellseiten"),
        required=False,
        initial="REGIONS",
        choices=[
            ("REGIONS", _("Bestätigte Regionen extrahieren")),
            ("PAGES_ONCE", _("Vollständige Quellseite einmal erhalten")),
            ("PAGES_REPEAT", _("Vollständige Quellseite je Vorkommen wiederholen")),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        editions = (
            ContentEdition.objects.filter(arrangement__active=True, arrangement__work__active=True)
            .filter(Q(part=None) | Q(part__active=True, part__instrument__active=True))
            .select_related("arrangement__work", "part__instrument")
            .order_by("arrangement__work__title", "pk")[:501]
        )
        self.fields["editions"].choices = [
            (
                str(e.pk),
                (
                    f"{e.arrangement} · {e.part} · {e.pk}"
                    if e.part_id
                    else f"{e.arrangement} · {e.get_score_role_display()} · {e.pk}"
                ),
            )
            for e in editions
        ]


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def generate(request):
    form = ContentSelection(request.POST if request.method == "POST" else None)
    context, status = {"form": form}, 200
    if request.method == "POST" and form.is_valid():
        try:
            selected = content_export_services.report(form.cleaned_data["editions"])
            variant = form.cleaned_data["variant"]
            policy = form.cleaned_data["policy"] or "REGIONS"
            context.update(
                selected=selected,
                variant=variant,
                policy=policy,
                emitted_pages=sum(item["emit"] for pages in plan(selected, policy) for item in pages),
                token=content_export_services.token(selected, request.user, variant, policy),
            )
            if request.POST.get("action") == "authorize":
                run = content_export_services.authorize(
                    form.cleaned_data["editions"], request.POST.get("token", ""), request.user, variant, policy
                )
                return redirect("generation_detail", run.pk)
        except (ValidationError, ArchiveConflict, ObjectDoesNotExist, ValueError, OSError):
            context["error"] = _("Inhalte nicht bestätigt, geändert oder beschädigt; erneut auswählen und prüfen.")
            status = 409
    elif request.method == "POST":
        status = 400
    return render(request, "exports/content_selection.html", context, status=status)
