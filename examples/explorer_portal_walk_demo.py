"""Original side-facing explorer physically approaches and enters an opening portal."""
import argparse,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.rig import point

FPS=12
FRAMES=72
ROOT=(330,1080)
SOLE={"left":(300,1666),"right":(435,1666)}
GRIP=(558,780)
STEPS=[("right",6,18,600),("left",22,34,710),("right",38,50,890),("left",54,66,975)]
X=[(0,330),(6,338),(18,455),(22,475),(34,575),(38,595),(50,725),(54,745),(66,845),(72,870)]
Y=[(0,1080),(6,1110),(18,1115),(22,1115),(34,1115),(38,1105),(50,1110),(54,1105),(66,1110),(72,1100)]
PIVOTS={
    "pelvis":ROOT,"torso":ROOT,"head":(350,660),
    "right-upper":(405,760),"right-lower":(475,960),"right-hand":(535,820),
    "left-upper":(285,770),"left-lower":(265,980),"left-hand":(290,1180),
    "left-thigh":(295,1105),"left-shin":(285,1380),"left-foot":(275,1635),
    "right-thigh":(365,1100),"right-shin":(385,1380),"right-foot":(410,1635),
}

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}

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
        curve("pelvis","x",[320,875],400,X),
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
        curves.append(curve("ground-shadow","x",[300,1000],400,[(f,pivot[0]+v-ROOT[0]) for f,v in X]))
    # The exact redraw contract is provided by the artist source. Both
    # torso and head are switched together; arm/leg controls retain their
    # registered anchors. If face layers are separate, explicit bank supplied
    # below from the model-sheet (not guessed from filenames).
    model=json.loads(local_file(source.parent,"portal-model-sheet.json").read_text())
    bank=model["pose_states"]
    if not isinstance(bank,dict) or set(bank)!={"profile","away"}:
        raise ValueError("expected exact artist profile/away pose_states")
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
                        "sole":list(sole),"point":list(sole),"bend":1,"joint_limits":limits} for side,sole in SOLE.items()},
                "steps":[{"foot":side,"start_frame":a,"end_frame":b,"point":[target,1666],
                          "lift":28,"pitch":-6 if side=="right" else -4} for side,a,b,target in STEPS]},
            "performance":{"states":{},"cel_sets":{"body":bank},
                           "cues":[{"frame":0,"sets":{"body":"profile"}},{"frame":50,"sets":{"body":"away"}}]}}
    src=out/"portal-base.json";src.write_text(json.dumps(base,indent=2))
    rp=out/"portal-acting.json";rp.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rp,out/"portal-scene.json")
    scene=Scene(compiled)
    plants=[];angles=[];grips=[];joints=[];lengths=[];poses=[]
    for f in range(FRAMES+1):
        w=scene.world_matrices(f/FPS)[0]
        for side,sole in SOLE.items():
            expected=sole
            for nm,a,b,target in STEPS:
                if nm!=side:continue
                if a<f<b:expected=None;break
                if f>=b:expected=(target,1666)
            m=w[f"{side}-foot"]
            if expected is not None:
                plants.append(math.dist(point(m,*sole),expected))
                angles.append(abs(math.degrees(math.atan2(m[1],m[0]))))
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
            "grip_checks":len(grips),"max_grip_drift_px":max(grips),"joint_checks":len(joints),
            "max_joint_gap_px":max(joints),"max_segment_error_px":max(lengths),"poses":poses}
    (out/"portal-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
