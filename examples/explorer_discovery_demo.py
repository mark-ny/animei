"""Original silent explorer discovers a luminous compass in a cinematic stage."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,matrix
from anime_engine.rig import point
from explorer_acting_demo import SHOULDER, ELBOW, WRIST

FPS=24
FRAMES=120
TOUCH=(509,397)
TIP=(438,493)  # solid outline near the registered half-hand fingertip
HAND_ANGLE=-102


def finger_pose():
    # Solve an authored geometric FK pose for the actual hand drawing.
    angle=math.radians(HAND_ANGLE);c,s=math.cos(angle),math.sin(angle)
    x,y=TIP[0]-WRIST[0],TIP[1]-WRIST[1]
    wrist=(TOUCH[0]-(c*x-s*y),TOUCH[1]-(s*x+c*y))
    a,b=math.dist(SHOULDER,ELBOW),math.dist(ELBOW,WRIST)
    origin=math.atan2(ELBOW[1]-SHOULDER[1],ELBOW[0]-SHOULDER[0])
    second=math.atan2(WRIST[1]-ELBOW[1],WRIST[0]-ELBOW[0])
    d=math.dist(SHOULDER,wrist)
    theta=math.atan2(wrist[1]-SHOULDER[1],wrist[0]-SHOULDER[0])
    delta=-math.acos((d*d-a*a-b*b)/(2*a*b))
    upper=math.degrees(theta-math.atan2(b*math.sin(delta),a+b*math.cos(delta))-origin)
    lower=math.degrees(delta-(second-origin))
    return upper,lower,HAND_ANGLE-upper-lower


def make(source,out):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=copy.deepcopy(json.loads(source.read_text()))
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    # Brand-new shot framing; the shared artwork/rest scene remains intact.
    base.pop("camera",None)
    by_id={l["id"]:l for l in base["layers"]}
    for name,pivot in (("right-upper",SHOULDER),("right-lower",ELBOW),("right-hand",WRIST)):
        if tuple(by_id[name]["pivot"])!=pivot: raise ValueError("explorer joint registration changed")
    if "mesh" not in by_id["sleeve-art"]: raise ValueError("expected continuous skinned sleeve")
    states={
        "eyes-art":{n:f"eyes-{f}.png" for n,f in (("neutral","neutral"),("right","look-right"),
                    ("left","look-left"),("half","half"),("closed","closed"))},
        "brows-art":{n:f"brows-{n}.png" for n in ("neutral","curious","raised")},
        "hand-art":{n:f"hand-{n}.png" for n in ("relaxed","half","open")},
    }
    paths={p for group in states.values() for p in group.values()}
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
        if "cels" in layer:paths.update(x["asset"] for x in layer["cels"])
        if "mouths" in layer:paths.update(layer["mouths"].values());paths.add(layer["cues"])
    if base.get("audio"):paths.add(base["audio"])
    for name in paths:
        p=local_file(source.parent,name);dest=out/name
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    upper,lower,hand=finger_pose()
    def curve(name,channel,limits,speed,rows):
        return {"layer":name,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":r[0],"value":r[1],"velocity":r[2] if len(r)>2 else 0}
                         for r in rows]}
    curves=[
        curve("right-upper","rotation",[-10,32],85,[(0,0),(10,-3),(22,-6),(38,14,30),
              (54,upper),(82,upper),(98,12,-25),(112,0),(120,0)]),
        curve("right-lower","rotation",[-105,10],180,[(0,0),(10,5),(22,-20,-85),(38,-60,-60),
              (54,lower),(82,lower),(98,-45,85),(112,0),(120,0)]),
        curve("right-hand","rotation",[-50,10],100,[(0,0),(10,3),(22,-5),(38,-20,-30),
              (54,hand),(82,hand),(98,-14,30),(112,0),(120,0)]),
        curve("head","rotation",[-4,8],45,[(0,0),(10,2),(24,5),(54,5),
              (65,-2),(82,2),(105,0),(120,1)]),
        curve("torso","rotation",[-3,4],20,[(0,0),(12,1.5),(24,3),(54,0),(82,0),
              (98,-1),(120,0)]),
        curve("prop-glow","opacity",[0,1],4,[(0,.12),(54,.12),(64,.92),
              (77,.7),(90,.84),(120,.72)]),
        curve("depth-far","x",[-8,8],12,[(0,0),(54,3),(86,6),(120,4)]),
        curve("depth-mid","x",[-6,6],12,[(0,0),(54,-1),(86,-3),(120,-2)]),
    ]
    # Ensure depth controls actually start at their identity values; the
    # authored art contract deliberately specifies independent controls.
    for name in ("depth-far","depth-mid"):
        if by_id[name].get("transform",{}).get("x",0)!=0:
            raise ValueError("expected identity depth control")
    def event(frame,states):
        return {"frame":frame,"cels":{name:{"state":state} for name,state in states.items()}}
    cues=[event(0,{"eyes-art":"neutral","brows-art":"neutral","hand-art":"relaxed"}),
          event(7,{"eyes-art":"right","brows-art":"curious"}),
          event(25,{"hand-art":"half"}),
          event(59,{"brows-art":"raised"}),
          event(67,{"eyes-art":"left"}),
          event(76,{"eyes-art":"right"}),
          event(87,{"eyes-art":"half"}),
          event(88,{"eyes-art":"closed"}),
          event(90,{"eyes-art":"half"}),
          event(92,{"eyes-art":"neutral","brows-art":"curious"}),
          event(100,{"hand-art":"relaxed"}),
          event(112,{"brows-art":"neutral"})]
    framing={"keep_canvas_covered":True,"knots":[
        {"frame":0,"focus":[320,300],"screen":[310,353],"scale":1.22},
        {"frame":30,"focus":[390,325],"screen":[398,380],"scale":1.24},
        {"frame":54,"focus":[500,380],"screen":[540,452],"scale":1.29},
        {"frame":78,"focus":[520,365],"screen":[567,454],"scale":1.32},
        {"frame":120,"focus":[420,320],"screen":[440,391],"scale":1.30}]}
    recipe={"version":1,"inbetweens":curves,"performance":{"states":states,"cues":cues},
            "camera_framing":framing}
    src=out/"discovery-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"discovery-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"discovery-scene.json")
    scene=Scene(compiled);gaps=[];lengths=[];contact=[]
    for f in range(FRAMES+1):
        world=scene.world_matrices(f/FPS)[0]
        shoulder=point(world["right-upper"],*SHOULDER)
        elbow=point(world["right-lower"],*ELBOW)
        wrist=point(world["right-hand"],*WRIST)
        gaps.extend((math.dist(elbow,point(world["right-upper"],*ELBOW)),
                     math.dist(wrist,point(world["right-lower"],*WRIST))))
        lengths.extend((abs(math.dist(shoulder,elbow)-math.dist(SHOULDER,ELBOW)),
                        abs(math.dist(elbow,wrist)-math.dist(ELBOW,WRIST))))
        if 54<=f<=82:contact.append(math.dist(point(world["right-hand"],*TIP),TOUCH))
    camera_errors=[]
    for row in framing["knots"]:
        tr=scene.camera.evaluate(row["frame"]/FPS)
        tr["x"]+=scene.width/2;tr["y"]+=scene.height/2
        camera_errors.append(math.dist(point(matrix(tr,(scene.width/2,scene.height/2)),*row["focus"]),row["screen"]))
    report={"contact_point":TOUCH,"contact_samples":len(contact),"max_tip_contact_drift_px":max(contact),
            "joint_checks":len(gaps),"max_joint_gap_px":max(gaps),"max_segment_length_error_px":max(lengths),
            "camera_knot_checks":len(camera_errors),"max_camera_composition_error_px":max(camera_errors),
            "shoulder_contact_angle":upper,"elbow_contact_angle":lower,"wrist_contact_angle":hand}
    (out/"discovery-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
