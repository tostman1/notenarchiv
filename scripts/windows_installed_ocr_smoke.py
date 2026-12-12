"""Verify the installed OCR models and native subprocess with a synthetic scan."""

import io
import json
import sys
from pathlib import Path


def verify(install, scratch):
    sys.path.insert(0, str(install / "app"))
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    from core.ocr import Engine, Profile
    from core.ocr_windows import verified_runtime

    digital = io.BytesIO()
    canvas = Canvas(digital, pagesize=(420, 300))
    canvas.setFont("Helvetica", 26)
    canvas.drawString(35, 245, "Synthetic March")
    canvas.drawString(35, 190, "Posaune II")
    canvas.save()
    scratch.mkdir()
    languages = "deu+eng"
    with verified_runtime(install / "ocr", languages, checkpoint=lambda: None) as (exe, models, manifest):
        engine = Engine(scratch, exe, models, profile=Profile(languages=languages, dpi=200), runtime_manifest=manifest)
        raster = engine.processor.render(digital.getvalue(), 0, dpi=200)
        scan = io.BytesIO()
        canvas = Canvas(scan, pagesize=(420, 300))
        canvas.drawImage(ImageReader(io.BytesIO(raster)), 0, 0, width=420, height=300)
        canvas.save()
        evidence = engine.recognize_page(scan.getvalue(), page=0, rules="windows-install-smoke")
        words = {word["text"] for word in evidence["words"]}
        if evidence["text_layer"] or not {"Synthetic", "March", "Posaune"} <= words:
            raise RuntimeError("The installed OCR engine did not recognize the synthetic scan")
    if any(scratch.iterdir()):
        raise RuntimeError("The installed OCR engine left scratch content")
    return {"result": "success", "languages": languages, "source": "image-only synthetic PDF"}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2]))) + "\n")
