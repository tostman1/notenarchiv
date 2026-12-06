"""Actual-size marchbook geometry and immutable shared print controls."""

from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from pypdf import PdfReader

from apps.exports import print_services
from apps.exports.reprint import sheet_pages
from apps.exports.snapshot_services import authorize
from apps.projects.preflight_services import build_report
from core.pdf import Processor
from core.pdf.layout import A3, A4, MM
from core.pdf.template_settings import marchbook_configuration
from tests.pdf_fixtures import pdf
from tests.test_export_library import publish_synthetic_outputs
from tests.test_generation_snapshots import permission
from tests.test_resolution import resolver_inputs as _fixture

resolver_inputs = _fixture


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
    reading, _artifacts = publish_synthetic_outputs(reading, settings, tmp_path)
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
