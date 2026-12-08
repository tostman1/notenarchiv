"""Real DB mixed score/part preflight regression, without managed Windows writes."""

import os
from copy import deepcopy
from io import BytesIO
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from pypdf import PdfReader

from apps.archive import models as archive
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.catalog.models import Part
from apps.exports import conductor_export_services as conductor_exports
from apps.exports.content_inputs import load_content
from apps.exports.dependencies import dependency_payload
from apps.exports.project_content_generation import personal_content_pieces
from apps.exports.snapshot_services import authorize, load_pinned_inputs
from apps.projects.conductor_services import add_conductor
from apps.projects.models import GlobalRuleState, Project, ProjectParticipant, ProjectPosition
from apps.projects.preflight_services import build_report, report_token
from apps.projects.resolution_services import ResolutionSession
from core.pdf import Processor
from tests.test_editions import edition_inputs as edition_inputs_fixture

edition_inputs = edition_inputs_fixture


def confirm_edition(edition, page, file, actor, *, number=0):
    revision = propose_content(edition.pk, expected_number=number, inputs=[(page.pk, file.pk)])
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    return confirm_content(inspection.pk, actor=actor)


@pytest.fixture
def mixed_inputs(edition_inputs):
    actor, arrangement, parts, file, *_ = edition_inputs
    GlobalRuleState.objects.get_or_create(pk=1)
    project = Project.objects.create(name="Synthetic mixed roles", cover_enabled=False)
    position = ProjectPosition.objects.create(project=project, arrangement=arrangement, order=1)
    person = ProjectParticipant.objects.create(
        project=project, guest_id=uuid4(), display_name="Synthetic musician", default_part=parts[1]
    )
    pages = [
        archive.LogicalPageRevision.objects.create(
            logical_page=archive.LogicalPage.objects.create(), number=1, source_page=file.source_version.pages.first()
        )
        for _ in range(2)
    ]
    instrumental = archive.ContentEdition.objects.create(arrangement=arrangement, part=parts[1])
    score = archive.ContentEdition.objects.create(arrangement=arrangement, score_role="FULL")
    return actor, project, position, person, file, instrumental, score, pages


@pytest.mark.django_db
@pytest.mark.parametrize("order", [("part", "score"), ("score", "part")])
def test_mixed_confirmations_allow_ordinary_preflight(mixed_inputs, order, tmp_path):
    actor, project, position, person, file, instrumental, score, pages = mixed_inputs
    editions = {"part": (instrumental, pages[0]), "score": (score, pages[1])}
    for role in order:
        edition, page = editions[role]
        confirm_edition(edition, page, file, actor)
    report = build_report(project.pk, participant_ids=[person.pk], position_ids=[position.pk], include_content=True)
    assert report.blocking == 0
    assert report.payload["cells"][0]["content"]["edition_id"] == str(instrumental.pk)
    assert set(report.session.content_candidates) == {instrumental.pk}
    assert None not in report.session.parts
    assert (instrumental.arrangement_id, None) not in report.session.choices
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    report = build_report(project.pk, include_content=True)
    selection = dict(participant_ids=[person.pk], position_ids=[position.pk], include_content=True)
    ordinary = authorize(project.pk, **selection, token=report_token(report, actor), acknowledgements=[], actor=actor)
    score_report = conductor_exports.report(project.pk, conductor.pk)
    assert score_report["cells"][0]["content"]["edition_id"] == str(score.pk)
    score_run = conductor_exports.authorize(
        project.pk, conductor.pk, conductor_exports.token(score_report, actor), actor=actor
    )
    ordinary_pin = deepcopy(ordinary.snapshot.project_content_inputs.get().payload)
    score_pin = deepcopy(score_run.snapshot.conductor_inputs.get().payload)
    # Superseding both editions must not retarget already authorized music.
    for edition, page in editions.values():
        confirm_edition(edition, page, file, actor, number=1)
    snapshot, legacy = load_pinned_inputs(ordinary.snapshot.pk)
    score_pins = conductor_exports.load_pins(score_run.snapshot)
    scratch = tmp_path / "mixed-pdf-scratch"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    ordinary_pieces = personal_content_pieces(snapshot, person.pk, processor, legacy_pins=legacy)
    score_pieces = conductor_exports.pieces(
        score_run.snapshot, score_pins, score_run.snapshot.payload["participants"][0], processor
    )
    for pieces in (ordinary_pieces, score_pieces):
        data, manifest = processor.compose(
            pieces, project="Synthetic mixed roles", cover=False, contents=False, with_manifest=True
        )
        assert len(PdfReader(BytesIO(data)).pages) == 1
        assert manifest["origins"][0]["kind"] == "MUSIC"
    ordinary.snapshot.refresh_from_db()
    score_run.snapshot.refresh_from_db()
    assert ordinary.snapshot.project_content_inputs.get().payload == ordinary_pin
    assert score_run.snapshot.conductor_inputs.get().payload == score_pin
    assert load_content(ordinary_pin).part_id == instrumental.part_id
    assert load_content(score_pin).part_id is None
    assert (
        ordinary_pin["confirmation_id"]
        != build_report(project.pk, **selection).payload["cells"][0]["content"]["confirmation_id"]
    )
    assert (
        score_pin["confirmation_id"]
        != conductor_exports.report(project.pk, conductor.pk)["cells"][0]["content"]["confirmation_id"]
    )


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["part", "score"])
def test_single_confirmed_role_is_not_substituted(mixed_inputs, role):
    actor, project, position, person, file, instrumental, score, pages = mixed_inputs
    edition, page = (instrumental, pages[0]) if role == "part" else (score, pages[1])
    confirm_edition(edition, page, file, actor)
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    ordinary = build_report(project.pk, include_content=True)
    score_report = conductor_exports.report(project.pk, conductor.pk)
    assert ordinary.payload["cells"][0]["status"] == ("AVAILABLE" if role == "part" else "MISSING")
    assert score_report["cells"][0]["status"] == ("AVAILABLE" if role == "score" else "MISSING")
    assert ordinary.blocking == score_report["blocking"] == 0
    assert None not in ordinary.session.parts


@pytest.mark.django_db
def test_score_history_is_outside_instrumental_dependency_closure(mixed_inputs):
    actor, project, _, _, file, instrumental, score, pages = mixed_inputs
    confirm_edition(instrumental, pages[0], file, actor)
    before = dependency_payload(ResolutionSession(project.pk, include_content=True))
    confirm_edition(score, pages[1], file, actor)
    confirm_edition(score, pages[1], file, actor, number=1)
    after = dependency_payload(ResolutionSession(project.pk, include_content=True))
    assert before == after
    assert {row["id"] for row in after["content"]["editions"]} == {str(instrumental.pk)}
    assert len(after["content"]["revisions"]) == len(after["content"]["references"]) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("change", ["proposal", "confirmation", "logical", "file", "part", "instrument"])
def test_instrumental_dependency_changes_reject_stale_authorization(mixed_inputs, change):
    actor, project, position, person, file, instrumental, _, pages = mixed_inputs
    confirm_edition(instrumental, pages[0], file, actor)
    selection = dict(participant_ids=[person.pk], position_ids=[position.pk], include_content=True)
    before = build_report(project.pk, **selection)
    token = report_token(before, actor)
    if change in {"proposal", "confirmation"}:
        if change == "confirmation":
            confirm_edition(instrumental, pages[0], file, actor, number=1)
        else:
            propose_content(instrumental.pk, expected_number=1, inputs=[(pages[0].pk, file.pk)] * 2)
    elif change == "logical":
        from apps.archive.content_geometry_services import append_logical_page

        append_logical_page(
            pages[0].logical_page_id, expected_number=1, source_page_id=pages[0].source_page_id, orientation=90
        )
    elif change == "file":
        archive.ArchiveFile.objects.filter(pk=file.pk).update(publication_state="MISSING")
    elif change == "part":
        Part.objects.filter(pk=instrumental.part_id).update(active=False)
    else:
        type(person.default_part.instrument).objects.filter(pk=person.default_part.instrument_id).update(active=False)
    after = dependency_payload(ResolutionSession(project.pk, include_content=True))
    assert before.payload["dependencies"] != after
    with pytest.raises(ValidationError):
        authorize(project.pk, **selection, token=token, acknowledgements=[], actor=actor)


@pytest.mark.django_db
def test_unconfirmed_instrumental_part_remains_an_eligibility_dependency(mixed_inputs):
    _, project, _, _, _, _, _, _ = mixed_inputs
    session = ResolutionSession(project.pk, include_content=True)
    part = Part.objects.create(instrument=next(iter(session.parts.values())).instrument, code="unused-content")
    arrangement = next(iter(session.positions.values())).arrangement
    archive.ContentEdition.objects.create(arrangement=arrangement, part=part)
    before = dependency_payload(ResolutionSession(project.pk, include_content=True))
    assert str(part.pk) in {row["id"] for row in before["parts"]}
    Part.objects.filter(pk=part.pk).update(active=False)
    assert dependency_payload(ResolutionSession(project.pk, include_content=True)) != before


@pytest.mark.django_db
def test_unused_scores_do_not_consume_instrumental_edition_bound(mixed_inputs, monkeypatch):
    from apps.exports import dependencies
    from apps.projects import resolution_services

    _, project, _, _, _, instrumental, _, _ = mixed_inputs
    archive.ContentEdition.objects.bulk_create(
        [archive.ContentEdition(arrangement_id=instrumental.arrangement_id, score_role="FULL") for _ in range(12)]
    )
    original = resolution_services.bounded

    def small_content_bound(query, limit=resolution_services.MAX_INPUTS):
        # Exercise the real bounded query with a tiny edition budget, not 10,001
        # expensive fixture rows. Other graph budgets retain production defaults.
        return original(query, 1 if query.model is archive.ContentEdition else limit)

    monkeypatch.setattr(resolution_services, "bounded", small_content_bound)
    monkeypatch.setattr(dependencies, "bounded", small_content_bound)
    payload = dependency_payload(ResolutionSession(project.pk, include_content=True))
    assert len(payload["content"]["editions"]) == 1


def enqueue_mixed_worker_runs(data):
    """Fresh Installation subprocess API: review both roles, then authorize both."""
    from django.contrib.auth import get_user_model

    actor = get_user_model().objects.get(pk=data["actor"])
    file = archive.ArchiveFile.objects.get(pk=data["file"])
    GlobalRuleState.objects.get_or_create(pk=1)
    project = Project.objects.create(name="Synthetic mixed worker", cover_enabled=False)
    position = ProjectPosition.objects.create(project=project, order=1, arrangement_id=data["arrangement"])
    person = ProjectParticipant.objects.create(
        project=project, guest_id=uuid4(), display_name="Synthetic musician", default_part_id=data["parts"][0]
    )
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    for role in data["order"]:
        page = archive.LogicalPageRevision.objects.create(
            logical_page=archive.LogicalPage.objects.create(), number=1, source_page=file.source_version.pages.first()
        )
        identity = dict(part_id=person.default_part_id) if role == "part" else dict(score_role="FULL")
        edition = archive.ContentEdition.objects.create(arrangement_id=data["arrangement"], **identity)
        confirm_edition(edition, page, file, actor)
    selection = dict(participant_ids=[person.pk], position_ids=[position.pk], include_content=True)
    ordinary = build_report(project.pk, **selection)
    assert ordinary.payload["cells"][0]["status"] == "AVAILABLE"
    authorize(project.pk, **selection, token=report_token(ordinary, actor), acknowledgements=[], actor=actor)
    score = conductor_exports.report(project.pk, conductor.pk)
    assert score["cells"][0]["status"] == "AVAILABLE"
    conductor_exports.authorize(project.pk, conductor.pk, conductor_exports.token(score, actor), actor=actor)


@pytest.mark.skipif(os.name != "posix", reason="Actual managed worker publication remains gated on Windows")
@pytest.mark.parametrize("order", [("part", "score"), ("score", "part")])
def test_real_mixed_role_worker_generations_preserve_history(tmp_path, order):
    from tests.test_archive_publication import Installation

    installation = Installation(tmp_path / "mixed-role-worker")
    ids = installation.action("setup")
    installation.worker()
    raw = installation.root / "raw/correct.pdf"
    original = raw.read_bytes(), raw.stat().st_mtime_ns
    installation.code(
        "from tests.test_mixed_role_preflight import enqueue_mixed_worker_runs\nenqueue_mixed_worker_runs(data)\n",
        {**ids, "order": order},
    )
    # --once consumes one heavy job; both separately authorized recipients need
    # their own worker turn, without automatic retries.
    installation.worker()
    installation.worker()
    installation.code(
        "from pathlib import Path\n"
        "from django.conf import settings\n"
        "from io import BytesIO\n"
        "from pypdf import PdfReader\n"
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import verified_complete\n"
        "from apps.archive.models import ContentEdition,ArchiveFile\n"
        "from tests.test_mixed_role_preflight import confirm_edition\n"
        "runs=list(GenerationRun.objects.order_by('created_at'))\n"
        "assert {r.snapshot.kind for r in runs}=={'FULL','CONDUCTOR'} and len(runs)==2\n"
        "proof=[]\n"
        "for run in runs:\n"
        " assert verified_complete(run),(run.job.status,run.job.error_code)\n"
        " artifact=run.artifacts.get(); path=Path(settings.EXPORT_DIR)/artifact.relative_path\n"
        " content=run.snapshot.payload['cells'][0]['content']\n"
        " pins=(run.snapshot.conductor_inputs if run.snapshot.kind=='CONDUCTOR' "
        "else run.snapshot.project_content_inputs)\n"
        " assert pins.get().payload==content\n"
        " assert (content['part_id'] is None)==(run.snapshot.kind=='CONDUCTOR')\n"
        " assert len(PdfReader(BytesIO(path.read_bytes())).pages)==(1 if run.snapshot.kind=='CONDUCTOR' else 2)\n"
        " proof.append((run,path,path.read_bytes(),pins.get().payload))\n"
        " edition=ContentEdition.objects.get(pk=content['edition_id'])\n"
        " ref=edition.revisions.get(number=1).references.get()\n"
        " confirm_edition(edition,ref.logical_page_revision,ArchiveFile.objects.get(pk=ref.archive_file_id),"
        "run.snapshot.actor,number=1)\n"
        "for run,path,old,pin in proof:\n"
        " assert verified_complete(run) and path.read_bytes()==old\n"
        " pins=(run.snapshot.conductor_inputs if run.snapshot.kind=='CONDUCTOR' "
        "else run.snapshot.project_content_inputs)\n"
        " assert pins.get().payload==pin\n",
        {},
    )
    assert (raw.read_bytes(), raw.stat().st_mtime_ns) == original
