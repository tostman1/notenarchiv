"""Coarse retrieval and bounded, detail-sensitive comparison of review fingerprints."""

import math
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter

from core.document_assessment import FINGERPRINT_SIZE


def aspect_bucket(aspect):
    return round(math.log2(max(0.01, min(aspect, 100))) * 12)


def vertical_bucket(fingerprint):
    """Quantized ink centroid, insensitive to uniform gains in brightness."""
    width, height = FINGERPRINT_SIZE
    row_weights = [sum(fingerprint[row : row + width]) for row in range(0, width * height, width)]
    ink = sum(row_weights)
    return round(32 * sum(row * weight for row, weight in enumerate(row_weights)) / (height * ink)) if ink else 0


@dataclass(frozen=True)
class Comparison:
    # Fractions relative to the amount of ink in both fingerprints.
    structural_difference: float
    detail_difference: float
    shift: tuple[int, int]

    @property
    def similar(self):
        return self.structural_difference <= 0.25 and self.detail_difference <= 0.48


def _ink(image):
    return sum(value * count for value, count in enumerate(image.histogram()))


def _distance(left, right, total):
    return _ink(ImageChops.difference(left, right)) / total


def compare(left, right):
    """Align a small translation and retain independently measured detail changes."""
    if len(left) != math.prod(FINGERPRINT_SIZE) or len(right) != len(left):
        return None
    original = Image.frombytes("L", FINGERPRINT_SIZE, left)
    candidate = Image.frombytes("L", FINGERPRINT_SIZE, right)
    total = _ink(original) + _ink(candidate)
    if not total:
        return None
    if left == right:
        return Comparison(0.0, 0.0, (0, 0))
    smooth_left = original.filter(ImageFilter.GaussianBlur(0.85))
    smooth_right = candidate.filter(ImageFilter.GaussianBlur(0.85))
    shifts = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))
    # A translated pixel that leaves the canvas still contributes to the difference.
    best = None
    for dx, dy in shifts:
        moved = Image.new("L", FINGERPRINT_SIZE)
        moved.paste(smooth_right, (dx, dy))
        distance = (_ink(smooth_right) - _ink(moved)) / total + _distance(smooth_left, moved, total)
        if best is None or distance < best[0]:
            best = distance, (dx, dy)
    structural, shift = best
    moved = Image.new("L", FINGERPRINT_SIZE)
    moved.paste(candidate, shift)
    detail = (_ink(candidate) - _ink(moved)) / total + _distance(original, moved, total)
    return Comparison(round(structural, 4), round(detail, 4), shift)
