"""Map validated logical pages to the shared vector composer's sheet faces."""

from dataclasses import dataclass
from math import ceil

from core.pdf.layout import EPSILON, MM, LayoutError, PrintPlan, Sheet, _matrix, _placement, validate_pieces
from core.pdf.template_settings import printable_size, validate


@dataclass(frozen=True)
class Face(Sheet):
    sheet_number: int = 0
    face: str = "FRONT"
    printable: tuple = ()
    slots: tuple = ()
    marks: tuple = ()


@dataclass(frozen=True)
class TemplatePlan(PrintPlan):
    template: dict | None = None
    pagination: dict | None = None


def _flip_columns(config):
    return (config["flip"] == "LONG") == (config["sheet_width"] <= config["sheet_height"])


def _faces(count, config):
    rows, columns = config["rows"], config["columns"]
    slots = [(r, c) for r in range(rows) for c in range(columns)]
    if config["order"] == "COLUMN":
        slots.sort(key=lambda slot: (slot[1], slot[0]))
    capacity = len(slots)
    duplex = config["sides"] == "DUPLEX"
    if config["imposition"] == "BOOKLET":
        length = 4 * ceil(count / 4)
        for face in range(length // 2):
            pair = (length - face, face + 1) if face % 2 == 0 else (face + 1, length - face)
            if config["binding"] == "RIGHT":
                pair = pair[::-1]
            yield list(zip(((0, 0), (0, 1)), pair, strict=True))
        return
    face_count = ceil(count / capacity)
    if duplex and face_count % 2 and (config["pad"] or config["imposition"] == "CUT_STACK"):
        face_count += 1
    for face in range(face_count):
        entries = []
        for index, (row, column) in enumerate(slots):
            if config["imposition"] == "CUT_STACK":
                number = index * face_count + face + 1
            else:
                number = face * capacity + index + 1
            if duplex and face % 2:
                row, column = (row, columns - column - 1) if _flip_columns(config) else (rows - row - 1, column)
            entries.append(((row, column), number))
        yield entries


def _fit_area(box, config, number):
    x0, y0, x1, y1 = box
    cut = config["cut_tolerance"] * MM
    x0, y0, x1, y1 = x0 + cut, y0 + cut, x1 - cut, y1 - cut
    edge = config["binding"]
    if config["mirror"] and number % 2 == 0:
        edge = {"TOP": "BOTTOM", "BOTTOM": "TOP", "LEFT": "RIGHT", "RIGHT": "LEFT"}.get(edge, edge)
    inset = max(config["clearance"], config["punch"]) * MM
    return (
        x0 + inset * (edge == "LEFT"),
        y0 + inset * (edge == "BOTTOM"),
        x1 - inset * (edge == "RIGHT"),
        y1 - inset * (edge == "TOP"),
    )


def _fitting(page, area, config):
    info = page.geometry
    width, height = info.width_points, info.height_points
    available_width, available_height = area[2] - area[0], area[3] - area[1]
    normal = min(available_width / width, available_height / height)
    turned = min(available_width / height, available_height / width)
    rotate = config["rotation"] == "CLOCKWISE" or (config["rotation"] == "AUTO" and turned > normal + 1e-8)
    limit = turned if rotate else normal
    scale = {"FIT": limit, "ORIGINAL": 1, "FIXED": config["percentage"] / 100}[config["scale"]]
    if scale > limit + EPSILON / max(width, height):
        raise LayoutError("FIXED_SCALE_OVERFLOW")
    return rotate, min(scale, limit)


def _position(piece, page, area, rotate, scale, config):
    info = page.geometry
    width, height = info.width_points, info.height_points
    a, b, c, d, e, f = _matrix(info, 0, box=info.crop_box)
    if rotate:
        a, b, c, d, e, f = b, -a, d, -c, f, width - e
        width, height = height, width
    weights = {"LEFT": 0, "BOTTOM": 0, "CENTER": 0.5, "RIGHT": 1, "TOP": 1}
    x0, y0, x1, y1 = area
    x = x0 + (x1 - x0 - width * scale) * weights[config["align_x"]]
    y = y0 + (y1 - y0 - height * scale) * weights[config["align_y"]]
    return _placement(piece, page, "SLOT", (a * scale, b * scale, c * scale, d * scale, e * scale + x, f * scale + y))


def _marks(box, tolerance):
    length = min(tolerance * MM / 2, 4)
    x0, y0, x1, y1 = box
    for x, dx in ((x0, length), (x1, -length)):
        for y, dy in ((y0, length), (y1, -length)):
            yield (x + dx, y, x, y, x, y + dy)


def _paginate(pieces, config, instructions, maximum):
    capacity = config["rows"] * config["columns"]
    sequential = config["imposition"] == "SEQUENTIAL"
    duplex = config["sides"] == "DUPLEX"
    face = capacity if sequential else 1
    front = face * (2 if duplex else 1)
    group_size = capacity if sequential else (2 if duplex else 1)
    music = [piece for piece in pieces if piece.pages]
    pages, warnings = [], set()

    def align(unit):
        pages.extend([None] * (-len(pages) % unit))

    grouped = False
    for index, piece in enumerate(music):
        flags = instructions.get(piece.identity, ())
        if "FRONT" in flags:
            align(front)
            grouped = False
        elif "BREAK" in flags:
            align(face if sequential else front)
            grouped = False
        if "KEEP" in flags and not grouped and index + 1 < len(music):
            count, end = len(piece.pages), index
            while end + 1 < len(music) and "KEEP" in instructions.get(music[end].identity, ()):
                next_piece = music[end + 1]
                if {"FRONT", "BREAK"} & set(instructions.get(next_piece.identity, ())):
                    warnings.add("RELATED_GROUP_SPLIT")
                    break
                count += len(next_piece.pages)
                end += 1
            if count > group_size:
                warnings.add("RELATED_GROUP_SPLIT")
            elif count > group_size - len(pages) % group_size:
                align(group_size)
        grouped = "KEEP" in flags
        pages.extend((piece, page) for page in piece.pages)
        if len(pages) > maximum:
            raise LayoutError("LIMIT_EXCEEDED")
    return pages, warnings


def impose(pieces, config, *, mode="FULL", maximum_pages=1000, pagination=None):
    validate(config)
    validate_pieces(pieces, mode, maximum_pages)
    pagination = {} if pagination is None else pagination
    if not isinstance(pagination, dict) or any(
        not isinstance(key, str)
        or not isinstance(flags, (list, tuple))
        or any(flag not in ("FRONT", "BREAK", "KEEP") for flag in flags)
        for key, flags in pagination.items()
    ):
        raise LayoutError("INVALID_LAYOUT_OPTIONS")
    logical, pagination_warnings = _paginate(pieces, config, pagination, maximum_pages)
    width, height, page_width, page_height = (
        config[key] * MM for key in ("sheet_width", "sheet_height", "page_width", "page_height")
    )
    space_x, space_y = printable_size(config)
    printable = (config["left"] * MM, config["bottom"] * MM, width - config["right"] * MM, height - config["top"] * MM)
    left, top = printable[0] + max(space_x, 0) * MM / 2, printable[3] - max(space_y, 0) * MM / 2
    dx, dy = page_width + config["gap_x"] * MM, page_height + config["gap_y"] * MM
    media = (0, 0, width, height)
    duplex = config["sides"] == "DUPLEX"
    groups, faces = {}, []
    for index, entries in enumerate(_faces(len(logical), config)):
        if len(faces) == maximum_pages:
            raise LayoutError("LIMIT_EXCEEDED")
        face_printable = printable
        if duplex and index % 2:
            x0, y0, x1, y1 = printable
            face_printable = (
                (width - x1, y0, width - x0, y1) if _flip_columns(config) else (x0, height - y1, x1, height - y0)
            )
        face_left = left + face_printable[0] - printable[0]
        face_top = top + face_printable[3] - printable[3]
        slots, fittings = [], []
        for (row, column), number in entries:
            x, y = face_left + column * dx, face_top - row * dy
            box = (x, y - page_height, x + page_width, y)
            area = _fit_area(box, config, number)
            occupied = number <= len(logical) and logical[number - 1] is not None
            slots.append(
                {"page": number if occupied else None, "box": box, "fit_area": area, "row": row, "column": column}
            )
            if occupied:
                piece, page = logical[number - 1]
                rotate, scale = _fitting(page, area, config)
                key = {"PAGE": number, "PIECE": piece.identity, "OUTPUT": "output"}[config["consistency"]]
                groups[key] = min(scale, groups.get(key, scale))
                fittings.append((piece, page, area, rotate, key))
        faces.append((slots, fittings, face_printable))

    sheets = []
    for index, (slots, fittings, face_printable) in enumerate(faces):
        scales = [groups[key] for _, _, _, _, key in fittings]
        warnings = ("REDUCTION_BELOW_50_PERCENT",) if scales and min(scales) < 0.5 else ()
        if index == 0:
            warnings += tuple(sorted(pagination_warnings))
        marks = (
            tuple(
                mark
                for slot in slots
                if slot["page"] is not None
                for mark in _marks(slot["box"], config["cut_tolerance"])
            )
            if config["cut_marks"]
            else ()
        )
        sheets.append(
            Face(
                media,
                media,
                0,
                1,
                width,
                height,
                tuple(
                    _position(piece, page, area, rotate, groups[key], config)
                    for piece, page, area, rotate, key in fittings
                ),
                warnings,
                index // 2 + 1 if duplex else index + 1,
                "BACK" if duplex and index % 2 else "FRONT",
                face_printable,
                tuple(slots),
                marks,
            )
        )
    return TemplatePlan(mode, pieces, tuple(sheets), schema=2, template=config, pagination=pagination or None)
