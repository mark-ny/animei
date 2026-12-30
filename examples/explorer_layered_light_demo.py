"""Silent original portrait: a sudden map light, protective recoil and calm resolve."""
import argparse,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.rig import point

FPS=24
FRAMES=120
GRIP=(365,1450)
MARK=(530,1360)
PALM=(826,1502)
RIG={"torso":(540,1490),"head":(540,1010),"right-upper":(710,1110),
     "right-lower":(800,1290),"right-hand":(825,1470)}

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}

def face(pose,eyes,brows,mouth):
    return {"head-art":f"head-{pose}-base.png","head-shadow":f"head-shadow-{pose}.png",
            "head-highlight":f"head-highlight-{pose}.png","head-line":f"head-line-{pose}.png",
            "eyes-art":f"eyes-{pose}-{eyes}.png","brows-art":f"brows-{pose}-{brows}.png",
            "mouth-art":f"mouth-{pose}-{mouth}.png"}

def make(source,out):
    source=Path(source).resolve();out=Path(out)
    if out.exists() and any(out.iterdir()):raise ValueError("choose an empty output directory")
    out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None);base.pop("audio",None)
    ids={l["id"]:l for l in base["layers"]}
    for name,pivot in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:raise ValueError("registered artist pivot differs")
    required={"map-control","map-glow","map-mark-light","cloth-reflected","right-hand-reflected",
              "head-art","head-shadow","head-highlight","head-line","eyes-art","brows-art","mouth-art","hand-art",
              "left-upper","left-hand"}
    if not required<=ids.keys():raise ValueError(f"missing layered artist source IDs: {required-ids.keys()}")
    def r(layer,rows,limits,speed):return curve(layer,"rotation",limits,speed,rows)
    light=[(0,0),(13,0),(19,.23),(25,.08),(33,.52),(38,.58),(42,1),(48,.92),(62,.68),
           (82,.40),(99,.24),(120,.24)]
    def lighting(layer,low,high):
        return curve(layer,"opacity",[0,1],8,[(f,low+(high-low)*v) for f,v in light])
    curves=[
        r("head",[(0,0),(8,0),(20,7),(31,10),(37,7),(44,-10),(51,-12),(65,-7),(79,-3),(90,0),(108,1),(120,0)],[-14,12],125),
        r("torso",[(0,0),(14,0),(28,3),(36,3),(46,-5),(54,-5),(66,-3),(81,0),(100,0),(120,0)],[-6,5],50),
        curve("torso","y",[1476,1510],145,[(0,1490),(14,1490),(31,1506),(37,1506),(47,1481),(54,1483),(69,1487),(84,1490),(100,1493),(120,1490)]),
        r("left-upper",[(0,0),(18,0),(31,-3),(39,-3),(47,4),(60,4),(82,1),(120,0)],[-5,5],45),
        # The free hand recoils only after the light surge, then shields the
        # collar in a protective brace; release moves outward from the map.
        r("right-upper",[(0,0),(32,0),(38,6),(43,10),(51,45),(59,59),(72,55),(88,-8),(103,-3),(120,0)],[-10,62],180),
        r("right-lower",[(0,0),(32,0),(38,9),(43,14),(51,62),(59,80),(72,77),(88,48),(103,12),(120,0)],[-2,83],240),
        r("right-hand",[(0,0),(32,0),(43,-2),(54,-15),(59,-14),(72,-18),(88,-8),(103,0),(120,0)],[-22,4],120),
        lighting("map-glow",.03,.82),lighting("map-mark-light",.04,1),
        lighting("head-shadow",.95,.48),lighting("head-highlight",.30,1),
        lighting("cloth-reflected",.02,.84),lighting("right-hand-reflected",.02,.88),
    ]
    faces={
        "rest":face("attentive","neutral","neutral","X"),
        "down":face("attentive","look-down","neutral","X"),
        "suspect":face("attentive","look-down","concerned","pressed"),
        "surge":face("attentive","wonder","raised","thoughtful"),
        "flinch-half":face("attentive","half","concerned","pressed"),
        "flinch-closed":face("attentive","closed","concerned","pressed"),
        "recover":face("attentive","look-down","concerned","thoughtful"),
        "notice":face("attentive","look-down","raised","thoughtful"),
        "look-up":face("attentive","look-right","neutral","X"),
        "turn-half":face("attentive","half","neutral","X"),
        "turn-closed":face("attentive","closed","neutral","X"),
        "front-closed":face("front","closed","neutral","resolved"),
        "front-half":face("front","half","neutral","resolved"),
        "resolved":face("front","neutral","neutral","resolved"),
    }
    hands={name:f"hand-{name}.png" for name in ("rest","half","open")}
    assets={p for state in faces.values() for p in state.values()}|set(hands.values())
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    fc=[(0,"rest"),(8,"down"),(21,"suspect"),(34,"surge"),(42,"flinch-half"),
        (44,"flinch-closed"),(48,"flinch-half"),(51,"recover"),(64,"notice"),(77,"look-up"),
        (85,"turn-half"),(87,"turn-closed"),(88,"front-closed"),(90,"front-half"),(92,"resolved")]
    hc=[(0,"rest"),(38,"half"),(48,"open"),(83,"half"),(104,"rest")]
    events={}
    for f,s in fc:events.setdefault(f,{})["sets"]={"face":s}
    for f,s in hc:events.setdefault(f,{})["cels"]={"hand-art":{"state":s}}
    recipe={"version":1,"inbetweens":curves,
            "performance":{"states":{"hand-art":hands},"cel_sets":{"face":faces},
                "cues":[{"frame":f,**event} for f,event in sorted(events.items())]},
            "camera_framing":{"knots":[{"frame":0,"focus":[540,960],"screen":[540,960],"scale":1},
                {"frame":35,"focus":[540,960],"screen":[540,960],"scale":1},
                {"frame":57,"focus":[540,960],"screen":[540,987],"scale":1.04},
                {"frame":94,"focus":[540,960],"screen":[540,1000],"scale":1.07},
                {"frame":120,"focus":[540,960],"screen":[540,1000],"scale":1.07}]}}
    src=out/"layer-light-base.json";src.write_text(json.dumps(base,indent=2))
    rp=out/"layer-light-acting.json";rp.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rp,out/"layer-light-scene.json")
    # Controlled comparison scene freezes only illumination (preserving
    # identical geometry, exposures, authored line, face and camera).
    compiled_data=json.loads(Path(compiled).read_text())
    static=json.loads(Path(compiled).read_text())
    for layer in static["layers"]:
        if layer["id"] in {c["layer"] for c in curves if c["channel"]=="opacity"}:
            value=next(c["knots"][0]["value"] for c in curves if c["layer"]==layer["id"] and c["channel"]=="opacity")
            layer.setdefault("transform",{})["opacity"]=value
            keys=[{k:v for k,v in row.items() if k!="opacity"} for row in layer.get("keyframes",[])]
            layer["keyframes"]=[row for row in keys if set(row)-{"t","ease"}]
    fixed=out/"layer-light-static.json";fixed.write_text(json.dumps(static,indent=2))
    s=Scene(compiled);comparison=Scene(fixed);grips=[];gaps=[];lengths=[];markers=[];exposure_count=0
    schedules={l["id"]:l["cels"] for l in compiled_data["layers"] if "cels" in l}
    for f in range(FRAMES+1):
        w=s.world_matrices(f/FPS)[0]
        if w!=comparison.world_matrices(f/FPS)[0]:raise RuntimeError("comparison geometry mismatch")
        grips.append(math.dist(point(w["left-hand"],*GRIP),point(w["map-control"],*GRIP)))
        a,b,c=[RIG[n] for n in ("right-upper","right-lower","right-hand")]
        u,v,h=[w[n] for n in ("right-upper","right-lower","right-hand")]
        pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
        gaps.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
        lengths.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        name=next(n for at,n in reversed(fc) if at<=f)
        for layer,asset in faces[name].items():
            sched=schedules[layer]
            actual=next(row["asset"] for row in reversed(sched) if row["t"]<=f/FPS+1e-9)
            if actual!=asset:raise RuntimeError("unlinked face exposure")
            exposure_count+=1
        if f in (0,8,21,34,42,44,51,59,72,88,92,120):
            markers.append({"frame":f,"face_state":name,"head":point(w["head"],*RIG["head"]),
                "map":point(w["map-control"],*MARK),"palm":point(h,*PALM)})
    report={"frames":FRAMES,"linked_face_checks":exposure_count,"grip_checks":len(grips),
            "max_grip_gap_px":max(grips),"joint_checks":len(gaps),"max_joint_gap_px":max(gaps),
            "max_segment_error_px":max(lengths),"same_geometry_checks":FRAMES+1,"markers":markers}
    (out/"layer-light-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
