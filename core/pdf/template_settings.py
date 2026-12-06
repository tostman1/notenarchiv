"""Canonical settings for persistent templates and immutable print snapshots."""

import math

from core.pdf.layout import LayoutError

DEFAULTS = {
    "sheet_width": 297,
    "sheet_height": 210,
    "page_width": 148,
    "page_height": 210,
    "rows": 1,
    "columns": 2,
    "gap_x": 0,
    "gap_y": 0,
    "left": 0,
    "right": 0,
    "top": 0,
    "bottom": 0,
    "binding": "NONE",
    "clearance": 0,
    "punch": 0,
    "mirror": True,
    "sides": "SIMPLEX",
    "flip": "SHORT",
    "pad": False,
    "order": "ROW",
    "imposition": "SEQUENTIAL",
    "rotation": "AUTO",
    "scale": "FIT",
    "percentage": 100,
    "consistency": "PAGE",
    "align_x": "CENTER",
    "align_y": "CENTER",
    "cut_tolerance": 0,
    "cut_marks": False,
    "include_cover": True,
    "include_contents": True,
}

DIMENSIONS = ("sheet_width", "sheet_height", "page_width", "page_height")
DISTANCES = ("gap_x", "gap_y", "left", "right", "top", "bottom", "clearance", "punch", "cut_tolerance")
BOOLEAN = ("mirror", "pad", "cut_marks", "include_cover", "include_contents")
CHOICES = {
    "binding": ("NONE", "LEFT", "RIGHT", "TOP", "BOTTOM"),
    "sides": ("SIMPLEX", "DUPLEX"),
    "flip": ("LONG", "SHORT"),
    "order": ("ROW", "COLUMN"),
    "imposition": ("SEQUENTIAL", "CUT_STACK", "BOOKLET"),
    "rotation": ("AUTO", "SOURCE", "CLOCKWISE"),
    "scale": ("FIT", "ORIGINAL", "FIXED"),
    "consistency": ("PAGE", "PIECE", "OUTPUT"),
    "align_x": ("LEFT", "CENTER", "RIGHT"),
    "align_y": ("BOTTOM", "CENTER", "TOP"),
}


def validate(value):
    if not isinstance(value, dict) or value.keys() != DEFAULTS.keys():
        raise LayoutError("INVALID_TEMPLATE")
    for fields, low, high in ((DIMENSIONS, 30, 1200), (DISTANCES, 0, 300), (("percentage",), 1, 400)):
        for field in fields:
            number = value[field]
            if type(number) not in (int, float) or not low <= number <= high or not math.isfinite(number):
                raise LayoutError("INVALID_TEMPLATE")
    if (
        any(type(value[f]) is not int or not 1 <= value[f] <= 8 for f in ("rows", "columns"))
        or any(type(value[f]) is not bool for f in BOOLEAN)
        or any(value[f] not in choices for f, choices in CHOICES.items())
        or (value["binding"] == "NONE" and (value["clearance"] or value["punch"]))
        or (value["cut_marks"] and value["cut_tolerance"] < 1)
    ):
        raise LayoutError("INVALID_TEMPLATE")
    if value["imposition"] == "BOOKLET" and (
        value["sides"] != "DUPLEX"
        or (value["rows"], value["columns"]) != (1, 2)
        or value["binding"] not in ("LEFT", "RIGHT")
        or (value["flip"] == "SHORT") != (value["sheet_width"] > value["sheet_height"])
        or value["gap_x"] != 0
        or value["left"] != value["right"]
        or not value["pad"]
        or not value["mirror"]
    ):
        raise LayoutError("INVALID_BOOKLET")
    inner_width, inner_height = printable_size(value)
    if inner_width < -0.00001 or inner_height < -0.00001:
        raise LayoutError("PRINTABLE_OVERFLOW")
    inset = max(value["clearance"], value["punch"])
    available_width = value["page_width"] - 2 * value["cut_tolerance"]
    available_height = value["page_height"] - 2 * value["cut_tolerance"]
    if value["binding"] in ("LEFT", "RIGHT"):
        available_width -= inset
    elif value["binding"] != "NONE":
        available_height -= inset
    if min(available_width, available_height) <= 0:
        raise LayoutError("BINDING_OVERFLOW")
    return value


def printable_size(value):
    """Space remaining after the exact final-page grid, in millimetres."""
    return (
        value["sheet_width"]
        - value["left"]
        - value["right"]
        - value["columns"] * value["page_width"]
        - (value["columns"] - 1) * value["gap_x"],
        value["sheet_height"]
        - value["top"]
        - value["bottom"]
        - value["rows"] * value["page_height"]
        - (value["rows"] - 1) * value["gap_y"],
    )


def marchbook_configuration(options):
    """Single end page on actual-size stock from the immutable project settings."""
    width, height = options["width_mm"], options["height_mm"]
    return DEFAULTS | {
        "sheet_width": width,
        "sheet_height": height,
        "page_width": width,
        "page_height": height,
        "columns": 1,
        "binding": "LEFT",
        "clearance": 8,
    }
