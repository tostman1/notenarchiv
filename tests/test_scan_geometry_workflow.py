"""Geometry and notation fidelity through the synthetic production PDF pipeline."""

from io import BytesIO

import pytest
from PIL import Image, ImageChops, ImageDraw

from core.pdf import Processor
from core.pdf.enhancement import document, page
from core.scan_enhancement import DEFAULTS, enhance, validate
from core.scan_geometry import FULL_FRAME, paper_frame
from tests.test_document_assessment import source_pdf


def edge_music():
    im = Image.new("RGB", (850, 620), "white")
    draw = ImageDraw.Draw(im)
    for y in (95, 106, 117, 128, 139, 350, 361, 372, 383, 394):
        draw.line((7, y, 842, y), fill=(35, 35, 35), width=2)
    draw.ellipse((18, 88, 34, 100), fill=(0, 0, 0))
    draw.arc((6, 370, 45, 416), 25, 300, fill=(165, 165, 165), width=2)
    draw.line((815, 320, 838, 338), fill=(158, 89, 61), width=3)
    draw.line((810, 318, 835, 318), fill=(205, 205, 205), width=2)
    return im


def _render(processor, pdf):
    with Image.open(BytesIO(processor.render(pdf, dpi=200))) as raster:
        return raster.copy()


def _staff_span(image):
    mask = image.convert("L").point(lambda value: 255 if value < 130 else 0)
    bounds = mask.getbbox()
    return bounds[2] - bounds[0]


def _color_marks(image):
    return sum(1 for r, g, b in image.get_flattened_data() if r - g > 25 and r - b > 45)


def test_paper_frame_requires_a_clear_surround():
    page_image = Image.new("RGB", (450, 600), (86, 85, 84))
    image = edge_music().resize((378, 504))
    page_image.paste(image, (35, 52))
    bounds = paper_frame(page_image)
    assert bounds is not None
    assert bounds[0] == pytest.approx((35 / 450, 52 / 600), abs=0.02)
    assert paper_frame(image) is None
    # A shadow or a dark stripe is not an enclosed boundary.
    ImageDraw.Draw(image).rectangle((0, 0, 20, image.height), fill=(80, 80, 80))
    assert paper_frame(image) is None


@pytest.mark.parametrize(
    "corners",
    [
        [[0, 0], [1, 1], [1, 0], [0, 1]],
        [[0, 0], [0, 0], [1, 1], [0, 1]],
        [[0, 0], [1.01, 0], [1, 1], [0, 1]],
        [[0, 0], [1, 0], [0.01, 0.01], [0, 1]],
    ],
)
def test_reviewed_frame_rejects_crossed_degenerate_and_out_of_bounds_corners(corners):
    with pytest.raises(ValueError):
        validate(DEFAULTS | {"geometry": {"page": 1, "corners": corners, "angle": 0, "tone": "color"}})


def test_perspective_rectification_and_rotation_use_one_geometry():
    image = edge_music()
    corners = ((0.04, 0.03), (0.97, 0.06), (0.93, 0.97), (0.02, 0.95))
    result = enhance(
        image,
        (107.95, 78.74),
        DEFAULTS
        | {
            "geometry": {"page": 1, "corners": corners, "angle": -2.8, "tone": "color"},
            "width_mm": 170,
            "height_mm": 120,
        },
    )
    assert result.image.size == (1339, 945)
    assert result.geometry["source_corners"] == corners
    assert result.image.getpixel((0, 0)) == (255, 255, 255)
    assert result.geometry["output_size_mm"] == [170, 120]
    assert len(result.geometry["output_to_source_raster"]) == 8
    assert "REVIEW_MANUAL_FRAME" in result.warnings


def test_preview_saved_derivative_regions_and_generation_preserve_edge_marks(tmp_path):
    processor = Processor(tmp_path)
    source_size = (306, 223.2)
    image = edge_music()
    data = source_pdf([(image, source_size), (image, (842, 1191))])
    first, second = processor.inspect(data).pages
    identity = DEFAULTS | {"deskew": False}
    _, before = page(processor, data, first, 0, identity)
    assert ImageChops.difference(before.image, _render(processor, data)).getbbox() is None

    # Equivalent numerical controls on an expanded, aspect-preserving canvas.
    # The production contrast acts on the bright background only and crop trims pure white.
    manual = {"page": 1, "corners": FULL_FRAME, "angle": -2.8, "tone": "color"}
    rotated = identity | {"geometry": manual}
    toned = identity | {"contrast": True, "strength": 12}
    cropped = identity | {"crop": True, "padding_mm": 1.5}
    combined = rotated | {
        "width_mm": first.size_mm[0] * 1.25,
        "height_mm": first.size_mm[1] * 1.25,
        "contrast": True,
        "strength": 12,
        "padding_mm": 1.5,
    }
    for configuration in (rotated, toned, cropped, combined):
        _, preview = page(processor, data, first, 0, configuration)
        assert _staff_span(preview.image) >= _staff_span(before.image) * 0.96
        assert _color_marks(preview.image) >= _color_marks(before.image) * 0.75
    derivative, receipts = document(processor, data, combined)
    one, two = processor.inspect(derivative).pages
    assert one.size_mm == pytest.approx(preview.size_mm, abs=1e-4)
    assert two.size_mm == pytest.approx(second.size_mm, abs=1e-4)
    assert receipts[0]["source_page"] == 1
    assert "geometry" not in receipts[1]
    assert _staff_span(_render(processor, derivative)) >= _staff_span(preview.image) - 2
    assert _color_marks(_render(processor, derivative)) >= _color_marks(preview.image) * 0.75

    # The extraction is positioned in derivative PDF points. Original source
    # region revisions still pin their own independent source-page coordinates.
    regions = processor.logical_pages(
        [derivative],
        [{"input": 0, "page": 0, "bounds": one.crop_box, "orientation": 0}],
    )
    generated = processor.compose(
        [{"number": 1, "title": "Synthetic", "state": "MUSIC", "data": regions}],
        project="Track D",
        contents=False,
    )
    assert processor.inspect(generated).pages[0].size_mm == pytest.approx(one.size_mm, abs=1e-4)
    assert _staff_span(_render(processor, generated)) >= _staff_span(preview.image) - 2
    assert _color_marks(_render(processor, generated)) >= _color_marks(preview.image) * 0.75
    assert processor.inspect(data).pages == (first, second)
