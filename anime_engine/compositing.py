"""Exact straight-RGBA output for a rational premultiplied-alpha dissolve."""
from __future__ import annotations

from fractions import Fraction
from PIL import Image

from .core import fail

# Keep scratch buffers independent of project frame count or full canvas size.
ROWS = 64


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
    result = Image.new("RGBA",(w,h))
    for top in range(0,h,ROWS):
        bottom = min(top+ROWS,h)
        a = first.crop((0,top,w,bottom)).tobytes()
        b = second.crop((0,top,w,bottom)).tobytes()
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
