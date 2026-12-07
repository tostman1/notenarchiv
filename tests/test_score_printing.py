"""Conservative score defaults preserve geometry and never pair A4 pages."""

import pytest

from core.pdf.layout import A3, A4, plan
from tests.test_print_layout import geometry, piece


def test_original_score_historical_sheets_use_recorded_independent_faces():
    from apps.exports.reprint import sheet_pages

    result = plan((piece(identity="position:7", count=3, info=geometry(*A3)),), preserve_original=True)
    assert sheet_pages({"print_plan": result.manifest(), "page_count": 3}, [7]) == (0, 1, 2)


@pytest.mark.parametrize("dimensions", [A4, A3, (340, 220), (420, 600)])
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_original_score_layout_keeps_every_page_and_physical_geometry(dimensions, rotation):
    info = geometry(*dimensions, rotation=rotation, unit=2, origin=(13, -7))
    result = plan((piece(count=4, info=info),), mode="ARCHIVE_NOTES", preserve_original=True)
    assert len(result.sheets) == 4
    for index, sheet in enumerate(result.sheets):
        assert sheet.media_box == info.media_box
        assert sheet.crop_box == info.crop_box
        assert sheet.rotation == rotation
        assert sheet.user_unit == 2
        assert len(sheet.placements) == 1
        assert sheet.placements[0].page == index
        assert sheet.placements[0].matrix == (1, 0, 0, 1, 0, 0)
