"""Artist-declared match-on-action checks across hard cuts in a local project."""
from __future__ import annotations

import argparse
import gc
import json
import math
from pathlib import Path
import sys

from .core import fail, integer, number, read_json
from .rig import point
from .timeline import Project


def _xy(value,label):
    if not isinstance(value,list) or len(value)!=2:fail(f"{label} requires [x,y]")
    return tuple(number(v,label,-1000000,1000000) for v in value)


def _side(spec):
    if not isinstance(spec,dict) or set(spec)-{"layer","point","registration"} or not {"layer","point"}<=spec.keys():
        fail("continuity marker side needs layer, point, optional registration")
    name=spec["layer"]
    if not isinstance(name,str) or not name:fail("continuity marker needs an existing layer ID")
    p=_xy(spec["point"],"continuity local point")
    reg=spec.get("registration",{"scale":1,"translate":[0,0]})
    if not isinstance(reg,dict) or set(reg)-{"scale","translate","rotation"} or not {"scale","translate"}<=reg.keys():
        fail("continuity registration needs scale, translate and optional rotation")
    scale=number(reg["scale"],"continuity registration scale",.01,100)
    trans=_xy(reg["translate"],"continuity registration translation")
    rotation=number(reg.get("rotation",0),"continuity registration rotation",-180,180)
    return name,p,scale,trans,rotation


def _reference(world,spec):
    name,p,scale,trans,rotation=spec
    if name not in world:fail(f"continuity marker layer does not exist: {name}")
    x,y=point(world[name],*p)
    x,y=x-trans[0],y-trans[1]
    c,s=math.cos(math.radians(rotation)),math.sin(math.radians(rotation))
    return ((c*x+s*y)/scale,(-s*x+c*y)/scale)


def _samples(project,shot,sides,frame,step):
    # Project revalidates dependency identity when loading. Only one
    # decoded scene is retained per side, even across different artwork.
    scene=project._load_source(project._checked_path(shot))
    first=scene.world_matrices(frame/project.fps)[0]
    if frame+step>scene.frames:step=-1
    second=scene.world_matrices((frame+step)/project.fps)[0]
    result=[]
    for spec in sides:
        p=_reference(first,spec)
        q=_reference(second,spec)
        result.append((p,tuple((v-u)/step for u,v in zip(p,q))))
    del scene,first,second
    gc.collect()
    return result,("forward" if step>0 else "backward")


def check_continuity(project_path,review):
    """Compare exact scene-space landmarks at reviewed hard cut boundaries.

    Registration describes a similarity from a shared reference space into
    each shot's pre-camera scene space. Metrics use shared reference pixels.
    No image comparison, collision detection or automatic marker discovery.
    """
    if not isinstance(review,dict) or set(review)!={"version","cuts"}:
        fail("continuity review requires version and cuts")
    integer(review["version"],"continuity version",1,1)
    rows=review["cuts"]
    if not isinstance(rows,list) or not 1<=len(rows)<=99:
        fail("continuity review requires 1-99 cut entries")
    project=Project(project_path)
    pairs={(a.id,b.id):(a,b) for a,b in zip(project.shots,project.shots[1:])}
    seen=set();reports=[];all_pass=True
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"outgoing","incoming","markers"}:
            fail("continuity cut needs outgoing, incoming and markers")
        ids=(row["outgoing"],row["incoming"])
        if not all(isinstance(x,str) for x in ids) or ids not in pairs or ids in seen:
            fail("continuity cuts must name unique adjacent project shots")
        seen.add(ids)
        outgoing,incoming=pairs[ids]
        if incoming.dissolve:
            fail("continuity match-on-action reviews only hard cuts, not dissolves")
        markers=row["markers"]
        if not isinstance(markers,list) or not 1<=len(markers)<=32:
            fail("continuity cut needs 1-32 markers")
        outgoing_specs=[];incoming_specs=[];thresholds=[];marker_ids=set()
        for marker in markers:
            if not isinstance(marker,dict) or set(marker)!={"id","out","in","position_tolerance","velocity_tolerance"}:
                fail("continuity marker requires id, out, in, position_tolerance and velocity_tolerance")
            name=marker["id"]
            if not isinstance(name,str) or not name or name in marker_ids:
                fail("continuity marker names must be nonempty and unique per cut")
            marker_ids.add(name)
            outgoing_specs.append(_side(marker["out"]));incoming_specs.append(_side(marker["in"]))
            thresholds.append((name,number(marker["position_tolerance"],"position tolerance",0,1000),
                               number(marker["velocity_tolerance"],"velocity tolerance",0,1000)))
        # Outgoing exclusive trim is the expected next instant, even when
        # at scene end (ordinary Track evaluates the held end exactly).
        left,mode=_samples(project,outgoing,outgoing_specs,outgoing.end,1)
        right,in_mode=_samples(project,incoming,incoming_specs,incoming.start,1)
        metrics=[]
        for (name,ptol,vtol),(p,v),(q,w) in zip(thresholds,left,right):
            position=math.dist(p,q);velocity=math.dist(v,w)
            ok=position<=ptol+1e-9 and velocity<=vtol+1e-9
            all_pass &= ok
            metrics.append({"id":name,"out_reference":p,"in_reference":q,
                            "position_error_px":position,"velocity_error_px_per_frame":velocity,
                            "position_tolerance":ptol,"velocity_tolerance":vtol,"pass":ok})
        reports.append({"outgoing":ids[0],"incoming":ids[1],"timeline_cut_frame":incoming.timeline_start,
                        "outgoing_last_frame":outgoing.end-1,"outgoing_expected_frame":outgoing.end,
                        "incoming_first_frame":incoming.start,"outgoing_velocity_sample":mode,
                        "incoming_velocity_sample":in_mode,"markers":metrics,
                        "pass":all(m["pass"] for m in metrics)})
    return {"project_frames":project.frames,"fps":project.fps,"reviewed_cuts":len(reports),
            "total_hard_cuts":sum(not b.dissolve for b in project.shots[1:]),
            "pass":all_pass,"cuts":reports,
            "note":"artist-declared local markers in shared reference space; match checks do not judge image or performance quality"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project");p.add_argument("--review",required=True)
    a=p.parse_args()
    try:
        report=check_continuity(Path(a.project),read_json(a.review))
        print(json.dumps(report,indent=2))
        return 0 if report["pass"] else 2
    except (OSError,ValueError,KeyError,TypeError) as exc:
        p.exit(2,f"continuity: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
