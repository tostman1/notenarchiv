"""Conservative score defaults preserve geometry and never pair A4 pages."""

import pytest

from core.pdf.layout import A3, A4, plan
from tests.test_print_layout import geometry, piece


def test_original_score_historical_sheets_use_recorded_independent_faces():
    from apps.exports.reprint import sheet_pages

    result = plan((piece(identity="position:7", count=3, info=geometry(*A3)),), preserve_original=True)
    assert sheet_pages({"print_plan": result.manifest(), "page_count": 3}, [7]) == (0, 1, 2)


def test_explicit_native_a3_to_a4_print_records_actual_reduction():
    from core.pdf.imposition import impose
    from core.pdf.template_settings import DEFAULTS

    template = DEFAULTS | {
        "sheet_width": 210,
        "sheet_height": 297,
        "page_width": 210,
        "page_height": 297,
        "rows": 1,
        "columns": 1,
        "rotation": "SOURCE",
        "scale": "FIT",
    }
    result = impose((piece(identity="position:7", count=1, info=geometry(*A3)),), template)
    placement = result.manifest()["sheets"][0]["placements"][0]
    assert 0 < placement["matrix"][0] < 0.72
    assert placement["matrix"][0] == placement["matrix"][3]
    assert placement["source"]["width_points"] == A3[0]
    assert len(result.manifest()["sheets"]) == 1
    from django.template.loader import render_to_string

    from apps.printing.views import diagrams

    faces = diagrams(result)
    assert faces[0]["slots"][0]["reduced"] is True
    assert faces[0]["slots"][0]["scale_percent"] == round(placement["matrix"][0] * 100, 1)
    html = render_to_string("printing/_faces.html", {"faces": faces})
    assert "tatsächliche Skalierung" in html and "Verkleinerung" in html


@pytest.mark.parametrize("dimensions", [A4, A3, (340, 220), (420, 600)])
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_original_score_layout_keeps_every_page_and_physical_geometry(dimensions, rotation):
    info = geometry(*dimensions, rotation=rotation, unit=2, origin=(13, -7))
    result = plan((piece(count=4, info=info),), mode="ARCHIVE_NOTES", preserve_original=True)
    assert len(result.sheets) == 4
    for index, sheet in enumerate(result.sheets):
        assert sheet.media_box == info.media_box
        assert sheet.crop_box == info.crop_box
        assert sheet.rotation == rotation
        assert sheet.user_unit == 2
        assert len(sheet.placements) == 1
        assert sheet.placements[0].page == index
        assert sheet.placements[0].matrix == (1, 0, 0, 1, 0, 0)


@pytest.mark.parametrize("pages", [[0], [4], [2, 1], [1, 1], []])
def test_historical_score_page_selection_rejects_invalid_order_and_bounds(pages):
    from django.core.exceptions import ValidationError

    from apps.exports.reprint import historical_score_pages

    with pytest.raises(ValidationError):
        historical_score_pages({"kind": "CONDUCTOR", "page_count": 3}, pages)


def test_historical_score_page_selection_uses_exact_artifact_indices():
    from apps.exports.reprint import historical_score_pages

    assert historical_score_pages({"kind": "CONDUCTOR", "page_count": 3}, [1, 3]) == (0, 2)


@pytest.mark.django_db
def test_historical_score_excerpt_requires_login_and_post(client):
    from uuid import uuid4

    from django.contrib.auth import get_user_model
    from django.urls import reverse

    url = reverse("historical_score_excerpt", args=[uuid4()])
    assert client.post(url, {"pages": "1"}).status_code == 302
    actor = get_user_model().objects.create_user(username="synthetic-score-excerpt")
    client.force_login(actor)
    assert client.get(url).status_code == 405
    assert client.post(url, {"pages": "1"}).status_code == 404


@pytest.mark.django_db
def test_historical_score_excerpt_rejects_oversized_text_without_extraction(client, monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from django.contrib.auth import get_user_model
    from django.urls import reverse

    from apps.exports import views

    client.force_login(get_user_model().objects.create_user(username="synthetic-score-bounds"))
    artifact = SimpleNamespace(run=object(), manifest={"kind": "CONDUCTOR", "page_count": 2})
    monkeypatch.setattr(views, "get_object_or_404", lambda *args, **kwargs: artifact)
    monkeypatch.setattr(views, "verified_complete", lambda run: True)

    def forbidden(*args):
        raise AssertionError("Oversized selection must not extract historical bytes")

    monkeypatch.setattr(views.reprint, "extract", forbidden)
    response = client.post(reverse("historical_score_excerpt", args=[uuid4()]), {"pages": "1" + " " * 5000 + "2"})
    assert response.status_code == 400


def test_historical_score_extraction_verifies_bytes_and_preserves_mixed_geometry(tmp_path, settings):
    from hashlib import sha256
    from io import BytesIO
    from types import SimpleNamespace

    from pypdf import PdfReader, PdfWriter

    from apps.exports.reprint import extract, historical_score_pages
    from core.files import FileError

    writer = PdfWriter()
    for width, height in [(842, 1191), (595, 842), (720, 510)]:
        writer.add_blank_page(width=width, height=height)
    writer.pages[2].rotate(90)
    buffer = BytesIO()
    writer.write(buffer)
    original = buffer.getvalue()
    root = tmp_path / "synthetic-exports"
    root.mkdir()
    path = root / "score.pdf"
    path.write_bytes(original)
    settings.EXPORT_DIR = root
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "diagnostics"
    artifact = SimpleNamespace(relative_path="score.pdf", sha256=sha256(original).hexdigest(), byte_size=len(original))
    pages = historical_score_pages({"kind": "CONDUCTOR", "page_count": 3}, [1, 3])
    output = PdfReader(BytesIO(extract(artifact, pages)))
    assert len(output.pages) == 2
    assert tuple(output.pages[0].mediabox) == (0, 0, 842, 1191)
    assert tuple(output.pages[1].mediabox) == (0, 0, 720, 510)
    assert output.pages[1].rotation == 90
    assert path.read_bytes() == original
    path.write_bytes(original + b"changed")
    with pytest.raises(FileError, match="CONTENT_CHANGED"):
        extract(artifact, pages)
