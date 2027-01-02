"""Exact straight-RGBA output for a rational premultiplied-alpha dissolve."""
from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
import os
from PIL import Image

from .core import fail

# Keep scratch buffers independent of project frame count or full canvas size.
ROWS = 64


def _dissolve_numpy(a, b, n, d, np):
    """Exact bounded integer block; no floating point or changed rounding."""
    a=np.frombuffer(a,dtype=np.uint8).reshape(-1,4)
    b=np.frombuffer(b,dtype=np.uint8).reshape(-1,4)
    m=d-n
    if np.all(a[:,3] == 255) and np.all(b[:,3] == 255):
        # Denominator <=121; weighted straight RGB <=30855 fits uint16.
        # Cancelling the common opaque coverage preserves scalar half-up ties.
        out=np.full(a.shape,255,dtype=np.uint8)
        out[:,:3]=(a[:,:3].astype(np.uint16)*m +
                   b[:,:3].astype(np.uint16)*n + d//2)//d
        return out.tobytes()
    aa=a[:,3:4].astype(np.uint32)*m
    ba=b[:,3:4].astype(np.uint32)*n
    alpha=aa+ba
    quant=(alpha+d//2)//d
    # Weighted channel sums <=255*255*121; exact unassociation performed
    # using weighted alpha, independently of quantized coverage. A divisor
    # of one is used only for mathematically transparent black output.
    rgb=(a[:,:3].astype(np.uint32)*aa + b[:,:3].astype(np.uint32)*ba +
         alpha//2)//np.maximum(alpha,1)
    out=np.empty(a.shape,dtype=np.uint8)
    out[:,:3]=rgb
    out[:,3]=quant[:,0]
    out[quant[:,0]==0]=0
    return out.tobytes()


def premultiplied_dissolve(first, second, weight):
    """Interpolate premultiplied colors and alpha, then unassociate once.

    The two inputs/output are straight 8-bit RGBA. Arithmetic is integer,
    with round-to-nearest, half-up output quantization. The incoming exact
    weight is an interior rational; a mathematically zero/quantized-to-zero
    output alpha is represented by transparent black. This does not remove
    an intentional overlap of two visible source images.
    """
    if (first.mode != "RGBA" or second.mode != "RGBA" or first.size != second.size or
            not isinstance(weight, Fraction) or not 0 < weight < 1):
        fail("premultiplied dissolve requires matching RGBA rasters and an interior rational weight")
    n, d = weight.numerator, weight.denominator
    if d > 121:
        fail("premultiplied dissolve exceeds rational weight budget")
    m = d - n
    w, h = first.size
    vector=os.environ.get("ANIMEI_VECTOR_DISSOLVE","0")
    if vector not in ("0","1"):
        fail("ANIMEI_VECTOR_DISSOLVE must be 0 or 1")
    np=_numpy_module() if vector == "1" and 0 < w <= VECTOR_BLOCK_PIXELS and h > 0 else None
    rows=ROWS if np is None else min(ROWS,max(1,VECTOR_BLOCK_PIXELS//w))
    result = Image.new("RGBA",(w,h))
    for top in range(0,h,rows):
        bottom = min(top+rows,h)
        a = first.crop((0,top,w,bottom)).tobytes()
        b = second.crop((0,top,w,bottom)).tobytes()
        if np is not None:
            result.paste(Image.frombytes("RGBA",(w,bottom-top),_dissolve_numpy(a,b,n,d,np)),(0,top))
            continue
        out = bytearray(len(a))
        for i in range(0,len(a),4):
            aa = a[i+3]*m
            ba = b[i+3]*n
            alpha = aa + ba
            quant = (alpha + d//2)//d
            if quant == 0:
                continue
            out[i+3] = quant
            if aa == 0:
                out[i:i+3] = b[i:i+3]
            elif ba == 0:
                out[i:i+3] = a[i:i+3]
            else:
                # The premultiplied numerator is divided by the *exact*
                # weighted alpha, not the already-quantized output alpha.
                half = alpha//2
                out[i] = (a[i]*aa + b[i]*ba + half)//alpha
                out[i+1] = (a[i+1]*aa + b[i+1]*ba + half)//alpha
                out[i+2] = (a[i+2]*aa + b[i+2]*ba + half)//alpha
        result.paste(Image.frombytes("RGBA",(w,bottom-top),bytes(out)),(0,top))
    return result

# Opt-in artistic layer blending. Normal still uses Pillow alpha_composite.
BLEND_MODES = frozenset(("normal", "multiply", "screen", "add"))
MAX_BLEND_LAYERS = 16
MAX_BLEND_PIXELS = 64_000_000


# Bound vector temporaries independently of image width. This is a scratch
# pixel cap, not a whole-image allocation or a cache.
VECTOR_BLOCK_PIXELS = 65_536


@lru_cache(maxsize=1)
def _numpy_module():
    # Import only for an actual nonnormal blend or explicitly enabled vector
    # dissolve. Ordinary alpha-over does not acquire the optional dependency.
    try:
        import numpy
    except ImportError:
        return None
    return numpy


def _blend_python(front, back, mode):
    out=bytearray(back)
    for i in range(0,len(front),4):
        sa=front[i+3]
        if sa == 0:
            continue
        ba=back[i+3]
        if ba == 0:
            out[i:i+4]=front[i:i+4]
            continue
        # W3C-style separable blending mixed by source-over coverage:
        # ao = as + ab*(1-as); co = (1-as)*ab*Cb +
        # (1-ab)*as*Cs + as*ab*B(Cb,Cs).
        # All channel/alpha quantities below are integer 0..255.
        alpha=255*sa + ba*(255-sa)
        den=255*alpha
        half=den//2
        back_weight=(255-sa)*ba*255
        source_weight=(255-ba)*sa*255
        overlap=sa*ba
        out[i+3]=(alpha+127)//255
        for j in range(i,i+3):
            cb,cs=back[j],front[j]
            # Blend-function color numerator over 255.
            if mode == "multiply":
                bnum=cb*cs
            elif mode == "screen":
                bnum=255*(cb+cs)-cb*cs
            else:
                bnum=255*min(255,cb+cs)
            out[j]=(back_weight*cb + source_weight*cs + overlap*bnum + half)//den
    return bytes(out)


def _opaque_rgb(src, dst, mode, np):
    """Exact opaque-backdrop specialization of the general integer equation."""
    # Both source and backdrop opaque cancels the factor 255, so
    # the multiply/screen numerator plus rounding is <= 65152.
    # Cheap endpoint/midpoint probes reject ordinary mixed coverage
    # without an allocation or full scan; a complete alpha check is
    # still required before taking the exact uint16 specialization.
    # Add and mixed-alpha math retain the established uint32 path.
    if (mode != "add" and len(src) and src[0,3] == 255 and
            src[-1,3] == 255 and src[len(src)//2,3] == 255 and
            np.all(src[:,3] == 255)):
        cs=src[:,:3].astype(np.uint16)
        cb=dst[:,:3].astype(np.uint16)
        if mode == "multiply":
            return ((cb*cs+127)//255).astype(np.uint8)
        return (cb+(cs*(255-cb)+127)//255).astype(np.uint8)
    sa=src[:,3:4].astype(np.uint32)
    cs=src[:,:3].astype(np.uint32)
    cb=dst[:,:3].astype(np.uint32)
    # With backdrop alpha 255 the old denominator is 255*65025.
    # Cancel the common factor 255 and fold the integer backdrop color
    # into the numerator. Denominator 65025 is odd; no half-tie ambiguity.
    if mode=="multiply":
        return (cb-(sa*cb*(255-cs)+32512)//65025).astype(np.uint8)
    if mode=="screen":
        return (cb+(sa*cs*(255-cb)+32512)//65025).astype(np.uint8)
    return (cb+(sa*np.minimum(cs,255-cb)+127)//255).astype(np.uint8)


def _blend_numpy(front, back, mode, np):
    """The same integer equation as the scalar implementation, in a bounded block."""
    src = np.frombuffer(front, dtype=np.uint8).reshape(-1,4)
    dst = np.frombuffer(back, dtype=np.uint8).reshape(-1,4)
    out = dst.copy()
    active = src[:,3] != 0
    if not np.any(active):
        return out.tobytes()
    if np.all(dst[:,3]==255):
        # Dense opaque blocks avoid fancy indexing altogether. For a sparse
        # light patch, touch only its nonzero-alpha pixels.
        if np.count_nonzero(active)*2 < len(src):
            out[active,:3]=_opaque_rgb(src[active],dst[active],mode,np)
        else:
            out[:,:3]=_opaque_rgb(src,dst,mode,np)
        return out.tobytes()
    # Both-transparent and source-transparent preserve hidden backdrop
    # colors exactly; transparent backdrop reveals the original source.
    reveals = active & (dst[:,3] == 0)
    out[reveals] = src[reveals]
    both = active & (dst[:,3] != 0)
    if not np.any(both):
        return out.tobytes()
    s = src[both].astype(np.uint32)
    b = dst[both].astype(np.uint32)
    sa, ba = s[:,3:4], b[:,3:4]
    cs, cb = s[:,:3], b[:,:3]

    # Unsigned 32-bit is sufficient: max color numerator 255^4 =
    # 4,228,250,625, plus half denominator <= 8,290,687, both together
    # below 2^32. Every contribution is nonnegative and their sum is
    # bounded by this maximum. No float, unassociate or intermediate
    # quantization is introduced.
    alpha = 255*sa + ba*(255-sa)
    den = 255*alpha
    back_weight = (255-sa)*ba*255
    source_weight = (255-ba)*sa*255
    overlap = sa*ba
    if mode == "multiply":
        blend = cb*cs
    elif mode == "screen":
        blend = 255*(cb+cs)-cb*cs
    else:
        blend = 255*np.minimum(255,cb+cs)
    rgb = (back_weight*cb + source_weight*cs + overlap*blend + den//2)//den
    out[both,:3] = rgb.astype(np.uint8)
    out[both,3] = ((alpha[:,0]+127)//255).astype(np.uint8)
    return out.tobytes()


def blend_patch(canvas, patch, mode, *, backend="auto"):
    """Blend a positioned straight RGBA source over the existing backdrop.

    The nonnormal modes use identical exact source-over equations in the
    optional NumPy and scalar implementations. `auto` chooses NumPy only
    when importable; `python` is useful as a deterministic reference
    backend, and `numpy` explicitly requires the optional dependency.
    Only the destination canvas is modified.
    """
    source, (left, top) = patch
    if (not isinstance(mode,str) or mode not in BLEND_MODES or
            canvas.mode != "RGBA" or source.mode != "RGBA" or
            left < 0 or top < 0 or left + source.width > canvas.width or
            top + source.height > canvas.height or source.width < 1 or source.height < 1):
        fail("blend requires a valid in-canvas RGBA patch and supported mode")
    if backend not in ("auto","python","numpy"):
        fail("blend backend must be auto, python or numpy")
    if mode == "normal":
        canvas.alpha_composite(source, dest=(left,top))
        return
    np = None if backend == "python" else _numpy_module()
    if backend == "numpy" and np is None:
        fail("NumPy blend backend requires optional NumPy")
    w,h = source.size
    # For exceptionally wide direct API inputs, fallback to the scalar
    # path instead of violating the vector scratch cap.
    if np is not None and w > VECTOR_BLOCK_PIXELS:
        if backend == "numpy":
            fail("blend width exceeds vector scratch budget")
        np = None
    rows = ROWS if np is None else min(ROWS, max(1,VECTOR_BLOCK_PIXELS//w))
    for offset in range(0,h,rows):
        end=min(offset+rows,h)
        front=source.crop((0,offset,w,end)).tobytes()
        back=canvas.crop((left,top+offset,left+w,top+end)).tobytes()
        out = _blend_python(front,back,mode) if np is None else _blend_numpy(front,back,mode,np)
        canvas.paste(Image.frombytes("RGBA",(w,end-offset),out),(left,top+offset))
