"""Use the isolated renderer for scan pixels and emit a separate image PDF."""

import time
from io import BytesIO

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from core.pdf.layout import MM
from core.pdf.types import PdfError
from core.scan_enhancement import enhance

DPI = 200
MAX_RASTER_BYTES = 128 * 1024**2


def page(processor, source, geometry, index, configuration):
    original = processor.render(source, index, dpi=DPI)
    with Image.open(BytesIO(original)) as image:
        result = enhance(image, geometry.size_mm, configuration)
    return original, result


def document(processor, source, configuration):
    geometry = processor.inspect(source).pages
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
        pdf.drawImage(ImageReader(result.image), 0, 0, width=width, height=height)
        pdf.showPage()
        receipts.append({"correction": result.correction, "warnings": list(result.warnings)})
    pdf.save()
    if not 0 < output.tell() <= processor.limits.max_output_bytes:
        raise PdfError("LIMIT_EXCEEDED")
    return output.getvalue(), receipts
