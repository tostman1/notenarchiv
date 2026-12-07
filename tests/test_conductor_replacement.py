"""Updated score insertion at real confirmation, snapshot and artifact boundaries."""

import hashlib
import json
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from pypdf import PdfReader, PdfWriter

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage, LogicalPageRevision
from apps.catalog.models import Arrangement
from apps.exports import generation, reprint
from apps.exports.conductor_export_services import authorize, report, token
from apps.exports.models import ExportCompletion, ExportStage
from apps.exports.snapshot_services import load_pinned_inputs
from apps.jobs.models import Job, OperationIntent
from apps.projects import list_services
from apps.projects.conductor_services import add_conductor, choose_score
from apps.projects.models import Project
from apps.projects.preflight_services import fingerprint
from core.pdf.layout import LogicalPage as PrintPage
from core.pdf.layout import LogicalPiece, plan
from core.pdf.types import PageInfo
from tests.test_conductor_publication import context_for
from tests.test_resolution import resolver_inputs as project_inputs

resolver_inputs = project_inputs


@pytest.fixture
def score_history(resolver_inputs, settings, tmp_path):
    actor, project, arrangement, _, _, positions, first, second, *_ = resolver_inputs
    settings.EXPORT_DIR = tmp_path / "synthetic-export-receipts"
    settings.EXPORT_DIR.mkdir()

    def revision(edition, source=first, *, confirmed=True):
        page = LogicalPageRevision.objects.create(
            logical_page=LogicalPage.objects.create(), number=1, source_page=source.source_version.pages.first()
        )
        current = edition.revisions.order_by("-number").values_list("number", flat=True).first() or 0
        proposed = propose_content(edition.pk, expected_number=current, inputs=[(page.pk, source.pk)])
        if confirmed:
            inspection = inspect_content(
                proposed.pk, actor=actor, expected_fingerprint=proposed.fingerprint, visually_reviewed=True
            )
            confirm_content(inspection.pk, actor=actor)
        return proposed

    def edition(**metadata):
        value = ContentEdition.objects.create(
            arrangement=metadata.pop("arrangement", arrangement),
            **({"score_role": "FULL", "notation_completeness": "FULL", "score_pitch": "CONCERT"} | metadata),
        )
        revision(value)
        return value

    def conductor(owner=project):
        owner.refresh_from_db()
        return add_conductor(
            owner.pk, actor=actor, expected_revision=owner.revision, display_name="Synthetic replacement conductor"
        )

    selected = edition()
    recipient = conductor()

    def choose(value, *, person=recipient, position=None):
        owner = person.project
        owner.refresh_from_db()
        return choose_score(
            person.pk,
            value.arrangement_id,
            actor=actor,
            expected_revision=owner.revision,
            position_id=position,
            edition_id=value.pk,
            score_role=value.score_role,
        )

    def artifact(*, person=recipient, variant="PRINT", geometry=None):
        payload = report(person.project_id, person.pk)
        missing = [
            f"{cell['position_id']}:{cell['participant_id']}"
            for cell in payload["cells"]
            if cell["status"] == "MISSING"
        ]
        run = authorize(
            person.project_id,
            person.pk,
            token(payload, actor),
            actor=actor,
            acknowledgements=missing,
            output_variant=variant,
        )
        page = first.source_version.pages.first()
        info = PageInfo(
            tuple(page.media_box),
            tuple(page.effective_crop_box),
            page.user_unit,
            page.rotation,
            first.source_version.page_info[page.page_index]["width_points"],
            first.source_version.page_info[page.page_index]["height_points"],
        )
        info = geometry or info
        logical = tuple(
            LogicalPiece(
                f"position:{row['order']}",
                "MUSIC" if cell["status"] == "AVAILABLE" else cell["status"],
                () if cell["status"] == "RESERVE" else (PrintPage("synthetic-reading", index, info),),
            )
            for index, (row, cell) in enumerate(
                zip(run.snapshot.payload["positions"], run.snapshot.payload["cells"], strict=True)
            )
        )
        physical = plan(logical, preserve_original=True)
        writer = PdfWriter()
        for face in physical.sheets:
            writer.add_blank_page(width=face.width_points, height=face.height_points)
        output = BytesIO()
        writer.write(output)
        data = output.getvalue()
        context = context_for(run)
        publication = generation._plan(context, run.snapshot, run.snapshot.payload["participants"][0])
        # Synthetic receipt evidence, not a managed filesystem publication or worker proof.
        stage = ExportStage.objects.create(
            publication=publication,
            attempt=1,
            sha256=hashlib.sha256(data).hexdigest(),
            byte_size=len(data),
            manifest={
                "kind": "CONDUCTOR",
                "snapshot_id": str(run.snapshot_id),
                "snapshot_sha256": run.snapshot.sha256,
                "participant_id": None,
                "conductor_id": str(person.pk),
                "page_count": len(physical.sheets),
                "print_plan": json.loads(json.dumps(physical.manifest())),
            },
        )
        intent = OperationIntent.objects.create(
            job=run.job,
            key=publication.effect_key,
            attempt=1,
            state="APPLIED",
            payload={"publication": str(publication.pk)},
            result=stage.receipt,
        )
        generation.acknowledge(context, intent)
        result = run.artifacts.get()
        inventory = generation.inventory(run)
        ExportCompletion.objects.create(run=run, inventory=inventory, sha256=fingerprint(inventory))
        Job.objects.filter(pk=run.job_id).update(status="SUCCEEDED")
        run.job.refresh_from_db()
        assert generation.is_complete(run)
        path = settings.EXPORT_DIR / result.relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return result

    choose(selected)
    original = artifact()
    return SimpleNamespace(
        actor=actor,
        project=project,
        arrangement=arrangement,
        positions=positions,
        first=first,
        second=second,
        selected=selected,
        recipient=recipient,
        revision=revision,
        edition=edition,
        conductor=conductor,
        choose=choose,
        artifact=artifact,
        original=original,
    )


@pytest.mark.django_db
def test_confirmed_updated_original_score_preserves_history_and_occurrence_identity(score_history):
    history = score_history
    old_snapshot, old_pins = load_pinned_inputs(history.original.run.snapshot_id)
    before = [pin.payload for pin in old_pins]
    updated = history.revision(history.selected, history.second)
    newer = history.artifact()
    assert old_snapshot.payload["score_print_policy"] == newer.run.snapshot.payload["score_print_policy"] == "ORIGINAL"
    assert newer.conductor_id == history.original.conductor_id and newer.participant_id is None
    assert {pin.payload["revision_id"] for pin in load_pinned_inputs(newer.run.snapshot_id)[1]} == {str(updated.pk)}
    assert reprint.replacement_for(history.original, newer, 1) == (0,)
    for original, candidate in ((history.original, history.original), (newer, history.original)):
        with pytest.raises(ValidationError) as caught:
            reprint.replacement_for(original, candidate, 1)
        assert caught.value.code == "REPLACEMENT_INPUT_UNAVAILABLE"
    history.project.refresh_from_db()
    list_services.reorder(
        history.project.pk,
        [history.positions[1].pk, history.positions[0].pk, history.positions[2].pk],
        actor=history.actor,
        expected_revision=history.project.revision,
    )
    moved = history.artifact()
    assert reprint.replacement_for(history.original, moved, 1) == (1,)
    assert [pin.payload for pin in load_pinned_inputs(old_snapshot.pk)[1]] == before
    history.original.refresh_from_db()
    assert history.original.run.snapshot.payload == old_snapshot.payload


@pytest.mark.django_db
@pytest.mark.parametrize(
    "change", ["role", "completeness", "pitch", "conductor", "occurrence", "arrangement", "project", "reading"]
)
def test_updated_score_identity_changes_fail_closed(score_history, change):
    history = score_history
    person = history.recipient
    variant = "PRINT"
    if change in {"role", "completeness", "pitch"}:
        metadata = {
            "role": {"score_role": "CONDENSED"},
            "completeness": {"notation_completeness": "REDUCED"},
            "pitch": {"score_pitch": "TRANSPOSING"},
        }[change]
        history.choose(history.edition(**metadata))
    elif change == "conductor":
        person = history.conductor()
    elif change == "occurrence":
        history.project.refresh_from_db()
        list_services.remove(
            history.project.pk,
            history.positions[0].pk,
            actor=history.actor,
            expected_revision=history.project.revision,
        )
        history.project.refresh_from_db()
        list_services.insert(
            history.project.pk,
            arrangement_id=history.arrangement.pk,
            at=1,
            actor=history.actor,
            expected_revision=history.project.revision,
        )
    elif change == "arrangement":
        other = Arrangement.objects.create(work=history.arrangement.work, edition="Synthetic other arrangement")
        history.project.refresh_from_db()
        list_services.replace(
            history.project.pk,
            history.positions[0].pk,
            other.pk,
            actor=history.actor,
            expected_revision=history.project.revision,
            acknowledge=True,
        )
        history.choose(history.edition(arrangement=other), position=history.positions[0].pk)
    elif change == "project":
        person = history.conductor(Project.objects.create(name="Synthetic foreign project"))
        list_services.insert(
            person.project_id,
            arrangement_id=history.arrangement.pk,
            actor=history.actor,
            expected_revision=person.project.revision,
        )
    else:
        variant = "READING"
    candidate = history.artifact(person=person, variant=variant)
    with pytest.raises(ValidationError) as caught:
        reprint.replacement_for(history.original, candidate, 1)
    assert caught.value.code == (
        "REPLACEMENT_INCOMPATIBLE"
        if change in {"role", "completeness", "pitch", "arrangement"}
        else "REPLACEMENT_INPUT_UNAVAILABLE"
    )


@pytest.mark.django_db
@pytest.mark.parametrize("confirmed", [False, True])
def test_retained_replacement_is_rejected_when_no_longer_confirmed_current_revision(score_history, confirmed):
    history = score_history
    history.revision(history.selected, history.second)
    candidate = history.artifact()
    _, retained = load_pinned_inputs(candidate.run.snapshot_id)
    previous = [pin.payload for pin in retained]
    history.revision(history.selected, confirmed=confirmed)
    with pytest.raises(ValidationError) as caught:
        reprint.replacement_for(history.original, candidate, 1)
    assert caught.value.code == "REPLACEMENT_INPUT_UNAVAILABLE"
    assert [pin.payload for pin in load_pinned_inputs(candidate.run.snapshot_id)[1]] == previous


@pytest.mark.django_db
def test_confirmed_score_with_changed_physical_geometry_requires_separate_excerpt(score_history):
    history = score_history
    history.revision(history.selected, history.second)
    page = history.first.source_version.pages.first()
    info = PageInfo(
        tuple(page.media_box),
        tuple(page.effective_crop_box),
        page.user_unit,
        page.rotation,
        history.first.source_version.page_info[page.page_index]["width_points"],
        history.first.source_version.page_info[page.page_index]["height_points"],
    )
    candidate = history.artifact(geometry=replace(info, rotation=180))
    from apps.exports.score_replacement_services import validate

    assert validate(history.original, candidate, 1)["id"] == str(history.positions[0].pk)
    with pytest.raises(ValidationError, match="Einlegen nicht möglich"):
        reprint.replacement_for(history.original, candidate, 1)


@pytest.mark.django_db
def test_available_incompatible_score_keeps_historical_excerpt_alternative(score_history):
    history = score_history
    history.choose(history.edition(score_pitch="TRANSPOSING"))
    candidate = history.artifact()
    client = Client()
    client.force_login(history.actor)
    response = client.post(
        reverse("generation_replacement_sheets", args=[history.original.pk]),
        {"position": "1", "replacement": str(candidate.pk)},
    )
    assert response.status_code == 409
    assert response.context["candidate"] == candidate
    assert reverse("generation_preview", args=[candidate.pk]) in response.content.decode()


@pytest.mark.django_db
def test_authenticated_conductor_replacement_selection_filters_recipients_and_enforces_csrf(score_history, settings):
    history = score_history
    history.revision(history.selected, history.second)
    candidate = history.artifact()
    foreign = history.artifact(person=history.conductor())
    client = Client(enforce_csrf_checks=True)
    url = reverse("generation_replacement_sheets", args=[history.original.pk])
    assert client.get(url).status_code == 302
    client.force_login(history.actor)
    response = client.get(url)
    assert response.status_code == 200
    assert set(response.context["outputs"]) == {str(candidate.pk)}
    assert response.context["form"].fields["position"].choices[1:3] == [
        (position.order, f"{position.order}. {history.arrangement}") for position in history.positions[:2]
    ]
    assert "no-store" in response["Cache-Control"]
    csrf = str(response.context["csrf_token"])
    request = {"position": "1", "replacement": str(candidate.pk)}
    assert client.post(url, request).status_code == 403
    assert client.post(url, request | {"replacement": str(foreign.pk)}, HTTP_X_CSRFTOKEN=csrf).status_code == 400
    path = settings.EXPORT_DIR / candidate.relative_path
    before = path.read_bytes()
    response = client.post(url, request, HTTP_X_CSRFTOKEN=csrf)
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"
    assert len(PdfReader(BytesIO(b"".join(response.streaming_content))).pages) == 1
    assert "sandbox" in response["Content-Security-Policy"]
    assert path.read_bytes() == before
    history.revision(history.selected, confirmed=False)
    response = client.post(url, request, HTTP_X_CSRFTOKEN=csrf)
    assert response.status_code == 409 and "candidate" not in response.context
