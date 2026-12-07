"""Isolated structural print renderer using the single deterministic sheet planner."""

from io import BytesIO

from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject

from core.pdf.imposition import impose
from core.pdf.layout import EPSILON, LayoutError, LogicalPage, LogicalPiece, plan
from core.pdf.merging import merge
from core.pdf.structure import page_info
from core.pdf.types import PdfError


def _unchanged(sheet):
    if len(sheet.placements) != 1 or sheet.marks:
        return False
    placement = sheet.placements[0]
    source = placement.source
    return (
        source.rotation == 0
        and source.user_unit == 1
        and source.media_box == source.crop_box
        and all(abs(a - b) <= 1e-5 for a, b in zip(source.media_box, sheet.media_box, strict=True))
        and all(abs(a - b) <= 1e-5 for a, b in zip(placement.matrix, (1, 0, 0, 1, 0, 0), strict=True))
    )


def logical_pieces(geometry, origins):
    if not isinstance(origins, list) or not 1 <= len(origins) <= 1000:
        raise PdfError("INVALID_PDF")
    indices, pieces = [], []
    for entry in origins:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"identity", "kind", "pages"}
            or not isinstance(entry["pages"], list)
        ):
            raise PdfError("INVALID_PDF")
        pages = []
        for index in entry["pages"]:
            if type(index) is not int or not 0 <= index < len(geometry):
                raise PdfError("INVALID_PAGE")
            indices.append(index)
            pages.append(LogicalPage("reading", index, geometry[index]))
        pieces.append(LogicalPiece(entry["identity"], entry["kind"], tuple(pages)))
    if indices != list(range(len(geometry))):
        raise PdfError("INVALID_PDF")
    return tuple(pieces)


def render(reader, origins, mode, limits, output, template=None, pagination=None, preserve_original=False):
    pieces = logical_pieces([page_info(page) for page in reader.pages], origins)
    try:
        options = {"mode": mode, "maximum_pages": limits.max_pages}
        layout = (
            plan(pieces, preserve_original=preserve_original, **options)
            if template is None
            else impose(pieces, template, pagination=pagination, **options)
        )
    except LayoutError as exc:
        raise PdfError("PRINT_GEOMETRY" if template is not None else "INVALID_PDF") from exc
    # Reuse the established annotation/action safe-copy primitive before transforms.
    safe = BytesIO()
    merge([reader], [None], limits, safe)
    clean = PdfReader(BytesIO(safe.getvalue()), strict=True)
    writer = PdfWriter()
    writer.pdf_header = "%PDF-1.7"
    try:
        for sheet in layout.sheets:
            if (template is None and len(sheet.placements) == 1) or (template is not None and _unchanged(sheet)):
                writer.add_page(clean.pages[sheet.placements[0].page])
                continue
            target = PageObject.create_blank_page(width=sheet.width_points, height=sheet.height_points)
            resources, commands = DictionaryObject(), []
            areas = (
                [slot["fit_area"] for slot in sheet.slots if slot["page"] is not None] if template is not None else []
            )
            for number, placement in enumerate(sheet.placements):
                a, b, c, d, e, f = placement.matrix
                box = placement.source.media_box if template is None else placement.source.crop_box
                corners = [(a * x + c * y + e, b * x + d * y + f) for x in (box[0], box[2]) for y in (box[1], box[3])]
                x0, y0, x1, y1 = areas[number] if areas else sheet.media_box
                if any(
                    not (x0 - EPSILON <= x <= x1 + EPSILON and y0 - EPSILON <= y <= y1 + EPSILON) for x, y in corners
                ):
                    raise PdfError("INVALID_PDF")
                page = clean.pages[placement.page]
                form = DecodedStreamObject()
                contents = page.get_contents()
                form.set_data(contents.get_data() if contents is not None else b"")
                form.update(
                    {
                        NameObject("/Type"): NameObject("/XObject"),
                        NameObject("/Subtype"): NameObject("/Form"),
                        NameObject("/FormType"): NumberObject(1),
                        NameObject("/BBox"): ArrayObject([FloatObject(v) for v in box]),
                        NameObject("/Resources"): page.get("/Resources", DictionaryObject()).clone(writer),
                    }
                )
                if page.get("/Group"):
                    form[NameObject("/Group")] = page["/Group"].clone(writer)
                name = NameObject(f"/Source{number}")
                resources[name] = writer._add_object(form)
                matrix = " ".join(format(v, ".12g") for v in placement.matrix)
                commands.append(f"q {matrix} cm {name} Do Q\n".encode("ascii"))
            if template is not None and sheet.marks:
                commands.append(b"q 0 G .2 w\n")
                for x0, y0, x1, y1, x2, y2 in sheet.marks:
                    commands.append(f"{x0:.8f} {y0:.8f} m {x1:.8f} {y1:.8f} l {x2:.8f} {y2:.8f} l S\n".encode())
                commands.append(b"Q\n")
            target[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): resources})
            content = DecodedStreamObject()
            content.set_data(b"".join(commands))
            target[NameObject("/Contents")] = writer._add_object(content)
            writer.add_page(target)
        if len(writer.pages) != len(layout.sheets):
            raise PdfError("INVALID_PDF")
        for page, sheet in zip(writer.pages, layout.sheets, strict=True):
            info = page_info(page)
            physical = (
                (info.media_box[2] - info.media_box[0]) * info.user_unit,
                (info.media_box[3] - info.media_box[1]) * info.user_unit,
            )
            if info.rotation in (90, 270):
                physical = physical[::-1]
            if (
                any(abs(a - b) > EPSILON for a, b in zip(info.media_box, sheet.media_box, strict=True))
                or any(abs(a - b) > EPSILON for a, b in zip(info.crop_box, sheet.crop_box, strict=True))
                or abs(physical[0] - sheet.width_points) > EPSILON
                or abs(physical[1] - sheet.height_points) > EPSILON
            ):
                raise PdfError("INVALID_PDF")
        writer.write(output)
        if output.tell() > limits.max_output_bytes:
            raise PdfError("LIMIT_EXCEEDED")
        return layout.manifest()
    finally:
        writer.close()
        clean.close()
