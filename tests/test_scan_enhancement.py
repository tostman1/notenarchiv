"""Staff-based correction and notation-safe processing on authored fixtures."""

import pytest
from PIL import Image, ImageDraw

from core.scan_enhancement import DEFAULTS, enhance, staff_correction, validate


def notation():
    image = Image.new("RGB", (800, 640), "white")
    draw = ImageDraw.Draw(image)
    for top in (125, 245, 365):
        for line in range(5):
            y = top + line * 10
            draw.line((75, y, 735, y), fill="black", width=2)
        draw.ellipse((300, top + 13, 317, top + 25), fill="black")
        draw.line((317, top - 8, 317, top + 20), fill="black")
    return image


@pytest.mark.parametrize("angle", [-2, 0, 1.5])
def test_staff_correction_finds_small_synthetic_skew(angle):
    source = notation().rotate(angle, fillcolor="white")
    current = enhance(source, (200, 160), DEFAULTS)
    assert current.correction == pytest.approx(-angle, abs=0.25)
    assert not current.warnings
    assert staff_correction(current.image, 3) == pytest.approx(0, abs=0.25)


def test_uncertain_skew_and_disabled_stages_retain_color_and_pixels():
    image = Image.new("RGB", (300, 240), (255, 255, 255))
    ImageDraw.Draw(image).line((5, 65, 110, 97), fill=(128, 57, 25), width=3)
    result = enhance(image, (150, 120), DEFAULTS)
    assert result.warnings == ("SKEW_UNCERTAIN",)
    assert result.image.tobytes() == image.tobytes()
    assert not enhance(image, (150, 120), DEFAULTS | {"deskew": False}).warnings


def test_background_correction_preserves_dark_and_colored_marks():
    image = Image.new("RGB", (300, 240), (230, 230, 230))
    draw = ImageDraw.Draw(image)
    draw.line((0, 18, 290, 18), fill="black")
    draw.point((299, 239), fill=(200, 40, 35))
    draw.point((149, 100), fill=(224, 224, 224))
    for stage in ("noise", "shadow", "contrast"):
        result = enhance(image, (150, 120), DEFAULTS | {"deskew": False, stage: True})
        assert result.image.getpixel((0, 18)) == (0, 0, 0)
        assert result.image.getpixel((299, 239)) == (200, 40, 35)
        assert result.image.getpixel((149, 100))[0] > 224
        assert result.warnings == ("REVIEW_BACKGROUND_ADJUSTMENTS",)


def test_crop_keeps_faint_edge_mark_and_respects_padding_and_target_format():
    image = Image.new("RGB", (300, 240), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 60, 120, 139), fill="black")
    draw.point((290, 81), fill=(255, 255, 254))
    config = DEFAULTS | {"deskew": False, "crop": True, "padding_mm": 4}
    cropped = enhance(image, (150, 120), config)
    assert cropped.image.size == (277, 96)
    assert cropped.image.getpixel((268, 29)) == (255, 255, 254)
    normal = enhance(image, (150, 120), config | {"width_mm": 170, "height_mm": 120})
    assert normal.size_mm == (170, 120) and normal.image.size == (340, 240)
    assert normal.image.getpixel((0, 0)) == (255, 255, 255)
    assert image.size == (300, 240)


@pytest.mark.parametrize(
    "changes", [{"max_skew": 6}, {"strength": False}, {"width_mm": 170}, {"padding_mm": float("nan")}]
)
def test_settings_are_bounded_and_require_both_physical_dimensions(changes):
    with pytest.raises(ValueError):
        validate(DEFAULTS | changes)
