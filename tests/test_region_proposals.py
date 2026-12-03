import pytest

from core.region_proposals import explicit_heading_boxes, propose_regions
from tests.test_raster_evidence import png


def sheet(*, four=False, faint=False):
    pixels = bytearray(b"\xff" * 100 * 100 * 3)
    rectangles = [(5, 5, 40, 40), (60, 5, 95, 40)]
    if four:
        rectangles += [(5, 60, 40, 95), (60, 60, 95, 95)]
    for left, top, right, bottom in rectangles:
        for y in range(top, bottom):
            for x in range(left, right):
                pixels[(100 * y + x) * 3 : (100 * y + x) * 3 + 3] = b"\x00" * 3
    if faint:
        for x in range(40, 60):
            pixels[(100 * 20 + x) * 3] = 254
    anchors = [(left + 1, top + 1, right - 1, top + 8) for left, top, right, bottom in rectangles]
    return png(pixels, 100, 100), anchors


@pytest.mark.parametrize("four", [False, True])
def test_gutters_and_independent_anchors_propose_full_cover_only(four):
    image, anchors = sheet(four=four)
    proposals = propose_regions(image, anchors)
    expected = (
        ((0.0, 0.0, 0.5, 0.5), (0.5, 0.0, 1.0, 0.5), (0.0, 0.5, 0.5, 1.0), (0.5, 0.5, 1.0, 1.0))
        if four
        else ((0.0, 0.0, 0.5, 1.0), (0.5, 0.0, 1.0, 1.0))
    )
    assert tuple(item.box for item in proposals) == expected
    assert all(item.uncertain for item in proposals)
    assert sum((right - left) * (bottom - top) for left, top, right, bottom in expected) == 1


def test_native_page_size_blank_or_single_anchor_never_split():
    image, anchors = sheet()
    assert propose_regions(image, anchors[:1]) == ()
    assert propose_regions(png(b"\xff" * 30000, 100, 100), anchors) == ()
    assert propose_regions(b"unsupported", anchors) == ()


def test_faint_gutter_content_prevents_vertical_partition():
    image, anchors = sheet(faint=True)
    assert propose_regions(image, anchors) == ()


@pytest.mark.parametrize("bad", [(True, 1, 2, 3), (0, 0, float("nan"), 2), (0, 0, 101, 2), (0, 0, 10**400, 2), None])
def test_invalid_anchor_geometry_abstains(bad):
    image, anchors = sheet()
    assert propose_regions(image, [anchors[0], bad]) == ()


def test_region_analysis_propagates_cancellation():
    image, anchors = sheet()

    def cancel():
        raise RuntimeError("Synthetic lease loss")

    with pytest.raises(RuntimeError, match="Synthetic lease loss"):
        propose_regions(image, anchors, checkpoint=cancel)


def test_crossing_anchors_and_unanchored_quadrants_abstain():
    image, anchors = sheet(four=True)
    assert propose_regions(image, anchors[:3]) == ()
    assert propose_regions(image, [*anchors, (30, 10, 70, 20)]) == ()
    assert propose_regions(image[:-1] + bytes([image[-1] ^ 1]), anchors) == ()


def test_explicit_native_heading_anchors_feed_region_producer():
    image, anchors = sheet(four=True)
    words = [
        {"text": f"Titel: Synthetic {i}", "line": [1, i + 1, 1, 1], "box": list(box)} for i, box in enumerate(anchors)
    ]
    assert explicit_heading_boxes(words) == tuple(anchors)
    assert len(propose_regions(image, explicit_heading_boxes(words))) == 4
    assert explicit_heading_boxes([{**words[0], "text": "Synthetic unlabelled"}]) == ()
    assert explicit_heading_boxes([{**words[0], "line": [True, 1, 1, 1]}]) == ()
    assert explicit_heading_boxes([{**words[0], "box": [0, 0, 10**400, 3]}]) == ()
