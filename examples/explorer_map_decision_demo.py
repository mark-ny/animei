"""Silent original map decision: downward gaze leads anticipation, contact and resolution."""
import argparse,json,math,shutil
from pathlib import Path
from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,matrix,multiply
from anime_engine.rig import point

FPS=24
FRAMES=132
TIP=(842,1564)
MARK=(530,1360)
GRIP=(365,1450)
RIG={"torso":(540,1490),"head":(540,1010),"right-upper":(710,1110),
     "right-lower":(800,1290),"right-hand":(825,1470)}

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":row[0],"value":row[1],"velocity":row[2] if len(row)>2 else 0} for row in rows]}

def face(pose,eyes,brows,mouth):
    return {"head-art":f"head-{pose}.png","eyes-art":f"eyes-{pose}-{eyes}.png",
            "brows-art":f"brows-{pose}-{brows}.png","mouth-art":f"mouth-{pose}-{mouth}.png"}

def make(source,out):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None);base.pop("audio",None)
    ids={l["id"]:l for l in base["layers"]}
    for name,pivot in RIG.items():
        if name not in ids or math.dist(ids[name]["pivot"],pivot)>1e-7:raise ValueError("registered artist pivot differs")
    def r(layer,rows,limits,speed):return curve(layer,"rotation",limits,speed,rows)
    curves=[
        # Eyes anticipate the visible head turn; the body follows later.
        r("head",[(0,0),(8,0),(24,8),(42,6),(65,5),(71,3),(84,-4),(99,-2),(116,0),(132,0)],[-8,10],70),
        r("torso",[(0,0),(12,0),(30,3),(51,2),(68,3),(80,0),(93,-3),(112,-1),(132,0)],[-5,5],30),
        curve("torso","y",[1482,1502],100,[(0,1490),(12,1493),(28,1500),(45,1497),(65,1499),(76,1493),(90,1485),(108,1490),(132,1490)]),
        r("right-upper",[(0,0),(12,4),(30,3),(47,2),(65,2),(79,-8),(93,-20),(109,-12),(125,0),(132,0)],[-28,10],130),
        r("right-lower",[(0,0),(12,6),(30,20),(47,75),(65,75),(79,40),(93,55),(109,40),(125,5),(132,0)],[-5,84],180),
        r("right-hand",[(0,0),(12,-4),(30,0),(47,24),(65,24),(79,5),(93,-10),(109,0),(132,0)],[-15,40],160),
    ]
    if "map-glow" in ids:
        curves.append(curve("map-glow","opacity",[0,1],4,[(0,0),(42,0),(52,.32),(65,.82),(76,.65),(93,.55),(132,.40)]))
    faces={
        "rest":face("attentive","neutral","neutral","X"),
        "look-down":face("attentive","look-down","neutral","X"),
        "concern":face("attentive","look-down","concerned","pressed"),
        "down-half":face("attentive","half","concerned","pressed"),
        "down-blink":face("attentive","closed","concerned","pressed"),
        "notice":face("attentive","look-down","raised","thoughtful"),
        "understand":face("attentive","look-down","raised","thoughtful"),
        "look-up":face("attentive","look-right","neutral","X"),
        "turn-half":face("attentive","half","neutral","X"),
        "turn-blink":face("attentive","closed","neutral","X"),
        "front-closed":face("front","closed","neutral","resolved"),
        "front-half":face("front","half","neutral","resolved"),
        "resolved":face("front","neutral","neutral","resolved"),
        "emphasis":face("front","neutral","raised","resolved"),
    }
    hands={name:f"hand-{name}.png" for name in ("rest","half","point","open")}
    assets={p for state in faces.values() for p in state.values()}|set(hands.values())
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    fc=[(0,"rest"),(7,"look-down"),(18,"concern"),(26,"down-half"),(28,"down-blink"),
        (30,"down-half"),(32,"concern"),(52,"notice"),(60,"understand"),(69,"look-up"),
        (80,"turn-half"),(82,"turn-blink"),(83,"front-closed"),(85,"front-half"),
        (87,"resolved"),(94,"emphasis"),(106,"resolved")]
    hc=[(0,"rest"),(30,"half"),(37,"point"),(77,"half"),(90,"open"),(111,"half"),(123,"rest")]
    events={}
    for f,s in fc:events.setdefault(f,{})["sets"]={"face":s}
    for f,s in hc:events.setdefault(f,{})["cels"]={"hand-art":{"state":s}}
    recipe={"version":1,"inbetweens":curves,"fk_grips":[
        {"upper":"right-upper","lower":"right-lower","hand":"right-hand",
         "follow":{"layer":"map-control","point":list(MARK)},"hand_point":list(TIP),
         "orientation_offset":100,"bend":1,"start_frame":33,"end_frame":79,
         "fade_in_frames":14,"fade_out_frames":14,
         "joint_limits":{"upper":[-35,35],"lower":[-10,85],"hand":[-30,45]}}],
        "performance":{"states":{"hand-art":hands},"cel_sets":{"face":faces},
            "cues":[{"frame":f,**event} for f,event in sorted(events.items())]},
        "camera_framing":{"knots":[{"frame":0,"focus":[540,960],"screen":[540,960],"scale":1},
            {"frame":66,"focus":[540,960],"screen":[540,960],"scale":1},
            {"frame":91,"focus":[540,960],"screen":[540,1000],"scale":1.10},
            {"frame":132,"focus":[540,960],"screen":[540,1000],"scale":1.10}]}}
    src=out/"decision-base.json";src.write_text(json.dumps(base,indent=2))
    rp=out/"decision-acting.json";rp.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rp,out/"decision-scene.json")
    s=Scene(compiled);contact=[];grips=[];joints=[];lengths=[];markers=[]
    for f in range(FRAMES+1):
        w=s.world_matrices(f/FPS)[0]
        if 47<=f<=65:contact.append(math.dist(point(w["right-hand"],*TIP),point(w["map-control"],*MARK)))
        grips.append(math.dist(point(w["left-hand"],*GRIP),point(w["map-control"],*GRIP)))
        a,b,c=[RIG[n] for n in ("right-upper","right-lower","right-hand")]
        u,v,h=[w[n] for n in ("right-upper","right-lower","right-hand")]
        pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
        joints.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
        lengths.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        if f in (0,7,18,32,47,52,65,69,83,94,106,132):
            markers.append({"frame":f,"head":point(w["head"],*RIG["head"]),
                "torso":point(w["torso"],*RIG["torso"]),"map":point(w["map-control"],*MARK),
                "fingertip":point(w["right-hand"],*TIP)})
    report={"frames":FRAMES,"point_hold_samples":len(contact),"max_point_error_px":max(contact),
            "grip_samples":len(grips),"max_grip_error_px":max(grips),"joint_checks":len(joints),
            "max_joint_gap_px":max(joints),"max_segment_error_px":max(lengths),"markers":markers}
    (out/"decision-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
