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
    response = client.post(url, {"action": "inspect", "conductor": str(conductor.pk)})
    assert response.status_code == 200
    assert b"MISSING" in response.content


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
