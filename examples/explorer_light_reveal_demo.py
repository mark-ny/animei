"""Original native 3/4 turn, independently inked cels and lantern-lit door reveal."""
import argparse,copy,gc,json,math,shutil
from pathlib import Path

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,matrix,multiply
from anime_engine.rig import point

FPS=12
FRAMES=84
FIRST_CUT=36
SECOND_CUT=50
GRIP=(815,1035)
DOOR=(846,696)
LAMP=(862,1140)

def curve(layer,channel,limits,speed,rows):
    return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
            "knots":[{"frame":f,"value":v,"velocity":0} for f,v in rows]}

def face(direction,eyes,brows,mouth):
    return {"head-art":f"head-{direction}.png","eyes-art":f"eyes-{direction}-{eyes}.png",
            "brows-art":f"brows-{direction}-{brows}.png","mouth-art":f"mouth-{direction}-{mouth}.png",
            "face-light":f"face-light-{direction}.png"}

def make(source,out):
    source=Path(source).resolve()
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text())
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):
        raise ValueError("expected original native lit explorer fixture")
    ids={l["id"]:l for l in base["layers"]}
    required={"torso","head","right-upper","right-lower","right-hand","lantern-control",
              "head-art","eyes-art","brows-art","mouth-art","face-light","cloth-light",
              "sleeve-light","hand-light","sleeve-art","hand-art","lantern-glow","door-engraving","door-reveal"}
    if not required<=ids.keys():raise ValueError(f"missing source IDs: {required-ids.keys()}")
    def r(layer,rows,limits,speed):
        return curve(layer,"rotation",limits,speed,rows)
    curves=[
        r("torso",[(0,0),(7,1),(16,2),(28,-2),(36,-2),(50,-1),(64,1),(84,0)],[-4,4],25),
        r("head",[(0,0),(7,2),(14,4),(20,1),(28,-3),(36,-4),(50,-4),(62,-1),(84,0)],[-5,5],40),
        r("right-upper",[(0,0),(9,1),(16,-5),(24,-10),(32,-14),(36,-13),(50,-12),(64,-9),(84,-8)],[-15,3],45),
        curve("lantern-glow","opacity",[.1,1],5,[(0,.15),(14,.15),(20,.35),(30,.92),(36,.86),(50,.80),(64,.72),(84,.68)]),
        curve("face-light","opacity",[0,1],5,[(0,.12),(14,.12),(20,.3),(30,.90),(36,.82),(50,.76),(64,.66),(84,.60)]),
        curve("cloth-light","opacity",[0,1],5,[(0,.10),(14,.10),(20,.22),(30,.85),(36,.79),(50,.72),(64,.62),(84,.56)]),
        curve("sleeve-light","opacity",[0,1],5,[(0,.10),(14,.10),(20,.30),(30,.85),(36,.79),(50,.72),(64,.62),(84,.56)]),
        curve("hand-light","opacity",[0,1],5,[(0,.10),(14,.10),(20,.30),(30,.85),(36,.79),(50,.72),(64,.62),(84,.56)]),
        curve("door-reveal","opacity",[0,1],5,[(0,0),(23,0),(36,.34),(46,1),(50,.96),(64,.9),(84,.85)]),
    ]
    faces={
        "down":face("down","look-right","curious","neutral"),
        "down-half":face("down","half","curious","neutral"),
        "down-blink":face("down","closed","curious","neutral"),
        "mid":face("mid","look-right","curious","neutral"),
        "up":face("up","surprise","raised","wonder"),
        "settle":face("up","look-right","neutral","neutral"),
        "up-half":face("up","half","neutral","neutral"),
        "up-blink":face("up","closed","neutral","neutral"),
    }
    arms={"base":{"hand-art":ids["hand-art"]["asset"],"sleeve-art":ids["sleeve-art"]["asset"],
                  "hand-light":ids["hand-light"]["asset"],"sleeve-light":ids["sleeve-light"]["asset"]},
          "adjusted":{"hand-art":"hand-grip-adjusted.png","sleeve-art":"sleeve-adjusted.png",
                      "hand-light":"hand-light-adjusted.png","sleeve-light":"sleeve-light-adjusted.png"}}
    assets={p for bank in (faces,arms) for state in bank.values() for p in state.values()}
    assets.update(l["asset"] for l in base["layers"] if "asset" in l)
    for name in sorted(assets):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    # Source scenes contain exactly the exposures needed by the corresponding
    # trimmed shot, avoiding unrelated native art exhausting the asset budget.
    for name,states,face_cues,arm_cues,knots in (
        ("setup",["down","down-half","down-blink","mid"],
         [(0,"down"),(7,"down-half"),(8,"down-blink"),(9,"down-half"),(10,"down"),
          (14,"mid")],[(0,"base"),(22,"adjusted")],
         [(0,[540,960],1),(36,[540,980],1.04),(84,[540,980],1.04)]),
        ("reaction",["up","settle","up-half","up-blink"],
         [(0,"up"),(62,"settle"),(71,"up-half"),(72,"up-blink"),(73,"up-half"),(74,"settle")],
         [(0,"adjusted"),(76,"base")],
         [(0,[495,1090],1.24),(50,[495,1090],1.24),(62,[495,1080],1.22),(84,[500,1080],1.20)])
    ):
        shot=copy.deepcopy(base)
        if name=="reaction":
            # Initialize the matching up and adjusted artwork in the unused
            # pre-trim source portion as well; avoid loading down assets.
            initial=faces["up"]|arms["adjusted"]
            for l in shot["layers"]:
                if l["id"] in initial:l["asset"]=initial[l["id"]]
        events={}
        for f,state in face_cues:events.setdefault(f,{})["face"]=state
        for f,state in arm_cues:events.setdefault(f,{})["arm"]=state
        rec={"version":1,"inbetweens":curves,"performance":{"states":{},
             "cel_sets":{"face":{k:faces[k] for k in states},"arm":arms},
             "cues":[{"frame":f,"sets":sets} for f,sets in sorted(events.items())]},
             "camera_framing":{"knots":[{"frame":f,"focus":[540,960],"screen":xy,"scale":zoom} for f,xy,zoom in knots]}}
        src=out/f"{name}-base.json";src.write_text(json.dumps(shot,indent=2))
        rp=out/f"{name}-acting.json";rp.write_text(json.dumps(rec,indent=2))
        compile_file(src,rp,out/f"{name}-scene.json")
    # Genuine eyeline insert: no character artwork. Preserve the exact
    # stage's door/reveal and its time-dependent illumination.
    insert=copy.deepcopy(base)
    stage_ids={"depth-far","depth-mid","stage-far","stage-mid","door-engraving","door-reveal"}
    insert["layers"]=[l for l in insert["layers"] if l["id"] in stage_ids]
    # Same global source clock as adjacent shots. Door stays registered.
    rec={"version":1,"inbetweens":[c for c in curves if c["layer"]=="door-reveal"],
         "camera_framing":{"knots":[
             {"frame":0,"focus":[810,696],"screen":[540,960],"scale":2},
             {"frame":36,"focus":[810,696],"screen":[540,960],"scale":2},
             {"frame":50,"focus":[817,696],"screen":[540,960],"scale":2.07},
             {"frame":84,"focus":[817,696],"screen":[540,960],"scale":2.07}]}}
    src=out/"door-base.json";src.write_text(json.dumps(insert,indent=2))
    rp=out/"door-acting.json";rp.write_text(json.dumps(rec,indent=2))
    compile_file(src,rp,out/"door-scene.json")
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[
        {"id":"setup","scene":"setup-scene.json","start":0,"end":FIRST_CUT},
        {"id":"door","scene":"door-scene.json","start":FIRST_CUT,"end":SECOND_CUT},
        {"id":"reaction","scene":"reaction-scene.json","start":SECOND_CUT,"end":FRAMES}]}
    pp=out/"project.json";pp.write_text(json.dumps(project,indent=2))
    # Check eyeline cuts for the continuous story clock via the shared
    # doorway point and identical light opacity; no false match-on-action
    # claim across the deliberately different subject framing.
    cut_review=[]
    def door_state(name,frame):
        s=Scene(out/f"{name}-scene.json")
        w=s.world_matrices(frame/FPS)[0]
        result=(point(w["door-reveal"],*DOOR),s.ids["door-reveal"]["track"].evaluate(frame/FPS)["opacity"])
        del s;gc.collect()
        return result
    for a,b,f in (("setup","door",FIRST_CUT),("door","reaction",SECOND_CUT)):
        ap,aa=door_state(a,f);bp,ba=door_state(b,f)
        err=math.dist(ap,bp)
        ae=abs(aa-ba)
        if err>1e-6 or ae>1e-7:raise RuntimeError("doorway eyeline action clock mismatch")
        cut_review.append({"cut_frame":f,"door_anchor_error_px":err,"door_reveal_opacity_error":ae})
    gaps=[];angles=[];poses=[]
    for n,interval in (("setup",range(FIRST_CUT+1)),("reaction",range(SECOND_CUT,FRAMES+1))):
        s=Scene(out/f"{n}-scene.json")
        for f in interval:
            w=s.world_matrices(f/FPS)[0];h=w["right-hand"];l=w["lantern-control"]
            gaps.append(math.dist(point(h,*GRIP),point(l,*GRIP)))
            angles.append(abs(math.remainder(math.degrees(math.atan2(h[1],h[0])-math.atan2(l[1],l[0])),360)))
            poses.append({"frame":f,"lantern":point(l,*LAMP)})
        del s;gc.collect()
    (out/"acting-report.json").write_text(json.dumps({"grip_checks":len(gaps),"max_grip_gap_px":max(gaps),
        "max_grip_angle_error_deg":max(angles),"cut_review":cut_review,"lantern":poses},indent=2))
    return pp

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
