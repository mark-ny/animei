"""Build an original three-shot discovery edit from registered medium and insert art."""
import argparse
import copy
import json
from pathlib import Path
import shutil

from anime_engine.acting import compile_file
from anime_engine.core import local_file
from anime_engine.continuity import check_continuity
from explorer_discovery_demo import make as make_medium, TIP, TOUCH, WRIST

FPS=24
REG={"scale":3.5,"translate":[-1420,-927.5]}
INSERT_TIP=[361.5,462]
INSERT_WRIST=[216.47185884314877,503.56125927577773]


def prepare_medium(source,dir,active_prop=None):
    source=Path(source).resolve()
    make_medium(source,dir)
    directory=Path(dir)
    base_path=directory/"discovery-base.json"
    base=json.loads(base_path.read_text())
    recipe=json.loads((directory/"discovery-acting.json").read_text())
    # Beyond the outgoing trim, hold the contact until reaction begins.
    # This is one source performance, cut with two independent cameras.
    for curve in recipe["inbetweens"]:
        name=curve["layer"]
        if name in ("right-upper","right-lower","right-hand"):
            for knot in curve["knots"]:
                knot["frame"]={82:92,98:108,112:118}.get(knot["frame"],knot["frame"])
        elif name=="torso":
            for k in curve["knots"]:k["frame"]={82:92,98:108}.get(k["frame"],k["frame"])
        elif name=="prop-glow":
            curve["knots"]=[{"frame":0,"value":.12},{"frame":54,"value":.12},
                            {"frame":88,"value":.92},{"frame":120,"value":.92}]
        elif name=="head":
            curve["limits"]=[-6,8]
            curve["knots"]=[{"frame":0,"value":0},{"frame":10,"value":2},
                            {"frame":24,"value":5},{"frame":54,"value":5},
                            {"frame":88,"value":-4},{"frame":95,"value":-5},
                            {"frame":106,"value":2},{"frame":120,"value":0}]
    performance=recipe["performance"]
    # An original held gasp drawing (no speech/audio) makes reaction
    # legible in the closer frame. Eye and hand timing remain independent.
    mouth=next(l for l in base["layers"] if l["id"]=="mouth-art")
    for state in ("D","X"):
        name=f"mouth-{state}.png";shutil.copy2(local_file(source.parent,name),directory/name)
    performance["states"]["mouth-art"]={"rest":mouth["asset"],"gasp":"mouth-D.png"}
    if active_prop:
        active=Path(active_prop).resolve()
        dst=directory/"prop-active.png";shutil.copy2(active,dst)
        prop=next(l for l in base["layers"] if l["id"]=="prop")
        performance["states"]["prop"]={"quiet":prop["asset"],"active":"prop-active.png"}
    # Preserve gaze and hand opening at approach; restructure the
    # reaction so the cut begins on wide eyes and raised brows.
    cues=[c for c in performance["cues"] if c["frame"]<54]
    def cue(frame,items):
        cues.append({"frame":frame,"cels":{name:{"state":state} for name,state in items.items()}})
    reaction={"eyes-art":"right","brows-art":"raised","mouth-art":"gasp"}
    if active_prop:reaction["prop"]="active"
    cue(88,reaction)
    cue(94,{"eyes-art":"neutral"})
    cue(97,{"eyes-art":"half","mouth-art":"rest"})
    cue(98,{"eyes-art":"closed"})
    cue(100,{"eyes-art":"half"})
    cue(102,{"eyes-art":"neutral","brows-art":"curious"})
    cue(109,{"hand-art":"relaxed"})
    cue(116,{"brows-art":"neutral"})
    performance["cues"]=cues
    # Both edited medium scene documents compile from the identical base.
    setup=copy.deepcopy(recipe)
    setup_path=directory/"setup-acting.json";setup_path.write_text(json.dumps(setup,indent=2))
    compile_file(base_path,setup_path,directory/"setup-scene.json")
    reaction_recipe=copy.deepcopy(recipe)
    reaction_recipe["camera_framing"]={"keep_canvas_covered":True,"knots":[
        {"frame":0,"focus":[320,210],"screen":[285,245],"scale":1.48},
        {"frame":88,"focus":[320,210],"screen":[285,245],"scale":1.48},
        {"frame":104,"focus":[320,210],"screen":[290,248],"scale":1.46},
        {"frame":120,"focus":[320,210],"screen":[300,250],"scale":1.40}]}
    reaction_path=directory/"reaction-acting.json";reaction_path.write_text(json.dumps(reaction_recipe,indent=2))
    compile_file(base_path,reaction_path,directory/"reaction-scene.json")
    return directory


def prepare_insert(source,directory):
    source=Path(source).resolve();directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    base=json.loads(source.read_text());base["canvas"].update(fps=FPS,duration=40/FPS)
    base.pop("camera",None)
    paths=set()
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
        if "cels" in layer:paths.update(c["asset"] for c in layer["cels"])
    for name in paths:
        dest=directory/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    def curve(layer,channel,limits,speed,rows):
        return {"layer":layer,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":a,"value":b} for a,b in rows]}
    curves=[
        curve("needle-control","rotation",[0,95],240,[(0,0),(4,0),(23,85),(40,85)]),
        curve("compass-glow","opacity",[0,1],4,[(0,.12),(5,.12),(16,.95),(24,.80),(34,.92),(40,.92)]),
    ]
    if any(l["id"]=="direction-ray" for l in base["layers"]):
        curves.append(curve("direction-ray","opacity",[0,1],4,[(0,0),(9,0),(20,.85),(30,.75),(40,.6)]))
    recipe={"version":1,"inbetweens":curves,
            "camera_framing":{"knots":[{"frame":0,"focus":[400,350],"screen":[400,350],"scale":1},
                                       {"frame":40,"focus":[400,350],"screen":[400,350],"scale":1.05}]}}
    src=directory/"insert-base.json";src.write_text(json.dumps(base,indent=2))
    rec=directory/"insert-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    return compile_file(src,rec,directory/"insert-scene.json")


def finish(out):
    out=Path(out)
    project={"version":1,"canvas":{"width":640,"height":800,"fps":FPS},"shots":[
        {"id":"setup","scene":"medium/setup-scene.json","start":0,"end":54},
        {"id":"insert","scene":"insert/insert-scene.json","start":0,"end":34},
        {"id":"reaction","scene":"medium/reaction-scene.json","start":88,"end":120}]}
    project_file=out/"project.json";project_file.write_text(json.dumps(project,indent=2))
    def marker(name,medium_layer,medium_point,insert_layer,insert_point,reverse=False,tol=.001):
        a={"layer":medium_layer,"point":list(medium_point)}
        b={"layer":insert_layer,"point":list(insert_point),"registration":REG}
        return {"id":name,"out":b if reverse else a,"in":a if reverse else b,
                "position_tolerance":tol,"velocity_tolerance":.001}
    def markers(reverse):
        return [marker("fingertip","right-hand",TIP,"hand-close-control",INSERT_TIP,reverse),
                marker("wrist","right-hand",WRIST,"hand-close-control",INSERT_WRIST,reverse),
                marker("compass_center","prop",(520,365),"needle-control",(400,350),reverse)]
    review={"version":1,"cuts":[{"outgoing":"setup","incoming":"insert","markers":markers(False)},
                                {"outgoing":"insert","incoming":"reaction","markers":markers(True)}]}
    review_file=out/"continuity-review.json";review_file.write_text(json.dumps(review,indent=2))
    report=check_continuity(project_file,review)
    (out/"continuity-report.json").write_text(json.dumps(report,indent=2))
    if not report["pass"]:raise ValueError("artist-declared match-on-action review failed")
    return project_file


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("medium");p.add_argument("insert");p.add_argument("out")
    p.add_argument("--active-prop")
    a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    prepare_medium(a.medium,out/"medium",a.active_prop)
    prepare_insert(a.insert,out/"insert")
    print(finish(out))


if __name__=="__main__":main()
