"""Optional zero-origin transparent-tail affine source window."""
from PIL import Image

# Pillow's bicubic filter has a 4-sample footprint. Keep four known
# transparent pixels beyond each shortened axis, rather than shift the
# sampling origin or risk a nonzero sample near the cropped boundary.
APRON = 4


def source_window(source, bounds):
    """Return a conservative zero-origin crop, or None for legacy sampling.

    Bounds are the immutable registered RGBA source's alpha getbbox.
    Every pixel beyond the right/bottom bound has zero alpha; after Pillow's
    RGBA->RGBa conversion these are zero in every channel, even if hidden
    RGB was nonzero. A zero-only apron preserves the clamped bicubic edge
    and transparent outside fill. Keep the original north/west boundaries
    and the exact affine coefficients. Only use the crop when its area is
    at most half the original: the extra crop copy is not free.
    """
    if source.mode != "RGBA" or bounds is None:
        return None
    width,height=source.size
    right=min(width,bounds[2]+APRON)
    bottom=min(height,bounds[3]+APRON)
    if right*bottom*2 > width*height:
        return None
    return (0,0,right,bottom)


def transform_window(source, size, affine, bounds):
    box=source_window(source,bounds)
    sampled=source.crop(box) if box is not None else source
    return sampled.transform(size,Image.Transform.AFFINE,affine,Image.Resampling.BICUBIC)
