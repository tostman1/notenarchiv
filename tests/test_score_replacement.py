"""Pure schema1/schema2 physical compatibility checks for score sheet replacement."""

import pytest
from django.core.exceptions import ValidationError

from apps.exports.reprint import replacement_pages
from core.pdf.imposition import impose
from core.pdf.layout import A3, A4, LogicalPage, LogicalPiece, plan
from core.pdf.template_settings import DEFAULTS
from core.pdf.types import PageInfo

TEMPLATE = DEFAULTS | {
    "sheet_width": 210,
    "sheet_height": 297,
    "page_width": 210,
    "page_height": 297,
    "rows": 1,
    "columns": 1,
    "sides": "DUPLEX",
    "pad": True,
    "binding": "LEFT",
    "punch": 5,
}


def geometry(width=A4[0], height=A4[1], rotation=0, unit=1):
    box = (0.0, 0.0, float(width) / unit, float(height) / unit)
    physical = (height, width) if rotation in (90, 270) else (width, height)
    return PageInfo(box, box, unit, rotation, *physical)


def pieces(*specs, geometry_info=None):
    info = geometry_info or geometry()
    index = 0
    built = []
    for number, count in specs:
        pages = tuple(LogicalPage("reading", index + i, info) for i in range(count))
        built.append(LogicalPiece(f"position:{number}", "MUSIC", pages))
        index += count
    return tuple(built)


def schema1(*specs, geometry_info=None):
    result = plan(pieces(*specs, geometry_info=geometry_info), preserve_original=True)
    return {"print_plan": result.manifest(), "page_count": len(result.sheets)}


def schema2(*specs, template=TEMPLATE, geometry_info=None):
    result = impose(pieces(*specs, geometry_info=geometry_info), template)
    return {"print_plan": result.manifest(), "page_count": len(result.sheets)}


def test_equal_original_native_a3_sheets_are_compatible():
    info = geometry(*A3)
    assert replacement_pages(
        schema1((1, 3), (2, 2), geometry_info=info), 1, schema1((1, 3), (2, 2), geometry_info=info), 1
    ) == (0, 1, 2)


def test_equal_original_independent_faces_per_page_are_compatible():
    # preserve_original records one independent face per page, never inferred pairs.
    assert replacement_pages(schema1((1, 4)), 1, schema1((1, 4)), 1) == (0, 1, 2, 3)


def test_equal_original_custom_geometry_rotation_and_userunit_are_compatible():
    info = geometry(340 * 72 / 25.4, 220 * 72 / 25.4, rotation=180, unit=2)
    assert replacement_pages(
        schema1((1, 2), (2, 2), geometry_info=info), 1, schema1((1, 2), (2, 2), geometry_info=info), 1
    ) == (0, 1)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_equal_original_rotation_variants_are_compatible(rotation):
    info = geometry(297 * 72 / 25.4, 210 * 72 / 25.4, rotation=rotation)
    assert replacement_pages(schema1((1, 2), geometry_info=info), 1, schema1((1, 2), geometry_info=info), 1) == (0, 1)


def test_recorded_a3_pair_is_never_inferred_from_new_independent_faces():
    # A historical output recorded an A3 double page; a new output with the
    # same music as two independent A4 faces must not be paired or inserted.
    result = plan(
        (LogicalPiece("position:1", "MUSIC", tuple(LogicalPage("reading", i, geometry()) for i in range(2))),),
        preserve_original=True,
    )
    faces = result.manifest()["sheets"]
    first, second = faces
    media = (0.0, 0.0, *A3)
    left = first["placements"][0]
    pair = dict(
        first,
        media_box=media,
        crop_box=media,
        width_points=A3[0],
        height_points=A3[1],
        placements=(
            dict(left),
            dict(
                left,
                page=second["placements"][0]["page"],
                matrix=tuple(left["matrix"][:4]) + (A4[0], left["matrix"][5]),
            ),
        ),
    )
    old = {"print_plan": {"schema": 1, "mode": "FULL", "pieces": (), "sheets": (pair,)}, "page_count": 2}
    new = schema1((1, 2))
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(old, 1, new, 1)


def test_original_geometry_change_is_rejected_even_with_equal_page_count():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema1((1, 2)), 1, schema1((1, 2), geometry_info=geometry(300, 220)), 1)


def test_original_orientation_change_is_rejected_even_with_equal_page_count():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema1((1, 2)), 1, schema1((1, 2), geometry_info=geometry(220, 300, rotation=90)), 1)


def test_original_scaled_or_sheared_placement_is_rejected():
    old = schema1((1, 2))
    result = plan(
        (LogicalPiece("position:1", "MUSIC", tuple(LogicalPage("reading", i, geometry()) for i in range(2))),),
        preserve_original=True,
    )
    face = result.manifest()["sheets"][0]
    bad = dict(face, placements=(dict(face["placements"][0], matrix=(2.0, 0.0, 0.0, 2.0, 0.0, 0.0)),))
    new = {"print_plan": {"schema": 1, "mode": "FULL", "pieces": (), "sheets": (bad,)}, "page_count": 1}
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(old, 1, new, 1)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (schema1((1, 2), (2, 2)), schema2((1, 2), (2, 2))),
        (schema2((1, 2), (2, 2)), schema1((1, 2), (2, 2))),
    ],
)
def test_schema_mismatch_is_rejected(original, replacement):
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(original, 1, replacement, 1)


def test_equal_original_sheets_replay_is_compatible():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema1((1, 2), (2, 2)), 2, schema1((1, 2), (2, 1)), 2)


def test_schema2_exact_duplex_backs_are_still_compatible():
    old = schema2((1, 2), (2, 2))
    new = schema2((1, 4), (3, 2))
    assert replacement_pages(old, 2, new, 3) == (4, 5)


def test_schema2_rejects_changed_page_count_even_with_same_sides():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema2((1, 2), (2, 2)), 2, schema2((1, 2), (2, 4)), 2)


def test_schema2_rejects_changed_geometry_even_with_same_page_count():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(
            schema2((1, 2), (2, 2)),
            1,
            schema2((1, 2), (2, 2), geometry_info=geometry(205 * 72 / 25.4, 297 * 72 / 25.4)),
            1,
        )


def test_schema2_rejects_changed_orientation_even_with_same_page_count():
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(
            schema2((1, 2), (2, 2)),
            1,
            schema2((1, 2), (2, 2), geometry_info=geometry(297 * 72 / 25.4, 210 * 72 / 25.4, 90)),
            1,
        )


def test_schema2_rejects_scaling_change_even_with_same_page_count():
    template = TEMPLATE | {"page_width": 200, "page_height": 280}
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema2((1, 2), (2, 2)), 1, schema2((1, 2), (2, 2), template=template), 1)


def test_schema2_rejects_cutstack_imposition_even_with_equal_fits():
    template = TEMPLATE | {"imposition": "CUT_STACK"}
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(schema2((1, 2), (2, 2)), 1, schema2((1, 2), (2, 2), template=template), 1)
