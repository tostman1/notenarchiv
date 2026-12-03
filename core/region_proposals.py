"""Conservative review-only partitions from owned raster gutters and OCR anchors."""

import math
import re
from dataclasses import dataclass

from core.raster_evidence import _inspect_render

_EXPLICIT_HEADING = re.compile(r"^(?:(?:Titel|Title)\s*:\s*|(?:Nr|No)\.\s*\d{1,4}[.)]?\s+)\S", re.IGNORECASE)


def explicit_heading_boxes(words):
    """Bounded native OCR line anchors; no inferred title or catalog identity."""
    if not isinstance(words, list) or len(words) > 2048:
        return ()
    lines = {}
    for word in words:
        if not isinstance(word, dict):
            return ()
        line, box, text = word.get("line"), word.get("box"), word.get("text")
        if (
            not isinstance(line, list)
            or len(line) != 4
            or any(type(value) is not int or not 0 <= value <= 100000 for value in line)
            or not isinstance(box, list)
            or len(box) != 4
            or any(type(value) is not int or not 0 <= value <= 100000 for value in box)
            or not box[0] < box[2]
            or not box[1] < box[3]
            or not isinstance(text, str)
            or not 1 <= len(text) <= 512
        ):
            return ()
        lines.setdefault(tuple(line), []).append((text, box))
    anchors = []
    for parts in lines.values():
        text = " ".join(part[0] for part in parts)
        if len(text) > 256 or not _EXPLICIT_HEADING.match(text):
            continue
        boxes = [part[1] for part in parts]
        anchors.append(
            (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        )
        if len(anchors) > 128:
            return ()
    return tuple(anchors)


@dataclass(frozen=True)
class RegionCandidate:
    box: tuple[float, float, float, float]
    reason: str = "white_gutter_with_heading_anchors"
    uncertain: bool = True


def propose_regions(image, heading_boxes, *, checkpoint=lambda: None):
    """Suggest two/four full-cover rectangles, never split merely because of size.

    Exact-white interior gutters must separate independent heading anchors on
    both sides. Geometry is normalized to this rendered selection, not original
    PDF coordinates. No crop, omission, musical identity or reading order is
    approved. Unsupported/malformed rasters or anchors yield no proposals.
    """
    if not isinstance(heading_boxes, (tuple, list)) or not 2 <= len(heading_boxes) <= 128:
        return ()
    anchors = []
    for box in heading_boxes:
        if not isinstance(box, (tuple, list)) or len(box) != 4:
            return ()
        if any(
            type(value) not in (int, float) or not 0 <= value <= 100000 or not math.isfinite(value) for value in box
        ):
            return ()
        if not 0 <= box[0] < box[2] <= 100000 or not 0 <= box[1] < box[3] <= 100000:
            return ()
        anchors.append(tuple(box))
    columns = None
    occupied_rows = []

    def observe(y, width, height, pixels):
        nonlocal columns
        if columns is None:
            columns = bytearray(width)
        occupied = False
        for x in range(width):
            if pixels[3 * x : 3 * x + 3] != b"\xff\xff\xff":
                columns[x] = 1
                occupied = True
        occupied_rows.append(occupied)

    raster = _inspect_render(image, checkpoint=checkpoint, row_observer=observe)
    if raster is None or raster["blank_candidate"]:
        return ()
    width, height = raster["width"], raster["height"]
    if any(box[2] > width or box[3] > height for box in anchors):
        return ()

    def cut(occupancy, axis, extent):
        # Exactly one substantial interior gutter per axis. Multiple competing
        # gutters are uncertain: abstain instead of arbitrarily ranking them.
        candidates = []
        crossed = False
        start = None
        for index, occupied in enumerate((*occupancy, True)):
            if not occupied and start is None:
                start = index
            elif occupied and start is not None:
                end = index
                if (
                    extent * 0.2 <= start < end <= extent * 0.8
                    and end - start >= max(3, extent * 0.03)
                    and any(box[axis + 2] <= start for box in anchors)
                    and any(box[axis] >= end for box in anchors)
                ):
                    if all(box[axis + 2] <= start or box[axis] >= end for box in anchors):
                        candidates.append((start + end) / (2 * extent))
                    else:
                        crossed = True
                start = None
        if crossed or len(candidates) > 1:
            return False
        return candidates[0] if candidates else None

    vertical, horizontal = cut(columns, 0, width), cut(occupied_rows, 1, height)
    if vertical is False or horizontal is False:
        return ()
    xs = (0.0, vertical, 1.0) if vertical is not None else (0.0, 1.0)
    ys = (0.0, horizontal, 1.0) if horizontal is not None else (0.0, 1.0)
    if len(xs) == len(ys) == 2:
        return ()
    boxes = [
        (left, top, right, bottom)
        for top, bottom in zip(ys, ys[1:], strict=False)
        for left, right in zip(xs, xs[1:], strict=False)
    ]
    # Every rectangle needs independent heading evidence. A lone decorative
    # gutter or a genuinely native music page never supplies that evidence.
    if any(
        not any(
            left <= box[0] / width < box[2] / width <= right and top <= box[1] / height < box[3] / height <= bottom
            for box in anchors
        )
        for left, top, right, bottom in boxes
    ):
        return ()
    return tuple(RegionCandidate(box) for box in boxes)
