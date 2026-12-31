"""Revise the wide-to-portrait courier cut, preserving timeline and original speech."""
import argparse
import bisect
import copy
import json
import math
from pathlib import Path
import shutil

from PIL import Image
from anime_engine.core import Scene, local_file
from anime_engine.rig import point
from anime_engine.shot_match import compare
from anime_engine.timeline import Project
from examples.courier_signal_story_demo import copy_source, verify_mix, RETRIEVAL_SHA, DIALOGUE_SHA
from examples.courier_continuous_turn_demo import BASELINE_WAV_SHA, BASELINE_CUE_SHA
from examples.courier_signal_dialogue_demo import digest, FPS

PROJECT_SHA="84e894c9cfd636ef5b99a8387d905256cf79b2ec58530ae41054ed5855111cf2"
INSERT_SHA="a56a3e094aa1c5905bc5c66a7857d8d7a3be15e6d72e2dd4042b5ff81ee99fda"
WALL_SHA="fb608b2f6d4ad9067dd49faeb7ac956c0765f7ae756da419699a60808ae00fcb"
MIX_SHA="5e3db22349eb902dd149364e84493d2b9bdd4fac3e631e00f1cc93d278399e19"
EDIT_START=94
CUT_WIDE=103
CUT_PORTRAIT=0
WIDE_WRIST=(650.,1090.)
WIDE_GRIP=(664.,1155.)
WIDE_HANDLE=(800.,1260.)
WIDE_CENTER=(800.,1316.)
PORTRAIT_WRIST=(700.,1430.)
PORTRAIT_GRIP=(625.,1350.)
PORTRAIT_CENTER=(585.,1426.)
PORTRAIT_ROLL=-18.
PORTRAIT_ROLL_END=12
HEAD_SCALE=.315
HEAD_OFFSET=(249.9,380.75)
HEAD_FILES=tuple(f"head-{pose}.png" for pose in ("upright","anticipate","bend","inspect"))
FACE_FILES=tuple(f"face-{pose}.png" for pose in ("upright","anticipate","bend","inspect","bend-blink","inspect-blink"))


def angle(p,q):return math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))


def difference(a,b):return math.remainder(a-b,360)


def rotated(v,deg):
    a=math.radians(deg);c,s=math.cos(a),math.sin(a)
    return (c*v[0]-s*v[1],s*v[0]+c*v[1])


def roll_weight(frame):
    u=max(0.,min(1.,(frame-EDIT_START)/(CUT_WIDE-EDIT_START)))
    return u*u*(3-2*u)


def wide_landmarks(scene,f):
    w,_=scene.world_matrices(f/FPS)
    return {"wrist":point(w["right-hand"],*WIDE_WRIST),
        "grip":point(w["right-hand"],*WIDE_GRIP),
        "handle":point(w["capsule-control"],*WIDE_HANDLE),
        "center":point(w["capsule-control"],*WIDE_CENTER),
        "head_angle":math.degrees(math.atan2(w["head"][1],w["head"][0])),
        "prop_angle":math.degrees(math.atan2(w["capsule-control"][1],w["capsule-control"][0]))}


def portrait_landmarks(scene,f):
    w,_=scene.world_matrices(f/FPS)
    return {"wrist":point(w["right-hand"],*PORTRAIT_WRIST),
        "grip":point(w["right-hand"],*PORTRAIT_GRIP),
        "center":point(w["capsule-control"],*PORTRAIT_CENTER),
        "head_angle":math.degrees(math.atan2(w["head"][1],w["head"][0]))}


def revise_wide(data,source,portrait):
    """Change only late wrist/prop/head keys and inspect blink exposure."""
    d=copy.deepcopy(data);ids={l["id"]:l for l in d["layers"]}
    out=wide_landmarks(source,CUT_WIDE)
    incoming=portrait_landmarks(portrait,CUT_PORTRAIT)
    # Preserve the grip and joint, align the visible grip→capsule body axis.
    # Different hand artwork remains a genuine intentional pose/camera cut.
    roll=difference(angle(incoming["grip"],incoming["center"]),angle(out["grip"],out["center"]))
    head=difference(incoming["head_angle"],out["head_angle"])
    if abs(roll)>12 or abs(head)>6:raise ValueError("expected small authored cut correction")
    for name,correction in (("right-hand",roll),("head",head)):
        for key in ids[name]["keyframes"]:
            f=round(key["t"]*FPS)
            if f>EDIT_START:key["rotation"]+=correction*roll_weight(f)
    # Derive capsule's new independent transform from actual wide hand
    # trajectory and same grip point; no global reposition or pose relabel.
    for key in ids["capsule-control"]["keyframes"]:
        f=round(key["t"]*FPS)
        if f<=EDIT_START:continue
        w=wide_landmarks(source,f);delta=roll*roll_weight(f)
        dx,dy=rotated((w["grip"][0]-w["wrist"][0],w["grip"][1]-w["wrist"][1]),delta)
        grip=(w["wrist"][0]+dx,w["wrist"][1]+dy)
        new_angle=w["prop_angle"]+delta
        offset=rotated((WIDE_HANDLE[0]-WIDE_CENTER[0],WIDE_HANDLE[1]-WIDE_CENTER[1]),new_angle)
        key.update(x=grip[0]-offset[0],y=grip[1]-offset[1],rotation=new_angle)
    # Blink on recovery instead of cutting from closed eyes into open eyes.
    faces=ids["face-art"]["cels"]
    blink=[r for r in faces if r["asset"]=="face-inspect-blink.png"]
    if len(blink)!=1 or round(blink[0]["t"]*FPS)!=101:raise ValueError("baseline inspect blink changed")
    reopen=[r for r in faces if r["asset"]=="face-inspect.png" and round(r["t"]*FPS)==104]
    if len(reopen)!=1:raise ValueError("baseline inspect reopen changed")
    blink[0]["t"]=96/FPS;reopen[0]["t"]=99/FPS
    return d,{"roll_delta_degrees":roll,"head_delta_degrees":head,"wide_blink_old":[101,104],"wide_blink_new":[96,99]}


def revise_portrait(data):
    """Match opening downward gaze and modest wrist counter-roll before speech."""
    d=copy.deepcopy(data);ids={l["id"]:l for l in d["layers"]}
    for part,old,new in (("eyes-art","eyes-attentive-open.png","eyes-attentive-down.png"),
        ("brows-art","brows-attentive-neutral.png","brows-attentive-concern.png")):
        c=ids[part]["cels"]
        if c[0]!={"t":0,"asset":old} or c[1]!={"t":5/FPS,"asset":new}:
            raise ValueError("baseline opening face exposure changed")
        ids[part]["cels"]=[{"t":0,"asset":new}]+c[2:]
    # A modest wrist turn towards the outgoing hand direction, allowing the
    # suspended capsule to counter-rotate about the same grip pin. Both return
    # to the exact existing source pose by frame 12, before speech starts.
    hand=ids.get("right-hand");capsule=ids.get("capsule-control")
    if hand is None or capsule is None or capsule.get("parent")!="right-hand" or capsule.get("keyframes"):
        raise ValueError("expected original rigid capsule parent and unkeyed local mount")
    if tuple(capsule["pivot"])!=PORTRAIT_CENTER:raise ValueError("portrait capsule pivot changed")
    def delta(f):
        u=max(0.,min(1.,f/PORTRAIT_ROLL_END))
        return PORTRAIT_ROLL*(1-u*u*(3-2*u))
    for key in hand["keyframes"]:
        f=round(key["t"]*FPS)
        if f<PORTRAIT_ROLL_END:key["rotation"]+=delta(f)
    keys=[]
    for f in range(PORTRAIT_ROLL_END+1):
        a=-delta(f)
        x,y=rotated((PORTRAIT_GRIP[0]-PORTRAIT_CENTER[0],PORTRAIT_GRIP[1]-PORTRAIT_CENTER[1]),a)
        keys.append({"t":f/FPS,"x":PORTRAIT_GRIP[0]-x,"y":PORTRAIT_GRIP[1]-y,"rotation":a,"ease":"linear"})
    capsule["keyframes"]=keys
    return d


def chosen(layer,frame):
    c=layer["cels"];i=bisect.bisect_right([r["t"] for r in c],frame/FPS)-1
    return c[i]["asset"]


def make(previous,art,out):
    previous=Path(previous).resolve();art=Path(art).resolve();out=Path(out).resolve()
    old_project=Project(previous)
    if digest(previous)!=PROJECT_SHA:raise ValueError("expected exact v0.35 story manifest")
    expected={"retrieve/courier-scene.json":RETRIEVAL_SHA,"dialogue/turn-scene.json":DIALOGUE_SHA,
        "insert/signal-insert-scene.json":INSERT_SHA,"wall/signal-wall-scene.json":WALL_SHA}
    for name,sha in expected.items():
        if digest(previous.parent/name)!=sha:raise ValueError(f"baseline scene changed: {name}")
    out.mkdir(parents=True,exist_ok=False)
    copies={}
    for shot in old_project.shots:
        src=previous.parent/shot.scene
        p,d=copy_source(src,out/Path(shot.scene).parent);copies[shot.id]=(p,d)
    for name,sha in (("dialogue.wav",BASELINE_WAV_SHA),("dialogue-cues.json",BASELINE_CUE_SHA)):
        p=local_file(previous.parent/"dialogue",name)
        if digest(p)!=sha:raise ValueError("baseline audio/cues changed")
        shutil.copy2(p,out/"dialogue"/name)
    for name in ("dialogue-grid.json","audio-diagnostic.json"):
        shutil.copy2(local_file(previous.parent/"dialogue",name),out/"dialogue"/name)
    wide,dwide=copies["retrieve"];portrait,dportrait=copies["recognize"]
    oldwide=Scene(wide);oldportrait=Scene(portrait)
    nudged,edits=revise_wide(dwide,oldwide,oldportrait)
    newportrait=revise_portrait(dportrait)
    # All body, prop, sleeve, foot, stage and camera art retained byte-exact.
    for name in HEAD_FILES+FACE_FILES:
        replacement=local_file(art,name)
        shutil.copy2(replacement,wide.parent/name)
    wide.write_text(json.dumps(nudged,indent=2));portrait.write_text(json.dumps(newportrait,indent=2))
    shutil.copy2(previous,out/"project.json")
    proj=Project(out/"project.json");nw=Scene(wide);np=Scene(portrait)
    # Verify unchanged track transforms except authored late head, wrist and
    # independent prop descendants; all planted joints/sole controls fixed.
    changed_matrix_ids={"head","head-art","face-art","right-hand","hand-art","capsule-control","capsule-art"}
    matrix_checks=0;untouched_max=0.;grip=[];angle_error=[]
    for f in range(nw.frames+1):
        w,_=nw.world_matrices(f/FPS);o,_=oldwide.world_matrices(f/FPS)
        for name in w:
            if f<=EDIT_START or name not in changed_matrix_ids:
                e=max(abs(x-y) for x,y in zip(w[name],o[name]))
                untouched_max=max(untouched_max,e);matrix_checks+=1
                if e>1e-9:raise ValueError(f"unintended matrix change at {name} frame {f}")
        if f>=44:
            p=wide_landmarks(nw,f);grip.append(math.dist(p["grip"],p["handle"]))
            angle_error.append(abs(difference(math.degrees(math.atan2(w["right-hand"][1],w["right-hand"][0]))-p["prop_angle"],10)))
    if max(grip)>1e-7 or max(angle_error)>1e-7:raise ValueError("held capsule contact changed")
    # Every portrait face after frame 4, all mouth exposures and all geometry
    # from frame 12 stay as previously baked, including the later insert.
    portrait_gaps=[];portrait_track_checks=0;portrait_track_error=0.
    for f in range(np.frames+1):
        w,_=np.world_matrices(f/FPS);old,_=oldportrait.world_matrices(f/FPS)
        portrait_gaps.append(math.dist(point(w["right-hand"],*PORTRAIT_GRIP),point(w["capsule-control"],*PORTRAIT_GRIP)))
        for name in w:
            if f>=PORTRAIT_ROLL_END or name not in {"right-hand","hand-art","capsule-control","capsule-art","capsule-glow"}:
                e=max(abs(x-y) for x,y in zip(w[name],old[name]))
                portrait_track_checks+=1;portrait_track_error=max(portrait_track_error,e)
                if e>1e-9:raise ValueError(f"unintended portrait matrix change at {name} frame {f}")
    if max(portrait_gaps)>1e-7:raise ValueError("portrait counter-roll grip gap")
    oldp={l["id"]:l for l in dportrait["layers"]};newp={l["id"]:l for l in newportrait["layers"]}
    portrait_checks=0
    for f in range(np.frames):
        for name in ("head-art","eyes-art","brows-art","mouth-art"):
            if f>=5 or name not in ("eyes-art","brows-art"):
                if chosen(oldp[name],f)!=chosen(newp[name],f):
                    raise ValueError("unexpected portrait drawing change")
                portrait_checks+=1
    ow=wide_landmarks(oldwide,CUT_WIDE);rw=wide_landmarks(nw,CUT_WIDE);ip=portrait_landmarks(np,CUT_PORTRAIT);op=portrait_landmarks(oldportrait,CUT_PORTRAIT)
    def metrics(w,ip):
        return {"prop_axis_difference_degrees":abs(difference(angle(w["grip"],w["center"]),angle(ip["grip"],ip["center"]))),
                "wrist_to_grip_axis_difference_degrees":abs(difference(angle(w["wrist"],w["grip"]),angle(ip["wrist"],ip["grip"]))),
                "head_tilt_difference_degrees":abs(difference(w["head_angle"],ip["head_angle"]))}
    mix=verify_mix(proj,out/"dialogue"/"dialogue.wav",out/"mixed-timeline.wav")
    if digest(out/"mixed-timeline.wav")!=MIX_SHA:raise ValueError("audio mix changed in visual edit")
    # Artist supplies actual shared visible landmarks in portrait registration.
    model=json.loads(local_file(art,"courier-head-match.json").read_text())
    landmarks=model["landmarks"];anchors=[];alpha=[]
    for row in landmarks:
        p=row["portrait"];w=row["wide"]
        if math.dist(w,[HEAD_SCALE*p[0]+HEAD_OFFSET[0],HEAD_SCALE*p[1]+HEAD_OFFSET[1]])>1e-6:
            raise ValueError("head registration marker differs from art contract")
        for file,xy in ((wide.parent/"head-inspect.png",w),(portrait.parent/"head-attentive.png",p)):
            with Image.open(file) as im:
                a=im.convert("RGBA").getpixel(tuple(round(x) for x in xy))[3]
            if a<128:raise ValueError("declared head marker has no visible reference ink")
            alpha.append(a)
        anchors.append({"id":row["id"],"outgoing":{"layer":"head","point":w},
                        "incoming":{"layer":"head","point":p}})
    spec={"version":1,"outgoing":{"scene":"retrieve/courier-scene.json","frame":CUT_WIDE},
          "incoming":{"scene":"dialogue/turn-scene.json","frame":CUT_PORTRAIT},
          "anchors":anchors,"max_error_px":.01}
    path=out/"match-head.json";path.write_text(json.dumps(spec,indent=2))
    match,_=compare(path);(out/"match-head-report.json").write_text(json.dumps(match,indent=2))
    report={"frames":proj.frames,"timeline_manifest_sha256":digest(out/"project.json"),"mixed_pcm_sha256":MIX_SHA,
        "audio_mix":mix,"edits":{**edits,"portrait_wrist_delta_degrees":PORTRAIT_ROLL,"portrait_roll_end_frame":PORTRAIT_ROLL_END},"before":metrics(ow,op),"after":metrics(rw,ip),
        "unchanged_matrix_checks":matrix_checks,"unchanged_matrix_max_error":untouched_max,
        "unchanged_portrait_exposure_checks":portrait_checks,"unchanged_portrait_matrix_checks":portrait_track_checks,"unchanged_portrait_matrix_max_error":portrait_track_error,
        "portrait_grip_checks":len(portrait_gaps),"portrait_grip_max_px":max(portrait_gaps),"grip_samples":len(grip),
        "max_grip_gap_px":max(grip),"max_grip_orientation_error_deg":max(angle_error),
        "head_landmark_checks":len(anchors),"head_landmark_alpha":alpha,
        "head_match_residual_px":match["max_error_px"],"head_match_scale":match["screen_scale"],
        "note":"Head match covers direct registered re-ink only; hand/arm/prop silhouette and costume remain different authored views."}
    (out/"cut-refinement-report.json").write_text(json.dumps(report,indent=2))
    return out/"project.json"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("previous");p.add_argument("art");p.add_argument("out")
    a=p.parse_args();print(make(a.previous,a.art,a.out))
