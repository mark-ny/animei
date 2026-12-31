"""Original courier's spoken decision after retrieval; synthetic local voice diagnostic."""
import argparse
import array
import bisect
import copy
import gc
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from anime_engine.acting import compile_file
from anime_engine.core import Scene, local_file
from anime_engine.dialogue import anchor_frame, dialogue_grid
from anime_engine.lip_bake import bake_file, quantize
from anime_engine.lip_review import baseline_hash, review_shapes
from anime_engine.recognizer import lipsync
from anime_engine.rig import point

FPS=24
RATE=48000
LINES=(("signal","That is the signal."),("resolve","We can move."))
RHUBARB_HASH="d9aefa0627f843cd306333cc761368c4750ceddfa43236f0e607fa074249390c"
RIG={"torso":(540,1520),"head":(540,950),"right-upper":(710,1080),
    "right-lower":(830,1270),"right-hand":(700,1430),
    "left-upper":(350,1080),"left-lower":(250,1280),"left-hand":(370,1450)}
GRIP=(625,1350)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def speech(out):
    """Two actually measured local synthetic phrases separated by exact PCM zeros."""
    pcm=array.array("h",[0]*int(.75*RATE)); phrases=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for name,line in LINES:
            txt=Path(tmp)/f"{name}.txt"; txt.write_text(line)
            wav=Path(tmp)/f"{name}.wav"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                f"flite=textfile={txt}:voice=slt","-ar",str(RATE),"-ac","1",
                "-c:a","pcm_s16le",str(wav)],check=True,timeout=30)
            with wave.open(str(wav),"rb") as src:
                data=array.array("h",src.readframes(src.getnframes()))
            stride=RATE//100
            active=[i for i in range(0,len(data),stride)
                    if max(map(abs,data[i:i+stride]),default=0)>160]
            if not active: raise RuntimeError("local speech synthesis produced no active PCM")
            a=max(0,active[0]-2*stride); b=min(len(data),active[-1]+3*stride)
            start=len(pcm); pcm.extend(data[a:b])
            phrases.append({"id":name,"start_sample":start,"end_sample":len(pcm)})
            pcm.extend([0]*int(.75*RATE))
    frames=max(120,math.ceil(len(pcm)*FPS/RATE))
    pcm.extend([0]*(frames*RATE//FPS-len(pcm)))
    with wave.open(str(out/"dialogue.wav"),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(RATE);f.writeframes(pcm.tobytes())
    return frames,{"sample_rate":RATE,"samples":len(pcm),"audio_sha256":digest(out/"dialogue.wav"),"phrases":phrases}


def rest_review(shapes,pcm,grid):
    """Only correct full-frame intervals within known inserted zero PCM."""
    silence=[];prev=0
    for phrase in grid["phrases"]:
        if phrase["start_sample"]>prev:silence.append((prev,phrase["start_sample"]))
        prev=phrase["end_sample"]
    silence.append((prev,grid["samples"]))
    if len(pcm)!=grid["samples"] or any(any(pcm[a:b]) for a,b in silence):
        raise ValueError("declared inserted silence is not exact zero PCM")
    exact_silent=[f for f in range(len(shapes)) if any(f*RATE>=a*FPS and (f+1)*RATE<=b*FPS for a,b in silence)]
    correction=[]
    for f in exact_silent:
        if shapes[f]=="X":continue
        if correction and correction[-1]["end_frame"]==f:correction[-1]["end_frame"]=f+1
        else:correction.append({"start_frame":f,"end_frame":f+1,"shape":"X"})
    return silence,exact_silent,correction


def recognize(out,rhubarb):
    binary=Path(rhubarb).resolve()
    if digest(binary)!=RHUBARB_HASH:raise ValueError("expected pinned official Rhubarb 1.14.0")
    frames,grid=speech(out)
    (out/"dialogue.txt").write_text(" ".join(line for _,line in LINES))
    lipsync(out/"dialogue.wav",out/"dialogue-cues.json",str(binary),out/"dialogue.txt","phonetic")
    cues=json.loads((out/"dialogue-cues.json").read_text())
    shapes,report=quantize(cues,FPS,frames)
    with wave.open(str(out/"dialogue.wav"),"rb") as f:
        pcm=array.array("h",f.readframes(f.getnframes()))
    silence,exact_silent,correction=rest_review(shapes,pcm,grid)
    review={"version":1,"fps":FPS,"frames":frames,"baseline_sha256":baseline_hash(shapes),
            "silence":[{"start":a/RATE,"end":b/RATE} for a,b in silence],"corrections":correction}
    # Only verifiable inserted zero-PCM rest correction; no guessed phonemes.
    for filename,value in (("dialogue-grid.json",grid),("mouth-review.json",review),
        ("baseline-quantize.json",report),("audio-diagnostic.json",{
        "source":"original local FLITE synthetic speech", "recognizer":"pinned Rhubarb 1.14.0 phonetic",
        "binary_sha256":RHUBARB_HASH,"cue_count":len(cues["mouthCues"]),"exact_silent_frames":exact_silent,
        "baseline_shapes":"".join(shapes),"rest_corrections":correction,"human_phonetic_accuracy_verified":False})):
        (out/filename).write_text(json.dumps(value,indent=2))
    return frames,grid,review


def make(source,out,rhubarb):
    source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    base=json.loads(source.read_text()); ids={l["id"]:l for l in base["layers"]}
    for name,pivot in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:
            raise ValueError(f"artist pivot changed: {name}")
    frames,grid,review=recognize(out,rhubarb)
    resolved=dialogue_grid(grid,FPS,frames)
    def mark(phrase,edge,offset=0):return {"phrase":phrase,"edge":edge,"offset_frames":offset}
    def resolve(at):return at if isinstance(at,int) else anchor_frame(at,resolved,FPS,frames)
    anchors={p["id"]:{edge:resolve(mark(p["id"],edge)) for edge in ("start","mid","end")} for p in grid["phrases"]}
    cut=(anchors["signal"]["end"]+anchors["resolve"]["start"])//2
    base["canvas"].update(fps=FPS,duration=frames/FPS)
    base.pop("camera",None);base["audio"]="dialogue.wav"
    def curve(layer,channel,rows,limits,speed):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":resolve(a),"value":v,"velocity":0} for a,v in rows]}
    def rot(layer,rows,limits,speed):return curve(layer,"rotation",rows,limits,speed)
    s=mark("signal","start");m=mark("signal","mid");e=mark("signal","end")
    rs=mark("resolve","start");rm=mark("resolve","mid");re=mark("resolve","end")
    curves=[
        rot("head",[(0,2),(5,3),(s,7),(m,5),(e,4),(cut,0),(rs,-3),(rm,-2),(re,0),(frames,1)],[-6,9],85),
        rot("torso",[(0,0),(s,1.6),(m,2.1),(e,1.4),(cut,.5),(rs,-1),(rm,-1.6),(re,0),(frames,.3)],[-3,3],36),
        rot("right-upper",[(0,0),(s,3),(m,6),(e,4),(cut,2),(rs,3),(rm,5),(re,3),(frames,2)],[-2,8],75),
        curve("capsule-glow","opacity",[(0,.2),(5,.2),(s,.8),(m,.95),(e,.75),(cut,.6),(rs,.55),(rm,.65),(re,.4),(frames,.3)],[0,1],6),
    ]
    banks={}
    for pose in ("attentive","front"):
        banks[pose]={"head":f"head-{pose}.png",
            "eyes":{k:f"eyes-{pose}-{k}.png" for k in ("open","down","up","half","closed","side")},
            "brows":{k:f"brows-{pose}-{k}.png" for k in ("neutral","concern","raised","resolve")},
            "mouth":{s:f"mouth-{pose}-{s}.png" for s in "ABCDEFGHX"}}
    assets=set()
    for b in banks.values():
        assets.add(b["head"]);assets.update(b["eyes"].values());assets.update(b["brows"].values());assets.update(b["mouth"].values())
    for l in base["layers"]:
        if "asset" in l:assets.add(l["asset"])
        if "cels" in l:assets.update(r["asset"] for r in l["cels"])
    for asset in sorted(assets):
        dest=out/asset;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,asset),dest)
    def event(at,**kw):
        return {"frame":resolve(at),"cels":{part.replace("_","-"):{"state":state} for part,state in kw.items()}}
    for pose in ("attentive","front"):
        b=banks[pose];shot=copy.deepcopy(base);parts={l["id"]:l for l in shot["layers"]}
        parts["head-art"]["asset"]=b["head"]
        parts["eyes-art"]["asset"]=b["eyes"]["down" if pose=="attentive" else "open"]
        parts["brows-art"]["asset"]=b["brows"]["concern" if pose=="attentive" else "neutral"]
        mouth=parts["mouth-art"];mouth.pop("asset",None);mouth["mouths"]=b["mouth"];mouth["cues"]="dialogue-cues.json"
        if pose=="attentive":
            cues=[event(0,eyes_art="open",brows_art="neutral"),event(5,eyes_art="down",brows_art="concern"),
                  event(m,brows_art="raised"),event(e,brows_art="resolve"),
                  event(cut-2,eyes_art="half"),event(cut-1,eyes_art="closed")]
            cam=[(0,[540,960],1),(cut,[540,960],1.035),(frames,[540,960],1.035)]
        else:
            cues=[event(0,eyes_art="open",brows_art="resolve"),event(cut,eyes_art="closed"),
                  event(cut+1,eyes_art="half"),event(cut+2,eyes_art="up"),event(cut+6,eyes_art="side"),
                  event(rs,eyes_art="open",brows_art="resolve"),event(rm,brows_art="raised"),
                  event(re,brows_art="resolve"),event(resolve(re)+4,eyes_art="half"),
                  event(resolve(re)+5,eyes_art="closed"),event(resolve(re)+6,eyes_art="half"),
                  event(resolve(re)+7,eyes_art="open")]
            cam=[(0,[540,960],1.12),(cut,[540,960],1.12),(frames,[540,980],1.14)]
        recipe={"version":1,"inbetweens":curves,"performance":{"states":{"eyes-art":b["eyes"],"brows-art":b["brows"]},"cues":cues,"dialogue":grid},
                "camera_framing":{"knots":[{"frame":f,"focus":[540,960],"screen":xy,"scale":zoom} for f,xy,zoom in cam]}}
        src=out/f"{pose}-base.json";src.write_text(json.dumps(shot,indent=2))
        rp=out/f"{pose}-acting.json";rp.write_text(json.dumps(recipe,indent=2))
        raw=compile_file(src,rp,out/f"{pose}-recognized-scene.json")
        baked=out/f"{pose}-baked-audio-scene.json"
        report=bake_file(raw,"mouth-art",baked,review=review);report["output"]=baked.name
        (out/f"{pose}-lip-report.json").write_text(json.dumps(report,indent=2))
        final=json.loads(baked.read_text());final.pop("audio")
        finalpath=out/f"{pose}-scene.json";finalpath.write_text(json.dumps(final,indent=2));Scene(finalpath)
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
        "audio":"dialogue.wav","shots":[{"id":"attentive","scene":"attentive-scene.json","start":0,"end":cut},
        {"id":"front","scene":"front-scene.json","start":cut,"end":frames}]}
    pp=out/"project.json";pp.write_text(json.dumps(project,indent=2))
    baseline,_=quantize(json.loads((out/"dialogue-cues.json").read_text()),FPS,frames)
    expected,_=review_shapes(baseline,FPS,review)
    gaps=[];joints=[];mouth_checks=0
    for pose,interval in (("attentive",range(cut)),("front",range(cut,frames))):
        sc=Scene(out/f"{pose}-scene.json")
        for f in interval:
            w=sc.world_matrices(f/FPS)[0]
            layer=sc.ids["mouth-art"]
            image=layer["cels"][bisect.bisect_right(layer["times"],f/FPS)-1][1]
            if image is not sc.image(banks[pose]["mouth"][expected[f]]):
                raise ValueError(f"baked pose/mouth mismatch at frame {f}")
            mouth_checks+=1
            gaps.append(math.dist(point(w["right-hand"],*GRIP),point(w["capsule-control"],*GRIP)))
            for a,b in (("right-upper","right-lower"),("right-lower","right-hand"),("left-upper","left-lower"),("left-lower","left-hand")):
                joints.append(math.dist(point(w[a],*RIG[b]),point(w[b],*RIG[b])))
        del sc;gc.collect()
    report={"frames":frames,"cut_frame":cut,"phrase_anchor_frames":anchors,
            "mouth_frame_checks":mouth_checks,"mouth_shapes":"".join(expected),
            "grip_samples":len(gaps),"max_grip_gap_px":max(gaps),
            "joint_checks":len(joints),"max_joint_gap_px":max(joints)}
    (out/"dialogue-contact-report.json").write_text(json.dumps(report,indent=2))
    return pp


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    p.add_argument("--rhubarb",required=True);a=p.parse_args();print(make(a.source,a.out,a.rhubarb))
