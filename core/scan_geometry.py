"""Reviewed scan-frame geometry in normalized top-left source coordinates."""

import math
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFilter, ImageStat

FULL_FRAME = ((0, 0), (1, 0), (1, 1), (0, 1))


def checked_corners(value):
    """Require a substantial convex quadrilateral in TL, TR, BR, BL order."""
    if not isinstance(value, (tuple, list)) or len(value) != 4:
        raise ValueError("Four scan corners are required")
    if any(
        not isinstance(point, (tuple, list))
        or len(point) != 2
        or any(type(number) not in (int, float) or not 0 <= number <= 1 for number in point)
        for point in value
    ):
        raise ValueError("Scan corners must lie on the source page")
    corners = tuple(tuple(point) for point in value)
    vectors = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(corners, corners[1:] + corners[:1], strict=True)]
    if not (vectors[0][0] > 0 and vectors[1][1] > 0 and vectors[2][0] < 0 and vectors[3][1] < 0):
        raise ValueError("Scan corners must follow source-page order")
    for first, second in zip(vectors, vectors[1:] + vectors[:1], strict=True):
        if first[0] * second[1] - first[1] * second[0] < 0.01:
            raise ValueError("Scan boundary must be substantial and convex")
    return corners


def paper_frame(image):
    """Propose a frame only with a light interior and dark surround on all sides."""
    gray = image.convert("L")
    gray.thumbnail((192, 192), Image.Resampling.BOX)
    gray = gray.filter(ImageFilter.MedianFilter(5))
    width, height = gray.size
    if min(width, height) < 32:
        return None
    mask = gray.point(lambda value: 255 if value >= 195 else 0)
    box = mask.getbbox()
    if not box:
        return None
    x0, y0, x1, y1 = box
    if min(x0, y0, width - x1, height - y1) < 3 or (x1 - x0) * (y1 - y0) < width * height / 2:
        return None
    inside = mask.crop(box)
    if inside.histogram()[255] < inside.width * inside.height * 0.90:
        return None
    strips = (
        (x0 - 3, y0, x0, y1),
        (x1, y0, x1 + 3, y1),
        (x0, y0 - 3, x1, y0),
        (x0, y1, x1, y1 + 3),
    )
    interior = ImageStat.Stat(gray.crop(box)).median[0]
    if any(interior - ImageStat.Stat(gray.crop(strip)).median[0] < 35 for strip in strips):
        return None
    # Proposals are never applied by the renderer. Interior shadows, light
    # surroundings and irregular or rotated silhouettes may yield no proposal.
    return ((x0 / width, y0 / height), (x1 / width, y0 / height), (x1 / width, y1 / height), (x0 / width, y1 / height))


def _frame_mask(size, points):
    image = Image.new("L", size)
    ImageDraw.Draw(image).polygon(points, fill=255)
    return image


def _inverse_projection(target, source):
    """Eight linear equations for Pillow's output-to-source projective map."""
    rows = []
    for (x, y), (u, v) in zip(target, source, strict=True):
        rows.extend(([x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]))
    for column in range(8):
        pivot = max(range(column, 8), key=lambda index: abs(rows[index][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        value = rows[column][column]
        if abs(value) < 1e-10:
            raise ValueError("Degenerate scan projection")
        rows[column] = [entry / value for entry in rows[column]]
        for other in range(8):
            if other != column:
                factor = rows[other][column]
                rows[other] = [a - factor * b for a, b in zip(rows[other], rows[column], strict=True)]
    return tuple(row[-1] for row in rows)


@dataclass(frozen=True)
class Rectification:
    image: Image.Image
    size_mm: tuple[float, float]
    transform: tuple[float, ...]


def rectify(image, size_mm, corners, angle, target_mm, padding_mm, *, check_budget):
    """Compose the reviewed frame, rotation and output placement for one resampling."""
    source = tuple((x * image.width, y * image.height) for x, y in checked_corners(corners))
    top, right, bottom, left = [math.dist(a, b) for a, b in zip(source, source[1:] + source[:1], strict=True)]
    width, height = (top + bottom) / 2, (left + right) / 2
    radians = math.radians(angle)
    cosine, sine = math.cos(radians), math.sin(radians)
    rotated = tuple(
        (x * cosine + y * sine, -x * sine + y * cosine)
        for x, y in (
            (-width / 2, -height / 2),
            (width / 2, -height / 2),
            (width / 2, height / 2),
            (-width / 2, height / 2),
        )
    )
    natural_width = 2 * max(abs(x) for x, _ in rotated)
    natural_height = 2 * max(abs(y) for _, y in rotated)
    density = min(image.width / size_mm[0], image.height / size_mm[1])
    padding = padding_mm * density
    if target_mm == (None, None):
        output = math.ceil(natural_width + 2 * padding), math.ceil(natural_height + 2 * padding)
        physical = tuple(pixels / density for pixels in output)
        scale = 1
    else:
        output = tuple(round(extent * density) for extent in target_mm)
        physical = target_mm
        scale = min((output[0] - 2 * padding) / natural_width, (output[1] - 2 * padding) / natural_height)
    check_budget(*output)
    if scale <= 0:
        raise ValueError("Scan padding exceeds the output canvas")
    target = tuple((x * scale + output[0] / 2, y * scale + output[1] / 2) for x, y in rotated)
    inverse = _inverse_projection(target, source)
    projected = image.transform(
        output,
        Image.Transform.PERSPECTIVE,
        inverse,
        resample=Image.Resampling.BICUBIC,
        fillcolor="white",
    )
    # Pixels outside the reviewed frame belong to the margin, even when the
    # projection can map them back to other pixels within the source image.
    projected = Image.composite(projected, Image.new("RGB", output, "white"), _frame_mask(output, target))
    return Rectification(projected, physical, inverse)
