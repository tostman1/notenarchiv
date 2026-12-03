"""Validate review-only normalized partitions after ordinary evidence selection."""

import math


def region_boxes(evidence):
    if not isinstance(evidence, dict):
        return ()
    profile = evidence.get("profile")
    value = evidence.get("region_proposals")
    if (
        not isinstance(profile, dict)
        or profile.get("version") != "page-v5"
        or not isinstance(value, dict)
        or value.get("method") != "explicit-heading-white-gutter-v1"
    ):
        return ()
    candidates = value.get("candidates")
    if not isinstance(candidates, list) or len(candidates) not in (2, 4):
        return ()
    boxes = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            return ()
        box = candidate.get("box")
        if (
            candidate.get("uncertain") is not True
            or candidate.get("reason") != "white_gutter_with_heading_anchors"
            or not isinstance(box, (list, tuple))
            or len(box) != 4
            or any(type(v) not in (int, float) or not 0 <= v <= 1 or not math.isfinite(v) for v in box)
            or not box[0] < box[2]
            or not box[1] < box[3]
        ):
            return ()
        boxes.append(tuple(box))
    # Require a complete Cartesian partition. No omitted or overlapping cells.
    xs = sorted({v for box in boxes for v in (box[0], box[2])})
    ys = sorted({v for box in boxes for v in (box[1], box[3])})
    if xs[0] != 0 or xs[-1] != 1 or ys[0] != 0 or ys[-1] != 1:
        return ()
    expected = {
        (left, top, right, bottom)
        for left, right in zip(xs, xs[1:], strict=False)
        for top, bottom in zip(ys, ys[1:], strict=False)
    }
    return tuple(boxes) if len(set(boxes)) == len(boxes) and set(boxes) == expected else ()
