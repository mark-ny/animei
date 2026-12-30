"""Original silent three-shot manipulation: align a brass dial, unlock, react."""
import argparse,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.continuity import check_continuity
from anime_engine.shot_match import compare
from anime_engine.core import Scene,local_file
from anime_engine.rig import point
from PIL import Image

FPS=24
FRAMES=120
CUT1,CUT2=40,80
DIAL=(530,1360)
TIP=(842,1564)
GRIP=(365,1450)
REG={"scale":3,"translate":[-970,-3020]}
RIG={"torso":(540,1490),"head":(540,1010),"right-upper":(710,1110),
     "right-lower":(800,1290),"right-hand":(825,1470)}
DIAL_MOTION=[(0,0),(34,0),(43,12),(51,27),(58,35),(120,35)]
REVEAL=[(0,0),(55,0),(62,.92),(73,1),(120,.72)]

def registered(xy):return [3*xy[0]-970,3*xy[1]-3020]

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}

def face(pose,eyes,brows,mouth):
    return {"head-art":f"head-{pose}-base.png","head-shadow":f"head-shadow-{pose}.png",
            "head-highlight":f"head-highlight-{pose}.png","head-line":f"head-line-{pose}.png",
            "eyes-art":f"eyes-{pose}-{eyes}.png","brows-art":f"brows-{pose}-{brows}.png",
            "mouth-art":f"mouth-{pose}-{mouth}.png"}

def source_copy(source,out,extra=()):
    source=Path(source).resolve()
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None);base.pop("audio",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):
        raise ValueError("expected native original lockbox artwork")
    assets=set(extra)
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for l in base["layers"]:
        assets.update(c["asset"] for c in l.get("cels",[]))
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        origin=local_file(source.parent,name)
        if dest.exists():
            if dest.read_bytes()!=origin.read_bytes():raise ValueError(f"conflicting source asset: {name}")
        else:shutil.copy2(origin,dest)
    return base

def compile_named(base,recipe,out,name):
    src=out/f"{name}-base.json";src.write_text(json.dumps(base,indent=2))
    rp=out/f"{name}-acting.json";rp.write_text(json.dumps(recipe,indent=2))
    return compile_file(src,rp,out/f"{name}-scene.json")

def make(medium,insert,out):
    out=Path(out)
    if out.exists() and any(out.iterdir()):raise ValueError("choose an empty output directory")
    out.mkdir(parents=True,exist_ok=True)
    faces={
        "rest":face("attentive","neutral","neutral","X"),
        "inspect":face("attentive","look-down","concerned","pressed"),
        "focus":face("attentive","look-down","neutral","thoughtful"),
        "notice":face("attentive","wonder","raised","thoughtful"),
        "turn-half":face("attentive","half","neutral","X"),
        "turn-closed":face("attentive","closed","neutral","X"),
        "front-closed":face("front","closed","neutral","resolved"),
        "front-half":face("front","half","neutral","resolved"),
        "resolved":face("front","neutral","neutral","resolved"),
    }
    hands={name:f"hand-{name}.png" for name in ("rest","half","key","open")}
    assets={p for state in faces.values() for p in state.values()}|set(hands.values())
    base=source_copy(medium,out,assets)
    ids={l["id"]:l for l in base["layers"]}
    for name,pivot in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:raise ValueError("registered artist pivot differs")
    if math.dist(ids["dial-control"]["pivot"],DIAL)>1e-8 or ids["dial-control"]["parent"]!="map-control":
        raise ValueError("medium dial registration differs")
    def r(layer,rows,limits,speed):return curve(layer,"rotation",limits,speed,rows)
    def op(layer,rows):return curve(layer,"opacity",[0,1],8,rows)
    curves=[
        r("head",[(0,0),(8,0),(21,8),(34,5),(58,5),(74,2),(84,-6),(95,-3),(106,0),(120,0)],[-8,10],80),
        # Keep the actual prop reference stationary across both cuts. The
        # head continues acting independently; only the hidden camera changes.
        r("torso",[(0,0),(9,0),(20,2),(28,0),(86,0),(100,-2),(120,0)],[-3,3],40),
        curve("torso","y",[1480,1500],100,[(0,1490),(10,1490),(20,1498),(28,1490),(86,1490),(100,1485),(120,1490)]),
        r("right-upper",[(0,0),(10,0),(24,2),(28,1),(58,5),(84,5),(94,-8),(105,-5),(120,0)],[-12,15],100),
        r("right-lower",[(0,0),(10,0),(24,72),(28,80),(58,56),(84,56),(94,35),(105,22),(120,0)],[-2,85],220),
        r("right-hand",[(0,0),(10,0),(24,12),(28,9),(58,60),(84,60),(94,8),(105,0),(120,0)],[-4,65],200),
        r("dial-control",DIAL_MOTION,[0,35],100),
        op("lock-indicator",REVEAL),op("lock-seam",REVEAL),
    ]
    for n,low,high in (("map-glow",.05,.75),
                        ("head-shadow",.95,.65),("head-highlight",.3,.8),
                        ("cloth-reflected",.02,.65),("right-hand-reflected",.02,.68)):
        if n in ids:curves.append(op(n,[(f,low+(high-low)*v) for f,v in REVEAL]))
    fc=[(0,"rest"),(8,"inspect"),(27,"focus"),(79,"notice"),(87,"turn-half"),
        (89,"turn-closed"),(90,"front-closed"),(92,"front-half"),(94,"resolved")]
    hc=[(0,"rest"),(15,"half"),(25,"key"),(87,"half"),(93,"open"),(106,"half"),(115,"rest")]
    events={}
    for f,s in fc:events.setdefault(f,{})["sets"]={"face":s}
    for f,s in hc:events.setdefault(f,{})["cels"]={"hand-art":{"state":s}}
    recipe={"version":1,"inbetweens":curves,"fk_grips":[
        {"upper":"right-upper","lower":"right-lower","hand":"right-hand",
         "follow":{"layer":"dial-control","point":list(DIAL)},"hand_point":list(TIP),
         "orientation_offset":90,"bend":1,"start_frame":12,"end_frame":98,
         "fade_in_frames":16,"fade_out_frames":14,
         "joint_limits":{"upper":[-20,25],"lower":[-10,90],"hand":[-20,75]}}],
        "performance":{"states":{"hand-art":hands},"cel_sets":{"face":faces},
          "cues":[{"frame":f,**event} for f,event in sorted(events.items())]},
        "camera_framing":{"knots":[{"frame":0,"focus":[540,960],"screen":[540,960],"scale":1},
            {"frame":40,"focus":[540,960],"screen":[540,960],"scale":1},
            {"frame":80,"focus":[540,960],"screen":[540,995],"scale":1.10},
            {"frame":120,"focus":[540,960],"screen":[540,995],"scale":1.10}]}}
    compiled=compile_named(base,recipe,out,"medium")

    close=source_copy(insert,out)
    close_ids={l["id"]:l for l in close["layers"]}
    pin=registered(DIAL)
    for n in ("dial-control","insert-hand"):
        if math.dist(close_ids[n]["pivot"],pin)>1e-8:raise ValueError("insert pivot differs")
    # Independently inked insert; identical control clock and rigid rotation
    # about the registered contact point. The box stays closed throughout.
    close_curves=[r("dial-control",DIAL_MOTION,[0,35],100),
                  r("insert-hand",DIAL_MOTION,[0,35],100),
                  op("lock-indicator",REVEAL),op("lock-seam",REVEAL)]
    if "lock-glow" in close_ids:
        close_curves.append(op("lock-glow",[(f,.05+.70*v) for f,v in REVEAL]))
    close_recipe={"version":1,"inbetweens":close_curves, "camera_framing":{"knots":[
        {"frame":0,"focus":[540,1060],"screen":[540,930],"scale":1.18},
        {"frame":120,"focus":[540,1060],"screen":[540,930],"scale":1.18}]}}
    close_path=compile_named(close,close_recipe,out,"insert")
    pins={
        "medium-key-tip":("hand-key.png",TIP),
        "insert-key-tip":(close_ids["insert-hand-art"]["asset"],pin),
        "insert-wrist":(close_ids["insert-hand-art"]["asset"],(902,1009)),
        "insert-support":(close_ids["support-hand-art"]["asset"],registered(GRIP)),
    }
    alpha={}
    for name,(asset,xy) in pins.items():
        with Image.open(out/asset) as im:
            value=im.convert("RGBA").getpixel(tuple(round(n) for n in xy))[3]
        if value<128:raise ValueError(f"artist pin not covered by actual ink: {name}")
        alpha[name]=value
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[
        {"id":"setup","scene":"medium-scene.json","start":0,"end":CUT1},
        {"id":"insert","scene":"insert-scene.json","start":CUT1,"end":CUT2},
        {"id":"reaction","scene":"medium-scene.json","start":CUT2,"end":FRAMES}]}
    pp=out/"project.json";pp.write_text(json.dumps(project,indent=2))
    # Fixed bezel/case landmarks and rotating central contact are distinct.
    # Canonical registration is supplied by the source artist; not fitted
    # after observing motion or guessed from unrelated frames.
    markers=[
        ("knob-pin","dial-control",DIAL,"dial-control"),
        ("bezel-top","dial-bezel",(530,1332),"dial-bezel"),
        ("bezel-right","dial-bezel",(558,1360),"dial-bezel"),
        ("support","map-control",GRIP,"box-body"),
        ("key-contact","right-hand",TIP,"insert-hand"),
        ("turning-knob-mark","dial-control",(538,1360),"dial-control"),
        ("wrist-pin","right-hand",RIG["right-hand"],"insert-hand"),
    ]
    # For the hand contact the insert local point is the registered knob,
    # not the untransformed medium bind-space fingertip.
    def ip(name,xy):
        if name=="wrist-pin":
            # Neutral medium wrist is a rotated bind-space offset from the
            # fingertip, not a directly transformed bind-position point.
            dx=RIG["right-hand"][0]-TIP[0];dy=RIG["right-hand"][1]-TIP[1]
            return registered((DIAL[0]-dy,DIAL[1]+dx))
        return registered(DIAL if name=="key-contact" else xy)
    def pair(n,ml,mp,il,direction):
        left={"layer":ml,"point":list(mp)}
        right={"layer":il,"point":ip(n,mp),"registration":REG}
        if direction:return {"id":n,"out":left,"in":right,"position_tolerance":1e-5,"velocity_tolerance":1e-5}
        return {"id":n,"out":right,"in":left,"position_tolerance":1e-5,"velocity_tolerance":1e-5}
    review={"version":1,"cuts":[{"outgoing":a,"incoming":b,"markers":[pair(*m,forward) for m in markers]}
                                 for a,b,forward in (("setup","insert",True),("insert","reaction",False))]}
    rev=out/"continuity.json";rev.write_text(json.dumps(review,indent=2))
    cr=check_continuity(pp,review)
    if not cr["pass"]:raise RuntimeError("cut registration or timing drift")
    (out/"continuity-report.json").write_text(json.dumps(cr,indent=2))
    # Screen-space similarity fit on actual visible fixed landmarks (three
    # non-collinear bezel pins + one support pin) at the shared boundary
    # instant. Do not count the same contact point twice.
    for label,at,forward in (("in",CUT1,True),("out",CUT2,False)):
        a,b=("medium-scene.json","insert-scene.json") if forward else ("insert-scene.json","medium-scene.json")
        anchors=[]
        for n,ml,mp,il in markers[:4]:
            left={"layer":ml,"point":list(mp)};right={"layer":il,"point":ip(n,mp)}
            anchors.append({"id":n,"outgoing":left if forward else right,"incoming":right if forward else left})
        spec={"version":1,"outgoing":{"scene":a,"frame":at},"incoming":{"scene":b,"frame":at},
                "anchors":anchors,"max_error_px":1e-5}
        # camera matrix can differ substantially; compare fits exact
        # projected landmarks through the artist-declared registration.
        m=out/f"match-{label}.json";m.write_text(json.dumps(spec,indent=2))
        report,_=compare(m);(out/f"match-{label}-report.json").write_text(json.dumps(report,indent=2))
    # Continuous contact, orientation and joint integrity.
    s=Scene(compiled);i=Scene(close_path);grips=[];contacts=[];angles=[];joints=[];close_gaps=[]
    for f in range(FRAMES+1):
        w=s.world_matrices(f/FPS)[0];q=i.world_matrices(f/FPS)[0]
        grips.append(math.dist(point(w["map-control"],*GRIP),point(w["left-hand"],*GRIP)))
        close_gaps.append(math.dist(point(q["dial-control"],*pin),point(q["insert-hand"],*pin)))
        if 28<=f<=84:
            contacts.append(math.dist(point(w["right-hand"],*TIP),point(w["dial-control"],*DIAL)))
            h,d=w["right-hand"],w["dial-control"]
            angles.append(abs(math.remainder(math.degrees(math.atan2(h[1],h[0])-math.atan2(d[1],d[0]))-90,360)))
        u,v,h=[w[n] for n in ("right-upper","right-lower","right-hand")]
        for j,k,p in ((u,v,RIG["right-lower"]),(v,h,RIG["right-hand"])):
            joints.append(math.dist(point(j,*p),point(k,*p)))
    velocity=[]
    for f in (CUT1,CUT2):
        a,b=s.world_matrices(f/FPS)[0],s.world_matrices((f+1)/FPS)[0]
        c,d=i.world_matrices(f/FPS)[0],i.world_matrices((f+1)/FPS)[0]
        mp=(538,1360);ipoint=registered(mp)
        p,q=point(a["dial-control"],*mp),point(b["dial-control"],*mp)
        r,t=point(c["dial-control"],*ipoint),point(d["dial-control"],*ipoint)
        mv=[y-x for x,y in zip(p,q)];iv=[(y-x)/3 for x,y in zip(r,t)]
        velocity.append({"frame":f,"medium_px_per_frame":mv,"insert_reference_px_per_frame":iv,
                         "speed_px_per_frame":math.hypot(*mv),"error_px_per_frame":math.dist(mv,iv)})
    if velocity[0]["speed_px_per_frame"]<=.01:raise RuntimeError("first cut has no actual knob motion")
    report={"frames":FRAMES,"artist_pin_alpha":alpha,"cut_knob_velocities":velocity,"medium_grip_checks":len(grips),"medium_grip_max_px":max(grips),
        "medium_key_checks":len(contacts),"medium_key_max_px":max(contacts),
        "medium_orientation_max_deg":max(angles),"insert_pin_checks":len(close_gaps),
        "insert_pin_max_px":max(close_gaps),"joint_checks":len(joints),"max_joint_gap_px":max(joints)}
    (out/"lockbox-report.json").write_text(json.dumps(report,indent=2))
    return pp

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("medium");p.add_argument("insert");p.add_argument("out")
    a=p.parse_args();print(make(a.medium,a.insert,a.out))
