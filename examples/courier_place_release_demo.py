"""Original courier carefully replaces a held capsule, releases and retreats."""
from __future__ import annotations
import argparse, copy, json, math, shutil, tempfile
from pathlib import Path
from PIL import Image
from anime_engine.acting import compile_acting, compile_file
from anime_engine.core import Scene, Track, IDENTITY, matrix, multiply, local_file
from anime_engine.rig import point
from anime_engine.project_bundle import _target, _rename_noreplace
from examples.courier_tucked_retrieval_demo import PIVOTS, SOLE, HAND, HANDLE, PROP, ROOT, curve

FPS=24
FRAMES=120
ARM=("right-upper","right-lower","right-hand")
PLACE=48
RELEASE=56
START={"left":(480,1666),"right":(690,1666)}
STEPS=(("left",73,89,310),("right",96,112,550))
LIMITS={"upper":[-85,85],"lower":[-105,105],"hand":[-85,85]}

def recipe(contact):
    u,l,h=contact
    def r(n,rows,limits=(-85,85),speed=180):return curve(n,"rotation",list(limits),speed,rows)
    curves=[
        curve("pelvis","x",[400,590],240,[(0,575),(8,575),(18,580),(30,554),(48,525),(56,525),(65,530),(73,555),(89,500),(96,489),(112,425),(120,420)]),
        curve("pelvis","y",[1115,1225],240,[(0,1120),(8,1120),(18,1132),(30,1157),(48,1208),(56,1208),(65,1170),(73,1142),(89,1140),(96,1145),(112,1138),(120,1120)]),
        r("torso",[(0,0),(8,-2),(18,-5),(30,6),(48,22),(56,22),(65,12),(73,3),(89,-3),(96,-3),(112,0),(120,0)],(-8,25),90),
        r("head",[(0,4),(8,9),(18,-8),(30,2),(48,10),(56,10),(65,-4),(73,-6),(89,4),(96,8),(112,2),(120,1)],(-12,14),140),
        r("right-upper",[(0,5),(8,1),(18,-2),(30,-17),(48,u),(56,u),(64,-22),(72,0),(89,5),(96,4),(112,0),(120,0)]),
        r("right-lower",[(0,78),(8,83),(18,77),(30,72),(48,l),(56,l),(64,53),(72,40),(89,12),(96,7),(112,2),(120,0)],(-8,90)),
        r("right-hand",[(0,-38),(8,-36),(18,-48),(30,-42),(48,h),(56,h),(64,-27),(72,-12),(89,0),(96,2),(112,0),(120,0)],(-65,20)),
        r("left-upper",[(0,0),(8,0),(18,8),(30,16),(48,18),(56,18),(65,24),(73,19),(89,6),(96,12),(112,2),(120,0)],(-8,35)),
        r("left-lower",[(0,0),(8,0),(18,-12),(30,-20),(48,-24),(56,-22),(65,-28),(73,-15),(89,-8),(96,-12),(112,-3),(120,0)],(-40,8)),
        r("left-hand",[(0,0),(18,4),(30,7),(48,8),(56,5),(65,12),(73,4),(89,0),(96,0),(120,0)],(-8,16)),
        curve("ground-shadow","x",[400,600],240,[(0,575),(18,580),(48,505),(56,505),(73,585),(89,500),(96,500),(112,430),(120,420)]),
        curve("ground-shadow","scale",[.9,1.4],2,[(0,1.03),(18,1.03),(48,1.3),(56,1.3),(73,1.08),(89,1.01),(96,1.02),(120,1)])
    ]
    gait={"feet":{s:{"thigh":f"{s}-thigh","shin":f"{s}-shin","foot":f"{s}-foot",
        "sole":list(SOLE[s]),"point":list(START[s]),"bend":bend,"joint_limits":LIMITS}
        for s,bend in (("left",-1),("right",1))},"steps":[
        {"foot":s,"start_frame":a,"end_frame":b,"point":[x,1666],"lift":38 if s=="right" else 34,"pitch":-4 if s=="right" else 4}
        for s,a,b,x in STEPS]}
    return {"version":1,"inbetweens":curves,"grounded_gait":gait}

def grip():
    return {"upper":ARM[0],"lower":ARM[1],"hand":ARM[2],
        "follow":{"layer":"capsule-control","point":list(HANDLE)},"hand_point":list(HAND),
        "orientation_offset":10,"bend":1,"start_frame":0,"end_frame":RELEASE+1,
        "fade_in_frames":0,"fade_out_frames":1,"joint_limits":LIMITS}

def guide(base):
    # Solve exact static seating pose, then derive held object from artist
    # authored arm paths. No reverse footage or automatic physics.
    probe=recipe((-35,58,-34));g=grip()
    g.update(start_frame=PLACE-2,end_frame=PLACE+3,fade_in_frames=2,fade_out_frames=2)
    probe["fk_grips"]=[g]
    solved=compile_acting(base,probe)
    nodes={l["id"]:l for l in solved["layers"]}
    contact=tuple(Track(nodes[n].get("transform"),nodes[n].get("keyframes"),FRAMES/FPS).evaluate(PLACE/FPS)["rotation"] for n in ARM)
    authored=recipe(contact);solved=compile_acting(base,authored)
    nodes={l["id"]:l for l in solved["layers"]}
    tracks={n:Track(l.get("transform"),l.get("keyframes"),FRAMES/FPS) for n,l in nodes.items()}
    keys=[]
    for f in range(PLACE+1):
        def world(n):
            if n is None:return IDENTITY
            l=nodes[n];return multiply(world(l.get("parent")),matrix(tracks[n].evaluate(f/FPS),l.get("pivot",[0,0])))
        hand=world("right-hand");at=point(hand,*HAND)
        theta=math.degrees(math.atan2(hand[1],hand[0]))-10
        c,s=math.cos(math.radians(theta)),math.sin(math.radians(theta))
        dx,dy=HANDLE[0]-PROP[0],HANDLE[1]-PROP[1]
        x,y=at[0]-(dx*c-dy*s),at[1]-(dx*s+dy*c)
        if f==PLACE:
            if math.dist((x,y),PROP)>1e-6 or abs(theta)>1e-6:raise ValueError("seat registration differs")
            x,y=PROP;theta=0.
        keys.append({"t":f/FPS,"x":x,"y":y,"rotation":theta,"ease":"linear"})
    keys.append({"t":FRAMES/FPS,"x":PROP[0],"y":PROP[1],"rotation":0,"ease":"linear"})
    prop=next(l for l in base["layers"] if l["id"]=="capsule-control")
    prop["keyframes"]=keys
    authored["fk_grips"]=[grip()]
    return authored,contact

def visible_ink(path):
    with Image.open(path) as im:
        a=im.convert("RGBA").getchannel("A");bbox=a.getbbox()
        if bbox is None:raise ValueError("empty artwork")
        x0,y0,x1,y1=bbox;crop=a.crop(bbox)
        return [(x0+i%(x1-x0)+.5,y0+i//(x1-x0)+.5) for i,v in enumerate(crop.tobytes()) if v>=128]

def build(source,out):
    source=Path(source).resolve();out=_target(out,folder=True)
    base=json.loads(source.read_text());base["canvas"].update(fps=FPS,duration=FRAMES/FPS)
    base.pop("audio",None);base.pop("camera",None)
    ids={l["id"]:l for l in base["layers"]}
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):raise ValueError("native registered courier required")
    for n,p in PIVOTS.items():
        if math.dist(ids[n]["pivot"],p)>1e-7:raise ValueError("rig registration differs: "+n)
    if ids["capsule-control"].get("parent") or math.dist(ids["capsule-control"]["pivot"],PROP)>1e-7:raise ValueError("capsule world bind differs")
    ids["ground-shadow"].update(pivot=[420,1664],transform={"x":420,"y":1664})
    # Mild opening push, then pull back to keep the actual retreat and floor
    # readable. No hard cut or duplicate scene frames.
    base["camera"]={"transform":{"scale":1.04},"keyframes":[{"t":0,"scale":1.04},
        {"t":18/FPS,"scale":1.07,"ease":"smooth"},{"t":PLACE/FPS,"scale":1.035,"ease":"smooth"},
        {"t":73/FPS,"scale":1,"ease":"smooth"},{"t":FRAMES/FPS,"scale":1}]}
    model=json.loads(local_file(source.parent,"courier-refined-model-sheet.json").read_text())
    bank=copy.deepcopy(model["pose_states"])
    bank["inspect-blink"]={**bank["inspect"],"face-art":"face-inspect-blink.png"}
    bank["bend-blink"]={**bank["bend"],"face-art":"face-bend-blink.png"}
    states=[(0,"inspect"),(11,"inspect-blink"),(13,"inspect"),(24,"anticipate"),(37,"bend"),
        (53,"bend-blink"),(55,"bend"),(69,"anticipate"),(92,"upright")]
    hands={k:"hand-"+k+".png" for k in ("pinch","open","rest")}
    hand_states=[(0,"pinch"),(RELEASE+1,"open"),(76,"rest")]
    events={}
    for f,s in states:events.setdefault(f,{})["sets"]={"body":s}
    for f,s in hand_states:events.setdefault(f,{})["cels"]={"hand-art":{"state":s}}
    for n,initial in (("right-sleeve-neutral-visibility",0),("right-sleeve-bend-visibility",1)):
        row=ids[n];row["transform"]["opacity"]=initial
        row["keyframes"]=[{"t":0,"opacity":initial,"ease":"hold"},{"t":72/FPS,"opacity":1-initial,"ease":"hold"}]
    assets={l["asset"] for l in base["layers"] if "asset" in l}|{a for v in bank.values() for a in v.values()}|set(hands.values())
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".courier-place-") as temp:
        stage=Path(temp)/"action";stage.mkdir()
        for name in sorted(assets):shutil.copy2(local_file(source.parent,name),stage/name)
        pin_checks={}
        for name,asset,xy in (("grip",hands["pinch"],HAND),("handle",ids["capsule-art"]["asset"],HANDLE),
                               ("left-sole",ids["left-boot"]["asset"],SOLE["left"]),("right-sole",ids["right-boot"]["asset"],SOLE["right"])):
            with Image.open(stage/asset) as im:pin_checks[name]=im.convert("RGBA").getpixel(xy)[3]
            if pin_checks[name]<128:raise ValueError("source artwork lacks visible pin "+name)
        authored,contact=guide(base)
        authored["performance"]={"states":{"hand-art":hands},"cel_sets":{"body":bank},
            "cues":[{"frame":f,**v} for f,v in sorted(events.items())]}
        for name,doc in (("place-base.json",base),("place-acting.json",authored)):
            (stage/name).write_text(json.dumps(doc,indent=2)+"\n")
        result=compile_file(stage/"place-base.json",stage/"place-acting.json",stage/"place-scene.json")
        scene=Scene(result)
        ink={s:visible_ink(stage/ids[s+"-boot"]["asset"]) for s in SOLE}
        prop_ink=visible_ink(stage/ids["capsule-art"]["asset"])
        planted=[];sole_errors=[];swing=[];depth=[];grips=[];placed=[];prop_depth=[];joints=[];samples=[]
        for f in range(FRAMES+1):
            w=scene.world_matrices(f/FPS)[0]
            for side,s in SOLE.items():
                m=w[side+"-foot"];q=point(m,*s)
                sole_errors.append(math.dist(q,point(w["grounded-sole-"+side],0,0)))
                expected=START[side]
                for foot,a,b,x in STEPS:
                    if foot==side:
                        if a<f<b:expected=None;swing.append(1666-q[1])
                        elif f>=b:expected=(x,1666)
                if expected is not None:planted.append(math.dist(q,expected))
                bm=w[side+"-boot"];depth.append(max(bm[1]*x+bm[3]*y+bm[5] for x,y in ink[side])-1666)
                for a,b in ((side+"-thigh",side+"-shin"),(side+"-shin",side+"-foot"),(side+"-upper",side+"-lower"),(side+"-lower",side+"-hand")):
                    joints.append(math.dist(point(w[a],*PIVOTS[b]),point(w[b],*PIVOTS[b])))
            pm=w["capsule-control"]
            pos=point(pm,*PROP)
            if f<=RELEASE:grips.append(math.dist(point(w["right-hand"],*HAND),point(pm,*HANDLE)))
            if f>=PLACE:placed.append(math.dist(pos,PROP))
            prop_depth.append(max(pm[1]*x+pm[3]*y+pm[5] for x,y in prop_ink)-1350)
            if f in (0,8,18,24,30,37,48,56,57,64,73,81,89,96,104,112,119):
                samples.append({"frame":f,"capsule":pos,"grip_gap":math.dist(point(w["right-hand"],*HAND),point(pm,*HANDLE)),
                                "pelvis":point(w["pelvis"],*ROOT),"left":point(w["left-foot"],*SOLE["left"]),"right":point(w["right-foot"],*SOLE["right"])})
        if max(planted+sole_errors+grips+placed+joints)>1e-6 or max(depth)>1.01 or min(swing)<0:raise RuntimeError("contact or boot clearance invalid")
        # Capsule art sits on ledge top; require no material penetration
        # beyond bind ink sampling tolerance (measured actual source alpha).
        if max(prop_depth)>max(1.0,prop_depth[PLACE]+.01):raise RuntimeError("capsule penetrates shelf before seating")
        report={"frames":FRAMES,"fps":FPS,"size":list(scene.size),"contact_angles":contact,"pin_alpha":pin_checks,
                "planted_checks":len(planted),"max_planted_drift_px":max(planted),"sole_checks":len(sole_errors),"max_sole_target_error_px":max(sole_errors),
                "max_boot_ink_depth_px":max(depth),"max_swing_clearance_px":max(swing),"grip_checks":len(grips),"max_grip_gap_px":max(grips),
                "seated_checks":len(placed),"max_seated_drift_px":max(placed),"max_joint_gap_px":max(joints),
                "max_capsule_ink_depth_px":max(prop_depth),"bind_capsule_ink_depth_px":prop_depth[PLACE],"samples":samples,
                "note":"Original authored stylized 2D action, no dynamics or automatic anatomy."}
        (stage/"place-report.json").write_text(json.dumps(report,indent=2)+"\n")
        (stage/"project.json").write_text(json.dumps({"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[{"id":"place","scene":"place-scene.json","start":0,"end":FRAMES}]},indent=2)+"\n")
        from anime_engine.timeline import Project
        Project(stage/"project.json")
        _rename_noreplace(stage,out)
    return out/"project.json"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out");a=p.parse_args();print(build(a.source,a.out))
