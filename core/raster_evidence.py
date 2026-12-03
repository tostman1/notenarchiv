"""Conservative evidence from our owned RGB PNG renderer, not arbitrary images."""

import hashlib
import struct
import zlib


def inspect_render(image, *, max_pixels=30_000_000, checkpoint=lambda: None):
    """Stream bounded pixels; white raster is a review hint, never permission to omit.

    Accept only the renderer's non-interlaced RGB8/filter-zero encoding. The
    digest identifies equal rendered pixels, NOT byte-identical PDF pages or
    musical/edition identity. Unsupported encodings fail closed to no evidence.
    """
    return _inspect_render(image, max_pixels=max_pixels, checkpoint=checkpoint)


def _inspect_render(image, *, max_pixels=30_000_000, checkpoint=lambda: None, row_observer=None):
    """Internal validated-row stream; observers must discard data on parse failure."""
    if not isinstance(image, bytes) or not 0 < len(image) <= 104_857_600:
        return None
    if type(max_pixels) is not int or not 1 <= max_pixels <= 30_000_000:
        raise ValueError("Invalid raster limit")
    if image[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    offset = 8
    width = height = row_size = None
    decoder = zlib.decompressobj()
    digest = hashlib.sha256()
    row = bytearray()
    rows = nonwhite = total = 0
    ended = False
    seen_data = False
    try:
        while offset < len(image):
            if offset + 12 > len(image):
                return None
            length, kind = struct.unpack(">I4s", image[offset : offset + 8])
            end = offset + 12 + length
            if end > len(image) or ended:
                return None
            payload = memoryview(image)[offset + 8 : offset + 8 + length]
            crc = struct.unpack(">I", image[end - 4 : end])[0]
            if zlib.crc32(payload, zlib.crc32(kind)) != crc:
                return None
            if kind == b"IHDR":
                if width is not None or offset != 8 or length != 13:
                    return None
                width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
                if not width or not height or max(width, height) > 30000 or width * height > max_pixels:
                    return None
                if (depth, color, compression, filtering, interlace) != (8, 2, 0, 0, 0):
                    return None
                row_size = 1 + width * 3
                digest.update(struct.pack(">II", width, height))
            elif kind == b"IDAT":
                if width is None or decoder.eof:
                    return None
                seen_data = True
                for start in range(0, length, 65536):
                    pending = payload[start : start + 65536]
                    while pending:
                        checkpoint()
                        block = decoder.decompress(pending, 65536)
                        pending = decoder.unconsumed_tail
                        total += len(block)
                        if total > row_size * height or decoder.unused_data:
                            return None
                        row.extend(block)
                        while len(row) >= row_size:
                            if row[0] != 0:
                                return None
                            pixels = bytes(row[1:row_size])
                            digest.update(pixels)
                            if row_observer is not None:
                                row_observer(rows, width, height, pixels)
                            nonwhite += sum(pixels[i : i + 3] != b"\xff\xff\xff" for i in range(0, len(pixels), 3))
                            rows += 1
                            del row[:row_size]
            elif kind == b"IEND":
                if length or not seen_data or not decoder.eof or row or rows != height:
                    return None
                ended = True
            else:
                return None
            offset = end
    except (ValueError, struct.error, zlib.error):
        return None
    if not ended:
        return None
    return {
        "method": "owned-rgb-v1",
        "width": width,
        "height": height,
        "pixel_sha256": digest.hexdigest(),
        "nonwhite_pixels": nonwhite,
        "blank_candidate": nonwhite == 0,
    }
