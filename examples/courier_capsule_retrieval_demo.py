"""Original full-body courier notices, steps, crouches and retrieves a capsule."""
import argparse,json,math,shutil
from pathlib import Path

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file
from anime_engine.rig import point
from PIL import Image

FPS=24
FRAMES=108
ROOT=(420,1120)
SOLE={"left":(310,1666),"right":(550,1666)}
HAND=(664,1155)
HANDLE=(800,1260)
PROP=(800,1316)
STEPS=[("right",10,26,720),("left",86,100,465)]
PIVOTS={"pelvis":ROOT,"torso":ROOT,"head":(420,680),
        "right-upper":(560,754),"right-lower":(638,920),"right-hand":(650,1090),
        "left-upper":(280,754),"left-lower":(202,920),"left-hand":(190,1090),
        "left-thigh":(336,1146),"left-shin":(328,1370),"left-foot":(322,1604),
        "right-thigh":(504,1146),"right-shin":(510,1370),"right-foot":(530,1604)}

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}

def motion(base):
    def r(layer,rows,limits=(-100,100),speed=180):return curve(layer,"rotation",list(limits),speed,rows)
    curves=[
        # Anticipatory countershift before the right foot moves. Weight
        # lowers only after landing, then rises with the capsule.
        curve("pelvis","x",[400,580],240,[(0,420),(4,420),(9,409),(22,470),(26,493),(42,530),(48,530),(65,525),(80,525),(86,555),(100,566),(108,570)]),
        curve("pelvis","y",[1115,1230],220,[(0,1120),(4,1120),(9,1140),(22,1150),(26,1160),(42,1220),(48,1220),(65,1170),(80,1145),(86,1154),(100,1148),(108,1126)]),
        r("torso",[(0,0),(4,0),(9,-3),(22,4),(26,7),(42,17),(48,17),(65,9),(80,3),(86,1),(100,0),(108,0)],(-6,20),65),
        r("head",[(0,0),(6,0),(11,7),(22,9),(32,10),(43,13),(49,11),(62,5),(76,6),(85,8),(94,7),(108,10)],(-5,16),80),
        r("right-upper",[(0,0),(10,3),(22,-8),(30,-15),(44,-32),(80,-60),(108,-54)],(-72,8),165),
        r("right-lower",[(0,0),(10,5),(22,10),(30,24),(44,52),(80,86),(108,77)],(-5,92),180),
        r("right-hand",[(0,0),(10,0),(22,-6),(30,-13),(44,-27),(80,-11),(108,-5)],(-35,8),150),
        # Free arm balances the crouch and reacts after contact.
        r("left-upper",[(0,0),(9,4),(22,12),(30,20),(42,29),(48,27),(65,16),(80,7),(86,15),(100,5),(108,1)],(-6,35),100),
        r("left-lower",[(0,0),(9,-4),(22,-9),(30,-18),(42,-29),(48,-26),(65,-15),(80,-6),(86,-12),(100,-4),(108,0)],(-35,5),100),
        r("left-hand",[(0,0),(22,2),(42,8),(48,5),(65,0),(80,-3),(100,0),(108,0)],(-8,12),60),
        curve("capsule-control","x",[760,830],120,[(0,800),(48,800),(64,794),(80,780),(86,800),(100,820),(108,824)]),
        curve("capsule-control","y",[1030,1316],420,[(0,1316),(48,1316),(58,1260),(68,1160),(80,1060),(86,1065),(100,1050),(108,1035)]),
        r("capsule-control",[(0,0),(48,0),(64,12),(80,35),(86,35),(100,40),(108,45)],(-5,50),95),
    ]
    if any(l["id"]=="ground-shadow" for l in base["layers"]):
        sh=next(l for l in base["layers"] if l["id"]=="ground-shadow")
        pivot=sh.get("pivot",[420,1664]);sh["pivot"]=list(pivot);sh["transform"]={"x":pivot[0],"y":pivot[1]}
        curves.extend([curve("ground-shadow","x",[pivot[0]-20,pivot[0]+180],230,
                    [(0,pivot[0]),(10,pivot[0]-5),(26,pivot[0]+85),(42,pivot[0]+95),(48,pivot[0]+95),
                     (80,pivot[0]+95),(100,pivot[0]+169),(108,pivot[0]+169)]),
            curve("ground-shadow","scale",[.9,1.4],1.5,[(0,1),(10,1),(26,1.3),(42,1.36),(48,1.36),(80,1.3),(100,1.08),(108,1.08)])])
    limits={"upper":[-85,85],"lower":[-105,105],"hand":[-85,85]}
    return {"version":1,"inbetweens":curves,
        "grounded_gait":{"feet":{side:{"thigh":f"{side}-thigh","shin":f"{side}-shin","foot":f"{side}-foot",
            "sole":list(SOLE[side]),"point":list(SOLE[side]),"bend":bend,"joint_limits":limits}
            for side,bend in (("left",-1),("right",1))},
            "steps":[{"foot":s,"start_frame":a,"end_frame":b,"point":[x,1666],"lift":44 if s=="right" else 32,"pitch":8 if s=="right" else -5} for s,a,b,x in STEPS]},
        "fk_grips":[{"upper":"right-upper","lower":"right-lower","hand":"right-hand",
            "follow":{"layer":"capsule-control","point":list(HANDLE)},"hand_point":list(HAND),
            "orientation_offset":10,"bend":1,"start_frame":36,"end_frame":FRAMES,
            "fade_in_frames":8,"fade_out_frames":0,"joint_limits":limits}]}

def make(source,out):
    source=Path(source).resolve();out=Path(out)
    if out.exists() and any(out.iterdir()):raise ValueError("choose an empty output directory")
    out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text());base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    base.pop("camera",None);base.pop("audio",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):raise ValueError("expected native courier source")
    ids={l["id"]:l for l in base["layers"]}
    for name,pivot in PIVOTS.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:raise ValueError(f"registered courier pivot differs: {name}")
    if math.dist(ids["capsule-control"]["pivot"],PROP)>1e-7:raise ValueError("capsule pivot differs")
    model=json.loads(local_file(source.parent,"courier-model-sheet.json").read_text());bank=model["pose_states"]
    if not {"upright","bend","inspect"}<=bank.keys():raise ValueError("artist must supply upright/bend/inspect banks")
    # Artist-supplied full registration blink drawings share the exact
    # matching body/head artwork; only the face cel is exchanged.
    for pose in ("bend","inspect"):
        blink=f"face-{pose}-blink.png"
        if f"{pose}-blink" not in bank and (source.parent/blink).is_file():
            bank[f"{pose}-blink"]={**bank[pose],"face-art":blink}
    for state in bank.values():
        if set(state)!={"torso-art","head-art","face-art"}:raise ValueError("linked body/head/face art required")
    # Use only actual authored poses; no guessed/inferred raster redraws.
    states=[(0,"upright")]
    if "anticipate" in bank:states.append((4,"anticipate"))
    states.append((31,"bend"))
    if "bend-blink" in bank:states.extend(((37,"bend-blink"),(39,"bend")))
    if "rise" in bank:states.append((62,"rise"))
    states.append((73,"inspect"))
    if "inspect-blink" in bank:
        if "inspect-half" in bank:states.append((100,"inspect-half"))
        states.append((101,"inspect-blink"))
        if "inspect-half" in bank:states.append((103,"inspect-half"))
        states.append((104,"inspect"))
    used_states={s for _,s in states}
    bank={k:v for k,v in bank.items() if k in used_states}
    hands={k:f"hand-{k}.png" for k in ("rest","open","pinch")}
    hand_cues=[(0,"rest"),(28,"open"),(44,"pinch")]
    # Artist-specific held eyes state may be supplied as an independently
    # registered inspect blink redraw, not a guessed eye sprite.
    events={}
    for f,state in states:events.setdefault(f,{})["sets"]={"body":state}
    for f,state in hand_cues:events.setdefault(f,{})["cels"]={"hand-art":{"state":state}}
    assets={p for v in bank.values() for p in v.values()}|set(hands.values())
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(local_file(source.parent,name),dest)
    pins={}
    for label,asset,xy in (("hand-pinch",hands["pinch"],HAND),("capsule-handle",ids["capsule-art"]["asset"],HANDLE),
                           ("left-sole",ids["left-boot"]["asset"],SOLE["left"]),("right-sole",ids["right-boot"]["asset"],SOLE["right"])):
        with Image.open(out/asset) as im:alpha=im.convert("RGBA").getpixel(xy)[3]
        if alpha<128:raise ValueError(f"artist pin lacks actual ink: {label}")
        pins[label]=alpha
    def ink_points(asset):
        with Image.open(out/asset) as im:
            mask=im.convert("RGBA").getchannel("A")
            bbox=mask.getbbox()
            if bbox is None:raise ValueError("empty boot artwork")
            x0,y0,x1,y1=bbox;crop=mask.crop(bbox)
            # Pixel centers of visible source ink, not an entire opaque
            # bounding rectangle or an invisible control location.
            return [(x0+i%(x1-x0)+.5,y0+i//(x1-x0)+.5)
                    for i,v in enumerate(crop.tobytes()) if v>=128]
    boot_ink={side:ink_points(ids[f"{side}-boot"]["asset"]) for side in SOLE}
    recipe=motion(base)
    recipe["performance"]={"states":{"hand-art":hands},"cel_sets":{"body":bank},
        "cues":[{"frame":f,**ev} for f,ev in sorted(events.items())]}
    src=out/"courier-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"courier-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"courier-scene.json")
    scene=Scene(compiled);planted=[];sole_errors=[];angles=[];grips=[];joint=[];length=[];markers=[];clearance=[]
    boot_depth=[];support_depth=[];prop_rest=[];linked=0
    cels={l["id"]:l["cels"] for l in json.loads(Path(compiled).read_text())["layers"] if "cels" in l}
    for f in range(FRAMES+1):
        w=scene.world_matrices(f/FPS)[0]
        for side,sole in SOLE.items():
            foot=w[f"{side}-foot"];anchor=w[f"grounded-sole-{side}"]
            q=point(foot,*sole);sole_errors.append(math.dist(q,point(anchor,0,0)))
            angles.append(abs(math.remainder(math.degrees(math.atan2(foot[1],foot[0])-math.atan2(anchor[1],anchor[0])),360)))
            expected=sole
            for nm,start,end,x in STEPS:
                if nm!=side:continue
                if start<f<end:
                    expected=None;clearance.append(1666-q[1]);break
                if f>=end:expected=(x,1666)
            art=w[f"{side}-boot"]
            bottom=max(art[1]*x+art[3]*y+art[5] for x,y in boot_ink[side])
            boot_depth.append(bottom-1666)
            if expected is not None:
                planted.append(math.dist(q,expected));support_depth.append(bottom-1666)
            a,b,c=[PIVOTS[f"{side}-{n}"] for n in ("thigh","shin","foot")]
            u,v,h=[w[f"{side}-{n}"] for n in ("thigh","shin","foot")]
            pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
            joint.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
            length.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        for side in ("left","right"):
            a,b,c=[PIVOTS[f"{side}-{n}"] for n in ("upper","lower","hand")]
            u,v,h=[w[f"{side}-{n}"] for n in ("upper","lower","hand")]
            pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
            joint.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
            length.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        pose=next(s for at,s in reversed(states) if at<=f)
        for name,asset in bank[pose].items():
            actual=next(row["asset"] for row in reversed(cels[name]) if row["t"]<=f/FPS+1e-9)
            if actual!=asset:raise RuntimeError("unlinked body pose")
            linked+=1
        if f<=48:prop_rest.append(math.dist(point(w["capsule-control"],*PROP),PROP))
        if f>=44:grips.append(math.dist(point(w["right-hand"],*HAND),point(w["capsule-control"],*HANDLE)))
        if f in (0,8,10,26,31,42,44,48,58,68,73,80,86,100,108):
            markers.append({"frame":f,"pose":next(s for at,s in reversed(states) if at<=f),
                "pelvis":point(w["pelvis"],*ROOT),"right_hand":point(w["right-hand"],*HAND),
                "capsule":point(w["capsule-control"],*PROP)})
    if min(clearance)<-1e-6:raise RuntimeError("swing sole did not clear floor")
    if max(boot_depth)>2.5+1e-6:raise RuntimeError("visible boot penetrates ground")
    report={"frames":FRAMES,"artist_pin_alpha":pins,"linked_body_checks":linked,
        "max_visible_boot_depth_below_floor_px":max(boot_depth),"max_rest_prop_drift_px":max(prop_rest),
        "support_ink_depth_range_px":[min(support_depth),max(support_depth)],"planted_checks":len(planted),"max_planted_drift_px":max(planted),
        "sole_checks":len(sole_errors),"max_sole_target_gap_px":max(sole_errors),"max_sole_angle_error_deg":max(angles),
        "swing_min_clearance_px":min(clearance),"swing_max_clearance_px":max(clearance),"grip_checks":len(grips),
        "max_grip_error_px":max(grips),"joint_checks":len(joint),"max_joint_gap_px":max(joint),
        "max_segment_error_px":max(length),"markers":markers}
    (out/"courier-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
