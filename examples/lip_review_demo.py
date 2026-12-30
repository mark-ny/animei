"""Artist review on an original synthetic local speech fixture.

Requires an explicitly supplied trusted Rhubarb executable and FFmpeg flite.
The known silent intervals come from the fixture's inserted digital zeros,
not from recognition. No voice likeness or recognition accuracy is claimed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import wave

from lip_bake_demo import make, RATE, FPS
from anime_engine.recognizer import lipsync
from anime_engine.lip_bake import bake_file


def make_review(out, rhubarb):
    out=Path(out)
    posed=make(out)
    # Only the source sample boundaries of the generated words are used;
    # their approximate handwritten shapes never enter the recognized rig.
    written=json.loads((out/"mouth-cues.json").read_text())["mouthCues"]
    spans=[]
    previous=0.
    for row in written:
        if row["start"]>previous:
            spans.append({"start":previous,"end":row["start"]})
        previous=row["end"]
    if previous<4:
        spans.append({"start":previous,"end":4})
    with wave.open(str(out/"diagnostic.wav"),"rb") as w:
        assert w.getframerate()==RATE and w.getsampwidth()==2 and w.getnchannels()==1
        for span in spans:
            a,b=round(span["start"]*RATE),round(span["end"]*RATE)
            w.setpos(a)
            assert w.readframes(b-a)==b"\0\0"*(b-a)
    dialog=out/"dialog.txt"
    dialog.write_text("Make a move.",encoding="utf-8")
    lipsync(out/"diagnostic.wav",out/"recognized.json",rhubarb,dialog,"phonetic")
    scene=json.loads(posed.read_text())
    next(layer for layer in scene["layers"] if layer["id"]=="mouth")["cues"]="recognized.json"
    recognized_scene=out/"recognized-scene.json"
    recognized_scene.write_text(json.dumps(scene,indent=2))
    baseline=bake_file(recognized_scene,"mouth",out/"baseline-scene.json")
    # These explicitly reviewed spans are intentional artist overrides,
    # not phonetic guesses. Leave every partial/speech frame untouched.
    patches=[]
    for span in spans:
        lo=math.ceil(span["start"]*FPS-1e-9)
        hi=math.floor(span["end"]*FPS+1e-9)
        if lo<hi:
            patches.append({"start_frame":lo,"end_frame":hi,"shape":"X"})
    review={"version":1,"fps":FPS,"frames":96,"baseline_sha256":baseline["baseline_sha256"],
            "silence":spans,"corrections":patches}
    (out/"artist-review.json").write_text(json.dumps(review,indent=2))
    corrected=bake_file(recognized_scene,"mouth",out/"corrected-scene.json",review=review)
    report={"source":"local original synthetic diagnostic, actual local Rhubarb recognition; artist silence overrides",
            "recognized_cue_file_sha256":hashlib.sha256((out/"recognized.json").read_bytes()).hexdigest(),
            "verified_zero_sample_intervals":spans,"baseline":baseline,"corrected":corrected}
    (out/"review-report.json").write_text(json.dumps(report,indent=2))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out")
    p.add_argument("--rhubarb",required=True)
    args=p.parse_args()
    print(json.dumps(make_review(args.out,args.rhubarb),indent=2))
