"""Two-shot original three-quarter portrait: observe lantern, lift, look up."""
import argparse,copy,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,matrix,multiply
from anime_engine.rig import point
from anime_engine.continuity import check_continuity
from anime_engine.shot_match import compare

FPS=12
FRAMES=72
CUT=34
GRIP=(815,1035)
PIVOT=(862,1140)

def make(source,out):
    source=Path(source).resolve()
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    base.pop("camera",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):
        raise ValueError("expected original native three-quarter fixture")
    for layer in base["layers"]:
        if layer["id"]=="right-upper" and layer["pivot"]!=[660.0,1130.0]:
            raise ValueError("artist sleeve registration differs")
    def curve(layer,channel,limits,speed,rows):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}
    def r(layer,rows,limits,speed):
        return curve(layer,"rotation",limits,speed,rows)
    curves=[
        r("torso",[(0,0),(8,1),(18,2),(31,-1),(38,-2),(48,0),(63,1),(72,0)],[-4,4],20),
        r("head",[(0,0),(8,2),(18,4),(27,3),(34,0),(42,-3),(55,-1),(72,0)],[-5,5],30),
        # A bent, independently drawn sleeve remains rigid internally:
        # only its shoulder moves; no fake elbow or wrist deformation.
        r("right-upper",[(0,0),(10,1),(21,-8),(30,-12),(38,-9),(48,-8),(62,-7),(72,-7)],[-15,3],40),
        curve("lantern-glow","opacity",[.1,.9],5,[(0,.15),(20,.15),(28,.28),(34,.82),(43,.70),(55,.80),(72,.68)]),
    ]
    def face(direction,eyes,brows,mouth):
        return {"head-art":f"head-{direction}.png",
                "eyes-art":f"eyes-{direction}-{eyes}.png",
                "brows-art":f"brows-{direction}-{brows}.png",
                "mouth-art":f"mouth-{direction}-{mouth}.png"}
    bank={
        "observe":face("down","look-right","curious","neutral"),
        "down-half":face("down","half","curious","neutral"),
        "down-blink":face("down","closed","curious","neutral"),
        "anticipate":face("down","look-right","raised","neutral"),
        "wonder":face("up","surprise","raised","wonder"),
        "resolve":face("up","look-right","neutral","neutral"),
        "up-half":face("up","half","neutral","neutral"),
        "up-blink":face("up","closed","neutral","neutral"),
    }
    paths={p for state in bank.values() for p in state.values()}
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
    for name in paths:
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    schedule=[(0,"observe"),(9,"down-half"),(10,"down-blink"),(11,"down-half"),(12,"observe"),
              (25,"anticipate"),(34,"wonder"),(48,"resolve"),
              (60,"up-half"),(61,"up-blink"),(62,"up-half"),(63,"resolve")]
    recipe={"version":1,"inbetweens":curves,"performance":{"states":{},
        "cel_sets":{"face":bank},"cues":[{"frame":f,"sets":{"face":s}} for f,s in schedule]}}
    src=out/"reaction-base.json";src.write_text(json.dumps(base,indent=2))
    # Both shots share identical authored performance, deliberately cut
    # on the redraw and glow peak rather than a continuous digital zoom.
    for name,knots in (
        ("setup",[(0,[540,960],1.0),(34,[540,980],1.04),(72,[540,980],1.04)]),
        ("close",[(0,[495,1090],1.24),(34,[495,1090],1.24),(48,[490,1080],1.25),(72,[500,1080],1.22)])
    ):
        rec=copy.deepcopy(recipe)
        rec["camera_framing"]={"knots":[{"frame":f,"focus":[540,960],"screen":xy,"scale":scale} for f,xy,scale in knots]}
        path=out/f"{name}-acting.json";path.write_text(json.dumps(rec,indent=2))
        compile_file(src,path,out/f"{name}-scene.json")
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[
        {"id":"setup","scene":"setup-scene.json","start":0,"end":CUT},
        {"id":"close","scene":"close-scene.json","start":CUT,"end":FRAMES}]}
    project_path=out/"project.json";project_path.write_text(json.dumps(project,indent=2))
    def marker(ident,layer,p):
        side={"layer":layer,"point":list(p)}
        return {"id":ident,"out":side,"in":side,"position_tolerance":.001,"velocity_tolerance":.001}
    review={"version":1,"cuts":[{"outgoing":"setup","incoming":"close","markers":[
        marker("grip","right-hand",GRIP),marker("lantern-center","lantern-control",PIVOT),
        marker("head-pivot","head",(470,1030))]}]}
    (out/"continuity-spec.json").write_text(json.dumps(review,indent=2))
    report=check_continuity(project_path,review)
    if not report["pass"]: raise RuntimeError("cut continuity failed")
    (out/"continuity-report.json").write_text(json.dumps(report,indent=2))
    match={"version":1,"outgoing":{"scene":"setup-scene.json","frame":CUT},
           "incoming":{"scene":"close-scene.json","frame":CUT},"max_error_px":.001,
           "anchors":[{"id":row["id"],"outgoing":row["out"],"incoming":row["in"]} for row in review["cuts"][0]["markers"]]}
    match_path=out/"match-spec.json";match_path.write_text(json.dumps(match,indent=2))
    match_report,_=compare(match_path)
    (out/"match-report.json").write_text(json.dumps(match_report,indent=2))
    gap=[];angle=[];centers=[];margins=[]
    for name,interval in (("setup",range(CUT)),("close",range(CUT,FRAMES+1))):
        scene=Scene(out/f"{name}-scene.json")
        for f in interval:
            w=scene.world_matrices(f/FPS)[0]
            grip,lantern=w["right-hand"],w["lantern-control"]
            gap.append(math.dist(point(grip,*GRIP),point(lantern,*GRIP)))
            angle.append(abs(math.remainder(math.degrees(math.atan2(grip[1],grip[0])-math.atan2(lantern[1],lantern[0])),360)))
            centers.append(point(lantern,*PIVOT))
            cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960
            m=multiply(matrix(cam,(540,960)),lantern)
            for p in [(782,1010),(945,1265),(775,1265),(945,1010)]:
                x,y=point(m,*p);margins.append(min(x,1080-x,y,1920-y))
    (out/"acting-report.json").write_text(json.dumps({"grip_checks":len(gap),"max_grip_gap_px":max(gap),
        "max_grip_angle_error_deg":max(angle),"lantern_center_start":centers[0],"lantern_center_lift":centers[30],
        "minimum_lantern_box_margin_px":min(margins),"face_schedule":schedule},indent=2))
    return project_path

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
