"""Original side-facing explorer enters with heel/toe roll and a linked intermediate turn."""
import argparse,copy,gc,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.rig import point

FPS=12
FRAMES=72
ROOT=(330,1080)
SOLE={"left":(300,1666),"right":(435,1666)}
GRIP=(558,780)
STEPS=[("right",6,16,600),("left",22,32,710),("right",38,48,890),("left",54,64,975)]
HEEL={"left":(239,1666),"right":(374,1666)}
TOE={"left":(346,1666),"right":(481,1666)}
ROLL={"toe_frames":2,"heel_frames":2,"toe_degrees":16,"heel_degrees":10}
X=[(0,330,0),(4,335,40),(8,370,105),(16,447,110),(20,475,100),(24,510,115),(32,580,110),(36,615,115),(40,650,120),(48,728,115),(52,765,115),(56,800,105),(64,850,80),(72,880,0)]
Y=[(0,1082),(4,1084),(10,1093),(20,1109),(22,1098),(26,1083),(30,1087),(34,1100),(38,1091),(44,1085),(50,1089),(54,1086),(58,1083),(62,1088),(66,1100),(72,1095)]
PIVOTS={
    "pelvis":ROOT,"torso":ROOT,"head":(350,660),
    "right-upper":(405,760),"right-lower":(475,960),"right-hand":(535,820),
    "left-upper":(285,770),"left-lower":(265,980),"left-hand":(290,1180),
    "left-thigh":(295,1105),"left-shin":(285,1380),"left-foot":(275,1635),
    "right-thigh":(365,1100),"right-shin":(385,1380),"right-foot":(410,1635),
}

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":row[0],"value":row[1],"velocity":row[2] if len(row)>2 else 0} for row in rows]}

def make(source,out):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):raise ValueError("native source required")
    ids={l["id"]:l for l in base["layers"]}
    for name,target in PIVOTS.items():
        if name not in ids or math.dist(ids[name]["pivot"],target)>1e-7:
            raise ValueError(f"registered source pivot differs: {name}")
    curves=[
        curve("pelvis","x",[320,890],220,X),
        curve("pelvis","y",[1075,1120],180,Y),
        curve("torso","rotation",[-5,8],60,[(0,0),(6,-3),(18,5),(22,2),(34,4),(38,1),(50,5),(54,2),(66,0),(72,0)]),
        curve("head","rotation",[-8,8],65,[(0,0),(6,4),(18,-2),(22,2),(34,-4),(38,-3),(50,1),(54,-5),(66,0),(72,0)]),
        # Near bent lantern arm is a fixed authored silhouette; independent
        # shoulder rotation only preserves its exact wrist/cuff geometry.
        curve("right-upper","rotation",[-15,7],70,[(0,0),(6,4),(18,-6),(22,-4),(34,-8),(38,-7),(50,-13),(54,-7),(66,-5),(72,-5)]),
        curve("left-upper","rotation",[-15,20],95,[(0,0),(12,15),(18,5),(28,-12),(34,-4),(44,16),(50,4),(60,-12),(66,-4),(72,0)]),
        curve("door-left","x",[-176,0],300,[(0,0),(10,0),(30,-176),(72,-176)]),
        curve("door-right","x",[0,176],300,[(0,0),(10,0),(30,176),(72,176)]),
    ]
    if "portal-reveal" in ids:
        curves.append(curve("portal-reveal","opacity",[0,1],3,[(0,0),(9,0),(22,.55),(30,.9),(72,.85)]))
    if "lantern-glow" in ids:
        curves.append(curve("lantern-glow","opacity",[0,1],3,[(0,.3),(10,.4),(24,.8),(38,.72),(50,.6),(72,.55)]))
    if "ground-shadow" in ids:
        shadow=ids["ground-shadow"]
        pivot=shadow.get("pivot",[330,1666])
        # Source shadow registration at the root's initial floor center.
        shadow["pivot"]=list(pivot)
        shadow["transform"]={"x":pivot[0],"y":pivot[1]}
        curves.append(curve("ground-shadow","x",[300,1000],400,[(row[0],pivot[0]+row[1]-ROOT[0],row[2]) for row in X]))
    # The exact redraw contract is provided by the artist source. Both
    # torso and head are switched together; arm/leg controls retain their
    # registered anchors. If face layers are separate, explicit bank supplied
    # below from the model-sheet (not guessed from filenames).
    model=json.loads(local_file(source.parent,"portal-refined-model-sheet.json").read_text())
    bank=model["pose_states"]
    if not isinstance(bank,dict) or set(bank)!={"profile","mid","away"}:
        raise ValueError("expected exact artist profile/mid/away pose_states")
    for state in bank.values():
        if not {"torso-art","head-art"}<=state.keys():raise ValueError("pose state must include torso and head")
    assets={p for state in bank.values() for p in state.values()}
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    limits={"upper":[-80,80],"lower":[-80,90],"hand":[-80,80]}
    recipe={"version":1,"inbetweens":curves,
            "grounded_gait":{"feet":{side:{"thigh":f"{side}-thigh","shin":f"{side}-shin","foot":f"{side}-foot",
                        "sole":list(sole),"heel":list(HEEL[side]),"toe":list(TOE[side]),"point":list(sole),"bend":1,"joint_limits":limits} for side,sole in SOLE.items()},
                "steps":[{"foot":side,"start_frame":a,"end_frame":b,"point":[target,1666],
                          "lift":38,"pitch":0,"roll":ROLL} for side,a,b,target in STEPS]},
            "performance":{"states":{},"cel_sets":{"body":bank},
                           "cues":[{"frame":0,"sets":{"body":"profile"}},{"frame":47,"sets":{"body":"mid"}},{"frame":53,"sets":{"body":"away"}}]}}
    # Two contiguous source trims share exactly the same motion clock.
    # Load only the redraw bank required by each trim to stay within the
    # renderer's native decoded asset budget. No camera or timing reset.
    for name,states,cues in (
        ("approach",("profile","mid"),[(0,"profile"),(47,"mid")]),
        ("entry",("mid","away"),[(0,"mid"),(53,"away")])
    ):
        shot=copy.deepcopy(base)
        rec=copy.deepcopy(recipe)
        rec["performance"]["cel_sets"]["body"]={key:bank[key] for key in states}
        rec["performance"]["cues"]=[{"frame":f,"sets":{"body":state}} for f,state in cues]
        for layer in shot["layers"]:
            if layer["id"] in bank[states[0]]:layer["asset"]=bank[states[0]][layer["id"]]
        src=out/f"{name}-base.json";src.write_text(json.dumps(shot,indent=2))
        rp=out/f"{name}-acting.json";rp.write_text(json.dumps(rec,indent=2))
        compile_file(src,rp,out/f"{name}-scene.json")
    proj={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[
        {"id":"approach","scene":"approach-scene.json","start":0,"end":47},
        {"id":"entry","scene":"entry-scene.json","start":47,"end":FRAMES}]}
    compiled=out/"project.json";compiled.write_text(json.dumps(proj,indent=2))
    scene=Scene(out/"approach-scene.json")
    plants=[];angles=[];roll_gaps=[];roll_counts={"toe":0,"heel":0};grips=[];joints=[];lengths=[];poses=[];support_knees=[]
    for f in range(FRAMES+1):
        if f==47:
            del scene;gc.collect();scene=Scene(out/"entry-scene.json")
        w=scene.world_matrices(f/FPS)[0]
        for side,sole in SOLE.items():
            expected=sole;landmark=sole;phase="flat"
            for nm,a,b,target in STEPS:
                if nm!=side:continue
                dest=(target,1666)
                if a-ROLL["toe_frames"]<=f<=a:
                    phase="toe";landmark=TOE[side]
                    expected=(expected[0]+landmark[0]-sole[0],expected[1]);break
                if a<f<b:expected=None;phase="swing";break
                if b<=f<=b+ROLL["heel_frames"]:
                    phase="heel";landmark=HEEL[side]
                    expected=(dest[0]+landmark[0]-sole[0],dest[1]);break
                if f>b:expected=dest
            m=w[f"{side}-foot"]
            if expected is not None:
                error=math.dist(point(m,*landmark),expected)
                if phase=="flat":
                    plants.append(error);angles.append(abs(math.degrees(math.atan2(m[1],m[0]))))
                    support_knees.append(abs(scene.ids[f"{side}-shin"]["track"].evaluate(f/FPS)["rotation"]))
                else:roll_gaps.append(error);roll_counts[phase]+=1
            a,b,c=[PIVOTS[f"{side}-{j}"] for j in ("thigh","shin","foot")]
            u,v,h=[w[f"{side}-{j}"] for j in ("thigh","shin","foot")]
            pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
            joints.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
            lengths.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        grips.append(math.dist(point(w["right-hand"],*GRIP),point(w["lantern-control"],*GRIP)))
        if f in (0,6,18,22,34,38,50,54,66,72):
            poses.append({"frame":f,"pelvis":point(w["pelvis"],*ROOT),
                          "left_sole":point(w["left-foot"],*SOLE["left"]),
                          "right_sole":point(w["right-foot"],*SOLE["right"]),
                          "door_left_x":scene.ids["door-left"]["track"].evaluate(f/FPS)["x"],
                          "door_right_x":scene.ids["door-right"]["track"].evaluate(f/FPS)["x"]})
    report={"planted_checks":len(plants),"max_plant_drift_px":max(plants),"max_plant_angle_deg":max(angles),
            "roll_contact_checks":roll_counts,"max_roll_contact_drift_px":max(roll_gaps),"mean_flat_support_knee_deg":sum(support_knees)/len(support_knees),"grip_checks":len(grips),"max_grip_drift_px":max(grips),"joint_checks":len(joints),
            "max_joint_gap_px":max(joints),"max_segment_error_px":max(lengths),"poses":poses}
    (out/"portal-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
