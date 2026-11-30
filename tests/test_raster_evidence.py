import io
import struct
import zlib
from types import SimpleNamespace

import pytest

from core.pdf.rendering import _chunk, _png
from core.raster_evidence import inspect_render


def png(pixels, width=2, height=2):
    stream = io.BytesIO()
    _png(SimpleNamespace(width=width, height=height, stride=width * 3, buffer=bytearray(pixels)), stream, 1048576)
    return stream.getvalue()


def test_blank_and_single_faint_pixel_are_distinct_review_evidence():
    white = inspect_render(png(b"\xff" * 12))
    faint = inspect_render(png(b"\xff" * 11 + b"\xfe"))
    assert white["blank_candidate"] is True
    assert white["nonwhite_pixels"] == 0
    assert faint["blank_candidate"] is False
    assert faint["nonwhite_pixels"] == 1
    assert faint["pixel_sha256"] != white["pixel_sha256"]
    assert inspect_render(png(b"\xff" * 12)) == white
    assert inspect_render(png(b"\xff" * 12, width=1, height=4))["pixel_sha256"] != white["pixel_sha256"]


@pytest.mark.parametrize("image", [None, b"", b"synthetic PNG", png(b"\xff" * 12)[:-1]])
def test_invalid_raster_has_no_evidence(image):
    assert inspect_render(image) is None


def test_crc_limits_filters_and_decompression_bomb_fail_closed():
    image = png(b"\xff" * 12)
    assert inspect_render(image, max_pixels=3) is None
    assert inspect_render(image[:-1] + bytes([image[-1] ^ 1])) is None
    with pytest.raises(ValueError):
        inspect_render(image, max_pixels=True)
    for data in (b"\x01" + b"\xff" * 6 + b"\0" + b"\xff" * 6, b"\0" * 1000000):
        stream = io.BytesIO()
        stream.write(b"\x89PNG\r\n\x1a\n")
        _chunk(stream, b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        _chunk(stream, b"IDAT", zlib.compress(data))
        _chunk(stream, b"IEND", b"")
        assert inspect_render(stream.getvalue()) is None


def test_large_multichunk_render_is_streamed():
    image = png(bytes(range(256)) * 768, width=256, height=256)
    checkpoints = []
    evidence = inspect_render(image, checkpoint=lambda: checkpoints.append(True))
    assert evidence["width"] == evidence["height"] == 256
    assert evidence["nonwhite_pixels"] == 65536
    assert len(checkpoints) >= 3


def test_raster_analysis_propagates_cancellation():
    def cancel():
        raise RuntimeError("Synthetic lease loss")

    with pytest.raises(RuntimeError, match="Synthetic lease loss"):
        inspect_render(png(b"\xff" * 12), checkpoint=cancel)
