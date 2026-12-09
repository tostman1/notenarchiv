"""Use the authenticated German scan comparison and profile controls in Chrome."""

import hashlib
import json
import os
import subprocess
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import connections
from django.urls import reverse
from PIL import Image

from apps.archive import models, services
from apps.exports.models import GenerationRun
from apps.jobs.models import Job, WorkerLease
from apps.jobs.services.worker import run_worker
from apps.projects.models import GlobalRuleState, Project, ProjectParticipant, ProjectPosition
from core.pdf import Processor
from core.pdf.enhancement import document
from core.scan_enhancement import DEFAULTS, PAGE_ALGORITHM
from tests.archive_fixtures import PAGE
from tests.pdf_fixtures import A3, A4
from tests.test_archive_workflow import receipt
from tests.test_document_assessment import notation, source_pdf
from tests.test_editions import edition_inputs as _fixture
from tests.test_scan_geometry_workflow import edge_music
from tests.test_scan_page_processing import faded_music, frame

edition_inputs = _fixture


def _source(edition_inputs, settings, data, sizes=(A4, A3)):
    _, _, _, first, *_ = edition_inputs
    folder = first.source_version.source_file.folder
    version, _ = services.observe_version(
        folder.pk,
        "Synthetic editions/two-pages.pdf",
        sha256=hashlib.sha256(data).hexdigest(),
        byte_size=len(data),
        pdf_state="VALID",
        page_info=[
            {
                **PAGE,
                "media_box": [0, 0, *size],
                "crop_box": [0, 0, *size],
                "width_points": size[0],
                "height_points": size[1],
            }
            for size in sizes
        ],
    )
    source, _ = receipt(services.register_base(version.pk, "_Ungeprueft/two-pages.pdf"))
    target = settings.CURATED_DIR / source.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return source, target


def _browser_inputs(edition_inputs, settings, tmp_path, request):
    actor = edition_inputs[0]
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "logs"
    settings.STATIC_ROOT = tmp_path / "static"
    call_command("collectstatic", interactive=False, verbosity=0)
    actor.set_password("Synthetic-enhancement-135")
    actor.save()
    return request.getfixturevalue("live_server").url


@pytest.mark.django_db(transaction=True)
def test_scan_comparison_browser(edition_inputs, settings, tmp_path, request):
    surrounded = Image.new("RGB", (450, 600), (86, 85, 84))
    surrounded.paste(edge_music().resize((378, 504)), (35, 52))
    source, _ = _source(edition_inputs, settings, source_pdf([(surrounded, A4), (notation(count=14), A3)]))
    origin = _browser_inputs(edition_inputs, settings, tmp_path, request)
    subprocess.run(
        ["node", str(Path(__file__).with_name("enhancement.cjs")), origin, str(source.pk)],
        check=True,
        timeout=75,
    )
    assert not source.derivatives.exists()
    assert Job.objects.get(kind=Job.Kind.SCAN_ASSESS).payload["file"] == str(source.pk)


def _portable_derivative(source, actor, input_pdf, settings, tmp_path):
    configuration = DEFAULTS | {"pages": {"1": frame(tone="adaptive"), "2": frame(), "3": frame()}}
    derived_pdf, pages = document(Processor(tmp_path), input_pdf, configuration)
    operation_id = uuid4()
    job = Job.objects.create(kind="SCAN_PROCESS", status="SUCCEEDED", payload={"operation_id": str(operation_id)})
    enhancement = models.EnhancementRequest.objects.create(
        pk=operation_id,
        source=source,
        source_revision=source.revision,
        source_hash=source.sha256,
        actor=actor,
        profile="Synthetic",
        algorithm=PAGE_ALGORITHM,
        configuration=configuration,
        job=job,
    )
    derivative, _ = receipt(
        models.ArchiveFile.objects.create(
            source_version=source.source_version,
            relative_path="_Ungeprueft/two-pages-processed.pdf",
            root_kind="PROCESSED",
            kind="DERIVATIVE",
            derived_from=source,
            sha256=hashlib.sha256(derived_pdf).hexdigest(),
            byte_size=len(derived_pdf),
            processing_profile=enhancement.profile,
            processing_version=enhancement.algorithm,
        ),
        kind="DERIVATIVE",
    )
    models.EnhancementResult.objects.create(request=enhancement, derivative=derivative, pages=pages)
    derivative_path = settings.PROCESSED_DIR / derivative.relative_path
    derivative_path.parent.mkdir(parents=True, exist_ok=True)
    derivative_path.write_bytes(derived_pdf)
    return derivative, derived_pdf


@contextmanager
def _worker():
    WorkerLease.objects.get_or_create(pk=1)
    lock = Path(connections["default"].settings_dict["NAME"]).parent / "worker.lock"
    stop, errors = Event(), []

    def serve():
        try:
            run_worker(lock, poll_seconds=0.1, shutdown=stop)
        except Exception as exc:
            errors.append(exc)
        finally:
            connections.close_all()

    thread = Thread(target=serve)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=10)
        assert not thread.is_alive() and not errors


def _project_path(edition):
    GlobalRuleState.objects.get_or_create(pk=1)
    project = Project.objects.create(name="Synthetic processed music", cover_enabled=False)
    ProjectPosition.objects.create(project=project, order=1, arrangement=edition.arrangement)
    ProjectParticipant.objects.create(
        project=project,
        guest_id=uuid4(),
        display_name="Synthetic player",
        default_part=edition.part,
    )
    return reverse("project_preflight", args=[project.pk])


@pytest.mark.django_db(transaction=True)
def test_processed_sequence_browser(edition_inputs, settings, tmp_path, request):
    actor, arrangement, (part, _), *_ = edition_inputs
    sizes = ((306, 223.2), A3, (419.53, 595.28))
    small_format = Image.new("L", (850, 620), 255)
    small_format.paste(faded_music().resize((570, 620)), (140, 0))
    input_pdf = source_pdf(list(zip([small_format, notation(count=14), notation(count=3)], sizes, strict=True)))
    source, target = _source(edition_inputs, settings, input_pdf, sizes)
    edition = models.ContentEdition.objects.create(arrangement=arrangement, part=part)
    scores = [
        models.ContentEdition.objects.create(arrangement=arrangement, score_role=role) for role in ("FULL", "CONDENSED")
    ]
    score_args = [
        {
            "page": number,
            "edition": str(score.pk),
            "label": str(score.get_score_role_display()),
            "archive": reverse("archive_preview:confirmed", args=[score.pk]),
        }
        for number, score in enumerate(scores, 2)
    ]
    project_args = []
    worker = nullcontext()
    if os.name == "posix":
        settings.SOURCE_DIR = tmp_path / "raw"
        settings.EXPORT_DIR = tmp_path / "export"
        settings.EXPORT_DIR.mkdir()
        settings.PROCESSED_DIR.mkdir()
        raw = settings.SOURCE_DIR / source.source_version.source_file.relative_path
        raw.parent.mkdir(parents=True)
        raw.write_bytes(input_pdf)
        worker = _worker()
        editor = reverse("archive_enhancement", args=[source.pk])
        project_args = [reverse("content_preference", args=[edition.pk]), _project_path(edition)]
    else:
        derivative, derived_pdf = _portable_derivative(source, actor, input_pdf, settings, tmp_path)
        editor = reverse("archive_preview:processed_proposal", args=[derivative.pk])
    origin = _browser_inputs(edition_inputs, settings, tmp_path, request)
    with worker:
        subprocess.run(
            [
                "node",
                str(Path(__file__).with_name("processed_editor.cjs")),
                origin,
                editor,
                str(edition.pk),
                reverse("archive_preview:confirmed", args=[edition.pk]),
                json.dumps(score_args),
                *project_args,
            ],
            check=True,
            timeout=150,
        )
    revision = edition.revisions.get()
    assert revision.inspections.count() == 1
    assert models.ContentConfirmation.objects.filter(inspection__revision=revision).exists()
    for page_number, score in enumerate(scores, 2):
        confirmation = models.ContentConfirmation.objects.get(inspection__revision__edition=score)
        selection = confirmation.inspection.revision.references.get().logical_page_revision.processed_selection
        assert selection.page.source_page.page_index == page_number - 1
        assert selection.bounds_points == pytest.approx([0, 0, *sizes[page_number - 1]], abs=0.01)
    selections = [reference.logical_page_revision.processed_selection for reference in revision.references.all()]
    assert [item.name for item in selections] == ["Partitur A3", "Leise Solostimme"]
    assert selections[0].bounds_points == pytest.approx([0, 0, *A3], abs=0.01)
    assert 28 < selections[1].bounds_points[0] < 40
    assert target.read_bytes() == input_pdf
    publication = selections[0].page.enhancement
    derivative_path = settings.PROCESSED_DIR / publication.derivative.relative_path
    if os.name == "posix":
        assert raw.read_bytes() == input_pdf
        expected, receipts = document(Processor(tmp_path), input_pdf, publication.request.configuration)
        assert publication.pages == json.loads(json.dumps(receipts))
        assert derivative_path.read_bytes() == expected
        run = GenerationRun.objects.get()
        assert run.job.status == "SUCCEEDED"
        pin = run.snapshot.project_content_inputs.get().payload
        assert pin["edition_id"] == str(edition.pk) and pin["schema"].endswith("-v2")
        generated = Processor(tmp_path).inspect((settings.EXPORT_DIR / run.artifacts.get().relative_path).read_bytes())
        assert len(generated.pages) == 3 and generated.pages[1].paper == "A3"
        left, bottom, right, top = selections[1].bounds_points
        assert [generated.pages[2].width_points, generated.pages[2].height_points] == pytest.approx(
            [right - left, top - bottom], abs=0.01
        )
    else:
        assert derivative_path.read_bytes() == derived_pdf
