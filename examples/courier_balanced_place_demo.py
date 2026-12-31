"""Refined original courier: less crouch, tucked elbow and staggered retreat."""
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
STEPS=(("left",72,85,400),("right",88,101,550),("left",104,116,310))
LIMITS={"upper":[-85,85],"lower":[-105,105],"hand":[-85,85]}

def recipe(contact):
    u,l,h=contact
    def r(n,rows,limits=(-85,85),speed=180):return curve(n,"rotation",list(limits),speed,rows)
    curves=[
        # Subtle opening inspection, then forward weight transfer with a
        # shallower knee bend. Three short staggered steps replace two long
        # ones; support-side root position is authored independently.
        curve("pelvis","x",[400,630],240,[(0,575),(8,575),(18,580),(30,582),(48,585),(56,585),(65,592),(72,605),(85,550),(88,540),(101,490),(104,490),(116,440),(120,420)]),
        curve("pelvis","y",[1115,1170],220,[(0,1120),(8,1120),(18,1125),(30,1134),(48,1140),(56,1140),(65,1130),(72,1130),(85,1135),(88,1130),(101,1130),(104,1130),(116,1125),(120,1120)]),
        r("torso",[(0,0),(8,-2),(18,-3),(30,10),(48,24),(56,24),(65,12),(72,3),(85,0),(88,-3),(101,1),(104,1),(116,0),(120,0)],(-8,28),100),
        r("head",[(0,4),(8,9),(18,-9),(30,1),(40,6),(48,-2),(56,-2),(64,-6),(72,-4),(85,2),(88,4),(101,3),(116,0),(120,0)],(-12,14),140),
        r("right-upper",[(0,5),(8,1),(18,0),(30,1),(40,-3),(48,u),(56,u),(62,-2),(70,4),(85,5),(88,3),(101,0),(104,2),(116,0),(120,0)]),
        r("right-lower",[(0,78),(8,83),(18,72),(30,46),(40,27,),(48,l),(56,l),(62,20),(70,24),(85,12),(88,8),(101,5),(104,4),(116,0),(120,0)],(-12,90)),
        r("right-hand",[(0,-38),(8,-36),(18,-45),(30,-32),(40,-24),(48,h),(56,h),(62,-25),(70,-16),(85,0),(88,2),(101,0),(104,0),(116,0),(120,0)],(-65,20)),
        r("left-upper",[(0,0),(8,0),(18,-2),(30,-6),(40,-13),(48,-17),(56,-17),(65,-5),(72,1),(85,3),(88,-2),(101,3),(104,-2),(116,0),(120,0)],(-22,15)),
        r("left-lower",[(0,0),(8,0),(18,-5),(30,-8),(40,-12),(48,-15),(56,-15),(65,-12),(72,-8),(85,-3),(88,-5),(101,-2),(104,-4),(116,0),(120,0)],(-25,8)),
        r("left-hand",[(0,0),(18,3),(30,5),(48,5),(56,2),(65,8),(72,3),(85,0),(88,0),(101,0),(116,0),(120,0)],(-8,12)),
        curve("ground-shadow","x",[400,630],240,[(0,575),(18,580),(48,585),(56,585),(72,585),(85,545),(88,545),(101,475),(104,475),(116,430),(120,420)]),
        curve("ground-shadow","scale",[.9,1.3],2,[(0,1.03),(18,1.03),(48,1.08),(56,1.08),(72,1.03),(85,1.08),(88,1.08),(101,1.0),(104,1.0),(116,1),(120,1)])
    ]
    gait={"feet":{s:{"thigh":f"{s}-thigh","shin":f"{s}-shin","foot":f"{s}-foot",
        "sole":list(SOLE[s]),"point":list(START[s]),"bend":bend,"joint_limits":LIMITS}
        for s,bend in (("left",-1),("right",1))},"steps":[
        {"foot":s,"start_frame":a,"end_frame":b,"point":[x,1666],"lift":30 if s=="right" else 27,"pitch":-3 if s=="right" else 3}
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
    probe=recipe((-5,14,-23));g=grip()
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
    states=[(0,"inspect"),(11,"inspect-blink"),(13,"inspect"),(24,"anticipate"),(34,"bend"),
        (64,"bend-blink"),(66,"bend"),(70,"anticipate"),(96,"upright")]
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
        planted=[];sole_errors=[];swing=[];depth=[];grips=[];placed=[];prop_depth=[];joints=[];samples=[];angles=[]
        for f in range(FRAMES+1):
            w=scene.world_matrices(f/FPS)[0]
            for side,s in SOLE.items():
                m=w[side+"-foot"];q=point(m,*s)
                sole_errors.append(math.dist(q,point(w["grounded-sole-"+side],0,0)))
                expected=START[side]
                for foot,a,b,x in STEPS:
                    if foot==side:
                        if a<f<b:expected=None;swing.append(1666-q[1]);break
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
            knees=[scene.ids[side+"-shin"]["track"].evaluate(f/FPS)["rotation"] for side in ("left","right")]
            elbows=[]
            for side in ("left","right"):
                shoulder=point(w[side+"-upper"],*PIVOTS[side+"-upper"])
                elbow=point(w[side+"-lower"],*PIVOTS[side+"-lower"])
                elbows.append(elbow[0]-shoulder[0] if side=="right" else shoulder[0]-elbow[0])
            angles.append({"frame":f,"knee_rotation_deg":knees,"outward_elbow_px":elbows})
            if f in (0,8,18,24,30,37,48,56,57,64,72,79,85,88,95,101,104,110,116,119):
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
                "angles":angles,"note":"Original authored stylized 2D action, no dynamics or automatic anatomy."}
        (stage/"place-report.json").write_text(json.dumps(report,indent=2)+"\n")
        (stage/"project.json").write_text(json.dumps({"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[{"id":"place","scene":"place-scene.json","start":0,"end":FRAMES}]},indent=2)+"\n")
        from anime_engine.timeline import Project
        Project(stage/"project.json")
        _rename_noreplace(stage,out)
    return out/"project.json"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out");a=p.parse_args();print(build(a.source,a.out))
