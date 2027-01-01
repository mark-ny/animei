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
        yield _pack_rgba(image, mode)
        return
    for top in range(0, height, rows):
        strip = image.crop((0, top, width, min(height, top + rows)))
        data = _pack_rgba(strip, mode)
        del strip
        yield data
        del data


def _pack_rgba(image, mode):
    if mode == "RGBA":
        return image.tobytes()
    # The public raw encoder can pack RGBA directly into RGB24, including
    # hidden RGB at alpha=0, without allocating a converted RGB raster.
    # Some supported Pillow builds may not provide this specific packer.
    # Fall back only to the established pixel-local conversion in that case.
    try:
        return image.tobytes("raw", "RGB")
    except ValueError as exc:
        if str(exc) != "No packer found from RGBA to RGB":
            raise
        return image.convert("RGB").tobytes()


def update_rgba_digest(digest, image):
    """Update an existing digest in the same order as Image.tobytes()."""
    # Retain raw bytes even for a non-RGBA diagnostic image.
    for chunk in raster_chunks(image, image.mode):
        digest.update(chunk)
