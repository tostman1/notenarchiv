"""Shared authorization preserves mixed historical whole-file/region inputs."""

from io import BytesIO

import pytest
from django.urls import reverse
from pypdf import PdfReader

from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_preferences import set_content_preference
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage
from apps.exports.models import GenerationRun
from apps.exports.project_content_generation import personal_content_pieces
from apps.exports.snapshot_services import authorize, load_pinned_inputs
from apps.projects.models import PartOverride
from apps.projects.preflight_services import build_report, report_token
from core.pdf import Processor
from tests.test_editions import edition_inputs as legacy_inputs
from tests.test_resolution import resolver_inputs as project_inputs

edition_inputs = legacy_inputs
resolver_inputs = project_inputs


@pytest.mark.django_db
def test_mixed_shared_report_and_generation_use_exact_historical_inputs(resolver_inputs, tmp_path, client, settings):
    actor, project, arrangement, parts, people, positions, first, _, make = resolver_inputs
    logical = LogicalPage.objects.create()
    page = append_logical_page(
        logical.pk, expected_number=0, source_page_id=first.source_version.pages.get().pk, orientation=90
    )
    rotated = append_logical_page(
        LogicalPage.objects.create().pk, expected_number=0, source_page_id=page.source_page_id, orientation=180
    )
    edition = ContentEdition.objects.create(arrangement=arrangement, part=parts[1])
    revision = propose_content(edition.pk, expected_number=0, inputs=[(rotated.pk, first.pk), (page.pk, first.pk)])
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    arrangement.refresh_from_db()
    set_content_preference(arrangement.pk, parts[1].pk, edition.pk, actor=actor, expected_revision=arrangement.revision)
    legacy_file = make(90, part=parts[2])
    assignment = legacy_file.assignments.get()
    PartOverride.objects.create(
        project=project, position=positions[1], participant=people[1], desired_part=parts[2], edition=assignment
    )
    selection = {
        "participant_ids": [people[1].pk],
        "position_ids": [positions[0].pk, positions[1].pk],
        "include_content": True,
    }
    report = build_report(project.pk, **selection)
    assert report.blocking == 0 and report.payload["schema"] == 3
    run = authorize(
        project.pk, **selection, actor=actor, kind="EXCERPT", token=report_token(report, actor), acknowledgements=[]
    )
    assert run.snapshot.project_content_inputs.count() == run.snapshot.inputs.count() == 1
    append_logical_page(logical.pk, expected_number=1, source_page_id=page.source_page_id, orientation=270)

    client.force_login(actor)
    url = reverse("historical_excerpt", args=[run.snapshot_id])
    selected = {"participants": [str(people[1].pk)], "positions": [str(p.pk) for p in reversed(positions[:2])]}
    response = client.post(url, selected)
    assert response.status_code == 200 and response.context["token"]
    request = {**selected, "action": "authorize", "token": response.context["token"]}
    subset = {**selected, "positions": [str(positions[0].pk)]}
    assert client.post(url, {**request, **subset}).status_code == 409
    response = client.post(url, request)
    assert response.status_code == 302
    assert client.post(url, request)["Location"] == response["Location"]
    excerpt = GenerationRun.objects.get(snapshot__source_snapshot=run.snapshot)
    assert excerpt.snapshot.project_content_inputs.get().payload == run.snapshot.project_content_inputs.get().payload
    snapshot, legacy_pins = load_pinned_inputs(excerpt.snapshot_id)
    assert len(legacy_pins) == 1 and legacy_pins[0].assignment_id == assignment.pk
    scratch = tmp_path / "private-mixed-inputs"
    scratch.mkdir(mode=0o700)
    pieces = personal_content_pieces(snapshot, people[1].pk, Processor(scratch), legacy_pins=legacy_pins)
    assert [(piece["number"], piece["state"]) for piece in pieces] == [(1, "MUSIC"), (2, "MUSIC")]
    assert [len(PdfReader(BytesIO(piece["data"])).pages) for piece in pieces] == [2, 1]
    assert [item["orientation"] for item in snapshot.payload["cells"][0]["content"]["inputs"]] == [180, 90]
    assert snapshot.payload["cells"][1]["assignment_id"] == str(assignment.pk)

    logical_only = client.post(url, subset)
    assert logical_only.status_code == 200 and logical_only.context["token"]
    assert (
        client.post(url, {**subset, "action": "authorize", "token": logical_only.context["token"]}).status_code == 302
    )
    logical_excerpt = GenerationRun.objects.get(snapshot__source_snapshot=run.snapshot, snapshot__inputs__isnull=True)
    assert logical_excerpt.snapshot.project_content_inputs.count() == 1

    from apps.exports import library_services
    from tests.test_export_library import publish_synthetic_outputs

    _, [artifact] = publish_synthetic_outputs(excerpt, settings, tmp_path)
    assert library_services.classify(artifact).reproducible
    (settings.CURATED_DIR / first.relative_path).unlink()
    state = library_services.classify(artifact)
    assert state.output == "VERIFIED" and not state.reproducible and state.input_reasons == ("INPUT_UNAVAILABLE",)
    assert client.post(url, subset).status_code == 409
    legacy_only = {**selected, "positions": [str(positions[1].pk)]}
    assert client.post(url, legacy_only).context["token"]
