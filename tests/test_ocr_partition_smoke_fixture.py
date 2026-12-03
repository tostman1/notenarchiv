"""Native-render geometry oracle, independent of mocked/native OCR accuracy."""

from core.pdf import Processor
from core.region_proposals import propose_regions
from scripts.ocr_smoke import partition_fixture


def test_smoke_image_only_columns_have_detector_compatible_interior_gutter(tmp_path):
    processor = Processor(tmp_path)
    source = partition_fixture(processor)
    image = processor.render(source, 0, dpi=200)
    # Independent synthetic anchors at the two printed heading locations.
    # This establishes geometry only; actual native heading OCR remains in CI.
    scale = 200 / 72
    anchors = [(x * scale, 33 * scale, (x + 84) * scale, 52 * scale) for x in (61, 351)]
    boxes = tuple(item.box for item in propose_regions(image, anchors))
    assert len(boxes) == 2
    assert boxes[0][0] == 0 and boxes[1][2] == 1
    assert boxes[0][2] == boxes[1][0]
    assert boxes[0][1::2] == boxes[1][1::2] == (0, 1)
