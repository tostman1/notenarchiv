"""Actual pinned container OCR; exclusively generated synthetic text fixtures."""

import io
import time

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from core.ocr import Engine, Profile


def partition_fixture(processor):
    """Image-only columns with an interior gutter inside detector bounds."""
    partition = io.BytesIO()
    canvas = Canvas(partition, pagesize=(600, 300))
    for left, title in ((60, "Title: March"), (350, "Title: Polka")):
        canvas.setFont("Helvetica", 18)
        canvas.drawString(left, 250, title)
        canvas.setFont("Helvetica", 14)
        for bottom in (180, 110, 40):
            canvas.drawString(left, bottom, "Synthetic music")
    canvas.save()
    image = processor.render(partition.getvalue(), 0, dpi=200)
    scanned = io.BytesIO()
    canvas = Canvas(scanned, pagesize=(600, 300))
    canvas.drawImage(ImageReader(io.BytesIO(image)), 0, 0, width=600, height=300)
    canvas.save()
    return scanned.getvalue()


def main():
    started = time.monotonic()
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=(420, 300))
    for title in ("Synthetic March", "Synthetic Polka"):
        canvas.setFont("Helvetica", 24)
        canvas.drawString(30, 250, title)
        canvas.drawString(30, 200, "Posaune II")
        canvas.showPage()
    canvas.save()
    engine = Engine(
        "/scratch",
        "/usr/bin/tesseract",
        "/usr/share/tessdata",
        profile=Profile(dpi=200),
        runtime_manifest="/lib/apk/db/installed",
    )
    # A true image-only page is built locally from generated synthetic music
    # headings. It must be recognized without any PDF text-layer assistance.
    image = engine.processor.render(stream.getvalue(), 0, dpi=200)
    scanned = io.BytesIO()
    scan_canvas = Canvas(scanned, pagesize=(420, 300))
    scan_canvas.drawImage(ImageReader(io.BytesIO(image)), 0, 0, width=420, height=300)
    scan_canvas.save()
    for page in range(2):
        result = engine.recognize_page(stream.getvalue(), page=page, rules="synthetic-smoke-v1")
        words = " ".join(word["text"] for word in result["words"])
        if "Synthetic" not in words or "Posaune" not in words or not result["text_layer"]:
            raise RuntimeError("Synthetic OCR smoke failed")
    result = engine.recognize_page(scanned.getvalue(), page=0, rules="synthetic-smoke-v1")
    words = " ".join(word["text"] for word in result["words"])
    if result["text_layer"] or "Synthetic" not in words or "Posaune" not in words:
        raise RuntimeError("Synthetic image-only OCR smoke failed")
    selected = engine.recognize_page(scanned.getvalue(), page=0, bounds=[0, 225, 420, 300], rules="synthetic-smoke-v1")
    selected_words = " ".join(word["text"] for word in selected["words"])
    if "Synthetic" not in selected_words or "Posaune" in selected_words:
        raise RuntimeError("Synthetic selected-region OCR smoke failed")
    if selected["cache_key"] == result["cache_key"]:
        raise RuntimeError("Synthetic selected-region cache isolation failed")
    digital_selection = engine.recognize_page(
        stream.getvalue(), page=0, bounds=[0, 225, 420, 300], rules="synthetic-smoke-v1"
    )
    if "Synthetic" not in digital_selection["text_layer"] or "Posaune" in digital_selection["text_layer"]:
        raise RuntimeError("Synthetic selected-region text-layer isolation failed")
    compound = io.BytesIO()
    compound_canvas = Canvas(compound, pagesize=(420, 300))
    compound_canvas.setFont("Helvetica", 24)
    compound_canvas.drawString(30, 250, "Synthetic March")
    compound_canvas.drawString(30, 100, "Synthetic Polka")
    compound_canvas.save()
    compound_image = engine.processor.render(compound.getvalue(), 0, dpi=200)
    compound_scan = io.BytesIO()
    compound_scan_canvas = Canvas(compound_scan, pagesize=(420, 300))
    compound_scan_canvas.drawImage(ImageReader(io.BytesIO(compound_image)), 0, 0, width=420, height=300)
    compound_scan_canvas.save()
    evidence = engine.recognize_page(compound_scan.getvalue(), page=0, rules="synthetic-smoke-v1")
    lines = {}
    for word in evidence["words"]:
        lines.setdefault(tuple(word["line"]), []).append(word)
    recognized = [(" ".join(word["text"] for word in words), words[0]["box"][1]) for words in lines.values()]
    titles = [(text, top) for text, top in recognized if text in ("Synthetic March", "Synthetic Polka")]
    if evidence["text_layer"] or [text for text, _ in titles] != ["Synthetic March", "Synthetic Polka"]:
        raise RuntimeError("Synthetic image-only compound heading smoke failed")
    if titles[0][1] >= titles[1][1]:
        raise RuntimeError("Synthetic compound heading location order failed")
    from pypdf import PdfWriter

    from apps.archive.raster_observations import raster_observation

    blank = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(blank)
    blank_result = engine.recognize_page(blank.getvalue(), page=0, rules="synthetic-smoke-v1")
    blank_hint = raster_observation(blank_result)
    if blank_hint is None or not blank_hint.blank_candidate or blank_hint.conflict:
        raise RuntimeError("Synthetic native blank-raster smoke failed")
    repeated = engine.recognize_page(scanned.getvalue(), page=0, rules="synthetic-smoke-v1")
    if repeated["raster"] != result["raster"] or raster_observation(repeated).blank_candidate:
        raise RuntimeError("Synthetic repeated-render identity smoke failed")
    if repeated["cache_key"] != result["cache_key"]:
        raise RuntimeError("Synthetic repeated-render cache closure failed")
    # Actual native OCR must supply independent explicit heading anchors before
    # a white gutter can yield a partition; size alone never supplies evidence.
    partition_result = engine.recognize_page(partition_fixture(engine.processor), page=0, rules="synthetic-smoke-v1")
    from apps.archive.region_observations import region_boxes

    boxes = region_boxes(partition_result)
    if partition_result["text_layer"] or len(boxes) != 2:
        raise RuntimeError("Synthetic native explicit-heading partition smoke failed")
    if boxes[0][0] != 0 or boxes[1][2] != 1 or boxes[0][2] != boxes[1][0]:
        raise RuntimeError("Synthetic native partition full-cover smoke failed")
    # Only synthetic aggregate timing is printed; it is not NAS throughput or
    # per-page peak-memory acceptance, and no extracted text enters the log.
    elapsed = time.monotonic() - started
    print(f"Synthetic OCR/render smoke passed; elapsed_seconds={elapsed:.2f}")  # noqa: T201


if __name__ == "__main__":
    main()
