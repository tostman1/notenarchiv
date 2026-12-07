"""Bounded pixel observations for review of exact source-page renditions."""

from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter

from core.scan_enhancement import staff_correction

ALGORITHM = "music-page-review-v2"
SAMPLE_EDGE = 960
FINGERPRINT_SIZE = (64, 96)
WINDOW_PAGES = 80
MAX_PAGES = 500


@dataclass(frozen=True)
class PageAssessment:
    measurements: dict
    warnings: tuple[str, ...]
    fingerprint: bytes | None


def _percentile(histogram, fraction):
    limit = sum(histogram) * fraction
    total = 0
    for value, count in enumerate(histogram):
        total += count
        if total > limit:
            return value
    return 255


def assess(image, *, rotation=0, crop_box_differs=False):
    """Measure image properties. Coverage or texture alone cannot identify music."""
    gray = image.convert("L")
    gray.thumbnail((SAMPLE_EDGE, SAMPLE_EDGE), Image.Resampling.LANCZOS)
    width, height = gray.size
    histogram = gray.histogram()
    paper = _percentile(histogram, 0.9)
    normal = ImageChops.invert(gray)
    ink_floor = min(24, max(9, (255 - _percentile(histogram, 0.03)) // 5)) + 255 - paper
    mask = normal.point(lambda value: 255 if value > ink_floor else 0)
    bounds = mask.getbbox()
    coverage = mask.histogram()[255] / (width * height)
    tile_paper, edge_paper = [], []
    divisions = 8
    for row in range(divisions):
        for column in range(divisions):
            tile = gray.crop(
                (
                    column * width // divisions,
                    row * height // divisions,
                    (column + 1) * width // divisions,
                    (row + 1) * height // divisions,
                )
            )
            if tile.width and tile.height:
                value = _percentile(tile.histogram(), 0.8)
                tile_paper.append(value)
                if {row, column} & {0, divisions - 1}:
                    edge_paper.append(value)

    uneven = max(tile_paper) - min(tile_paper)
    edge_shadow = bool(edge_paper and min(edge_paper) + 32 < paper)
    warnings = []
    if rotation:
        warnings.append("ROTATED")
    if crop_box_differs:
        warnings.append("PDF_CROP_BOX")
    if uneven >= 24:
        warnings.append("UNEVEN_BACKGROUND")
    if edge_shadow:
        warnings.append("LOCAL_SHADOW")
    if histogram[255] == width * height:
        warnings.append("WHITE_RENDER")
    elif coverage <= 0.00015:
        warnings.append("VERY_LOW_COVERAGE")

    values = {
        "sample": [width, height],
        "ink_fraction": round(coverage, 5),
        "background_spread": uneven,
        "pdf_rotation": rotation,
    }
    if not bounds or coverage <= 0.00015:
        return PageAssessment(values, tuple(warnings), None)

    left, top, right, bottom = bounds
    margins = left / width, top / height, (width - right) / width, (height - bottom) / height
    values["margins"] = [round(m, 3) for m in margins]
    if min(margins) <= 0.009:
        warnings.append("INK_AT_EDGE")
    if max(margins) >= 0.25 or abs(margins[0] - margins[2]) >= 0.16:
        warnings.append("UNEVEN_MARGINS")

    ink_only = ImageChops.multiply(normal, mask).histogram()
    ink_only[0] = 0
    contrast = _percentile(ink_only, 0.6) - (255 - paper)
    values["ink_contrast"] = contrast
    if contrast < 36:
        warnings.append("WEAK_CONTRAST")
    if contrast < 65:
        warnings.append("FAINT_MARKS")

    # Count isolated dark pixels, keeping dense regular notation out of the noise metric.
    neighbours = mask.filter(ImageFilter.MedianFilter(3))
    isolated = ImageChops.subtract(mask, neighbours)
    background = neighbours.filter(ImageFilter.MaxFilter(5))
    isolated_fraction = ImageChops.subtract(isolated, background).histogram()[255] / (width * height)
    values["isolated_dark_fraction"] = round(isolated_fraction, 5)
    if isolated_fraction >= 0.009:
        warnings.append("ISOLATED_MARKS")

    differences = ImageChops.difference(gray, gray.filter(ImageFilter.GaussianBlur(1.0)))
    edge_contrast = _percentile(ImageChops.multiply(differences, mask).histogram(), 1 - coverage / 2)
    values["edge_contrast"] = edge_contrast
    if contrast >= 36 and edge_contrast * 6 < contrast:
        warnings.append("SOFT_EDGES")

    # Soft edges and isolated artifacts can produce false staff peaks.
    angle = staff_correction(gray, 3) if not {"SOFT_EDGES", "ISOLATED_MARKS"}.intersection(warnings) else None
    if angle and abs(angle) >= 0.5:
        values["deskew_degrees"] = angle
        warnings.append("STAFF_SKEW")
    values["ink_aspect"] = round((right - left) / (bottom - top), 3)
    fingerprint = _fingerprint(gray, paper, ink_floor, angle)
    return PageAssessment(values, tuple(warnings), fingerprint)


def _fingerprint(gray, paper, ink_floor, angle):
    signal = ImageChops.invert(gray).point(lambda value: max(0, min(255, (value - (255 - paper) - ink_floor // 3) * 2)))
    if angle:
        signal = signal.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=0)
    frame = signal.point(lambda value: 255 if value > max(10, ink_floor - (255 - paper)) else 0).getbbox()
    if not frame:
        return None
    return signal.crop(frame).resize(FINGERPRINT_SIZE, Image.Resampling.BOX).tobytes()
