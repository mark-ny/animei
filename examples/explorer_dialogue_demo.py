"""Original explorer dialogue with phrase-anchored deformable sleeve motion."""
import argparse
import array
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from anime_engine.core import Scene,local_file
from anime_engine.acting import compile_file
from anime_engine.recognizer import lipsync
from anime_engine.rig import point,inv_affine
from anime_engine.dialogue import dialogue_grid,anchor_frame
from explorer_acting_demo import chest_angles, SHOULDER, ELBOW, WRIST, CHEST

FPS=24
RATE=48000
LINES=(("offer","Look, we can make this."),("resolve","One step at a time."))


def speech(out):
    data=array.array("h",[0]*round(.65*RATE));phrases=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for name,text in LINES:
            p=Path(tmp)/f"{name}.txt";p.write_text(text)
            wav=Path(tmp)/f"{name}.wav"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi",
                            "-i",f"flite=textfile={p}:voice=slt","-ar",str(RATE),
                            "-ac","1","-c:a","pcm_s16le",str(wav)],check=True,timeout=30)
            with wave.open(str(wav),"rb") as w:
                src=array.array("h",w.readframes(w.getnframes()))
            stride=RATE//100
            active=[i for i in range(0,len(src),stride) if max(map(abs,src[i:i+stride]),default=0)>160]
            if not active: raise RuntimeError("local synthetic speech unavailable")
            begin=max(0,active[0]-2*stride);end=min(len(src),active[-1]+3*stride)
            start=len(data);data.extend(src[begin:end])
            phrases.append({"id":name,"start_sample":start,"end_sample":len(data)})
            data.extend([0]*round(.75*RATE))
    # A brief resting payoff after the final phrase, on the exact frame grid.
    frames=max(120,math.ceil(len(data)*FPS/RATE))
    data.extend([0]*(frames*RATE//FPS-len(data)))
    wav=out/"dialogue.wav"
    with wave.open(str(wav),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(data.tobytes())
    return frames,{"sample_rate":RATE,"samples":len(data),
                   "audio_sha256":hashlib.sha256(wav.read_bytes()).hexdigest(),"phrases":phrases}


def make(source,out,rhubarb):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    original=json.loads(source.read_text());base=copy.deepcopy(original)
    by_id={l["id"]:l for l in base["layers"]}
    if "sleeve-art" not in by_id or "mesh" not in by_id["sleeve-art"]:
        raise ValueError("expected the original explorer with continuous skinned sleeve")
    for name,pivot in (("right-upper",SHOULDER),("right-lower",ELBOW),("right-hand",WRIST)):
        if tuple(by_id[name]["pivot"])!=pivot: raise ValueError("explorer joint registration changed")
    eyes={name:f"eyes-{file}.png" for name,file in
          (("neutral","neutral"),("right","look-right"),("left","look-left"),("half","half"),("closed","closed"))}
    hand={name:f"hand-{name}.png" for name in ("relaxed","half","open")}
    mouths={s:f"mouth-{s}.png" for s in "ABCDEFGHX"}
    paths=set(eyes.values())|set(hand.values())|set(mouths.values())
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
        if "cels" in layer:paths.update(x["asset"] for x in layer["cels"])
    for name in paths:
        src=local_file(source.parent,name);dst=out/name
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    frames,grid=speech(out)
    base["canvas"].update(fps=FPS,duration=frames/FPS)
    base["audio"]="dialogue.wav"
    mouth=by_id["mouth-art"];mouth.pop("asset")
    mouth["mouths"]=mouths;mouth["cues"]="dialogue-cues.json"
    speech_text=out/"dialogue.txt";speech_text.write_text(" ".join(t for _,t in LINES))
    lipsync(out/"dialogue.wav",out/"dialogue-cues.json",rhubarb,speech_text,"phonetic")
    upper,lower=chest_angles()

    def marker(phrase,edge,offset=0):
        return {"phrase":phrase,"edge":edge,"offset_frames":offset}
    def knot(at,value,velocity=0):
        return {**({"frame":at} if isinstance(at,int) else {"anchor":at}),
                "value":value,"velocity":velocity}
    def curve(name,channel,limits,max_speed,rows):
        return {"layer":name,"channel":channel,"limits":limits,"max_speed":max_speed,
                "knots":[knot(*row) for row in rows]}
    pre=marker("offer","start",-7); start=marker("offer","start")
    peak=marker("offer","mid"); released=marker("offer","end",3)
    turn=marker("resolve","start",3); finish=marker("resolve","end",2)
    curves=[
        curve("right-upper","rotation",[-60,12],180,[(0,0),(pre,6),(start,-12,-75),
              (peak,-46),(released,-38),(turn,-24,45),(finish,upper),(frames,upper)]),
        curve("right-lower","rotation",[-70,85],220,[(0,0),(pre,7),(start,-15,-100),
              (peak,-60),(released,-45),(turn,-12,110),(finish,lower),(frames,lower)]),
        curve("right-hand","rotation",[-15,15],180,[(0,0),(pre,-3),(peak,9),
              (released,-5),(turn,1),(finish,-12),(frames,-12)]),
        curve("head","rotation",[-8,7],45,[(0,0),(pre,-2),(peak,-5),(released,1),
              (turn,3),(finish,-1),(frames,0)]),
        curve("torso","rotation",[-4,4],25,[(0,0),(pre,1),(peak,-2),(released,-1),
              (turn,1),(finish,2),(frames,0)]),
        curve("brows-art","y",[-9,3],50,[(0,0),(pre,-3),(peak,-7),(released,-1),
              (turn,-5),(finish,-2),(frames,0)]),
    ]
    # Cues are in phrase-relative chronological order; gaze precedes the
    # arm movement and a half-drawing bridges closed/open fingers.
    def event(at,updates):
        return {**({"frame":at} if isinstance(at,int) else {"anchor":at}),
                "cels":{layer:{"state":state} for layer,state in updates.items()}}
    cues=[
        event(0,{"eyes-art":"neutral","hand-art":"relaxed"}),
        event(marker("offer","start",-9),{"eyes-art":"right"}),
        event(marker("offer","start",-2),{"hand-art":"half"}),
        event(marker("offer","start",2),{"hand-art":"open"}),
        event(marker("offer","mid"),{"eyes-art":"neutral"}),
        event(marker("offer","end",2),{"eyes-art":"half"}),
        event(marker("offer","end",3),{"eyes-art":"closed"}),
        event(marker("offer","end",4),{"eyes-art":"half"}),
        event(marker("offer","end",6),{"eyes-art":"neutral"}),
        event(marker("resolve","start",-4),{"eyes-art":"left"}),
        event(marker("resolve","start",4),{"hand-art":"half"}),
        event(marker("resolve","mid"),{"eyes-art":"neutral","hand-art":"relaxed"}),
        event(marker("resolve","end",4),{"eyes-art":"half"}),
        event(marker("resolve","end",5),{"eyes-art":"closed"}),
        event(marker("resolve","end",6),{"eyes-art":"half"}),
        event(marker("resolve","end",8),{"eyes-art":"neutral"}),
    ]
    recipe={"version":1,"performance":{"dialogue":grid,
                                        "states":{"eyes-art":eyes,"hand-art":hand},"cues":cues},
            "inbetweens":curves}
    src=out/"dialogue-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"dialogue-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"dialogue-scene.json")
    source_scene=Scene(src);result=Scene(compiled)
    resolved=dialogue_grid(grid,FPS,frames)
    hold_start=anchor_frame(finish,resolved,FPS,frames)
    errors=[];gaps=[];contacts=[]
    for f in range(frames+1):
        world=result.world_matrices(f/FPS)[0]
        shoulder=point(world["right-upper"],*SHOULDER)
        elbow=point(world["right-lower"],*ELBOW)
        wrist=point(world["right-hand"],*WRIST)
        errors.extend((abs(math.dist(shoulder,elbow)-math.dist(SHOULDER,ELBOW)),
                       abs(math.dist(elbow,wrist)-math.dist(ELBOW,WRIST))))
        gaps.extend((math.dist(elbow,point(world["right-upper"],*ELBOW)),
                     math.dist(wrist,point(world["right-lower"],*WRIST))))
        if f>=hold_start:
            contacts.append(math.dist(point(inv_affine(world["torso"]),*wrist),CHEST))
    report={"frames":frames,"recognized_cues":len(result.ids["mouth-art"]["cues"].cues),
            "mouth_selections_preserved":all(source_scene.ids["mouth-art"]["cues"].at(f/FPS)==
                result.ids["mouth-art"]["cues"].at(f/FPS) for f in range(frames)),
            "maximum_joint_gap_px":max(gaps),"maximum_segment_length_error_px":max(errors),
            "joint_checks":len(gaps),"chest_hold_start_frame":hold_start,
            "chest_hold_samples":len(contacts),"max_chest_relative_wrist_drift_px":max(contacts),
            "phrase_anchor_frames":{p["id"]:{edge:anchor_frame({"phrase":p["id"],"edge":edge},
                  resolved,FPS,frames) for edge in ("start","mid","end")} for p in grid["phrases"]}}
    (out/"dialogue-contact-report.json").write_text(json.dumps(report,indent=2))
    return compiled


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("out");p.add_argument("--rhubarb",required=True)
    a=p.parse_args();print(make(a.source,a.out,a.rhubarb))
