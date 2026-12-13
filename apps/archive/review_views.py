"""Thin authenticated review UI; GET/preview never changes workflow state."""

from contextlib import suppress
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.db.models import F, OuterRef, Q, Subquery, Window
from django.db.models.functions import RowNumber
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive import models as m
from apps.archive import ocr_runtime
from apps.archive import review_forms as forms
from apps.archive import review_services as services
from apps.archive.duplicate_observations import exact_source_matches
from apps.archive.index_presentation import CANDIDATES, REVIEW, review_page_value, review_scope
from apps.archive.review_presentation import EVENTS, REASONS
from apps.jobs.models import Job
from apps.jobs.presentation import ERRORS, describe

FORMS = {
    "save": forms.CorrectionForm,
    "inspect": forms.InspectionForm,
    "approve": forms.ApprovalForm,
    "reject": forms.RejectionForm,
}


def _presented_groups(groups, group_reasons):
    """Present immutable group proposals read-only; never assigns or approves."""
    presented = []
    for group in groups:
        presented.append(
            {
                "pages": group.pages,
                "work_id": group.work_id,
                "instrument_label": group.instrument.label if group.instrument else None,
                "conflict": group.conflict,
                "part_labels": list(group.part_labels),
                "reasons": [
                    group_reasons.get(reason, _("Erkennungsvorschlag; visuell prüfen")) for reason in group.reasons
                ],
            }
        )
    return presented


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def detail(request, file_id):
    try:
        file = services.review_file(file_id)
    except m.ArchiveFile.DoesNotExist:
        raise Http404 from None
    queue, state = review_scope(request.GET)
    legacy_page = review_page_value(request.GET.get("page"))
    explicit_source_page = "source_page" in request.GET
    source_page = review_page_value(request.GET.get("source_page")) if explicit_source_page else legacy_page
    if legacy_page and (state or explicit_source_page):
        state["page"] = legacy_page
    review_query = urlencode(state)
    review_context = f"?{review_query}" if review_query else ""
    detail_state = state.copy()
    # Legacy scoped links used page for both controls. Keep them usable.
    if source_page and (explicit_source_page or "page" not in state):
        detail_state["source_page"] = source_page
    current_url = reverse("archive_review_detail", args=[file.pk], query=detail_state)
    failed_form, status = None, 200
    if request.method == "POST":
        action = request.POST.get("action")
        if file.kind == "DERIVATIVE" and action not in FORMS:
            raise Http404
        if action == "dismiss_automatic_proposals":
            from apps.archive.proposal_dismissal_services import dismiss_proposals

            form = forms.ProposalDismissalForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Explicit rejection acknowledgement is required.")
                values = form.cleaned_data
                dismiss_proposals(
                    file.pk,
                    actor=request.user,
                    fingerprint=values["fingerprint"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Automatische Vorschläge nicht verworfen. Neu laden und Quellstand prüfen."))
            else:
                messages.success(
                    request, _("Aktuelle automatische Vorschläge verworfen. Originalseiten bleiben erhalten.")
                )
            return redirect(current_url)
        if action == "region_proposal":
            from apps.archive.region_proposal_services import apply_regions

            form = forms.RegionProposalForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Explicit visual boundary acknowledgement is required.")
                values = form.cleaned_data
                apply_regions(
                    file.pk,
                    page=values["page"] - 1,
                    fingerprint=values["fingerprint"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Regionsvorschläge nicht gespeichert. Neu laden und Quellstand prüfen."))
            else:
                messages.success(
                    request,
                    _(
                        "Unbestätigte Regionen gespeichert. "
                        "Reihenfolge, Zuordnung, Inspektion und Freigabe separat festlegen."
                    ),
                )
            return redirect(current_url)
        if action == "group_content":
            from apps.archive.group_proposal_services import apply_group

            form = forms.GroupContentForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid explicit group proposal.")
                values = form.cleaned_data
                apply_group(
                    file.pk,
                    fingerprint=values["fingerprint"],
                    edition_id=values["edition"].pk,
                    expected_edition_number=values["expected_edition_number"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(
                    request,
                    _("Gruppenvorschlag nicht gespeichert. Prüfseite neu laden; OCR, Ausgabe und Quellstand prüfen."),
                )
            else:
                messages.success(
                    request,
                    _("Gruppenseiten als unbestätigte Originalfolge gespeichert – keine Inspektion oder Freigabe."),
                )
            return redirect(current_url)
        if action == "content_edition_create":
            from apps.archive.region_sequence_services import create_content_edition

            form = forms.ContentEditionCreationForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid explicit edition identity.")
                values = form.cleaned_data
                create_content_edition(
                    arrangement_id=values["arrangement"].pk,
                    part_id=values["part"].pk if values["part"] else None,
                    score_role=values["score_role"] or None,
                    notation_completeness=values["notation_completeness"] or "UNKNOWN",
                    score_pitch=values["score_pitch"] or "UNKNOWN",
                    intended_usage=(values["intended_usage"] or "").strip(),
                    original_designation=(values["original_designation"] or "").strip(),
                    movement_coverage=values["movement_coverage"],
                )
            except (ValidationError, DatabaseError, ValueError):
                messages.error(
                    request, _("Inhaltsausgabe nicht angelegt. Arrangement, Stimme und Notentexttyp prüfen.")
                )
            else:
                messages.success(
                    request, _("Neue Inhaltsausgabe angelegt. Noch keine Inhalte, Inspektion oder Freigabe.")
                )
            return redirect(current_url)
        if action == "mixed_content":
            from apps.archive.mixed_sequence_services import propose_mixed_sequence

            form = forms.MixedContentForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid explicit mixed proposal.")
                values = form.cleaned_data
                propose_mixed_sequence(
                    file.pk,
                    edition_id=values["edition"].pk,
                    expected_edition_number=values["expected_edition_number"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                    occurrences=values["occurrences"],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Gemischte Inhaltsfolge nicht gespeichert. Auswahl und Quellstand prüfen."))
            else:
                messages.success(request, _("Gemischte Inhaltsfolge als Vorschlag gespeichert – keine Freigabe."))
            return redirect(current_url)
        if action == "whole_page_content":
            from apps.archive.whole_page_sequence_services import propose_whole_page_sequence

            form = forms.WholePageContentForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid intact-page proposal.")
                values = form.cleaned_data
                indices = values["page_numbers"]
                propose_whole_page_sequence(
                    file.pk,
                    edition_id=values["edition"].pk,
                    expected_edition_number=values["expected_edition_number"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                    page_indices=indices,
                    orientations=[values["orientation"]] * len(indices),
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(
                    request, _("Originalseitenfolge nicht gespeichert. Seiten, Ausgabe und Quellstand prüfen.")
                )
            else:
                messages.success(
                    request, _("Originalseitenfolge als Vorschlag gespeichert – keine automatische Freigabe.")
                )
            return redirect(current_url)
        if action == "region_content":
            from apps.archive.region_sequence_services import propose_region_sequence

            form = forms.RegionContentForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid content proposal.")
                values = form.cleaned_data
                region_slots = request.POST.getlist("region")
                rotation_slots = request.POST.getlist("orientation")
                if len(region_slots) > 16 or (rotation_slots and len(rotation_slots) != len(region_slots)):
                    raise ValidationError("Invalid occurrence orientations.")
                selected_regions = []
                selected_rotations = []
                for index, region_id in enumerate(region_slots):
                    if region_id:
                        rotation = rotation_slots[index] if rotation_slots else "0"
                        if rotation not in ("0", "90", "180", "270"):
                            raise ValidationError("Invalid occurrence orientation.")
                        selected_regions.append(region_id)
                        selected_rotations.append(int(rotation))
                propose_region_sequence(
                    file.pk,
                    edition_id=values["edition"].pk,
                    expected_edition_number=values["expected_edition_number"],
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                    region_revision_ids=selected_regions,
                    orientations=selected_rotations,
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(
                    request, _("Inhaltsvorschlag nicht gespeichert. Ausgabe, Revision und Quellstand prüfen.")
                )
            else:
                messages.success(request, _("Inhaltsvorschlag gespeichert – noch nicht inspiziert oder freigegeben."))
            return redirect(current_url)
        if action == "region_merge":
            from apps.archive.region_editor_services import merge_adjacent_regions

            form = forms.RegionMergeForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid explicit region merge.")
                values = form.cleaned_data
                merge_adjacent_regions(
                    file.pk,
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                    region_revision_ids=[values["first_region"], values["second_region"]],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Bereiche nicht vereinigt. Aktuelle Versionen und gemeinsame Kante prüfen."))
            else:
                messages.success(request, _("Neue vereinigte Region gespeichert – bisherige Regionen unverändert."))
            return redirect(current_url)
        if action == "region_split":
            from apps.archive.region_editor_services import split_rectangle

            selection_form = forms.OcrSelectionForm(request.POST)
            revision_form = forms.RegionRevisionForm(request.POST)
            split_form = forms.RegionSplitForm(request.POST)
            try:
                if not all(form.is_valid() for form in (selection_form, revision_form, split_form)):
                    raise ValidationError("Invalid explicit region split.")
                values = selection_form.cleaned_data
                split_rectangle(
                    file.pk,
                    expected_file_revision=revision_form.cleaned_data["expected_file_revision"],
                    source_version_id=revision_form.cleaned_data["source_version_id"],
                    selection={
                        "page": values["page"] - 1,
                        "box": [values[name] / 100 for name in ("left", "top", "right", "bottom")],
                    },
                    axis=split_form.cleaned_data["split_axis"],
                    fraction=split_form.cleaned_data["split_percent"] / 100,
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Bereich nicht geteilt. Quellstand, Grenzen und Teilungsposition prüfen."))
            else:
                messages.success(
                    request, _("Zwei neue Bereiche gespeichert – bestehende Bereiche und Freigaben unverändert.")
                )
            return redirect(current_url)
        if action == "region_save":
            from apps.archive.region_editor_services import save_rectangle

            selection_form = forms.OcrSelectionForm(request.POST)
            revision_form = forms.RegionRevisionForm(request.POST)
            try:
                if not selection_form.is_valid() or not revision_form.is_valid():
                    raise ValidationError("Invalid region edit.")
                values = selection_form.cleaned_data
                save_rectangle(
                    file.pk,
                    selection={
                        "page": values["page"] - 1,
                        "box": [values[name] / 100 for name in ("left", "top", "right", "bottom")],
                    },
                    **revision_form.cleaned_data,
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(request, _("Bereich nicht gespeichert. Quellstand und Grenzen prüfen; neu laden."))
            else:
                messages.success(request, _("Bereichsversion gespeichert – keine Zuordnung, Inspektion oder Freigabe."))
            return redirect(current_url)
        if action in ("ocr", "ocr_selection"):
            from apps.archive.ocr_services import request as request_ocr

            try:
                selection = None
                if action == "ocr_selection":
                    selection_form = forms.OcrSelectionForm(request.POST)
                    if not selection_form.is_valid():
                        raise ValidationError("Invalid OCR selection.")
                    values = selection_form.cleaned_data
                    selection = {
                        "page": values["page"] - 1,
                        "box": [values[name] / 100 for name in ("left", "top", "right", "bottom")],
                    }
                job = request_ocr(file.pk, selection=selection)
            except ocr_runtime.Unavailable as failure:
                messages.error(request, ERRORS[failure.code])
                return redirect(current_url)
            except (ValidationError, DatabaseError, ValueError, Http404):
                messages.error(
                    request, _("OCR-Auftrag nicht möglich. Dateistatus prüfen und bewusst erneut versuchen.")
                )
                return redirect(current_url)
            return redirect("job_detail", job_id=job.pk)
        if action == "page_classification":
            from apps.archive.page_classification_services import record_classification

            form = forms.PageClassificationForm(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Invalid explicit page classification.")
                values = form.cleaned_data
                record_classification(
                    file.pk,
                    page=values["page"],
                    classification=values["classification"],
                    actor=request.user,
                    expected_file_revision=values["expected_file_revision"],
                    source_version_id=values["source_version_id"],
                )
            except (ValidationError, DatabaseError, ValueError, OSError, Http404):
                messages.error(
                    request, _("Seitenklassifikation nicht gespeichert. Prüfseite neu laden und Quellstand prüfen.")
                )
            else:
                messages.success(
                    request,
                    _(
                        "Manuelle Seitenklassifikation gespeichert – keine Änderung von Quelle, Ausgabe, "
                        "Reihenfolge oder Freigabe. Die vorherigen Einträge bleiben als Geschichte erhalten."
                    ),
                )
            return redirect(current_url)
        if action not in FORMS:
            raise Http404
        failed_form = FORMS[action](request.POST, auto_id=action + "_%s")
        if failed_form.is_valid():
            try:
                result = services.act(file, action, failed_form.cleaned_data, request.user)
            except DatabaseError:
                failed_form.add_error(
                    None, _("Datenbank momentan belegt. Prüfseite neu laden und den Auftrag bewusst erneut versuchen.")
                )
                status = 409
            except (ValidationError, ValueError, OSError, Http404):
                failed_form.add_error(
                    None,
                    _(
                        "Prüfstand oder Dateistatus ungültig. Neu laden, Zuordnung speichern "
                        "und diese Version erneut prüfen."
                    ),
                )
                status = 409
            else:
                text = {
                    "save": _("Zuordnung gespeichert. Diese neue Zuordnung muss visuell geprüft werden."),
                    "inspect": _("Ihre ausdrückliche visuelle Prüfung ist für diese Version gespeichert."),
                    "approve": _("Freigabe beauftragt. Nutzbar erst nach erfolgreicher, verifizierter Publikation."),
                    "reject": _("Vorschlag verworfen. Datei und Prüfgeschichte bleiben erhalten."),
                }
                messages.success(request, text[action])
                if isinstance(result, Job):
                    return redirect("job_detail", job_id=result.pk)
                return redirect(current_url)
        else:
            status = 400
        file = services.review_file(file.pk)
    proposal = file.current_proposal
    if file.kind == "DERIVATIVE":
        from apps.archive.enhancement_views import WARNINGS

        initial = {
            "expected_revision": file.revision,
            "source_version": file.source_version_id,
            "sha256": file.sha256,
            "proposal": file.current_proposal_id,
        }
        if proposal:
            parts = list(proposal.parts.select_related("part__instrument"))
            initial.update(
                arrangement=proposal.arrangement_id,
                parts=[entry.part_id for entry in parts],
                instruments=list({entry.part.instrument_id for entry in parts}),
            )
        evidence = file.enhancement_result
        return render(
            request,
            "archive/enhancement_review.html",
            {
                "file": file,
                "proposal": proposal,
                "evidence": evidence,
                "review_context": review_context,
                "failed_form": failed_form,
                "warnings": [
                    (index, WARNINGS[code])
                    for index, page in enumerate(evidence.pages, 1)
                    for code in page["warnings"]
                    if code in WARNINGS
                ],
                "review_forms": [
                    (action, form(initial=initial, auto_id=action + "_%s")) for action, form in FORMS.items()
                ],
                "inspected": bool(
                    proposal
                    and proposal.inspections.filter(reviewer=request.user, inspected_sha256=file.sha256).exists()
                ),
            },
            status=status,
        )
    from core.page_geometry import DisplayTransform, PageGeometry

    latest_region = m.PageRegionRevision.objects.filter(region_id=OuterRef("region_id")).order_by("-number")
    regions = list(
        m.PageRegionRevision.objects.filter(
            region__source_page__source_version_id=file.source_version_id,
            pk=Subquery(latest_region.values("pk")[:1]),
        )
        .select_related("region__source_page")
        .order_by("region__source_page__page_index", "region_id")[:20]
    )
    for region in regions:
        page = region.region.source_page
        geometry = PageGeometry(page.media_box, page.original_crop_box, page.rotation, page.user_unit)
        transform = DisplayTransform(geometry, 1)
        width, height = geometry.display_points
        left, bottom, right, top = region.bounds_points
        corners = [transform.to_pixels([x, y]) for x in (left, right) for y in (bottom, top)]
        region.display_box = [
            min(p[0] for p in corners) / width * 100,
            min(p[1] for p in corners) / height * 100,
            max(p[0] for p in corners) / width * 100,
            max(p[1] for p in corners) / height * 100,
        ]
        region.page_number = page.page_index + 1
    initial = {
        "expected_revision": file.revision,
        "source_version": file.source_version_id,
        "sha256": file.sha256,
        "proposal": file.current_proposal_id,
    }
    if proposal:
        parts = list(proposal.parts.select_related("part__instrument"))
        initial.update(
            arrangement=proposal.arrangement_id,
            parts=[entry.part_id for entry in parts],
            instruments=list({entry.part.instrument_id for entry in parts}),
        )
    else:
        parts = []
    candidates = list(
        file.candidates.select_related("proposed_arrangement__work", "proposed_work")
        .prefetch_related("parts__part__instrument")
        .order_by("-created_at")[:10]
    )
    evidence_by_key = {
        evidence.cache_key: evidence
        for evidence in m.OcrPageEvidence.objects.filter(
            source_version_id=file.source_version_id,
            cache_key__in=[candidate.rule_version for candidate in candidates if candidate.method == "OCR"],
        )
    }
    heading_rules = None
    if evidence_by_key:
        from apps.archive.recognition import build_rule_set

        heading_rules = build_rule_set()
    for candidate in candidates:
        candidate.compound_headings = []
        candidate.printed_titles = []
        candidate.printed_metadata = []
        candidate.ocr_evidence = evidence_by_key.get(candidate.rule_version) if candidate.method == "OCR" else None
        if candidate.ocr_evidence:
            candidate.ocr_words = candidate.ocr_evidence.evidence.get("words", [])[:100]
            candidate.source_page_number = candidate.ocr_evidence.page + 1
            from apps.archive.printed_metadata import observations

            with suppress(ValueError):
                candidate.printed_metadata = observations(candidate.ocr_evidence.evidence)
            if candidate.ocr_evidence.evidence.get("rules") == heading_rules.version:
                from apps.archive.compound_recognition import headings, printed_title_observations

                # Historical evidence remains readable even if its shape
                # cannot support additional compound observations.
                with suppress(ValueError):
                    candidate.compound_headings = headings(candidate.ocr_evidence.evidence, heading_rules)[:16]
                # Separate unknown-title hints: explicit labels only, pixel
                # boxes for OCR words and pdf_text provenance for independent
                # PDF text lines. Never duplicates a known heading and never
                # changes catalog, work, assignment or group evidence.
                with suppress(ValueError):
                    candidate.printed_titles = printed_title_observations(
                        candidate.ocr_evidence.evidence, heading_rules
                    )[:16]
        candidate.reason_labels = [
            REASONS.get(reason, _("Erkennung unsicher; Inhalt und Zuordnung manuell prüfen."))
            for reason in candidate.reasons
        ]
    audit = list(file.auditevent_set.select_related("actor").order_by("-created_at")[:25])
    from apps.archive.raster_review import selected_rows

    group_reasons = {
        "work_heading": _("Eindeutig bekannte Werküberschrift als unsicherer Gruppenbeginn"),
        "continuation_without_heading": _("Mögliche Fortsetzung ohne wiederholte Überschrift"),
        "continuation_uncertain": _("Mögliche Fortsetzung; fehlende wiederholte Überschrift oder Stimmangabe"),
        "part_context_conflict": _("Widersprüchliche oder mehrere Stimmen/Kontexte; nicht automatisch vereinigt"),
        "repeated_work_heading": _("Gleiche Werküberschrift wiederholt"),
        "compound_or_ambiguous_page": _("Mehrere Überschriften oder unklare Werkidentität; nicht automatisch teilen"),
        "unidentified_page": _("Keine eindeutig bekannte Werküberschrift"),
        "blank_page": _("Unsicherer Leerseitenvorschlag aus weißem Raster; nicht automatisch entfernen"),
        "cover_page": _("Als Deckblatt klassifiziert; nicht automatisch entfernen"),
    }
    automatic_groups = []
    cover_instrument_hint = None
    raster_review_rows = selected_rows(file)
    from apps.archive.recognition import build_rule_set
    from apps.archive.score_observations import score_sequence

    score_hints = []
    with suppress(ValueError):
        score_hints = score_sequence(
            (row.evidence_row.evidence for row in raster_review_rows if row.evidence_row is not None),
            build_rule_set(),
        )
    from apps.archive.proposal_dismissal_services import current_dismissal, proposal_set

    dismissal_fingerprint = None
    with suppress(ValidationError, Http404, ValueError):
        dismissal_fingerprint = proposal_set(file, rows=raster_review_rows)
    dismissal = current_dismissal(file, fingerprint=dismissal_fingerprint) if dismissal_fingerprint else None
    dismissal_form = (
        forms.ProposalDismissalForm(
            initial={
                "fingerprint": dismissal_fingerprint,
                "expected_file_revision": file.revision,
                "source_version_id": file.source_version_id,
            },
            auto_id="dismissal_%s",
        )
        if dismissal_fingerprint and dismissal is None
        else None
    )
    from apps.archive.region_proposal_services import region_choices

    region_application_choices = [
        {
            "number": page + 1,
            "form": forms.RegionProposalForm(
                initial={
                    "page": page + 1,
                    "fingerprint": fingerprint,
                    "expected_file_revision": file.revision,
                    "source_version_id": file.source_version_id,
                },
                auto_id=f"region_hint_{page}_%s",
            ),
        }
        for page, boxes, fingerprint in region_choices(file, raster_review_rows)
        if dismissal is None
    ]
    raster_hints = []
    raster_conflicts = []
    repeated_rasters = []
    region_hints = []
    digest_groups = {}
    for row in raster_review_rows:
        from apps.archive.region_observations import region_boxes

        boxes = region_boxes(row.evidence_row.evidence) if row.evidence_row is not None else ()
        if boxes:
            region_hints.append({"number": row.page + 1, "boxes": boxes})
        observation = row.observation
        if cover_instrument_hint is None and observation.page == 0:
            instrument = observation.instrument
            if instrument is not None and instrument.provenance == "cover_hint" and instrument.conflict is False:
                # Cover-only instrument: a separate provenance-bearing hint for
                # the document. It never classifies the cover and never
                # overwrites explicit page values.
                cover_instrument_hint = {"label": instrument.label, "page": 0, "provenance": "cover_hint"}
        raster = row.raster
        if raster is None:
            continue
        page_number = row.page + 1
        hint = {"page": row.page, "number": page_number, "width": raster.width, "height": raster.height}
        if raster.conflict:
            # A text/OCR conflict opposes the white raster and is always shown
            # prominently; the page keeps all of its ordinary evidence.
            raster_conflicts.append(hint)
        elif raster.blank_candidate:
            raster_hints.append(hint)
        digest_groups.setdefault((raster.width, raster.height, raster.pixel_sha256), []).append(page_number)
    for width, height, digest in sorted(digest_groups, key=lambda item: (item[0], item[1], item[2])):
        numbers = digest_groups[(width, height, digest)]
        if len(numbers) >= 2:
            repeated_rasters.append(
                {
                    "width": width,
                    "height": height,
                    "pixel_sha256": digest,
                    "pages": [{"page": number - 1, "number": number} for number in sorted(set(numbers))[:50]],
                }
            )
    all_source_pages = list(
        m.SourcePage.objects.filter(source_version_id=file.source_version_id).order_by("page_index")[:500]
    )
    available_pages = {source_page.page_index + 1 for source_page in all_source_pages}
    initial_page = int(source_page or "1")
    if initial_page not in available_pages:
        initial_page = 1
    retain_page = request.GET.get("retain") == "1" and any(
        item["number"] == initial_page for group in repeated_rasters for item in group["pages"]
    )
    # Bound AFTER selecting history per page, not by globally truncating rows:
    # a heavily edited page must never hide another page's current manual state.
    manual_history = {}
    labels = dict(forms.PageClassificationForm.base_fields["classification"].choices)
    for row in (
        m.SourcePageClassification.objects.select_related("actor", "source_page")
        .filter(source_page_id__in=[page.pk for page in all_source_pages])
        .annotate(
            history_rank=Window(
                expression=RowNumber(),
                partition_by=[F("source_page_id")],
                order_by=[F("created_at").desc(), F("id").desc()],
            )
        )
        .filter(history_rank__lte=5)
        .order_by("source_page__page_index", "-created_at", "-id")
    ):
        row.state_label = labels[row.classification]
        manual_history.setdefault(row.source_page_id, []).append(row)
    blank_hint_pages = {hint["page"] for hint in raster_hints}
    classification_forms = {}
    for page in all_source_pages:
        history = manual_history.get(page.pk, [])
        latest = history[0] if history else None
        classification_forms[page.page_index] = {
            "form": forms.PageClassificationForm(
                initial={
                    "page": page.page_index,
                    "classification": latest.classification if latest else "UNKNOWN",
                    "expected_file_revision": file.revision,
                    "source_version_id": file.source_version_id,
                },
                auto_id=f"page_class_{page.page_index}_%s",
            ),
            "latest": latest,
            "history": history,
            "number": page.page_index + 1,
            "blank_hint": page.page_index in blank_hint_pages,
        }
    from apps.archive.group_proposal_services import group_choices

    for index, (group, fingerprint) in enumerate(group_choices(file, raster_review_rows)):
        if index >= 50:
            break
        presented = _presented_groups([group], group_reasons)[0]
        if fingerprint and dismissal is None:
            presented["content_form"] = forms.GroupContentForm(
                initial={
                    "fingerprint": fingerprint,
                    "expected_file_revision": file.revision,
                    "source_version_id": file.source_version_id,
                },
                auto_id=f"group_{index}_%s",
            )
        automatic_groups.append(presented)
    from apps.archive.content_preview_services import proposal_context
    from apps.archive.models import ContentEditionRevision

    content_proposals = []
    for revision in (
        ContentEditionRevision.objects.filter(references__archive_file=file)
        .distinct()
        .order_by("-created_at", "-pk")[:20]
    ):
        with suppress(Http404, ValidationError, ValueError):
            proposal_context(file, revision.pk)
            content_proposals.append(revision)
    for event in audit:
        event.event_label = EVENTS.get(event.event, _("Archivstatus aktualisiert"))
    inspected = bool(
        proposal
        and proposal.inspections.filter(
            reviewer=request.user, inspected_sha256=file.sha256, explicit_attestation=True
        ).exists()
    )
    jobs = [describe(operation.job) for operation in file.operations.select_related("job").order_by("-created_at")[:10]]
    file.review_label = REVIEW.get(
        file.review_state, _("Bestätigt") if file.review_state == "CONFIRMED" else _("Zurückgezogen")
    )
    file.candidate_label = CANDIDATES[file.candidate_state]
    previous = queue.filter(Q(created_at__lt=file.created_at) | Q(created_at=file.created_at, pk__lt=file.pk)).last()
    following = queue.filter(Q(created_at__gt=file.created_at) | Q(created_at=file.created_at, pk__gt=file.pk)).first()
    response = render(
        request,
        "archive/review_detail.html",
        {
            "file": file,
            "exact_sources": exact_source_matches(file),
            "proposal": proposal,
            "parts": parts,
            "candidates": candidates,
            "automatic_groups": automatic_groups,
            "proposal_dismissal": dismissal,
            "proposal_dismissal_form": dismissal_form,
            "proposal_dismissal_history": file.proposal_dismissals.select_related("actor").order_by(
                "-created_at", "-id"
            )[:10],
            "cover_instrument_hint": cover_instrument_hint,
            "raster_hints": raster_hints,
            "score_hints": score_hints,
            "classification_forms": classification_forms,
            "raster_conflicts": raster_conflicts,
            "repeated_rasters": repeated_rasters,
            "region_hints": region_hints,
            "region_application_choices": region_application_choices,
            "initial_page": initial_page,
            "retain_page": retain_page,
            "ocr_selection": forms.OcrSelectionForm(initial={"page": initial_page}),
            "ocr_notice": ERRORS.get(ocr_runtime.problem()),
            "region_split": forms.RegionSplitForm(),
            "region_merge": forms.RegionMergeForm(
                initial={"expected_file_revision": file.revision, "source_version_id": file.source_version_id},
                auto_id="merge_%s",
            ),
            "region_revision": forms.RegionRevisionForm(
                initial={"expected_file_revision": file.revision, "source_version_id": file.source_version_id}
            ),
            "regions": regions,
            "content_proposals": content_proposals,
            "content_edition_creation": forms.ContentEditionCreationForm(auto_id="content_edition_%s"),
            "mixed_pages": m.SourcePage.objects.filter(source_version_id=file.source_version_id).order_by("page_index")[
                :500
            ],
            "mixed_content": forms.MixedContentForm(
                initial={"expected_file_revision": file.revision, "source_version_id": file.source_version_id},
                auto_id="mixed_content_%s",
            ),
            "whole_page_content": forms.WholePageContentForm(
                initial={
                    "expected_file_revision": file.revision,
                    "source_version_id": file.source_version_id,
                    "page_numbers": str(initial_page) if retain_page else "",
                },
                auto_id="whole_page_%s",
            ),
            "region_content": forms.RegionContentForm(
                initial={"expected_file_revision": file.revision, "source_version_id": file.source_version_id}
            ),
            "inspected": inspected,
            "jobs": jobs,
            "failed_form": failed_form,
            "correction": forms.CorrectionForm(initial=initial, auto_id="correction_%s"),
            "inspection": forms.InspectionForm(initial=initial, auto_id="inspection_%s"),
            "approval": forms.ApprovalForm(initial=initial, auto_id="approval_%s"),
            "rejection": forms.RejectionForm(initial=initial, auto_id="rejection_%s"),
            "audit": audit,
            "previous": previous,
            "following": following,
            "review_context": review_context,
            "review_query": review_query,
        },
        status=status,
    )
    response["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; worker-src 'self'; connect-src 'self'; "
        "style-src 'self'; img-src 'self' blob: data:; font-src 'self' blob:; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    return response
