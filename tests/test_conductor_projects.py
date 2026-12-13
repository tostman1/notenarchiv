"""Conductor material never changes ordinary player assignments or availability."""

from dataclasses import replace

import pytest
from django.core.exceptions import ValidationError

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage, LogicalPageRevision
from apps.projects.conductor_services import add_conductor, choose_score, conductor_preflight
from apps.projects.models import ConductorScoreChoice, ProjectConductor
from apps.projects.resolution_services import ResolutionSession
from tests.test_resolution import resolver_inputs as project_inputs

resolver_inputs = project_inputs


@pytest.mark.django_db
@pytest.mark.parametrize("reserve", [False, True])
def test_arrangement_replacement_requires_conductor_override_revalidation(resolver_inputs, reserve):
    from apps.catalog.models import Arrangement
    from apps.projects.list_services import replace as replace_position
    from apps.projects.services import duplicate_project

    actor, project, arrangement, _, _, positions, *_ = resolver_inputs
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    project.refresh_from_db()
    choice = choose_score(
        conductor.pk,
        arrangement.pk,
        actor=actor,
        expected_revision=project.revision,
        position_id=positions[0].pk,
        score_role="REDUCTION",
    )
    target = None if reserve else Arrangement.objects.create(work=arrangement.work, edition="Synthetic replacement")
    project.refresh_from_db()
    replace_position(
        project.pk,
        positions[0].pk,
        target.pk if target else None,
        actor=actor,
        expected_revision=project.revision,
        acknowledge=True,
    )
    choice.refresh_from_db()
    assert choice.needs_revalidation
    assert conductor_preflight(project.pk, conductor.pk)[1][0]["status"] == "REVALIDATION_REQUIRED"
    project.refresh_from_db()
    clone = duplicate_project(
        project.pk, name="Synthetic conductor clone", actor=actor, expected_revision=project.revision
    )
    assert clone.conductors.first().score_choices.get(position__order=positions[0].order).needs_revalidation
    if target:
        project.refresh_from_db()
        updated = choose_score(
            conductor.pk,
            target.pk,
            actor=actor,
            expected_revision=project.revision,
            position_id=positions[0].pk,
            score_role="FULL",
        )
        assert updated.pk == choice.pk and not updated.needs_revalidation
        assert updated.arrangement_id == target.pk
        assert conductor_preflight(project.pk, conductor.pk)[1][0]["status"] == "MISSING"
    else:
        from apps.projects.conductor_services import clear_occurrence_choice

        project.refresh_from_db()
        cleared = clear_occurrence_choice(
            conductor.pk, positions[0].pk, actor=actor, expected_revision=project.revision
        )
        assert cleared.pk == choice.pk and not cleared.active
        assert conductor_preflight(project.pk, conductor.pk)[1][0]["status"] == "RESERVE"


@pytest.mark.django_db
def test_known_reduced_notation_requires_explicit_full_score_choice(resolver_inputs):
    from apps.archive.score_resolver import resolve_score

    actor, _, arrangement, _, _, _, first, *_ = resolver_inputs
    page = LogicalPageRevision.objects.create(
        logical_page=LogicalPage.objects.create(), number=1, source_page=first.source_version.pages.first()
    )
    edition = ContentEdition.objects.create(arrangement=arrangement, score_role="FULL", notation_completeness="REDUCED")
    revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, first.pk)])
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    assert resolve_score(arrangement.pk).edition is None
    assert resolve_score(arrangement.pk, explicit_edition_id=edition.pk).edition.edition_id == edition.pk


@pytest.mark.django_db
def test_conductor_and_player_are_independent_with_explicit_score_preferences(resolver_inputs, tmp_path, client):
    actor, project, arrangement, parts, people, positions, first, *_ = resolver_inputs
    ordinary = ResolutionSession(project.pk).resolve(positions[0].pk, people[1].pk)
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    _, rows = conductor_preflight(project.pk, conductor.pk)
    assert rows[0]["status"] == "MISSING"
    current = ResolutionSession(project.pk).resolve(positions[0].pk, people[1].pk)
    assert replace(current, project_revision=ordinary.project_revision) == ordinary
    editions = []
    for _ in range(2):
        logical = LogicalPage.objects.create()
        page = LogicalPageRevision.objects.create(
            logical_page=logical, number=1, source_page=first.source_version.pages.first()
        )
        edition = ContentEdition.objects.create(arrangement=arrangement, score_role="FULL")
        revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, first.pk)])
        inspection = inspect_content(
            revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
        )
        confirm_content(inspection.pk, actor=actor)
        editions.append(edition)
    assert conductor_preflight(project.pk, conductor.pk)[1][0]["status"] == "AMBIGUOUS"
    project.refresh_from_db()
    choose_score(
        conductor.pk, arrangement.pk, actor=actor, expected_revision=project.revision, edition_id=editions[0].pk
    )
    assert conductor_preflight(project.pk, conductor.pk)[1][0]["resolution"].edition.edition_id == editions[0].pk
    project.refresh_from_db()
    choose_score(
        conductor.pk,
        arrangement.pk,
        actor=actor,
        expected_revision=project.revision,
        position_id=positions[0].pk,
        edition_id=editions[1].pk,
    )
    assert conductor_preflight(project.pk, conductor.pk)[1][0]["resolution"].edition.edition_id == editions[1].pk
    assert people[1].default_part_id == parts[1].pk
    current = ResolutionSession(project.pk).resolve(positions[0].pk, people[1].pk)
    assert replace(current, project_revision=ordinary.project_revision) == ordinary
    with pytest.raises(ValidationError, match="exact arrangement and role"):
        ConductorScoreChoice.objects.create(
            project=project,
            conductor=conductor,
            arrangement=arrangement,
            position=positions[1],
            score_role="CONDENSED",
            edition=editions[0],
        )
    from apps.exports.conductor_export_services import authorize, report, token
    from apps.exports.snapshot_services import load_pinned_inputs

    payload = report(project.pk, conductor.pk)
    run = authorize(project.pk, conductor.pk, token(payload, actor), actor=actor)
    assert run.snapshot.kind == "CONDUCTOR"
    assert run.snapshot.payload["score_print_policy"] == "ORIGINAL"
    loaded, pins = load_pinned_inputs(run.snapshot_id)
    assert len(pins) == 2 and loaded.pk == run.snapshot_id
    from io import BytesIO

    from pypdf import PdfReader

    from apps.exports.conductor_export_services import pieces
    from core.pdf import Processor

    scratch = tmp_path / "conductor-pdf"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    material = pieces(loaded, pins, loaded.payload["participants"][0], processor)
    assert [piece["number"] for piece in material] == [position.order for position in positions]
    assert len(PdfReader(BytesIO(material[0]["data"])).pages) == 1
    data, composition = processor.compose(
        material, project="Synthetic conductor", cover=False, contents=False, with_manifest=True
    )
    printed, manifest = processor.print_pdf(data, composition["origins"], preserve_original=True)
    assert len(manifest["plan"]["sheets"]) == len(PdfReader(BytesIO(data)).pages)
    assert len(PdfReader(BytesIO(printed)).pages) == len(PdfReader(BytesIO(data)).pages)
    from apps.exports import print_services

    print_run = authorize(project.pk, conductor.pk, token(payload, actor), actor=actor, output_variant="PRINT")
    # Publication is separately gated on Windows; exercise exact historical authorization and pins here.
    from unittest.mock import patch

    with patch.object(print_services, "_reading"):
        replay = print_services.authorize_print(
            print_run.snapshot_id, print_services.token(print_run.snapshot, actor, reprint=True), actor
        )
    assert replay.snapshot.payload == print_run.snapshot.payload
    assert [pin.payload for pin in load_pinned_inputs(replay.snapshot_id)[1]] == [
        pin.payload for pin in load_pinned_inputs(print_run.snapshot_id)[1]
    ]
    project.refresh_from_db()
    choose_score(
        conductor.pk,
        arrangement.pk,
        actor=actor,
        expected_revision=project.revision,
        position_id=positions[0].pk,
        edition_id=editions[0].pk,
    )
    assert load_pinned_inputs(run.snapshot_id)[1][0].payload in [pin.payload for pin in pins]
    from types import SimpleNamespace

    from apps.exports.library_services import _historical_inputs_available, stale_reasons

    historical_artifact = SimpleNamespace(run=run)
    import time

    assert _historical_inputs_available(historical_artifact, {"bytes": 0, "deadline": time.monotonic() + 60})
    assert stale_reasons(historical_artifact) == ("CONDUCTOR_SELECTION_CHANGED",)
    from django.urls import reverse

    client.force_login(actor)
    assert client.get(reverse("archive_preview:confirmed", args=[editions[0].pk])).status_code == 200
    response = client.get(reverse("catalog_detail", args=["arrangements", arrangement.pk]))
    assert response.status_code == 200 and str(editions[0].pk).encode() in response.content
    response = client.get(reverse("catalog_list", args=["arrangements"]), {"score_role": "FULL"})
    assert response.status_code == 200 and str(arrangement.pk).encode() in response.content
    project.refresh_from_db()
    response = client.post(
        reverse("project_scores", args=[project.pk]),
        {
            "action": "choose",
            "conductor": str(conductor.pk),
            "arrangement": str(arrangement.pk),
            "position": str(positions[0].pk),
            "edition": str(editions[1].pk),
            "score_role": "FULL",
            "revision": project.revision,
        },
    )
    assert response.status_code == 302


@pytest.mark.django_db
def test_missing_score_acknowledgement_and_conductor_interface(resolver_inputs, client):
    from django.urls import reverse

    from apps.exports.conductor_export_services import authorize, report, token

    actor, project, *_ = resolver_inputs
    conductor = add_conductor(project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic")
    payload = report(project.pk, conductor.pk)
    authorization = token(payload, actor)
    with pytest.raises(ValidationError, match="Acknowledge"):
        authorize(project.pk, conductor.pk, authorization, actor=actor)
    missing = [
        f"{cell['position_id']}:{cell['participant_id']}" for cell in payload["cells"] if cell["status"] == "MISSING"
    ]
    run = authorize(project.pk, conductor.pk, authorization, actor=actor, acknowledgements=missing)
    assert run.snapshot.conductor_inputs.count() == 0
    assert authorize(project.pk, conductor.pk, authorization, actor=actor, acknowledgements=missing).pk == run.pk
    with pytest.raises(ValidationError, match="different output"):
        authorize(
            project.pk,
            conductor.pk,
            authorization,
            actor=actor,
            acknowledgements=missing,
            output_variant="PRINT",
        )
    url = reverse("project_scores", args=[project.pk])
    assert client.get(url).status_code == 302
    client.force_login(actor)
    assert client.get(url).status_code == 200
    selected = client.get(url, {"conductor": str(conductor.pk)})
    assert selected.status_code == 200
    assert selected.context["payload"]["participants"][0]["id"] == str(conductor.pk)
    response = client.post(url, {"action": "inspect", "conductor": str(conductor.pk)})
    assert response.status_code == 200
    assert b'aria-label="Projektbereiche"' in response.content
    assert b"Partitur fehlt" in response.content
    assert f'<th scope="row">{payload["positions"][0]["order"]}.'.encode() in response.content
    rejected = client.post(
        url,
        {"action": "authorize", "conductor": str(conductor.pk), "token": "expired", "variant": "PRINT"},
    )
    assert rejected.status_code == 409
    assert f'href="{url}?conductor={conductor.pk}&amp;variant=PRINT"'.encode() in rejected.content
    resumed = client.get(url, {"conductor": str(conductor.pk), "variant": "PRINT"})
    assert b'<option value="PRINT" selected>' in resumed.content


@pytest.mark.django_db
def test_existing_member_can_conduct_without_changing_member_instrument(resolver_inputs):
    actor, project, _, parts, *_ = resolver_inputs
    from apps.members.models import Member
    from apps.projects.models import ProjectParticipant

    member = Member.objects.create(name="Synthetic dual role", regular_part=parts[1])
    player = ProjectParticipant.objects.create(
        project=project, member=member, display_name=member.name, default_part=parts[1]
    )
    conductor = add_conductor(
        project.pk,
        actor=actor,
        expected_revision=project.revision,
        display_name="Synthetic dual role",
        member_id=member.pk,
    )
    assert conductor.member_id == member.pk and conductor.guest_id is None
    assert ProjectConductor.objects.filter(project=project).count() == 1
    player.refresh_from_db()
    member.refresh_from_db()
    assert player.default_part_id == member.regular_part_id == parts[1].pk
