"""Verify optional toner and geometry through actual rendered derivatives."""

import hashlib
from io import BytesIO

import pytest
from PIL import Image, ImageChops

from core.page_geometry import DisplayTransform, PageGeometry
from core.pdf import Processor
from core.pdf.enhancement import document, page
from core.scan_enhancement import DEFAULTS, PAGE_ALGORITHM, algorithm_for, enhance, validate
from core.scan_geometry import FULL_FRAME, move_parallel_edges, project_point
from tests.test_document_assessment import notation, source_pdf
from tests.test_scan_geometry_workflow import edge_music


def frame(**changes):
    return {
        "corners": FULL_FRAME,
        "edges": (0, 0, 0, 0),
        "angle": 0,
        "target_mm": (None, None),
        "padding_mm": 0,
        "tone": "color",
        "bilevel": False,
    } | changes


def faded_music():
    faint = edge_music().convert("L").point(lambda value: round(255 - (255 - value) * 0.34))
    illumination = Image.new("L", (850, 1))
    illumination.putdata([round(85 * (1 - x / 849)) for x in range(850)])
    return ImageChops.subtract(faint, illumination.resize(faint.size))


def _read(processor, data, index=0):
    with Image.open(BytesIO(processor.render(data, index, dpi=200))) as raster:
        return raster.convert("L")


def test_adaptive_threshold_preserves_faint_staves_in_rendered_and_saved_pdf(tmp_path):
    processor = Processor(tmp_path)
    original = faded_music()
    data = source_pdf([(original, (306, 223.2)), (notation(count=14), (841.89, 1190.55))])
    sha256 = hashlib.sha256(data).hexdigest()
    dimensions = processor.inspect(data).pages
    settings = DEFAULTS | {
        "deskew": False,
        "pages": {"1": frame(tone="adaptive", bilevel=True), "2": frame(tone="gray")},
    }
    assert algorithm_for(settings) == PAGE_ALGORITHM
    _, preview = page(processor, data, dimensions[0], 0, settings)
    assert preview.image.mode == "1"
    assert set(preview.image.get_flattened_data()) == {0, 255}
    global_tone = enhance(
        original,
        dimensions[0].size_mm,
        settings | {"pages": {"1": frame(tone="global", bilevel=True)}},
    ).image.convert("L")
    saved, receipts = document(processor, data, settings)
    actual = processor.inspect(saved).pages
    assert actual[1].size_mm == pytest.approx(dimensions[1].size_mm)
    assert actual[1].paper == "A3"
    dense_before = sum(_read(processor, data, 1).histogram()[:128])
    dense_after = sum(_read(processor, saved, 1).histogram()[:128])
    assert dense_before > 100_000
    assert dense_after == pytest.approx(dense_before, rel=0.01)
    assert [receipt["source_page"] for receipt in receipts] == [1, 2]
    assert receipts[0]["geometry"] == preview.geometry
    assert ImageChops.difference(_read(processor, saved), preview.image.convert("L")).getbbox() is None

    adaptive = preview.image.convert("L")
    assert adaptive.crop((10, 52, 150, 70)).getextrema() == (255, 255)
    assert global_tone.crop((10, 52, 150, 70)).getextrema() == (0, 0)
    assert sum(value == 0 for value in adaptive.crop((8, 95, 841, 97)).get_flattened_data()) >= 1600
    # This light, edge-adjacent annotation is separate from the staves.
    assert adaptive.crop((810, 318, 835, 320)).getextrema()[0] == 0
    assert processor.inspect(data).sha256 == sha256

    saved_page = actual[0]
    transform = DisplayTransform(PageGeometry(saved_page.media_box, saved_page.crop_box), 200 / 72)
    forward = receipts[0]["geometry"]["source_to_output_raster"]
    left, top = transform.to_points(project_point(forward, (10, 90)))
    right, bottom = transform.to_points(project_point(forward, (150, 110)))
    bounds = (left, bottom, right, top)
    region = processor.logical_pages([saved], [{"input": 0, "page": 0, "bounds": bounds, "orientation": 0}])
    composed = processor.compose(
        [{"number": 1, "title": "Synthetic", "state": "MUSIC", "data": region}],
        project="Technical verification",
        contents=False,
    )
    assert _read(processor, composed).getpixel((50, 5)) == 0


def test_parallel_edges_and_projective_receipt_round_trip():
    corners = ((0.04, 0.06), (0.93, 0.04), (0.96, 0.95), (0.03, 0.92))
    offsets = (0.01, 0.02, 0.03, 0.04)
    moved = move_parallel_edges(corners, offsets)
    for index in range(4):
        j = (index + 1) % 4
        x, y = (corners[j][axis] - corners[index][axis] for axis in range(2))
        u, v = (moved[j][axis] - moved[index][axis] for axis in range(2))
        assert x * v - y * u == pytest.approx(0, abs=1e-12)
    settings = DEFAULTS | {
        "pages": {
            "1": frame(
                corners=corners,
                edges=offsets,
                angle=12,
                target_mm=(170, 120),
                padding_mm=5,
            )
        }
    }
    result = enhance(edge_music(), (107.95, 78.74), settings)
    assert result.size_mm == (170, 120)
    geometry = result.geometry
    inverse = (*geometry["output_to_source_raster"], 1)
    for source, output in zip(moved, geometry["output_corners"], strict=True):
        source_pixels = tuple(value * pixels for value, pixels in zip(source, (850, 620), strict=True))
        assert project_point(geometry["source_to_output_raster"], source_pixels) == pytest.approx(output)
        assert project_point(inverse, output) == pytest.approx(source_pixels)
    center = (420, 310)
    assert project_point(inverse, project_point(geometry["source_to_output_raster"], center)) == pytest.approx(center)
    with pytest.raises(ValueError):
        validate(DEFAULTS | {"pages": {"1": frame(edges=(-0.1, 0, 0, 0))}})
    with pytest.raises(ValueError):
        validate(DEFAULTS | {"pages": {"1": frame(target_mm=(50, 80), padding_mm=25)}})
