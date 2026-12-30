"""Artist-authored frame corrections and independently declared silence review."""
from __future__ import annotations

from collections import Counter
import hashlib
import math

from .core import SHAPES, fail, integer, number


def baseline_hash(shapes):
    """Bind a reusable correction recipe to the complete baseline cel grid."""
    return hashlib.sha256("".join(shapes).encode("ascii")).hexdigest()


def review_shapes(shapes, fps, review):
    """Apply explicitly authored half-open frame patches, return metrics.

    Silence ranges are supplied by the artist in shot seconds; they are not
    inferred from the recognizer and this module does not detect speech.
    Only fully contained video frames count toward the silence diagnostic.
    """
    fields={"version","fps","frames","baseline_sha256","silence","corrections"}
    if not isinstance(review,dict) or set(review)-fields:
        fail("lip review must be a versioned object with fps, frames, baseline hash and optional silence/corrections")
    integer(review.get("version"),"lip review version",1,1)
    frames=len(shapes)
    if integer(review.get("fps"),"lip review fps",1,60)!=fps or integer(review.get("frames"),"lip review frames",1,18000)!=frames:
        fail("lip review frame grid differs from the scene")
    digest=baseline_hash(shapes)
    if review.get("baseline_sha256")!=digest:
        fail("lip review baseline hash differs from the current quantized cues; review the new baseline")

    output=list(shapes)
    patches=review.get("corrections",[])
    if not isinstance(patches,list) or len(patches)>1000:
        fail("lip review corrections expects at most 1000 spans")
    previous=0
    patched=changed=0
    details=[]
    for patch in patches:
        if not isinstance(patch,dict) or set(patch)!={"start_frame","end_frame","shape"}:
            fail("lip correction needs start_frame, end_frame and shape")
        lo=integer(patch["start_frame"],"lip correction start",0,frames-1)
        hi=integer(patch["end_frame"],"lip correction end",1,frames)
        if hi<=lo or lo<previous:
            fail("lip correction spans must be ordered, nonempty and nonoverlapping")
        previous=hi
        shape=patch["shape"]
        if not isinstance(shape,str) or shape not in SHAPES:
            fail("lip correction needs one A-H or X shape")
        count=sum(old!=shape for old in output[lo:hi])
        output[lo:hi]=[shape]*(hi-lo)
        patched+=hi-lo
        changed+=count
        details.append({"start_frame":lo,"end_frame":hi,"shape":shape,"changed_frames":count})

    spans=review.get("silence",[])
    if not isinstance(spans,list) or len(spans)>1000:
        fail("lip review silence expects at most 1000 artist-declared intervals")
    previous=0.
    silent=set()
    rows=[]
    for span in spans:
        if not isinstance(span,dict) or set(span)!={"start","end"}:
            fail("lip review silence needs start/end in shot seconds")
        a=number(span["start"],"silence start",0,frames/fps)
        b=number(span["end"],"silence end",0,frames/fps)
        if b<=a or a<previous:
            fail("silence intervals must be ordered and nonoverlapping")
        previous=b
        lo=max(0,math.ceil(a*fps-1e-9))
        hi=min(frames,math.floor(b*fps+1e-9))
        contained=range(lo,max(lo,hi))
        silent.update(contained)
        rows.append({"start":a,"end":b,"fully_contained_frames":len(contained),
                     "before_nonrest_frames":sum(shapes[f]!="X" for f in contained),
                     "after_nonrest_frames":sum(output[f]!="X" for f in contained)})
    ordered=sorted(silent)
    before=[f for f in ordered if shapes[f]!="X"]
    after=[f for f in ordered if output[f]!="X"]
    return output, {
        "baseline_sha256":digest,
        "final_sha256":baseline_hash(output),
        "requested_correction_frames":patched,
        "changed_frames":changed,
        "correction_spans":details[:100],
        "declared_silence_frames":len(ordered),
        "before_silence_nonrest_frames":len(before),
        "after_silence_nonrest_frames":len(after),
        "before_silence_nonrest_examples":before[:100],
        "after_silence_nonrest_examples":after[:100],
        "silence_intervals":rows[:100],
        "final_shape_frames":dict(sorted(Counter(output).items())),
        "note":"artist-declared silence only; no speech detection or phonetic accuracy estimate",
    }
