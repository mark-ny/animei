"""Resolve artist-annotated dialogue sample anchors into ordinary acting frames."""
from __future__ import annotations

import hashlib
import re
import wave

from .core import fail, integer


def dialogue_grid(spec, fps, frames):
    """Return named sample ranges and rate; no inferred word alignment."""
    if not isinstance(spec,dict) or set(spec)!={"sample_rate","samples","audio_sha256","phrases"}:
        fail("dialogue needs sample_rate, samples, audio_sha256 and phrases")
    rate=integer(spec["sample_rate"],"dialogue sample rate",8000,192000)
    samples=integer(spec["samples"],"dialogue sample count",1,rate*300)
    if samples*fps>frames*rate:
        fail("dialogue recording exceeds the shot frame grid")
    digest=spec["audio_sha256"]
    if not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest):
        fail("dialogue audio_sha256 must be a lowercase SHA256 of the local WAV")
    phrases=spec["phrases"]
    if not isinstance(phrases,list) or not 1<=len(phrases)<=500:
        fail("dialogue needs 1-500 named phrase intervals")
    result={}
    previous=0
    for row in phrases:
        if not isinstance(row,dict) or set(row)!={"id","start_sample","end_sample"}:
            fail("dialogue phrase requires id, start_sample and end_sample")
        name=row["id"]
        if not isinstance(name,str) or not name or len(name)>128 or name in result:
            fail("dialogue phrase ids must be nonempty and unique")
        start=integer(row["start_sample"],"dialogue phrase start",0,samples-1)
        end=integer(row["end_sample"],"dialogue phrase end",1,samples)
        if start<previous or end<=start:
            fail("dialogue phrase intervals must be ordered, nonempty and nonoverlapping")
        previous=end
        result[name]=(start,end)
    return result,rate


def anchor_frame(anchor, grid, fps, frames):
    if not isinstance(anchor,dict) or set(anchor)-{"phrase","edge","offset_frames"}:
        fail("dialogue anchor requires phrase, edge and optional offset_frames")
    ranges,rate=grid
    name=anchor.get("phrase")
    if not isinstance(name,str) or name not in ranges:
        fail("dialogue anchor names an unknown phrase")
    a,b=ranges[name]
    edge=anchor.get("edge")
    if edge=="start": twice=2*a
    elif edge=="mid": twice=a+b
    elif edge=="end": twice=2*b
    else: fail("dialogue anchor edge must be start, mid or end")
    # Exact rational nearest-frame calculation; ties go to the later
    # frame. No floating-point accumulation across phrase boundaries.
    base=(twice*fps+rate)//(2*rate)
    offset=integer(anchor.get("offset_frames",0),"dialogue anchor offset",-120,120)
    return integer(base+offset,"resolved dialogue cue frame",0,frames-1)


def verify_dialogue_audio(audio, spec):
    """File compiler binds annotation to the actual registered PCM WAV."""
    if audio is None:
        fail("dialogue anchors require a registered local PCM WAV recording")
    try:
        with wave.open(str(audio),"rb") as file:
            if file.getcomptype()!="NONE" or file.getframerate()!=spec["sample_rate"] or file.getnframes()!=spec["samples"]:
                fail("dialogue source WAV sample rate/count changed; re-annotate the recording")
            remaining=file.getnframes()
            width=file.getsampwidth()*file.getnchannels()
            while remaining:
                count=min(remaining,65536)
                if len(file.readframes(count))!=count*width:
                    fail("dialogue source WAV is truncated")
                remaining-=count
    except (wave.Error,EOFError):
        fail("dialogue anchors require a valid PCM WAV")
    digest=hashlib.sha256()
    with audio.open("rb") as handle:
        for chunk in iter(lambda:handle.read(65536),b""):
            digest.update(chunk)
    if digest.hexdigest()!=spec["audio_sha256"]:
        fail("dialogue source WAV hash changed; re-annotate the recording")
