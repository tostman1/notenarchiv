"""Use the isolated renderer for scan pixels and emit a separate image PDF."""

import time
from io import BytesIO

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from core.pdf.layout import MM
from core.pdf.types import PdfError
from core.scan_enhancement import enhance, validate, validate_page_count

DPI = 200
MAX_RASTER_BYTES = 128 * 1024**2


def page(processor, source, geometry, index, configuration):
    original = processor.render(source, index, dpi=DPI)
    settings = configuration
    if configuration.get("geometry", {}).get("page") != index + 1 and "geometry" in configuration:
        settings = {key: value for key, value in configuration.items() if key != "geometry"}
        settings.update(width_mm=None, height_mm=None)
    with Image.open(BytesIO(original)) as image:
        result = enhance(image, geometry.size_mm, settings, page_number=index + 1)
    return original, result


def document(processor, source, configuration):
    geometry = processor.inspect(source).pages
    validate(configuration)
    try:
        validate_page_count(configuration, len(geometry))
    except ValueError as exc:
        raise PdfError("INVALID_PAGE") from exc
    predicted = sum(round(info.width_points * DPI / 72) * round(info.height_points * DPI / 72) * 3 for info in geometry)
    if predicted > MAX_RASTER_BYTES:
        raise PdfError("LIMIT_EXCEEDED")
    output = BytesIO()
    pdf = Canvas(output, pageCompression=True, invariant=True)
    receipts, raster_bytes = [], 0
    deadline = time.monotonic() + 600
    for index, info in enumerate(geometry):
        processor.checkpoint()
        if time.monotonic() > deadline:
            raise PdfError("TIMEOUT")
        _, result = page(processor, source, info, index, configuration)
        raster_bytes += result.image.width * result.image.height * 3
        if raster_bytes > MAX_RASTER_BYTES:
            raise PdfError("LIMIT_EXCEEDED")
        width, height = (value * MM for value in result.size_mm)
        pdf.setPageSize((width, height))
        if result.image.mode == "1":
            pdf.drawInlineImage(result.image, 0, 0, width=width, height=height)
        else:
            pdf.drawImage(ImageReader(result.image), 0, 0, width=width, height=height)
        pdf.showPage()
        receipt = {"correction": result.correction, "warnings": list(result.warnings)}
        if result.geometry is not None:
            receipt.update(geometry=result.geometry, source_page=index + 1)
        receipts.append(receipt)
    pdf.save()
    if not 0 < output.tell() <= processor.limits.max_output_bytes:
        raise PdfError("LIMIT_EXCEEDED")
    return output.getvalue(), receipts
