"""Numerical, vector and rendered regressions for explicit print templates."""

from io import BytesIO

import pytest
from pypdf import PdfReader

from core.pdf import PdfError, Processor
from core.pdf.imposition import impose
from core.pdf.layout import A3, A4, MM, LayoutError, LogicalPage, LogicalPiece
from core.pdf.template_settings import DEFAULTS, validate
from core.pdf.types import PageInfo
from tests.pdf_fixtures import pdf
from tests.test_print_pdf import origins

A5 = (148 * MM, 210 * MM)
A3_GRID = {"sheet_width": 420, "sheet_height": 297, "rows": 2, "page_width": 210, "page_height": 148}


def music(count, dimensions=A5):
    box = (0, 0, *dimensions)
    geometry = PageInfo(box, box, 1, 0, *dimensions)
    return (LogicalPiece("music", "MUSIC", tuple(LogicalPage("source", index, geometry) for index in range(count))),)


@pytest.mark.parametrize(
    ("size", "sides", "count", "expected"),
    [
        ({}, "SIMPLEX", 2, A4[::-1]),
        (A3_GRID, "SIMPLEX", 4, A3),
        ({}, "DUPLEX", 4, A4[::-1]),
        (A3_GRID, "DUPLEX", 8, A3),
    ],
)
def test_a5_capacity_uses_physical_sides_and_preserves_vector_source(tmp_path, size, sides, count, expected):
    configuration = DEFAULTS | size | {"sides": sides}
    output, result = Processor(tmp_path).print_pdf(pdf(sizes=(A5,) * count), origins(count), template=configuration)
    plan = result["plan"]
    rendered = PdfReader(BytesIO(output))
    assert len(rendered.pages) == (2 if sides == "DUPLEX" else 1)
    assert {face["sheet_number"] for face in plan["sheets"]} == {1}
    for face, page in zip(plan["sheets"], rendered.pages, strict=True):
        assert tuple(page.mediabox)[2:] == pytest.approx(expected)
        assert all(f"Straße {entry['page']}" in page.extract_text() for entry in face["placements"])
        assert all(obj.get_object()["/Subtype"] == "/Form" for obj in page["/Resources"]["/XObject"].values())
    assert sorted(slot["page"] for face in plan["sheets"] for slot in face["slots"]) == list(range(1, count + 1))


def test_binding_parity_exclusions_mirrored_duplex_asymmetric_margins_and_padding():
    configuration = DEFAULTS | {
        "page_width": 140,
        "page_height": 200,
        "left": 2,
        "right": 8,
        "gap_x": 2,
        "binding": "LEFT",
        "clearance": 7,
        "punch": 10,
        "cut_tolerance": 2,
        "sides": "DUPLEX",
        "pad": True,
    }
    front, back, last, blank = impose(music(5), configuration).sheets
    assert [(s.sheet_number, s.face) for s in (front, back, last, blank)] == [
        (1, "FRONT"),
        (1, "BACK"),
        (2, "FRONT"),
        (2, "BACK"),
    ]
    assert [s["column"] for s in back.slots] == [1, 0]
    assert back.slots[0]["box"][2] == pytest.approx(front.width_points - front.slots[0]["box"][0])
    first, second = front.slots
    assert first["fit_area"][0] - first["box"][0] == pytest.approx(12 * MM)
    assert second["box"][2] - second["fit_area"][2] == pytest.approx(12 * MM)
    assert all(s["page"] is None for s in blank.slots)
    assert len(impose(music(5), configuration | {"pad": False}).sheets) == 3
    long_edge = impose(music(4), configuration | {"flip": "LONG"}).sheets[1]
    assert [s["column"] for s in long_edge.slots] == [0, 1]


def test_cut_stack_and_folded_booklet_have_distinct_recoverable_orders():
    def pages(faces):
        return [[slot["page"] for slot in face.slots] for face in faces]

    assert pages(impose(music(6), DEFAULTS | {"imposition": "CUT_STACK"}).sheets) == [[1, 4], [2, 5], [3, 6]]
    booklet = DEFAULTS | {"imposition": "BOOKLET", "binding": "LEFT", "sides": "DUPLEX", "pad": True}
    assert pages(impose(music(6), booklet).sheets) == [[None, 1], [2, None], [6, 3], [4, 5]]
    assert pages(impose(music(6), booklet | {"binding": "RIGHT"}).sheets)[0] == [1, None]
    assert pages(impose(music(7), booklet | {"imposition": "CUT_STACK"}).sheets) == [
        [1, 5],
        [2, 6],
        [3, 7],
        [4, None],
    ]


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"rows": True}, "INVALID_TEMPLATE"),
        ({"gap_x": 10}, "PRINTABLE_OVERFLOW"),
        ({"binding": "LEFT", "punch": 200}, "BINDING_OVERFLOW"),
        ({"imposition": "BOOKLET"}, "INVALID_BOOKLET"),
        ({"cut_marks": True}, "INVALID_TEMPLATE"),
    ],
)
def test_invalid_configurations_are_rejected(changes, code):
    with pytest.raises(LayoutError, match=code):
        validate(DEFAULTS | changes)


def test_native_a3_and_custom_crop_rotate_fit_without_splitting_or_unreviewed_content(tmp_path):
    processor = Processor(tmp_path)
    config = DEFAULTS | {"sheet_width": 430, "sheet_height": 320, "columns": 1, "page_width": 420, "page_height": 300}
    source = pdf(sizes=(A4, A3, (440, 310)), crop=None)
    data, result = processor.print_pdf(source, origins(3), template=config)
    assert tuple(PdfReader(BytesIO(data)).pages[0].mediabox)[2:] == pytest.approx((430 * MM, 320 * MM))
    assert [face["placements"][0]["page"] for face in result["plan"]["sheets"]] == [0, 1, 2]
    assert result["plan"]["sheets"][1]["placements"][0]["matrix"][:4] == pytest.approx((1, 0, 0, 1))
    cropped = pdf(sizes=((450, 320),), crop=(20, 40, 350, 240), rotation=90, unit=2)
    data, _plan = processor.print_pdf(cropped, origins(1), template=config)
    form = PdfReader(BytesIO(data)).pages[0]["/Resources"]["/XObject"]["/Source0"]
    assert tuple(form["/BBox"]) == (20, 40, 350, 240)
    with pytest.raises(PdfError, match="PRINT_GEOMETRY"):
        processor.print_pdf(source, origins(3), template=DEFAULTS | {"scale": "ORIGINAL"})


def test_original_booklet_sequence_is_visually_intact_and_has_no_added_marks(tmp_path):
    from tests.test_pdf import png

    processor = Processor(tmp_path)
    # Each source contains several independent strokes and text with its own order.
    original = pdf(sizes=(A5,) * 3)
    configuration = DEFAULTS | {"sheet_width": 148, "sheet_height": 210, "columns": 1, "rotation": "SOURCE"}
    printed, plan = processor.print_pdf(original, origins(3), template=configuration)
    assert [s["placements"][0]["page"] for s in plan["plan"]["sheets"]] == [0, 1, 2]
    for index in range(3):
        assert png(processor.render(printed, index, dpi=72)) == png(processor.render(original, index, dpi=72))
    data, metadata = processor.print_pdf(
        original, origins(3), template=configuration | {"cut_tolerance": 2, "cut_marks": True}
    )
    assert metadata["plan"]["sheets"][0]["marks"]
    assert b" l S" in PdfReader(BytesIO(data)).pages[0].get_contents().get_data()
