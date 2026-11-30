"""Fail-closed review hints from bounded owned-renderer observations."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RasterObservation:
    width: int
    height: int
    pixel_sha256: str
    blank_candidate: bool
    conflict: bool


def raster_observation(evidence):
    """Validate pixels separately from text; neither hint permits omission.

    Callers must first verify source hash, page/region, rules and runtime/profile
    compatibility. Equal observations identify rendered pixels, never PDF byte
    identity, work identity or interchangeable editions.
    """
    if not isinstance(evidence, dict):
        return None
    raster = evidence.get("raster")
    if not isinstance(raster, dict) or raster.get("method") != "owned-rgb-v1":
        return None
    width, height, count = (raster.get(key) for key in ("width", "height", "nonwhite_pixels"))
    if any(type(value) is not int for value in (width, height, count)):
        return None
    if not 0 < width <= 30000 or not 0 < height <= 30000 or width * height > 30_000_000:
        return None
    if not 0 <= count <= width * height:
        return None
    digest = raster.get("pixel_sha256")
    blank = raster.get("blank_candidate")
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        return None
    if type(blank) is not bool or blank != (count == 0):
        return None
    text, words = evidence.get("text_layer"), evidence.get("words")
    if not isinstance(text, str) or not isinstance(words, list):
        return None
    # Even very low-confidence OCR or invisible PDF text opposes a white raster.
    # Preserve the contradiction; never suppress it using a confidence cutoff.
    conflict = blank and (bool(text.strip()) or bool(words))
    return RasterObservation(width, height, digest, blank, conflict)
