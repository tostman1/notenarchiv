"""Use the actual planner to require safe physical replacement faces."""

import pytest
from django.core.exceptions import ValidationError

from apps.exports.reprint import replacement_pages
from core.pdf.imposition import impose
from core.pdf.layout import A4, LogicalPage, LogicalPiece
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


def output(*pieces, template=None, geometry=None):
    box = (0, 0, *A4)
    geometry = geometry or PageInfo(box, box, 1, 0, *A4)
    index = 0
    logical = []
    for number, count, kind in pieces:
        pages = tuple(LogicalPage("reading", n, geometry) for n in range(index, index + count))
        logical.append(LogicalPiece(f"position:{number}", kind, pages))
        index += count
    plan = impose(tuple(logical), TEMPLATE if template is None else template)
    return {"print_plan": plan.manifest(), "page_count": len(plan.sheets)}


def test_replace_complete_duplex_faces_even_when_original_sheet_numbers_shift():
    old = output((1, 2, "MUSIC"), (2, 2, "MUSIC"))
    new = output((1, 4, "MUSIC"), (3, 2, "MUSIC"))
    assert replacement_pages(old, 2, new, 3) == (4, 5)


@pytest.mark.parametrize(
    ("pieces", "changes"),
    [
        (((1, 2, "MUSIC"), (2, 4, "MUSIC")), {}),
        (((1, 2, "MUSIC"), (2, 1, "MUSIC")), {}),
        (((1, 1, "MUSIC"), (2, 2, "MUSIC")), {}),
        (((1, 2, "MUSIC"), (2, 2, "MISSING")), {}),
        (((1, 2, "MUSIC"), (2, 2, "MUSIC")), {"binding": "RIGHT"}),
        (((1, 2, "MUSIC"), (2, 2, "MUSIC")), {"flip": "LONG"}),
    ],
)
def test_changed_height_shared_faces_placeholders_or_binding_require_alternative(pieces, changes):
    old = output((1, 2, "MUSIC"), (2, 2, "MUSIC"))
    new = output(*pieces, template=TEMPLATE | changes)
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(old, 2, new, 2)


def test_implicit_back_is_not_treated_as_an_explicit_replacement_face():
    template = TEMPLATE | {"pad": False}
    old = output((1, 1, "MUSIC"), template=template)
    with pytest.raises(ValidationError, match="Einlegen nicht möglich"):
        replacement_pages(old, 1, old, 1)


def test_changed_page_rotation_with_same_paper_requires_alternative():
    box = (0, 0, *A4)
    geometry = PageInfo(box, box, 1, 180, *A4)
    old = output((1, 2, "MUSIC"))
    new = output((1, 2, "MUSIC"), geometry=geometry)
    with pytest.raises(ValidationError, match="separaten Auszug"):
        replacement_pages(old, 1, new, 1)
