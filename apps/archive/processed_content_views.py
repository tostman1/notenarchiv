"""Functional, authenticated interface for processed content proposals."""

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive.preview_services import preview_file
from apps.archive.preview_views import preview_headers
from apps.archive.processed_content_models import SUPPORTED_PAGE_ALGORITHMS
from apps.archive.processed_content_services import propose_processed
from apps.archive.review_forms import RegionContentForm


class ProcessedProposalForm(RegionContentForm):
    selections = forms.JSONField(label=_("Geordnete Seiten und Bereiche (JSON)"), widget=forms.Textarea)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def propose(request, file_id):
    file = preview_file(file_id)
    if file.kind != "DERIVATIVE" or not hasattr(file, "enhancement_result"):
        raise Http404
    form = ProcessedProposalForm(
        request.POST if request.method == "POST" else None,
        initial={"expected_file_revision": file.revision, "source_version_id": file.source_version_id},
    )
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        try:
            revision = propose_processed(
                file.pk,
                values["edition"].pk,
                selections=values["selections"],
                expected_number=values["expected_edition_number"],
                expected_file_revision=values["expected_file_revision"],
                source_version_id=values["source_version_id"],
                actor=request.user,
            )
        except (ValidationError, ValueError, OSError, Http404):
            form.add_error(
                None, _("Vorschlag konnte nicht gespeichert werden. Ausgabe, Revision, Seite und Rahmen prüfen.")
            )
        else:
            return redirect("archive_preview:content_proposal_viewer", file_id=file.pk, revision_id=revision.pk)
    result = file.enhancement_result
    pages = []
    if result.request.algorithm in SUPPORTED_PAGE_ALGORITHMS:
        pages = [
            index
            for index, receipt in enumerate(result.pages, 1)
            if receipt.get("source_page") == index and receipt.get("geometry")
        ]
    return preview_headers(
        render(
            request, "archive/processed_content_proposal.html", {"file": file, "form": form, "processed_pages": pages}
        )
    )
