"""Explicit paired native CLI proof for source identity hardening.

Run only when the native slot is free. Inputs are deterministic synthetic
art/calibration noise (no user material). Compare full decoded RGB/PCM and
encoded MP4 on unchanged source bytes. Timings are observations only.
"""
from __future__ import annotations

import argparse
from array import array
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time
import wave

from PIL import Image, ImageDraw


def make_fixture(root):
    root.mkdir()
    w,h=1080,1920
    bg=Image.new("RGBA",(w,h),(28,38,60,255))
    draw=ImageDraw.Draw(bg)
    for y in range(h):
        draw.line((0,y,w,y),fill=(28+y//55,38+y//65,60+y//40,255))
    draw.polygon([(0,1480),(360,1280),(720,1430),(1080,1240),(1080,1920),(0,1920)],
                 fill=(50,76,93,255))
    bg.save(root/"bg.png")
    figure=Image.new("RGBA",(432,620))
    d=ImageDraw.Draw(figure)
    d.rounded_rectangle((60,220,365,600),radius=48,fill=(74,106,155,255),
                        outline=(10,17,34,255),width=6)
    d.ellipse((110,15,345,283),fill=(210,150,116,255),outline=(18,24,33,255),width=6)
    d.polygon([(116,110),(143,44),(205,15),(282,29),(344,103),(323,160),(272,119),
               (221,139),(170,120),(120,166)],fill=(32,48,69,255))
    d.line((140,287,220,385,314,287), fill=(157,194,204,255),width=8)
    figure.save(root/"body.png")
    for index in range(3):
        cel=Image.new("RGBA",(432,620))
        d=ImageDraw.Draw(cel)
        d.rounded_rectangle((168,138,209,151+index*4),radius=4,fill=(15,22,32,255))
        d.rounded_rectangle((257,138,298,151+index*4),radius=4,fill=(15,22,32,255))
        if index!=1:
            d.ellipse((190,195,271,213+index*5),fill=(122,55,58,255))
        else:
            d.line((190,200,271,200),fill=(122,55,58,255),width=5)
        cel.save(root/f"cel{index}.png")
    # Local, nonmusical deterministic calibration noise in timed bursts.
    rng=random.Random(6501)
    samples=array("h",(rng.randint(-1400,1400) if (i//9600)%3==0 else 0 for i in range(96000)))
    if sys.byteorder!="little":
        samples.byteswap()
    with wave.open(str(root/"calibration.wav"),"wb") as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(48000)
        out.writeframes(samples.tobytes())
    d={"version":1,
       "canvas":{"width":w,"height":h,"fps":24,"duration":2,"background":"#1c263c"},
       "audio":"calibration.wav",
       "camera":{"keyframes":[{"t":0,"x":0},{"t":2,"x":-14}]},
       "layers":[{"id":"backdrop","asset":"bg.png"},
                 {"id":"rig","transform":{"x":325,"y":600,"scale":1.5},
                  "keyframes":[{"t":0,"x":325,"rotation":-2},{"t":1,"x":376,"rotation":2},
                               {"t":2,"x":360,"rotation":0}]},
                 {"id":"body","parent":"rig","asset":"body.png"},
                 {"id":"expression","parent":"rig","cels":[{"t":0,"asset":"cel0.png"},
                     {"t":0.75,"asset":"cel1.png"},{"t":1.5,"asset":"cel2.png"}]}]}
    (root/"scene.json").write_text(json.dumps(d,indent=2)+"\n")
    return root/"scene.json"


def digest_file(path):
    dig=sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            dig.update(chunk)
    return dig.hexdigest()


def decoded(path,stream,fmt,codec,extra=()):
    cmd=["ffmpeg","-v","error","-xerror","-nostdin","-threads","2","-i",str(path),
         "-map",stream,*extra,"-c",codec,"-f",fmt,"-"]
    dig=sha256();total=0
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        for chunk in iter(lambda:p.stdout.read(1024*1024),b""):
            dig.update(chunk);total+=len(chunk)
        err=p.stderr.read()
        if p.wait()!=0:
            raise RuntimeError(err.decode(errors="replace"))
    return {"bytes":total,"sha256":dig.hexdigest()}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--pairs",type=int,default=2,choices=(1,2,3))
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir()
    fixture=out/"fixture"
    scene=make_fixture(fixture)
    before={str(p.relative_to(fixture)):digest_file(p) for p in sorted(fixture.iterdir())}
    env={k:v for k,v in os.environ.items() if not k.startswith("ANIMEI_")}
    rows=[]
    for i in range(args.pairs):
        order=("base","candidate") if i%2==0 else ("candidate","base")
        for lane in order:
            repo=getattr(args,lane).resolve()
            path=out/f"{i+1}-{lane}.mp4"
            run_env={**env,"PYTHONPATH":str(repo)}
            start=time.monotonic()
            proc=subprocess.run([sys.executable,"-m","anime_engine","render",str(scene),
                                 "--out",str(path),"--cache-mib","8"],
                                cwd=repo,env=run_env,text=True,capture_output=True)
            elapsed=time.monotonic()-start
            (out/f"{i+1}-{lane}.stdout.json").write_text(proc.stdout)
            (out/f"{i+1}-{lane}.stderr.txt").write_text(proc.stderr)
            proc.check_returncode()
            report=json.loads(proc.stdout)
            assert report["frames"]==report["decoded_frames"]==48
            assert report["size"]==[1080,1920] and report["fps"]==24
            assert report["audio_timeline_samples"]==96000
            row={"pair":i+1,"lane":lane,"wall_seconds":elapsed,
                 "process_peak_rss_mib":report["process_peak_rss_mib"],
                 "encoded_sha256":digest_file(path),
                 "rgb24":decoded(path,"0:v:0","rawvideo","rawvideo",("-pix_fmt","rgb24","-vsync","0")),
                 "pcm16":decoded(path,"0:a:0","s16le","pcm_s16le")}
            assert row["rgb24"]["bytes"]==1080*1920*3*48
            assert row["pcm16"]["bytes"]==2*report["decoded_audio_samples"]
            rows.append(row)
    after={str(p.relative_to(fixture)):digest_file(p) for p in sorted(fixture.iterdir())}
    assert before==after
    exact=("encoded_sha256","rgb24","pcm16")
    for key in exact:
        assert all(row[key]==rows[0][key] for row in rows),key
    report={"pairs":args.pairs,"source_bytes_unchanged":True,"sources":before,"rows":rows,
            "median_wall_seconds":{lane:statistics.median(r["wall_seconds"] for r in rows if r["lane"]==lane)
                                    for lane in ("base","candidate")},
            "note":"Controlled correctness fixture only; timing observations are not a speed claim."}
    (out/"REPORT.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
