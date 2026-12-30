"""Screen-space alpha matte for independently authored moving layer patches."""
from PIL import ImageChops

MAX_MATTE_SOURCES = 8
MAX_MATTE_PIXELS = 16_777_216


def clip_patch(target, matte):
    """Intersect two positioned RGBA patches and multiply only target alpha.

    Straight RGB is left intact; Pillow's integer multiply implements
    floor(target_alpha * matte_alpha / 255). Missing/outside coverage
    is transparent. Never mutate a source or a cached patch.
    """
    if target is None or matte is None:
        return None
    image, (tx, ty) = target
    mask, (mx, my) = matte
    left, top = max(tx, mx), max(ty, my)
    right = min(tx + image.width, mx + mask.width)
    bottom = min(ty + image.height, my + mask.height)
    if right <= left or bottom <= top:
        return None
    out = image.crop((left-tx, top-ty, right-tx, bottom-ty))
    mask_alpha = mask.crop((left-mx, top-my, right-mx, bottom-my)).getchannel("A")
    out.putalpha(ImageChops.multiply(out.getchannel("A"), mask_alpha))
    return out, (left, top)
