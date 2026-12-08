"""Conservative page processing with millimetre geometry and no archive I/O."""

import math
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter

from core.scan_geometry import checked_corners, rectify

ALGORITHM = "staff-projection-v1"
FRAME_ALGORITHM = "reviewed-scan-frame-v1"
MAX_PIXELS = 16_000_000
DEFAULTS = {
    "deskew": True,
    "max_skew": 3,
    "noise": False,
    "shadow": False,
    "contrast": False,
    "strength": 20,
    "crop": False,
    "padding_mm": 4,
    "width_mm": None,
    "height_mm": None,
}


def validate(value):
    if not isinstance(value, dict) or value.keys() - {"geometry"} != DEFAULTS.keys():
        raise ValueError("Invalid enhancement settings")
    if any(type(value[key]) is not bool for key in ("deskew", "noise", "shadow", "contrast", "crop")):
        raise ValueError("Invalid enhancement stage")
    for key, lower, upper in (("max_skew", 0.5, 5), ("strength", 1, 50), ("padding_mm", 0, 30)):
        if type(value[key]) not in (int, float) or not lower <= value[key] <= upper:
            raise ValueError("Invalid enhancement parameter")
    dimensions = value["width_mm"], value["height_mm"]
    if dimensions != (None, None) and any(type(v) not in (int, float) or not 30 <= v <= 600 for v in dimensions):
        raise ValueError("Invalid enhancement target size")
    if "geometry" in value:
        frame = value["geometry"]
        if not isinstance(frame, dict) or set(frame) != {"page", "corners", "angle", "tone"}:
            raise ValueError("Invalid reviewed scan frame")
        if type(frame["page"]) is not int or not 1 <= frame["page"] <= 500:
            raise ValueError("Reviewed scan page is out of range")
        if type(frame["angle"]) not in (int, float) or not -180 <= frame["angle"] <= 180:
            raise ValueError("Invalid reviewed scan rotation")
        if frame["tone"] not in ("color", "gray"):
            raise ValueError("Invalid scan tone")
        checked_corners(frame["corners"])
    return value


def algorithm_for(configuration):
    return FRAME_ALGORITHM if isinstance(configuration, dict) and "geometry" in configuration else ALGORITHM


@dataclass(frozen=True)
class EnhancedPage:
    image: Image.Image
    size_mm: tuple[float, float]
    correction: float
    warnings: tuple[str, ...]
    geometry: dict | None = None


def _staff_score(mask, angle):
    rotated = mask.rotate(angle, resample=Image.Resampling.NEAREST, fillcolor=0)
    rows = rotated.resize((1, rotated.height), Image.Resampling.BOX).get_flattened_data()
    peaks = [row for row in range(1, len(rows) - 1) if rows[row] >= 60 and rows[row - 1] < rows[row] >= rows[row + 1]]
    evidence = {row: rows[row] for row in peaks}
    score = 0
    for first in peaks:
        for spacing in range(3, 25):
            staff = [
                max(evidence.get(first + line * spacing + offset, 0) for offset in (-1, 0, 1)) for line in range(5)
            ]
            if all(staff):
                score = max(score, sum(staff))
    return score


def staff_correction(image, maximum):
    sample = image.convert("L")
    sample.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
    mask = sample.point(lambda value: 255 if value < 150 else 0)
    steps = math.ceil(maximum * 4)
    samples = [
        (step * maximum / steps, _staff_score(mask, step * maximum / steps)) for step in range(-steps, steps + 1)
    ]
    angle, score = max(samples, key=lambda item: (item[1], -abs(item[0])))
    competitor = max(found for candidate, found in samples if abs(candidate - angle) >= 0.49)
    if score == 0 or score < competitor * 1.15 or abs(angle) >= maximum:
        return None
    return angle


def _bounded(width, height):
    if min(width, height) < 1 or width * height > MAX_PIXELS:
        raise ValueError("Enhancement pixel budget exceeded")


def _lighten_background(image, mask, strength):
    tinted = Image.blend(image, Image.new("RGB", image.size, "white"), strength / 100)
    return Image.composite(tinted, image, mask)


def enhance(image, size_mm, settings):
    settings = validate(settings)
    _bounded(*image.size)
    if len(size_mm) != 2 or not all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 1200 for v in size_mm):
        raise ValueError("Invalid source page geometry")
    density = min(image.width / size_mm[0], image.height / size_mm[1])
    image = image.convert("RGB")
    warnings = []
    receipt = None
    frame = settings.get("geometry")
    if frame:
        source_size = image.size
        target = settings["width_mm"], settings["height_mm"]
        size = rectify(
            image, size_mm, frame["corners"], frame["angle"], target, settings["padding_mm"], check_budget=_bounded
        )
        image, size_mm = size.image, size.size_mm
        receipt = {
            "source_corners": frame["corners"],
            "source_raster": list(source_size),
            "output_pixels": list(image.size),
            "output_size_mm": list(size_mm),
            "output_to_source_raster": list(size.transform),
        }
        warnings.append("REVIEW_MANUAL_FRAME")
        if frame["tone"] == "gray":
            image = image.convert("L").convert("RGB")
            warnings.append("REVIEW_GRAYSCALE")
    angle = frame["angle"] if frame else staff_correction(image, settings["max_skew"]) if settings["deskew"] else 0
    if angle is None:
        warnings.append("SKEW_UNCERTAIN")
    if angle and not frame:
        width, height = image.size
        sine, cosine = math.sin(abs(math.radians(angle))), math.cos(math.radians(angle))
        _bounded(math.ceil(width * cosine + height * sine) + 2, math.ceil(width * sine + height * cosine) + 2)
        image = image.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor="white")
        size_mm = (size_mm[0] * image.width / width, size_mm[1] * image.height / height)

    # Derive crop from the pre-adjustment page so even faint markings that
    # become lighter in another stage cannot be cropped away.
    bounds = ImageChops.invert(image).getbbox() if settings["crop"] else None
    if settings["noise"] or settings["shadow"] or settings["contrast"]:
        luminance = image.convert("L")
        # Only the bright end of the range is eligible. A dark-neighbour guard
        # protects the ink and its pale antialiasing and handwriting boundaries.
        eligible = luminance.filter(ImageFilter.MinFilter(3)).point(lambda value: 255 if value >= 224 else 0)
        if settings["noise"]:
            isolated = ImageChops.subtract(luminance.filter(ImageFilter.MedianFilter(3)), luminance)
            image = _lighten_background(
                image, ImageChops.multiply(eligible, isolated.point(lambda x: min(255, x * 8))), settings["strength"]
            )
        if settings["shadow"]:
            background = luminance.resize((32, 32), Image.Resampling.BOX).filter(ImageFilter.MaxFilter(3))
            correction = ImageChops.invert(background.resize(image.size, Image.Resampling.BILINEAR))
            image = _lighten_background(
                image, ImageChops.multiply(eligible, correction.point(lambda x: min(255, x * 5))), settings["strength"]
            )
        if settings["contrast"]:
            image = _lighten_background(image, eligible, settings["strength"])
        warnings.append("REVIEW_BACKGROUND_ADJUSTMENTS")

    if settings["crop"] and not frame:
        # Any departure from white, in any channel, stays inside the crop.
        if bounds:
            left, top, right, bottom = bounds
            pad = math.ceil(density * settings["padding_mm"])
            box = (
                max(0, left - pad),
                max(0, top - pad),
                min(image.width, right + pad),
                min(image.height, bottom + pad),
            )
            size_mm = (size_mm[0] * (box[2] - box[0]) / image.width, size_mm[1] * (box[3] - box[1]) / image.height)
            image = image.crop(box)
        else:
            warnings.append("CROP_NO_CONTENT")

    if settings["width_mm"] is not None and not frame:
        size_mm = settings["width_mm"], settings["height_mm"]
        width, height = (max(1, round(density * extent)) for extent in size_mm)
        _bounded(width, height)
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), "white")
        canvas.paste(image, ((width - image.width) // 2, (height - image.height) // 2))
        image = canvas
    return EnhancedPage(image, size_mm, angle or 0, tuple(warnings), receipt)
