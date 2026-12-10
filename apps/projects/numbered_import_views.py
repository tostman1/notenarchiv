"""Thin authenticated German review/capture/confirmation screens."""

from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.archive.models import IndexScan
from apps.projects import models as m
from apps.projects import numbered_import as adapter
from apps.projects import numbered_import_snapshots as snapshots
from apps.projects.numbered_import_confirmation import confirm_import, validate_receipt
from apps.projects.numbered_import_decision_validation import validate_decision
from apps.projects.numbered_import_decisions import capture_decisions
from apps.projects.numbered_import_forms import CaptureForm, ConfirmationForm, DecisionForm
from apps.projects.numbered_import_models import validate_catalog_pins
from apps.projects.services import ProjectConflict
from core.numbered_folders import CANDIDATE


def _failure(form, error):
    form.add_error(
        None,
        _(
            "Import nicht übernommen: Projekt, Entscheidung oder Inventarevidenz ungültig oder inzwischen geändert. "
            "Bitte neu prüfen."
        ),
    )
    return 409 if isinstance(error, ProjectConflict) else 400


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def overview(request, project_id):
    project = get_object_or_404(m.Project, pk=project_id, status="ACTIVE")
    form = CaptureForm(
        request.POST if request.method == "POST" else None, initial={"expected_revision": project.revision}
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                proposal = snapshots.capture_proposal(
                    project.pk,
                    form.cleaned_data["scan"],
                    actor=request.user,
                    expected_revision=form.cleaned_data["expected_revision"],
                )
            except (ValidationError, adapter.ProposalError) as error:
                status = _failure(form, error)
            else:
                return redirect("project_numbered_decisions", project_id=project.pk, proposal_id=proposal.pk)
    scans = Paginator(IndexScan.objects.filter(completed=True, inventory_ready=True).order_by("-created_at"), 25)
    proposals = Paginator(project.numbered_imports.order_by("-created_at"), 25)
    return render(
        request,
        "projects/numbered_import.html",
        {
            "project": project,
            "form": form,
            "scans": scans.get_page(request.GET.get("page")),
            "proposals": proposals.get_page(request.GET.get("captures")),
        },
        status=status,
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def decisions(request, project_id, proposal_id):
    project = get_object_or_404(m.Project, pk=project_id)
    proposal = get_object_or_404(m.NumberedImportProposal, pk=proposal_id, project=project)
    status = 200
    form = None
    current = None
    reason, _unused = snapshots.validate_current(proposal.pk)
    if reason == snapshots.OK:
        try:
            current = adapter.build_indexed_proposal(proposal.index_scan_id)
            rejected = {
                reference.index_entry_id for reference in current.entries if reference.status == adapter.REJECTED
            }
            eligible = [reference for reference in current.entries if reference.status == adapter.ELIGIBLE]
            rejected.update(
                reference.index_entry_id
                for reference, entry in zip(eligible, current.proposal.entries, strict=True)
                if entry.status != CANDIDATE
            )
            excluded = [
                (reference.index_entry_id, reference.original_path)
                for reference in current.entries
                if reference.index_entry_id in rejected
            ]
            form = DecisionForm(
                request.POST if request.method == "POST" else None,
                planner=current.proposal,
                excluded=excluded,
                initial={"expected_revision": proposal.captured_project_revision},
            )
        except (ValidationError, adapter.ProposalError, ValueError):
            status = 409
    else:
        status = 409
    if request.method == "POST" and form:
        status = 400
        if form.is_valid():
            data = form.cleaned_data
            try:
                decision = capture_decisions(
                    proposal.pk,
                    actor=request.user,
                    expected_revision=data["expected_revision"],
                    mode=data["mode"],
                    decisions=data["decisions"],
                    conflict_acks=data["conflict_acks"],
                    renumber_ack=data["renumber_ack"],
                    excluded_evidence_ids=set(data["excluded"]),
                )
            except ValidationError as error:
                status = _failure(form, error)
            else:
                return redirect("project_numbered_confirm", project_id=project.pk, decision_id=decision.pk)
    return render(
        request,
        "projects/numbered_decisions.html",
        {
            "project": project,
            "proposal": proposal,
            "form": form,
            "current": current,
            "evidence": proposal.evidence.order_by("ordinal")[:10_000],
            "decisions": Paginator(proposal.decisions.order_by("-created_at"), 25).get_page(request.GET.get("page")),
        },
        status=status,
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def confirmation(request, project_id, decision_id):
    project = get_object_or_404(m.Project, pk=project_id)
    decision = get_object_or_404(m.NumberedImportDecision, pk=decision_id, proposal__project=project)
    receipt = m.NumberedImportReceipt.objects.filter(decision=decision).first()
    form = ConfirmationForm(
        request.POST if request.method == "POST" else None,
        initial={
            "expected_revision": decision.proposal.captured_project_revision,
            "token": receipt.token if receipt else uuid4(),
            "decision_digest": decision.digest,
        },
    )
    status = 200
    current = True
    corrupt_receipt = False
    try:
        if receipt:
            validate_receipt(receipt)
        else:
            validate_decision(decision.pk)
    except ValidationError:
        current = False
        corrupt_receipt = receipt is not None
        receipt = None
        status = 409
    pins = {}
    try:
        validate_catalog_pins(decision.catalog_pins)
    except ValidationError:
        pass
    else:
        pins = {row["arrangement_id"]: row for row in decision.catalog_pins["arrangements"]}
    slots = [
        {"source_number": slot.source_number, "reserve": slot.reserve, "identity": pins.get(str(slot.arrangement_id))}
        for slot in decision.slots.order_by("order")[:1000]
    ]
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                receipt = confirm_import(
                    project.pk,
                    decision.proposal_id,
                    decision.pk,
                    actor=request.user,
                    **{key: form.cleaned_data[key] for key in ("expected_revision", "token", "decision_digest")},
                )
            except ValidationError as error:
                status = _failure(form, error)
            else:
                return redirect("project_numbered_confirm", project_id=project.pk, decision_id=decision.pk)
    return render(
        request,
        "projects/numbered_confirmation.html",
        {
            "project": project,
            "decision": decision,
            "form": form,
            "receipt": receipt,
            "current": current,
            "slots": slots,
            "corrupt_receipt": corrupt_receipt,
        },
        status=status,
    )
