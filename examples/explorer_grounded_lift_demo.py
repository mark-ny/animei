"""Original full-body explorer makes a grounded step, bends and lifts a lantern."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil

from anime_engine.acting import compile_file
from anime_engine.core import Scene, local_file
from anime_engine.rig import point

FPS=12
FRAMES=66
SOLE={"left":(310,1666),"right":(550,1666)}
HAND=(680,1144)
HANDLE=(800,1240)

def make(source,out,shadow_source=None):
    source=Path(source).resolve()
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    base=copy.deepcopy(json.loads(source.read_text()))
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    base.pop("camera",None)
    by_id={l["id"]:l for l in base["layers"]}
    if shadow_source is not None:
        shadow_source=Path(shadow_source).resolve()
    has_shadow=shadow_source is not None or "ground-shadow" in by_id
    if has_shadow:
        # The authored clean-stage fixture can supply an unregistered shadow
        # image. Normalize the shot-local registration to the same neutral
        # transform and ordering as the explicit clean-stage overlay.
        if "ground-shadow" in by_id:
            shadow=by_id["ground-shadow"]
            base["layers"].remove(shadow)
        else:
            shadow={"id":"ground-shadow","asset":"ground-shadow.png","z":-11}
        shadow.update(pivot=[420,1664],transform={"x":420,"y":1664})
        base["layers"].append(shadow)

    def curve(layer,channel,limits,speed,rows):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}
    def r(layer,rows,limits=(-90,90),speed=160):
        return curve(layer,"rotation",list(limits),speed,rows)
    curves=[
        curve("pelvis","x",[400,540],220,[(0,420),(6,410),(18,495),(28,530),(40,530),(53,510),(66,500)]),
        curve("pelvis","y",[1115,1225],250,[(0,1120),(6,1150),(18,1170),(28,1215),(40,1180),(53,1155),(66,1145)]),
        r("torso",[(0,0),(6,-4),(18,8),(28,15),(40,12),(53,4),(66,0)],(-6,20),60),
        r("head",[(0,0),(6,7),(18,4),(28,8),(40,3),(53,-7),(66,0)],(-10,12),75),
        r("right-upper",[(0,0),(6,4),(18,-13),(22,-24),(28,-30),(66,-30)]),
        r("right-lower",[(0,0),(6,4),(18,15),(22,37),(28,55),(66,55)]),
        r("right-hand",[(0,0),(6,0),(18,-7),(22,-15),(28,-29),(66,-29)]),
        r("left-upper",[(0,0),(6,3),(18,15),(28,30),(40,20),(53,10),(66,0)]),
        r("left-lower",[(0,0),(6,-3),(18,-20),(28,-28),(40,-18),(53,-8),(66,0)]),
        r("left-hand",[(0,0),(18,-7),(28,10),(53,0),(66,0)]),
        curve("lantern-control","x",[720,810],180,[(0,800),(29,800),(40,777),(53,754),(66,730)]),
        curve("lantern-control","y",[1100,1300],320,[(0,1298),(29,1298),(40,1234),(53,1164),(66,1174)]),
        r("lantern-control",[(0,0),(29,0),(40,5),(53,10),(66,10)],(-12,12),65),
    ]
    if has_shadow:
        curves += [curve("ground-shadow","x",[410,580],240,
                         [(0,420),(6,420),(18,515),(28,515),(53,515),(61,575),(66,575)]),
                   curve("ground-shadow","scale",[.9,1.4],1.2,
                         [(0,1),(6,1),(18,1.38),(28,1.38),(53,1.38),(61,1),(66,1)])]
    # Source contract: registered current character cels, used only when present.
    state={}
    for layer, candidates in (
        ("eyes-art",{"neutral":"eyes-neutral.png","right":"eyes-look-right.png","half":"eyes-half.png","closed":"eyes-closed.png"}),
        ("brows-art",{"neutral":"brows-neutral.png","curious":"brows-curious.png","raised":"brows-raised.png"}),
        ("mouth-art",{"rest":by_id.get("mouth-art",{}).get("asset","mouth-X.png"),"gasp":"mouth-D.png"}),
        ("hand-art",{"free":by_id.get("hand-art",{}).get("asset","hand-relaxed.png"),"grip":"hand-grip.png"}),
    ):
        if layer in by_id:
            state[layer]={k:v for k,v in candidates.items() if (source.parent/v).is_file()}
    def event(frame, **kw):
        result={}
        for k,v in kw.items():
            layer=k.replace("_","-")
            if layer in state and v in state[layer]: result[layer]={"state":v}
        return {"frame":frame,"cels":result}
    cues=[event(0,eyes_art="neutral",brows_art="neutral",mouth_art="rest",hand_art="free"),
          event(3,eyes_art="right",brows_art="curious"),
          event(26,hand_art="grip"),
          event(35,brows_art="raised",mouth_art="gasp"),
          event(46,eyes_art="neutral",mouth_art="rest"),
          event(54,eyes_art="half"),event(55,eyes_art="closed"),
          event(56,eyes_art="half"),event(57,eyes_art="right",brows_art="curious")]
    cues=[c for c in cues if c["cels"]]
    # Avoid duplicated or unused native assets.
    used={p for v in state.values() for p in v.values()}
    for layer in base["layers"]:
        if "asset" in layer:used.add(layer["asset"])
        for c in layer.get("cels",[]):used.add(c["asset"])
    for name in used:
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        folder=shadow_source if shadow_source is not None and name in {"stage-far.png","ground-shadow.png"} else source.parent
        shutil.copy2(local_file(folder,name),dest)
    limits={"upper":[-85,85],"lower":[-105,105],"hand":[-85,85]}
    recipe={"version":1,"inbetweens":curves,"grounded_gait":{
        "feet":{side:{"thigh":f"{side}-thigh","shin":f"{side}-shin","foot":f"{side}-foot",
            "sole":list(SOLE[side]),"point":list(SOLE[side]),"bend":bend,
            "joint_limits":limits} for side,bend in (("left",-1),("right",1))},
        "steps":[{"foot":"right","start_frame":6,"end_frame":18,
                   "point":[720,1666],"lift":38,"pitch":8},
                 {"foot":"left","start_frame":53,"end_frame":61,
                   "point":[430,1666],"lift":26,"pitch":-5}]},
        "fk_grips":[{"upper":"right-upper","lower":"right-lower","hand":"right-hand",
                      "follow":{"layer":"lantern-control","point":list(HANDLE)},"hand_point":list(HAND),
                      "orientation_offset":10,"bend":1,"start_frame":20,"end_frame":FRAMES,
                      "fade_in_frames":8,"fade_out_frames":0,"joint_limits":limits}]}
    if state and cues: recipe["performance"]={"states":state,"cues":cues}
    src=out/"lift-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"lift-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"lift-scene.json")
    scene=Scene(compiled);gaps={"left":[],"right":[],"grip":[]};angles=[];landmarks=[]
    for f in range(FRAMES+1):
        w=scene.world_matrices(f/FPS)[0]
        for side in ("left","right"):
            foot=w[f"{side}-foot"];anchor=w[f"grounded-sole-{side}"]
            gaps[side].append(math.dist(point(foot,*SOLE[side]),point(anchor,0,0)))
            angles.append(abs(math.remainder(math.degrees(math.atan2(foot[1],foot[0])-math.atan2(anchor[1],anchor[0])),360)))
        if f>=28:
            gaps["grip"].append(math.dist(point(w["right-hand"],*HAND),point(w["lantern-control"],*HANDLE)))
        landmarks.append({"frame":f,"left":point(w["left-foot"],*SOLE["left"]),
                          "right":point(w["right-foot"],*SOLE["right"]),
                          "handle":point(w["lantern-control"],*HANDLE)})
    report={"frames":FRAMES,"max_sole_drift_px":{k:max(v) for k,v in gaps.items()},
            "max_sole_angle_error_deg":max(angles),"landmarks":landmarks}
    (out/"lift-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("out")
    p.add_argument("--shadow-source",help="separate registered clean stage and shadow PNGs")
    a=p.parse_args();print(make(a.source,a.out,a.shadow_source))
