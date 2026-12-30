"""Original lockbox lighting edit: delay the reveal without retiming the grip."""
import argparse
import json
from pathlib import Path

from anime_engine.core import Scene
from anime_engine.keyframe_edit import create_plan, apply

TRACKS=("lock-seam","lock-indicator","lock-glow")


def make(scene,out):
    scene=Path(scene).resolve()
    out=Path(out)
    if out.exists():raise ValueError("choose a new example directory")
    s=Scene(scene)
    if s.fps!=24 or s.frames!=120 or s.size!=(1080,1920):
        raise ValueError("expected the original native lockbox insert from explorer_lockbox_demo")
    ops=[]
    # Hold until after the turn settles; delay six frames, then recover by
    # frame 76 so the outgoing cut at 80 retains its original opacity.
    # Explicit existing numeric keys only; no baked grip/control recompile.
    for layer in TRACKS:
        track=s.ids[layer]["track"]
        for f in range(56,76):
            old=track.evaluate(f/s.fps)["opacity"]
            delayed=track.evaluate((f-6)/s.fps)["opacity"]
            blend=min(1,max(0,(f-69)/6))
            blend=blend*blend*(3-2*blend)
            value=delayed+(old-delayed)*blend
            if abs(old-value)>1e-10:
                ops.append({"op":"set","layer":layer,"channel":"opacity","frame":f,"value":value})
    del s
    out.mkdir(parents=True)
    request=out/"lighting-edit-request.json"
    request.write_text(json.dumps({"version":1,"operations":ops,"preview_frames":[54,62,68,78]},indent=2))
    plan=out/"lighting-edit-plan.json";create_plan(scene,request,plan)
    result=apply(scene,plan,out/"revision")
    # New independent one-shot preview project reuses the exact original
    # close-up duration from the prior three-shot project.
    project={"version":1,"canvas":{"width":1080,"height":1920,"fps":24},"shots":[
        {"id":"edited-insert","scene":Path(result["scene"]).name,"start":40,"end":80}]}
    destination=out/"revision"/"preview-project.json"
    with destination.open("x") as f:json.dump(project,f,indent=2)
    return destination

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("scene");p.add_argument("out")
    a=p.parse_args();print(make(a.scene,a.out))
