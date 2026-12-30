"""Native-HD original explorer lifts and turns a rigidly mounted compass."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil

from PIL import Image
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,multiply,matrix
from anime_engine.rig import point,inv_affine

FPS=12  # Deliberately limited/five-second frame-authored illustration.
FRAMES=60
SHOULDER=(708,796.8)
ELBOW=(801.6,996)
WRIST=(816,1200)
COMPASS=(914,1255)
GRIP=(852,1264.8)


def make(source,out,grip=GRIP):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=copy.deepcopy(json.loads(source.read_text()))
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):
        raise ValueError("expected native 1080x1920 artwork")
    base.pop("camera",None)
    by_id={l["id"]:l for l in base["layers"]}
    for name,pivot in (("right-upper",SHOULDER),("right-lower",ELBOW),("right-hand",WRIST),
                       ("compass-control",COMPASS)):
        if math.dist(by_id[name]["pivot"],pivot)>1e-6:raise ValueError("native explorer registration changed")
    if "mesh" not in by_id["sleeve-art"]:raise ValueError("expected continuous skinned sleeve")
    # In a separate shot copy, start with the prop as an independent
    # world-space payload. All art controls are identity at neutral bind;
    # the explicit mount will follow the hand after motion is compiled.
    if by_id["compass-control"].get("parent")!="right-hand":
        raise ValueError("expected original neutral gripping registration")
    by_id["compass-control"].pop("parent")
    states={"eyes-art":{n:f"eyes-{p}.png" for n,p in
              (("neutral","neutral"),("right","look-right"),("half","half"),("closed","closed"))},
            "brows-art":{n:f"brows-{n}.png" for n in ("neutral","curious","raised")}}
    if (source.parent/"mouth-D.png").is_file() and "asset" in by_id["mouth-art"]:
        states["mouth-art"]={"rest":by_id["mouth-art"]["asset"],"gasp":"mouth-D.png"}
    if (source.parent/"hand-grip-tight.png").is_file():
        states["hand-art"]={"grip":by_id["hand-art"]["asset"],"tight":"hand-grip-tight.png"}
    paths={v for group in states.values() for v in group.values()}
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
        if "cels" in layer:paths.update(c["asset"] for c in layer["cels"])
        if "mouths" in layer:paths.update(layer["mouths"].values());paths.add(layer["cues"])
    for name in paths:
        p=local_file(source.parent,name);dest=out/name
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    def curve(name,channel,limits,speed,rows):
        return {"layer":name,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":r[0],"value":r[1],"velocity":r[2] if len(r)>2 else 0} for r in rows]}
    curves=[
        curve("right-upper","rotation",[-5,22],65,[(0,0),(6,2),(15,20),(24,15),(36,15),(48,18),(60,18)]),
        curve("right-lower","rotation",[-100,8],125,[(0,0),(6,3),(15,-42,-65),(24,-95),
              (36,-92),(48,-77),(60,-77)]),
        curve("right-hand","rotation",[-42,8],75,[(0,0),(6,3),(15,-14,-25),(24,-35),
              (33,-25),(42,-32),(60,-30)]),
        curve("head","rotation",[-7,9],35,[(0,0),(7,5),(24,4),(32,-4),(42,1),(60,0)]),
        curve("torso","rotation",[-3,3],20,[(0,0),(6,1.5),(21,0),(35,-1),(48,0),(60,0)]),
        curve("needle-control","rotation",[0,95],200,[(0,0),(24,0),(37,85),(60,85)]),
        curve("compass-glow","opacity",[0,1],4,[(0,.12),(24,.12),(33,.95),(43,.85),(60,.78)])
    ]
    def cue(frame,items):
        return {"frame":frame,"cels":{name:{"state":state} for name,state in items.items()}}
    cues=[cue(0,{"eyes-art":"neutral","brows-art":"neutral"}),cue(3,{"eyes-art":"right","brows-art":"curious"}),
          cue(27,{"brows-art":"raised"}),cue(33,{"eyes-art":"neutral"}),
          cue(39,{"eyes-art":"right"}),cue(45,{"eyes-art":"half"}),
          cue(46,{"eyes-art":"closed"}),cue(47,{"eyes-art":"half"}),
          cue(48,{"eyes-art":"neutral","brows-art":"curious"}),cue(55,{"brows-art":"neutral"})]
    if "mouth-art" in states:
        # Silent visual gasp at the needle response, then a relaxed mouth.
        for event in cues:
            if event["frame"]==27:event["cels"]["mouth-art"]={"state":"gasp"}
            if event["frame"]==39:event["cels"]["mouth-art"]={"state":"rest"}
    if "hand-art" in states:
        cues[0]["cels"]["hand-art"]={"state":"grip"}
        cues[1]["cels"]["hand-art"]={"state":"tight"}
    framing={"knots":[
        {"frame":0,"focus":[540,960],"screen":[540,960],"scale":1},
        {"frame":18,"focus":[690,1020],"screen":[676,1030],"scale":1.04},
        {"frame":30,"focus":[820,900],"screen":[800,930],"scale":1.10},
        {"frame":60,"focus":[780,1000],"screen":[765,1015],"scale":1.08}]}
    mount={"layer":"compass-control","driver":"right-hand","start_frame":0,"end_frame":FRAMES,
           "driver_point":list(grip),"payload_point":list(grip),"tolerance":.001}
    recipe={"version":1,"inbetweens":curves,"grip_mounts":[mount],"camera_framing":framing,
            "performance":{"states":states,"cues":cues}}
    src=out/"lift-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"lift-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"lift-scene.json")
    scene=Scene(compiled)
    initial=scene.world_matrices(0)[0]
    relative=multiply(inv_affine(initial["right-hand"]),initial["compass-control"])
    gaps=[];angle_errors=[];rigid_errors=[];centers=[];joints=[];lengths=[];screen_margins=[]
    for i in range(FRAMES+1):
        world=scene.world_matrices(i/FPS)[0]
        hand=world["right-hand"];prop=world["compass-control"]
        expected=multiply(hand,relative)
        rigid_errors.append(max(abs(a-b) for a,b in zip(prop,expected)))
        angle_errors.append(abs(math.atan2(prop[1],prop[0])-math.atan2(expected[1],expected[0])))
        gaps.append(math.dist(point(hand,*grip),point(prop,*grip)))
        centers.append(point(prop,*COMPASS))
        camera=scene.camera.evaluate(i/FPS)
        camera["x"]+=scene.width/2;camera["y"]+=scene.height/2
        viewed=point(multiply(matrix(camera,(scene.width/2,scene.height/2)),prop),*COMPASS)
        radius=76*camera["scale"]*math.hypot(prop[0],prop[1])
        screen_margins.append(min(viewed[0],scene.width-viewed[0],viewed[1],scene.height-viewed[1])-radius)
        shoulder=point(world["right-upper"],*SHOULDER)
        elbow=point(world["right-lower"],*ELBOW);wrist=point(hand,*WRIST)
        joints.extend((math.dist(elbow,point(world["right-upper"],*ELBOW)),
                       math.dist(wrist,point(world["right-lower"],*WRIST))))
        lengths.extend((abs(math.dist(shoulder,elbow)-math.dist(SHOULDER,ELBOW)),
                        abs(math.dist(elbow,wrist)-math.dist(ELBOW,WRIST))))
    report={"frames":FRAMES,"mount_samples":len(gaps),"max_grip_gap_px":max(gaps),
            "max_rigid_affine_error":max(rigid_errors),"max_angle_error_rad":max(angle_errors),
            "joint_checks":len(joints),"max_joint_gap_px":max(joints),"max_length_error_px":max(lengths),
            "compass_center_start":centers[0],"compass_center_highest":min(centers,key=lambda p:p[1]),
            "lift_pixels":centers[0][1]-min(p[1] for p in centers),
            "minimum_projected_compass_circle_margin_px":min(screen_margins),
            "grip_anchor_hand_alpha":Image.open(out/by_id["hand-art"]["asset"]).convert("RGBA").getpixel(tuple(round(v) for v in grip))[3],
            "grip_anchor_compass_alpha":Image.open(out/by_id["compass-ring"]["asset"]).convert("RGBA").getpixel(tuple(round(v) for v in grip))[3]}
    (out/"lift-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("out")
    p.add_argument("--grip",nargs=2,type=float,default=GRIP)
    a=p.parse_args();print(make(a.source,a.out,tuple(a.grip)))
