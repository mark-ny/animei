"""Original local synthetic dialogue with sample-anchored face/body acting."""
import argparse
import array
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import wave

from PIL import Image, ImageDraw
from lip_bake_demo import make as make_face
from blink_demo import INK, IRIS
from anime_engine.recognizer import lipsync
from anime_engine.acting import compile_file

FPS=24
RATE=48000
LINES=(("notice","Wait. Look at the light."),
       ("explain","It moves with us."),
       ("resolve","Now, try again."))


def speech(out):
    data=array.array("h",[0]*round(.55*RATE))
    phrases=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for name,text in LINES:
            source=Path(tmp)/f"{name}.txt";source.write_text(text)
            path=Path(tmp)/f"{name}.wav"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi",
                            "-i",f"flite=textfile={source}:voice=slt","-ar",str(RATE),
                            "-ac","1","-c:a","pcm_s16le",str(path)],check=True,timeout=30)
            with wave.open(str(path),"rb") as f:
                samples=array.array("h",f.readframes(f.getnframes()))
            stride=RATE//100
            active=[i for i in range(0,len(samples),stride)
                    if max(map(abs,samples[i:i+stride]),default=0)>160]
            if not active: raise RuntimeError("local synthetic speech unavailable")
            start=max(0,active[0]-2*stride);end=min(len(samples),active[-1]+3*stride)
            phrase=samples[start:end]
            at=len(data);data.extend(phrase)
            phrases.append({"id":name,"start_sample":at,"end_sample":len(data)})
            data.extend([0]*round(.7*RATE))
    frames=math.ceil(len(data)*FPS/RATE)
    data.extend([0]*(frames*RATE//FPS-len(data)))
    path=out/"dialogue.wav"
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(data.tobytes())
    return path,frames,{"sample_rate":RATE,"samples":len(data),
                        "audio_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "phrases":phrases}


def gaze_art(out,name,shift):
    # Original registered eye cel; fixed lids, shifted pupils, no morph.
    im=Image.new("RGBA",(65*3,36*3))
    d=ImageDraw.Draw(im)
    def ellipse(box,fill,outline=None,width=1):
        d.ellipse(tuple(x*3 for x in box),fill=fill,outline=outline,width=width*3)
    ellipse((2,3,62,32),"#f8ecd9",INK,2)
    ellipse((22+shift,3,43+shift,31),IRIS,INK)
    ellipse((29+shift,8,39+shift,26),INK)
    ellipse((32+shift,7,36+shift,12),"#fff2d4")
    d.arc((6,9,186,96),180,359,fill=INK,width=9)
    path=f"sprites/gaze-{name}.png"
    im.resize((65,36),Image.Resampling.LANCZOS).save(out/path)
    return path


def make(out,rhubarb):
    out=Path(out); make_face(out)
    audio,frames,grid=speech(out)
    dialog=out/"dialogue.txt";dialog.write_text(" ".join(t for _,t in LINES))
    lipsync(audio,out/"dialogue-cues.json",rhubarb,dialog,"phonetic")
    base=json.loads((out/"base.json").read_text())
    base["canvas"]["duration"]=frames/FPS
    base["audio"]="dialogue.wav"
    by_id={l["id"]:l for l in base["layers"]}
    by_id["mouth"]["cues"]="dialogue-cues.json"
    # Whole-bust root rotates around the lower torso; all head and speech
    # artwork is preserved under the original head parent.
    base["layers"].append({"id":"torso","pivot":[192,480],"transform":{"x":192,"y":480},"z":1})
    by_id["head"]["parent"]="torso"
    by_id["body"]["parent"]="torso"
    left=gaze_art(out,"left",-8);right=gaze_art(out,"right",8)
    states={name:{"center":"sprites/eye_open.png","left":left,"right":right,
                  "half":"sprites/eye_half.png","closed":"sprites/eye_closed.png"}
            for name in ("eye_l","eye_r")}
    def look(name,offset=0):
        return {eye:{"state":name,"offset_frames":offset} for eye in states}
    def pose(head,lean,raise_l,raise_r):
        return {"head":{"rotation":head},"torso":{"rotation":lean},
                "brow_l":{"y":-112-raise_l},"brow_r":{"y":-112-raise_r}}
    poses={"neutral":pose(0,0,0,0),"notice":pose(-5,-2,7,4),
           "explain":pose(2,1.5,4,3),"emphasize":pose(-2,2,7,6),
           "reflect":pose(4,0,1,4),"resolve":pose(-2,-1,3,5)}
    def cue(phrase,edge,offset,pose_name=None,blend=0,eyes=None):
        op={"anchor":{"phrase":phrase,"edge":edge,"offset_frames":offset}}
        if pose_name: op.update(pose=pose_name,blend_frames=blend)
        if eyes: op["cels"]=look(eyes)
        return op
    cues=[{"frame":0,"pose":"neutral","cels":look("center")},
          cue("notice","start",-5,eyes="left"),
          cue("notice","start",4,"notice",9),
          cue("notice","end",2,eyes="half"),
          cue("notice","end",3,eyes="closed"),
          cue("notice","end",4,eyes="half"),
          cue("notice","end",6,eyes="center"),
          cue("explain","start",1,"explain",9),
          cue("explain","mid",1,"emphasize",7),
          cue("explain","end",2,"reflect",6,eyes="right"),
          cue("resolve","start",-4,eyes="center"),
          cue("resolve","start",5,"resolve",8),
          cue("resolve","end",2,eyes="half"),
          cue("resolve","end",3,eyes="closed"),
          cue("resolve","end",4,eyes="half"),
          cue("resolve","end",6,eyes="center"),
          cue("resolve","end",10,"neutral",7)]
    recipe={"version":1,"poses":poses,"performance":{"dialogue":grid,"states":states,"cues":cues}}
    source=out/"dialogue-base.json";source.write_text(json.dumps(base,indent=2))
    recipe_path=out/"dialogue-acting.json";recipe_path.write_text(json.dumps(recipe,indent=2))
    return compile_file(source,recipe_path,out/"dialogue-scene.json")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out");p.add_argument("--rhubarb",required=True)
    a=p.parse_args()
    print(make(a.out,a.rhubarb))
