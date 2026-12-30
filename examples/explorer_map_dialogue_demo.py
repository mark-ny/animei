"""Original two-phrase explorer dialogue, pose-specific mouth banks and map contact."""
import argparse,array,copy,gc,hashlib,json,math,shutil,subprocess,tempfile,wave
from pathlib import Path

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.dialogue import dialogue_grid,anchor_frame
from anime_engine.lip_bake import bake_file,quantize
from anime_engine.lip_review import baseline_hash
from anime_engine.recognizer import lipsync
from anime_engine.rig import point

FPS=24
RATE=48000
RIG={"torso":(540,1490),"head":(540,1010),"right-upper":(710,1110),
     "right-lower":(800,1290),"right-hand":(825,1470)}
TIP=(842,1564)
MARK=(530,1360)
GRIP=(365,1450)
LINES=(("mark","Look at the mark."),("move","We can move."))
RHUBARB_HASH="d9aefa0627f843cd306333cc761368c4750ceddfa43236f0e607fa074249390c"

def speech(out):
    data=array.array("h",[0]*round(.55*RATE));phrases=[]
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
            if not active:raise RuntimeError("local synthetic speech unavailable")
            begin=max(0,active[0]-2*stride);end=min(len(src),active[-1]+3*stride)
            start=len(data);data.extend(src[begin:end])
            phrases.append({"id":name,"start_sample":start,"end_sample":len(data)})
            data.extend([0]*round(.65*RATE))
    frames=max(108,math.ceil((len(data)+round(.25*RATE))*FPS/RATE))
    data.extend([0]*(frames*RATE//FPS-len(data)))
    path=out/"dialogue.wav"
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(data.tobytes())
    return frames,{"sample_rate":RATE,"samples":len(data),
        "audio_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"phrases":phrases}

def recognize(out,rhubarb):
    binary=Path(rhubarb).resolve()
    if hashlib.sha256(binary.read_bytes()).hexdigest()!=RHUBARB_HASH:
        raise ValueError("expected pinned official Rhubarb 1.14.0 executable")
    frames,grid=speech(out)
    (out/"dialogue.txt").write_text(" ".join(t for _,t in LINES))
    lipsync(out/"dialogue.wav",out/"dialogue-cues.json",str(binary),out/"dialogue.txt","phonetic")
    cue=json.loads((out/"dialogue-cues.json").read_text())
    shapes,report=quantize(cue,FPS,frames)
    # The only automatic corrections use explicitly constructed zero-PCM
    # intervals, not a guessed phonetic alignment. Inspect/report them.
    silence=[];prev=0
    for p in grid["phrases"]:
        if p["start_sample"]>prev:silence.append({"start":prev/RATE,"end":p["start_sample"]/RATE})
        prev=p["end_sample"]
    silence.append({"start":prev/RATE,"end":grid["samples"]/RATE})
    with wave.open(str(out/"dialogue.wav"),"rb") as f:
        pcm=array.array("h",f.readframes(f.getnframes()))
    for span in silence:
        if any(pcm[round(span["start"]*RATE):round(span["end"]*RATE)]):
            raise RuntimeError("declared inserted silence contains nonzero PCM")
    bad=[]
    for f in range(frames):
        a,b=f/FPS,(f+1)/FPS
        if shapes[f]!="X" and any(a>=s["start"]-1e-9 and b<=s["end"]+1e-9 for s in silence):
            bad.append(f)
    corrections=[]
    for f in bad:
        if corrections and corrections[-1]["end_frame"]==f:corrections[-1]["end_frame"]+=1
        else:corrections.append({"start_frame":f,"end_frame":f+1,"shape":"X"})
    # Explicit artist timing choice: the source says "mark", but the
    # recognizer missed its initial /m/ closure. At the observed low-band
    # transition immediately before its D opening, expose one closed-lip
    # drawing. This is not machine-verified phonetic accuracy.
    if frames==108 and grid["phrases"][0]["start_sample"]==26400 and shapes[26]=="C" and shapes[27]=="D":
        corrections.append({"start_frame":26,"end_frame":27,"shape":"A"})
        corrections.sort(key=lambda row:row["start_frame"])
        (out/"artist-mouth-note.txt").write_text(
            "Frame 26 (1.083–1.125 s): artist-selected brief closed-lip A before mark vowel; original recognizer C. Exact word/phoneme boundary is not established.\n")
    review={"version":1,"fps":FPS,"frames":frames,"baseline_sha256":baseline_hash(shapes),
            "silence":silence,"corrections":corrections}
    (out/"mouth-review.json").write_text(json.dumps(review,indent=2))
    (out/"dialogue-grid.json").write_text(json.dumps(grid,indent=2))
    (out/"baseline-quantize.json").write_text(json.dumps(report,indent=2))
    return frames,grid,review

def make(source,out,rhubarb):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    ids={l["id"]:l for l in base["layers"]}
    for name,p in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],p)>1e-7:raise ValueError(f"artist pivot changed: {name}")
    frames,grid,review=recognize(out,rhubarb)
    resolved=dialogue_grid(grid,FPS,frames)
    def mark(phrase,edge,offset=0):return {"phrase":phrase,"edge":edge,"offset_frames":offset}
    def resolve(at):return at if isinstance(at,int) else anchor_frame(at,resolved,FPS,frames)
    anchors={p["id"]:{edge:resolve(mark(p["id"],edge)) for edge in ("start","mid","end")} for p in grid["phrases"]}
    # A genuine pause separates the two drawings and camera shots.
    cut=(anchors["mark"]["end"]+anchors["move"]["start"])//2
    base["canvas"].update(fps=FPS,duration=frames/FPS);base.pop("camera",None);base["audio"]="dialogue.wav"
    def curve(layer,channel,limits,speed,rows):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{**({"frame":a} if isinstance(a,int) else {"anchor":a}),"value":v,"velocity":0} for a,v in rows]}
    def rot(layer,rows,limits,speed):return curve(layer,"rotation",limits,speed,rows)
    start=mark("mark","start");mid=mark("mark","mid");end=mark("mark","end")
    ms=mark("move","start");mm=mark("move","mid");me=mark("move","end")
    curves=[
        rot("torso",[(0,0),(start,2),(mid,3),(end,2),(cut,0),(ms,-2),(mm,-1),(me,0),(frames,0)],[-5,5],35),
        rot("head",[(0,0),(mark("mark","start",-5),3),(mid,6),(end,3),(cut,0),(ms,-2),(mm,-3),(me,0),(frames,0)],[-8,8],80),
        rot("right-upper",[(0,0),(mark("mark","start",-5),5),(start,1),(mid,2),(end,2),(cut,-9),(ms,-16),(mm,-22),(me,-12),(frames,0)],[-30,10],160),
        rot("right-lower",[(0,0),(mark("mark","start",-5),6),(start,20),(mid,75),(end,75),(cut,35),(ms,42),(mm,56),(me,28),(frames,0)],[-5,82],180),
        rot("right-hand",[(0,0),(start,5),(mid,24),(end,24),(cut,4),(ms,0),(mm,-10),(me,0),(frames,0)],[-15,35],180),
    ]
    banks={}
    for pose in ("attentive","front"):
        banks[pose]={
          "head":f"head-{pose}.png",
          "eyes":{k:f"eyes-{pose}-{v}.png" for k,v in (("neutral","neutral"),("right","look-right"),("left","look-left"),("half","half"),("closed","closed"),("wonder","wonder"))},
          "brows":{k:f"brows-{pose}-{k}.png" for k in ("neutral","raised","concerned")},
          "mouth":{s:f"mouth-{pose}-{s}.png" for s in "ABCDEFGHX"}}
    hands={s:f"hand-{s}.png" for s in ("rest","half","point","open")}
    assets=set(hands.values())
    for b in banks.values():assets.add(b["head"]);assets.update(b["eyes"].values());assets.update(b["brows"].values());assets.update(b["mouth"].values())
    for l in base["layers"]:
        if "asset" in l:assets.add(l["asset"])
    for asset in sorted(assets):
        dest=out/asset;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(local_file(source.parent,asset),dest)
    lock_start=resolve(mark("mark","start",4));full_start=resolve(mid)
    release=resolve(mark("mark","end",5))
    grip={"upper":"right-upper","lower":"right-lower","hand":"right-hand",
          "follow":{"layer":"map-control","point":list(MARK)},"hand_point":list(TIP),
          "orientation_offset":100,"bend":1,"start_frame":lock_start,"end_frame":release,
          "fade_in_frames":full_start-lock_start,"fade_out_frames":release-resolve(end),
          "joint_limits":{"upper":[-35,35],"lower":[-10,85],"hand":[-30,45]}}
    def event(at,**kw):
        return {**({"frame":at} if isinstance(at,int) else {"anchor":at}),
                "cels":{part.replace("_","-"):{"state":state} for part,state in kw.items()}}
    for pose in ("attentive","front"):
        b=banks[pose];shot=copy.deepcopy(base);parts={l["id"]:l for l in shot["layers"]}
        parts["head-art"]["asset"]=b["head"]
        parts["eyes-art"]["asset"]=b["eyes"]["neutral"]
        parts["brows-art"]["asset"]=b["brows"]["neutral"]
        parts["hand-art"]["asset"]=hands["rest"]
        mouth=parts["mouth-art"];mouth.pop("asset",None);mouth["mouths"]=b["mouth"];mouth["cues"]="dialogue-cues.json"
        if pose=="attentive":
            cues=[event(0,eyes_art="neutral",brows_art="neutral",hand_art="rest"),
                  event(mark("mark","start",-7),eyes_art="right",brows_art="concerned"),
                  event(mark("mark","start",-2),hand_art="half"),
                  event(mark("mark","start",4),hand_art="point"),
                  event(mid,brows_art="raised"),
                  event(mark("mark","end",1),eyes_art="half"),
                  event(mark("mark","end",2),eyes_art="closed"),
                  event(mark("mark","end",3),eyes_art="half"),
                  event(mark("mark","end",5),eyes_art="right",hand_art="half")]
            cam=[(0,[540,960],1),(cut,[540,960],1),(frames,[540,960],1)]
        else:
            cues=[event(0,eyes_art="neutral",brows_art="neutral",hand_art="half"),
                  event(mark("move","start",-4),eyes_art="left"),
                  event(ms,brows_art="raised",hand_art="open",eyes_art="neutral"),
                  event(mm,eyes_art="neutral"),
                  event(me,hand_art="half",brows_art="neutral"),
                  event(mark("move","end",5),eyes_art="half"),
                  event(mark("move","end",6),eyes_art="closed"),
                  event(mark("move","end",7),eyes_art="half"),
                  event(mark("move","end",8),eyes_art="neutral",hand_art="rest")]
            cam=[(0,[540,1040],1.18),(cut,[540,1040],1.18),(frames,[540,1020],1.14)]
        recipe={"version":1,"inbetweens":curves,"fk_grips":[grip],
                "performance":{"states":{"eyes-art":b["eyes"],"brows-art":b["brows"],"hand-art":hands},
                               "cues":cues,"dialogue":grid},
                "camera_framing":{"knots":[{"frame":f,"focus":[540,960],"screen":xy,"scale":zoom} for f,xy,zoom in cam]}}
        src=out/f"{pose}-base.json";src.write_text(json.dumps(shot,indent=2))
        rp=out/f"{pose}-acting.json";rp.write_text(json.dumps(recipe,indent=2))
        raw=compile_file(src,rp,out/f"{pose}-recognized-scene.json")
        baked=out/f"{pose}-baked-audio-scene.json"
        report=bake_file(raw,"mouth-art",baked,review=review)
        report["output"]=baked.name
        (out/f"{pose}-lip-report.json").write_text(json.dumps(report,indent=2))
        final=json.loads(baked.read_text());final.pop("audio")
        finalpath=out/f"{pose}-scene.json";finalpath.write_text(json.dumps(final,indent=2));Scene(finalpath)
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"audio":"dialogue.wav","shots":[
        {"id":"attentive","scene":"attentive-scene.json","start":0,"end":cut},
        {"id":"front","scene":"front-scene.json","start":cut,"end":frames}]}
    pp=out/"project.json";pp.write_text(json.dumps(project,indent=2))
    reports={};contact=[];left=[];joints=[]
    for pose,interval in (("attentive",range(cut)),("front",range(cut,frames+1))):
        s=Scene(out/f"{pose}-scene.json")
        for f in interval:
            w=s.world_matrices(f/FPS)[0]
            if full_start<=f<=resolve(end):contact.append(math.dist(point(w["right-hand"],*TIP),point(w["map-control"],*MARK)))
            left.append(math.dist(point(w["left-hand"],*GRIP),point(w["map-control"],*GRIP)))
            joints.extend((math.dist(point(w["right-upper"],*RIG["right-lower"]),point(w["right-lower"],*RIG["right-lower"])),
                           math.dist(point(w["right-lower"],*RIG["right-hand"]),point(w["right-hand"],*RIG["right-hand"]))))
        del s;gc.collect()
    report={"frames":frames,"cut_frame":cut,"phrase_anchor_frames":anchors,"point_hold_samples":len(contact),
            "max_point_gap_px":max(contact),"left_grip_samples":len(left),"max_left_grip_gap_px":max(left),
            "joint_samples":len(joints),"max_joint_gap_px":max(joints)}
    (out/"dialogue-contact-report.json").write_text(json.dumps(report,indent=2))
    return pp

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    p.add_argument("--rhubarb",required=True);a=p.parse_args();print(make(a.source,a.out,a.rhubarb))
