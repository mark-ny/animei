"""Byte-exact bounded row strips for full native RGBA hashing and RGB transport."""
from __future__ import annotations

# Budget based on Pillow's four-byte-per-pixel RGBA/RGB storage. Each crop
# and packed byte chunk is bounded separately; the complete source Image,
# decoder, cache, temporary conversion and encoder still have their own memory.
_STRIP_BYTES = 512 * 1024


def raster_chunks(image, mode):
    """Yield exactly the packed bytes of one image in top-to-bottom row order.

    For RGBA native frames, both identity and dropping alpha are pixel-local.
    Crop bands contain all columns and preserve hidden RGB, including alpha=0.
    Non-RGBA inputs retain the whole-image conversion behavior: not all Pillow
    modes or conversions necessarily have pixel-local semantics.
    """
    if image.mode != "RGBA" or mode not in ("RGBA", "RGB"):
        yield (image if image.mode == mode else image.convert(mode)).tobytes()
        return
    width, height = image.size
    if width == 0 or height == 0:
        yield (image if image.mode == mode else image.convert(mode)).tobytes()
        return
    rows = max(1, _STRIP_BYTES // (width * 4))
    if height <= rows:
        yield (image if image.mode == mode else image.convert(mode)).tobytes()
        return
    for top in range(0, height, rows):
        strip = image.crop((0, top, width, min(height, top + rows)))
        if mode != "RGBA":
            strip = strip.convert(mode)
        data = strip.tobytes()
        del strip
        yield data
        del data


def update_rgba_digest(digest, image):
    """Update an existing digest in the same order as Image.tobytes()."""
    # Retain raw bytes even for a non-RGBA diagnostic image.
    for chunk in raster_chunks(image, image.mode):
        digest.update(chunk)
