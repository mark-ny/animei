"""Artist-directed wave, chest-contact hold and settle on the original explorer rig."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.rig import point,inv_affine

FPS=24
FRAMES=120
SHOULDER=(390,282)
ELBOW=(429,365)
WRIST=(435,450)
CHEST=(345,385)


def chest_angles():
    """Author a specific FK chest wrist pose, not a runtime IK solve."""
    a=math.dist(SHOULDER,ELBOW);b=math.dist(ELBOW,WRIST)
    origin=math.atan2(ELBOW[1]-SHOULDER[1],ELBOW[0]-SHOULDER[0])
    second=math.atan2(WRIST[1]-ELBOW[1],WRIST[0]-ELBOW[0])
    d=math.dist(SHOULDER,CHEST)
    angle=math.atan2(CHEST[1]-SHOULDER[1],CHEST[0]-SHOULDER[0])
    delta=math.acos((d*d-a*a-b*b)/(2*a*b))
    upper=angle-math.atan2(b*math.sin(delta),a+b*math.cos(delta))
    return math.degrees(upper-origin),math.degrees(delta-(second-origin))


def make(source,out,eyes=None,hand=None):
    source=Path(source).resolve();out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    scene=json.loads(source.read_text())
    base=copy.deepcopy(scene)
    base["canvas"]["fps"]=FPS;base["canvas"]["duration"]=FRAMES/FPS
    # A new local project copy; never modify the art worker's source or its
    # editable drawing files. Only registered scene assets are copied.
    paths=set()
    for layer in base["layers"]:
        if "asset" in layer: paths.add(layer["asset"])
        if "cels" in layer: paths.update(x["asset"] for x in layer["cels"])
        if "mouths" in layer: paths.update(layer["mouths"].values()); paths.add(layer["cues"])
    if base.get("audio"):paths.add(base["audio"])
    for group in (eyes,hand):
        if group: paths.update(group.values())
    for name in paths:
        p=local_file(source.parent,name);dest=out/name
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    by_id={l["id"]:l for l in base["layers"]}
    if any(tuple(by_id[n]["pivot"])!=p for n,p in
           (("right-upper",SHOULDER),("right-lower",ELBOW),("right-hand",WRIST))):
        raise ValueError("explorer rig requires exact registered shoulder/elbow/wrist pivots")

    upper,lower=chest_angles()
    def curve(name,channel,rows,limits,speed):
        return {"layer":name,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":row[0],"value":row[1],
                          **({"velocity":row[2]} if len(row)>2 else {})} for row in rows]}
    curves=[
        curve("right-upper","rotation",[(0,0),(10,7),(20,-25,-90),(32,-58),
              (58,-58),(70,-28,65),(88,upper),(120,upper)],[-65,10],170),
        curve("right-lower","rotation",[(0,0),(10,8),(20,-36,-125),(32,-78),
              (58,-78),(70,-20,145),(88,lower),(120,lower)],[-85,85],220),
        curve("right-hand","rotation",[(0,0),(10,-4),(32,-8),(39,12),(46,-13),
              (53,11),(58,0),(72,-4),(88,-12),(120,-12)],[-16,15],200),
        curve("head","rotation",[(0,0),(10,-3),(32,-5),(58,-2),(76,2),
              (90,4),(104,1),(120,0)],[-7,6],30),
        curve("torso","rotation",[(0,0),(10,1),(32,-2),(58,-1),(88,0),
              (100,2),(120,0)],[-3,3],15),
    ]
    # Eyebrows are full-canvas registered artwork attached to the head:
    # small translations supply an independent anticipation/relaxation.
    if "brows-art" in by_id:
        curves.append(curve("brows-art","y",[(0,0),(10,-4),(32,-7),(58,-3),
              (76,1),(90,-2),(120,0)],[-8,2],30))
    recipe={"version":1,"inbetweens":curves}
    states={};cues=[]
    def event(frame,layer,state):
        if cues and cues[-1]["frame"]==frame:
            cues[-1]["cels"][layer]={"state":state}
        else:
            cues.append({"frame":frame,"cels":{layer:{"state":state}}})
    events=[]
    if eyes:
        states["eyes-art"]=eyes
        for frame,state in [(0,"neutral"),(5,"right"),(33,"neutral"),(61,"half"),
                            (62,"closed"),(64,"half"),(66,"neutral"),(78,"left"),(91,"neutral")]:
            if state in eyes: events.append((frame,"eyes-art",state))
    if hand:
        states["hand-art"]=hand
        for frame,state in [(0,"relaxed"),(16,"half"),(19,"open"),(76,"half"),(80,"relaxed")]:
            if state in hand: events.append((frame,"hand-art",state))
    for f,l,s in sorted(events):event(f,l,s)
    if states: recipe["performance"]={"states":states,"cues":cues}
    src=out/"explorer-acting-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"explorer-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"explorer-acting-scene.json")
    # Verify authored hold geometry directly through the solved world
    # matrices, independent of drawing assets.
    result=Scene(compiled)
    drift=[]
    for frame in range(88,121):
        world=result.world_matrices(frame/FPS)[0]
        wrist=point(world["right-hand"],*WRIST)
        torso_local=point(inv_affine(world["torso"]),*wrist)
        drift.append(math.dist(torso_local,CHEST))
    report={"contact":"artist-authored FK wrist held at chest-relative landmark",
            "hold_frames_including_end":len(drift),"max_wrist_drift_px":max(drift),
            "wrist_target":CHEST,"shoulder_angle":upper,"elbow_angle":lower}
    (out/"explorer-contact-report.json").write_text(json.dumps(report,indent=2))
    return compiled


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("out")
    p.add_argument("--eyes",help="JSON state mapping for registered eye artwork")
    p.add_argument("--hand",help="JSON state mapping for registered hand artwork")
    a=p.parse_args()
    print(make(a.source,a.out,json.loads(a.eyes) if a.eyes else None,json.loads(a.hand) if a.hand else None))
