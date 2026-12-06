"""Actual-size marchbook geometry and immutable shared print controls."""

import json
import os
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from pypdf import PdfReader

from apps.exports import print_services
from apps.exports.library_services import classify
from apps.exports.reprint import sheet_pages
from apps.exports.snapshot_services import authorize
from apps.projects.preflight_services import build_report
from core.pdf import Processor
from core.pdf.imposition import impose
from core.pdf.layout import A3, A4, MM, LogicalPage, LogicalPiece
from core.pdf.template_settings import DEFAULTS, marchbook_configuration
from core.pdf.types import PageInfo
from tests.pdf_fixtures import pdf
from tests.test_archive_publication import installation as _installation
from tests.test_export_library import publish_synthetic_outputs
from tests.test_generation_publication import export_action
from tests.test_generation_snapshots import permission
from tests.test_resolution import resolver_inputs as _fixture

resolver_inputs = _fixture
installation = _installation


@pytest.mark.parametrize("size", [(170, 120), (180, 125)])
def test_marchbook_output_keeps_cover_parity_and_intact_source(size, tmp_path):
    source = pdf(sizes=(A4, A4, A3))
    origin = [
        {"identity": "cover", "kind": "COVER", "pages": [0]},
        {"identity": "contents", "kind": "CONTENTS", "pages": [1]},
        {"identity": "position:3", "kind": "MUSIC", "pages": [2]},
    ]
    configuration = marchbook_configuration({"width_mm": size[0], "height_mm": size[1]})
    output, result = Processor(tmp_path).print_pdf(
        source,
        origin,
        template=configuration | {"sides": "DUPLEX", "pad": True},
        pagination={"position:3": ["FRONT"]},
    )
    rendered = PdfReader(BytesIO(output))
    assert len(rendered.pages) == 4
    for page in rendered.pages:
        assert tuple(page.mediabox)[2:] == pytest.approx((size[0] * MM, size[1] * MM))
    faces = result["plan"]["sheets"]
    assert faces[2]["placements"][0]["kind"] == "MUSIC" and faces[2]["face"] == "FRONT"
    assert faces[2]["placements"][0]["source"]["width_points"] == pytest.approx(A3[0])
    assert not faces[3]["placements"]
    assert "Straße 2" in rendered.pages[2].extract_text()
    assert len(PdfReader(BytesIO(source)).pages) == 3


def test_saved_marchbook_print_controls_are_signed_and_preserve_historical_format(
    resolver_inputs, client, settings, tmp_path
):
    actor, project, _, _, _, positions, *_ = resolver_inputs
    client.force_login(actor)
    url = reverse("project_piece_change", args=[project.pk])
    photo = {"action": "print", "position": positions[0].pk, "expected_revision": project.revision, "front_start": True}
    assert client.post(url, photo).status_code == 302
    assert client.post(url, photo).status_code == 409
    assert build_report(project.pk).payload["positions"][0]["print"] == ["FRONT"]
    reading = authorize(**permission(resolver_inputs))
    reading, [artifact] = publish_synthetic_outputs(reading, settings, tmp_path)
    assert "PIECE_LIST_CHANGED" not in classify(artifact).stale_reasons
    token = print_services.token(reading.snapshot, actor, marchbook=True)
    preview = client.post(reverse("generation_print_preview", args=[reading.pk]), {"token": token})
    assert preview.context["pin"]["configuration"]["page_width"] == project.width_mm
    target = print_services.authorize_print(reading.snapshot_id, token, actor)
    assert target.snapshot.payload["positions"][0]["print"] == ["FRONT"]
    assert target.snapshot.payload["print_template"]["configuration"]["page_width"] == project.width_mm
    type(project).objects.filter(pk=project.pk).update(width_mm=190)
    target.snapshot.refresh_from_db()
    target.snapshot.full_clean()
    assert target.snapshot.payload["print_template"]["configuration"]["page_width"] != 190


def test_historical_replacement_keeps_original_back_and_requires_shared_sheet_acknowledgement():
    manifest = {
        "page_count": 4,
        "print_plan": {
            "schema": 2,
            "sheets": [
                {"sheet_number": 1, "placements": [{"piece": "position:4"}]},
                {"sheet_number": 1, "placements": []},
                {"sheet_number": 2, "placements": [{"piece": "position:5"}]},
                {"sheet_number": 2, "placements": [{"piece": "position:6"}]},
            ],
        },
    }
    assert sheet_pages(manifest, [4]) == (0, 1)
    with pytest.raises(ValidationError, match="weitere Inhalte"):
        sheet_pages(manifest, [5])
    assert sheet_pages(manifest, [5], include_shared=True) == (2, 3)
    assert sheet_pages(manifest, [6, 5]) == (2, 3)


def test_related_pieces_can_move_together_and_explicit_breaks_take_precedence():
    box = (0, 0, *A4)
    geometry = PageInfo(box, box, 1, 0, *A4)
    pieces = tuple(
        LogicalPiece(f"position:{index}", "MUSIC", (LogicalPage("reading", index, geometry),)) for index in range(1, 5)
    )
    together = impose(pieces, DEFAULTS, pagination={"position:2": ["KEEP"]})
    assert [[slot["page"] for slot in face.slots] for face in together.sheets] == [[1, None], [3, 4], [5, None]]
    separated = impose(pieces, DEFAULTS, pagination={"position:1": ["KEEP"], "position:2": ["BREAK", "KEEP"]})
    assert [entry.page for entry in separated.sheets[1].placements] == [2, 3]
    assert "RELATED_GROUP_SPLIT" in separated.sheets[0].warnings


@pytest.mark.skipif(os.name != "posix", reason="Managed export publication requires POSIX")
def test_worker_reprints_pinned_marchbook_and_extracts_exact_historical_sheet(installation):
    ids = installation.action("setup")
    installation.worker()
    ids = installation.action("review", ids)
    installation.worker()
    ids = export_action(installation, "setup", {**ids, "marchbook": True})
    installation.worker()
    print_ids = json.loads(
        installation.code(
            "from apps.exports.models import GenerationRun\n"
            "from apps.exports.print_services import authorize_print,token\n"
            "reading=GenerationRun.objects.get(pk=data['run']).snapshot\n"
            "run=authorize_print(reading.pk, token(reading,reading.actor,marchbook=True),reading.actor)\n"
            "print(json.dumps({'print_run':str(run.pk)}))",
            ids,
        )
    )
    installation.worker()
    replay_ids = json.loads(
        installation.code(
            "from io import BytesIO\n"
            "from pypdf import PdfReader\n"
            "from apps.exports.models import GenerationRun\n"
            "from apps.exports.generation import verified_complete\n"
            "from apps.exports.library_services import classify\n"
            "from apps.exports.print_services import authorize_print,token\n"
            "from apps.exports.reprint import extract,sheet_pages\n"
            "from apps.projects.models import Project,ProjectPosition\n"
            "run=GenerationRun.objects.get(pk=data['print_run']); assert verified_complete(run),run.job.error_code\n"
            "artifact=run.artifacts.first(); plan=artifact.manifest['print_plan']\n"
            "assert (plan['template']['page_width'],plan['template']['page_height'])==(170,120)\n"
            "sheets=sheet_pages(artifact.manifest,[1]); assert len(sheets)==1\n"
            "page=PdfReader(BytesIO(extract(artifact,sheets))).pages[0]\n"
            "assert abs(float(page.mediabox.width)-170*72/25.4)<.001\n"
            "ProjectPosition.objects.filter(project_id=run.snapshot.project_id,order=1).update(print_front_start=True)\n"
            "assert 'PROJECT_OPTIONS_CHANGED' in classify(artifact).stale_reasons\n"
            "Project.objects.filter(pk=run.snapshot.project_id).update(width_mm=200)\n"
            "actor=run.snapshot.actor\n"
            "replay=authorize_print(run.snapshot_id,token(run.snapshot,actor,reprint=True),actor)\n"
            "assert replay.snapshot.payload==run.snapshot.payload\n"
            "print(json.dumps({**data,'replay':str(replay.pk)}))",
            print_ids,
        )
    )
    installation.worker()
    installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import verified_complete\n"
        "first=GenerationRun.objects.get(pk=data['print_run']); replay=GenerationRun.objects.get(pk=data['replay'])\n"
        "assert verified_complete(first) and verified_complete(replay)\n"
        "assert sorted(first.artifacts.values_list('sha256',flat=True))=="
        "sorted(replay.artifacts.values_list('sha256',flat=True))",
        replay_ids,
    )
    installation.code(
        "from django.test import Client\n"
        "from django.urls import reverse\n"
        "from apps.exports.models import ExportArtifact,GenerationRun\n"
        "from apps.exports.reprint import extract,sheet_pages\n"
        "from apps.jobs.models import Job\n"
        "first=GenerationRun.objects.get(pk=data['print_run'])\n"
        "replay=GenerationRun.objects.get(pk=data['replay'])\n"
        "original=first.artifacts.order_by('pk').first()\n"
        "replacement=replay.artifacts.get(participant_id=original.participant_id)\n"
        "foreign=replay.artifacts.exclude(participant_id=original.participant_id).get()\n"
        "url=reverse('generation_replacement_sheets',args=[original.pk])\n"
        "client=Client(HTTP_HOST='localhost',enforce_csrf_checks=True)\n"
        "assert client.get(url).status_code==302\n"
        "client.force_login(first.snapshot.actor)\n"
        "assert client.post(url,{}).status_code==403\n"
        "selection=client.get(url)\n"
        "assert selection.status_code==200\n"
        "assert selection.content.count(b'<option value=\"\" selected>')==2\n"
        "token=client.cookies['notenarchiv_csrftoken'].value\n"
        "request={'position':1,'csrfmiddlewaretoken':token}\n"
        "assert client.post(url,request|{'replacement':foreign.pk}).status_code==400\n"
        "before=(Job.objects.count(),ExportArtifact.objects.count())\n"
        "response=client.post(url,request|{'replacement':replacement.pk})\n"
        "assert response.status_code==200,response.content if not response.streaming else response.status_code\n"
        "assert response['Content-Security-Policy']==\"sandbox; default-src 'none'\"\n"
        "assert b''.join(response.streaming_content)==extract(replacement,sheet_pages(replacement.manifest,[1]))\n"
        "assert (Job.objects.count(),ExportArtifact.objects.count())==before\n"
        "from config.env import env\n"
        "file=replay.snapshot.inputs.filter(participant_id=original.participant_id).first().archive_file\n"
        "(env.curated_dir/file.relative_path).unlink()\n"
        "response=client.post(url,request|{'replacement':replacement.pk})\n"
        "assert response.status_code==409,response.content\n"
        "download=reverse('generation_download',args=[replacement.pk])\n"
        "assert client.get(download).status_code==200",
        replay_ids,
    )
