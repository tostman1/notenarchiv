"""Optional tonal rendering for music scans with explicit review."""

import math

from PIL import Image, ImageChops, ImageFilter

TONES = ("color", "gray", "normalize", "contrast", "global", "adaptive")
THRESHOLD_MODES = ("global", "adaptive")


def _paper(gray):
    # Estimate illumination conservatively from bright neighborhoods in a
    # reduced image. Keeping the map small bounds the nonlinear filtering.
    size = tuple(max(1, math.ceil(extent / 16)) for extent in gray.size)
    sample = gray.resize(size, Image.Resampling.BOX)
    ceiling = sample.filter(ImageFilter.MaxFilter(5))
    return ceiling.filter(ImageFilter.GaussianBlur(1)).resize(gray.size, Image.Resampling.BILINEAR)


def apply_tone(image, mode, bilevel):
    """Keep the color default and make every threshold an explicit choice."""
    if mode == "color":
        return image, None
    gray = image.convert("L")
    if mode == "gray":
        return gray, "REVIEW_GRAYSCALE"
    if mode == "contrast":
        return gray.point(lambda level: max(0, min(255, round(127.5 + (level - 127.5) * 1.15)))), "REVIEW_TONE"
    if mode == "normalize":
        return ImageChops.add(gray, ImageChops.invert(_paper(gray))), "REVIEW_TONE"
    if mode == "adaptive":
        signal = ImageChops.subtract(_paper(gray), gray)
        mask = signal.point(lambda difference: 255 if difference >= 12 else 0)
    elif mode == "global":
        mask = gray.point(lambda level: 255 if level < 192 else 0)
    else:
        raise ValueError("Invalid scan tone")
    if bilevel:
        return ImageChops.invert(mask).convert("1", dither=Image.Dither.NONE), "REVIEW_THRESHOLD"
    return Image.composite(gray, Image.new("L", gray.size, 255), mask), "REVIEW_THRESHOLD"
