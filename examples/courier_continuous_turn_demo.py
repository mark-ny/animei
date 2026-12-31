"""One continuous camera shot, with independently drawn, linked turn exposures."""
import argparse
import bisect
import json
import math
from pathlib import Path
import shutil

from anime_engine.acting import compile_file
from anime_engine.core import Scene, local_file
from anime_engine.lip_bake import quantize
from anime_engine.lip_review import review_shapes
from anime_engine.rig import point
from examples.courier_signal_dialogue_demo import FPS, RATE, RIG, GRIP, digest, recognize

BASELINE_WAV_SHA="c763b38eda6194fd2321f4a0de2688cb9356adfcc6656769d4061e920040b6fc"
BASELINE_CUE_SHA="1015f8a5c335530767332b31655636c634ef823458f77dcf91ff019e57df7801"
POSES=("attentive","turn-1","turn-2","front")
PARTS=("head-art","eyes-art","brows-art","mouth-art")
FRAMES=120

# Exposure choices, not interpolation between images: head silhouette, eyes,
# brows and mouth are always selected from a single independently inked bank.
# Turn begins and completes inside the exact known zero PCM middle rest.
POSE_TIMING=((0,"attentive"),(50,"turn-1"),(53,"turn-2"),(56,"front"))
EXPRESSION_TIMING=(
    (0,"open","neutral"),(5,"down","concern"),(32,"down","raised"),
    (45,"down","resolve"),(48,"half","resolve"),(50,"half","resolve"),
    (51,"closed","resolve"),(53,"closed","resolve"),(55,"half","resolve"),
    (56,"half","resolve"),(57,"up","resolve"),(60,"side","resolve"),
    (63,"open","resolve"),(74,"open","raised"),(85,"open","resolve"),
    (89,"half","resolve"),(90,"closed","resolve"),(91,"half","resolve"),
    (92,"open","resolve"))


def at(timing,f):
    return timing[bisect.bisect_right([r[0] for r in timing],f)-1][1:]


def linked_face(shapes, silent_frames):
    """Compile all four parts atomically; reject speech on intermediate art."""
    if len(shapes)!=FRAMES or any(s not in "ABCDEFGHX" for s in shapes):
        raise ValueError("this exact authored beat requires the original 120-frame mouth grid")
    silent=set(silent_frames)
    bank={};events=[];expected=[];prev=None
    for f,shape in enumerate(shapes):
        pose,=at(POSE_TIMING,f)
        eyes,brows=at(EXPRESSION_TIMING,f)
        if pose.startswith("turn-") and (f not in silent or shape!="X"):
            raise ValueError(f"intermediate pose at frame {f} requires verified rest and X")
        state=f"{pose}-{eyes}-{brows}-{shape}"
        drawings={
            "head-art":f"head-{pose}.png",
            "eyes-art":f"eyes-{pose}-{eyes}.png",
            "brows-art":f"brows-{pose}-{brows}.png",
            "mouth-art":f"mouth-{pose}-{shape}.png"}
        bank[state]=drawings
        expected.append({"frame":f,"pose":pose,"eyes":eyes,"brows":brows,"mouth":shape,"state":state})
        if state!=prev:
            events.append({"frame":f,"sets":{"face":state}});prev=state
    if len(bank)>32:raise ValueError("linked face exceeds the bounded 32-state bank")
    return bank,events,expected


def make(source,out,rhubarb):
    source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    base=json.loads(source.read_text());ids={l["id"]:l for l in base["layers"]}
    for name,pivot in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:raise ValueError(f"artist pivot changed: {name}")
    frames,grid,review=recognize(out,rhubarb)
    if frames!=FRAMES or digest(out/"dialogue.wav")!=BASELINE_WAV_SHA or digest(out/"dialogue-cues.json")!=BASELINE_CUE_SHA:
        raise ValueError("diagnostic voice/cues differ from the prior approved source; re-author timing")
    shapes,_=quantize(json.loads((out/"dialogue-cues.json").read_text()),FPS,frames)
    shapes,lip_report=review_shapes(shapes,FPS,review)
    audio_diagnostic=json.loads((out/"audio-diagnostic.json").read_text())
    bank,events,expected=linked_face(shapes,audio_diagnostic["exact_silent_frames"])
    assets={v for d in bank.values() for v in d.values()}
    for l in base["layers"]:
        if "asset" in l:assets.add(l["asset"])
        if "cels" in l:assets.update(c["asset"] for c in l["cels"])
    for asset in sorted(assets):
        dest=out/asset;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,asset),dest)
    base["canvas"].update(fps=FPS,duration=frames/FPS)
    base.pop("camera",None);base["audio"]="dialogue.wav"
    def curve(layer,channel,rows,limits,speed):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}
    def rot(layer,rows,limits,speed):return curve(layer,"rotation",rows,limits,speed)
    curves=[
      # Small nod/pitch impression complements the separately drawn turn;
      # the turn itself is entirely new head/face drawings, not rotation.
      rot("head",[(0,2),(5,3),(18,7),(32,5),(45,4),(48,5),(56,-1),(63,-3),(74,-2),(85,0),(120,1)],[-6,9],85),
      rot("torso",[(0,0),(18,1.6),(32,2.1),(45,1.4),(49,1),(58,-.5),(63,-1),(74,-1.6),(85,0),(120,.3)],[-3,3],36),
      rot("right-upper",[(0,0),(18,3),(32,6),(45,4),(49,4.5),(58,2),(63,3),(74,5),(85,3),(120,2)],[-2,8],75),
      rot("right-hand",[(0,0),(18,-2),(32,-5),(45,-3),(49,-3),(58,0),(74,-1),(85,0),(120,0)],[-8,5],80),
      rot("left-upper",[(0,0),(18,.8),(32,1.4),(45,.7),(58,-1.4),(74,-1.8),(85,-.5),(120,0)],[-4,4],45),
      curve("capsule-glow","opacity",[(0,.2),(5,.2),(18,.8),(32,.95),(45,.75),(54,.6),(63,.55),(74,.65),(85,.4),(120,.3)],[0,1],6),
    ]
    # One continuous camera trajectory, no hold jump or editing cut during turn.
    camera=[(0,[540,960],1),(45,[540,960],1.035),(63,[540,960],1.065),(120,[540,980],1.10)]
    recipe={"version":1,"inbetweens":curves,
        "performance":{"states":{},"cel_sets":{"face":bank},"cues":events,"dialogue":grid},
        "camera_framing":{"knots":[{"frame":f,"focus":[540,960],"screen":xy,"scale":zoom} for f,xy,zoom in camera]}}
    src=out/"turn-base.json";src.write_text(json.dumps(base,indent=2))
    rp=out/"turn-acting.json";rp.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rp,out/"turn-audio-scene.json")
    data=json.loads(compiled.read_text());data.pop("audio")
    final=out/"turn-scene.json";final.write_text(json.dumps(data,indent=2))
    sc=Scene(final)
    joint_gaps=[];grip_gaps=[];exposure_checks=0
    for f,row in enumerate(expected):
        t=f/FPS
        for part,name in bank[row["state"]].items():
            layer=sc.ids[part]
            image=layer["cels"][bisect.bisect_right(layer["times"],t)-1][1]
            if image is not sc.image(name):raise ValueError(f"mixed face bank at {f}, {part}")
            exposure_checks+=1
        w=sc.world_matrices(t)[0]
        grip_gaps.append(math.dist(point(w["right-hand"],*GRIP),point(w["capsule-control"],*GRIP)))
        for a,b in (("right-upper","right-lower"),("right-lower","right-hand"),("left-upper","left-lower"),("left-lower","left-hand")):
            joint_gaps.append(math.dist(point(w[a],*RIG[b]),point(w[b],*RIG[b])))
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"audio":"dialogue.wav",
        "shots":[{"id":"continuous-turn","scene":"turn-scene.json","start":0,"end":frames}]}
    pp=out/"project.json";pp.write_text(json.dumps(project,indent=2))
    report={"frames":frames,"fps":FPS,"camera_cuts":0,"pose_timing":POSE_TIMING,"expression_timing":EXPRESSION_TIMING,
        "mouth_shapes":"".join(shapes),"wav_sha256":BASELINE_WAV_SHA,"rhubarb_cue_sha256":BASELINE_CUE_SHA,
        "linked_states":len(bank),"linked_frame_checks":exposure_checks,
        "intermediate_frames":sum(row["pose"].startswith("turn-") for row in expected),
        "exposures":expected,"grip_samples":len(grip_gaps),"max_grip_gap_px":max(grip_gaps),
        "joint_checks":len(joint_gaps),"max_joint_gap_px":max(joint_gaps),"lip_review":lip_report}
    (out/"turn-contact-report.json").write_text(json.dumps(report,indent=2))
    return pp


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    p.add_argument("--rhubarb",required=True);a=p.parse_args();print(make(a.source,a.out,a.rhubarb))
