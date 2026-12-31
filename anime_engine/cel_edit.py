"""Non-destructive explicit held-cel intervals on an existing registered scene."""
from __future__ import annotations
import argparse
from bisect import bisect_right
import copy
import gc
import json
from pathlib import Path
import tempfile

from PIL import Image
from .core import Scene, fail, integer
from .project_bundle import _target, _rename_noreplace
from .project_history import _direct_json, _canonical, _digest, _publish, MAX_RECORD_BYTES
from .scene_revision import (_snapshot, _copy_and_fingerprint, _read_document,
                             review, MAX_FRAMES, MAX_WORK_PIXELS)

FORMAT="animei-held-cel-edit-plan-1"
MAX_INTERVALS=128
MAX_PINS=16
MAX_CELS=1000
PLAN_NAME="cel-edit-plan.json"


def _eligible(doc,source,layer):
    if not isinstance(layer,str) or not layer:
        fail("select an existing registered cel layer")
    row=next((r for r in doc["layers"] if r["id"]==layer),None)
    if (row is None or "cels" not in row or "mesh" in row or
            "asset" in row or "mouths" in row or row.get("matte_only")):
        fail("select a visible existing held-cel layer, not static, mouth cues, mesh or matte-only")
    if any(r.get("alpha_matte")==layer for r in doc["layers"]):
        fail("selected drawing also drives another layer matte; edit a standalone cel track")
    if not isinstance(row["cels"],list) or not 1<=len(row["cels"])<=MAX_CELS:
        fail("selected cel track exceeds 1000 events")
    events={}
    for event in row["cels"]:
        if (not isinstance(event,dict) or set(event)!={"t","asset"} or
                type(event["t"]) not in (int,float) or not isinstance(event["asset"],str)):
            fail("each selected cel event must contain time and asset only")
        at=round(event["t"]*source.fps)
        if not 0<=at<=source.frames or event["t"]!=at/source.fps or at in events:
            fail("held-cel edits require exact integer-frame events with unique times; no subframe snapping")
        events[at]=event["asset"]
    if 0 not in events:fail("held-cel track must start at frame zero")
    # Actual Scene has already loaded and validated every declared asset.
    # A same-layer drawing bank is eligible only if all are ordinary,
    # equally registered PNG rasters (no external names or mixed dimensions).
    assets={}
    for name in sorted(set(events.values())):
        if Path(name).suffix.lower()!=".png":
            fail("held-cel edit bank must use registered PNGs")
        with Image.open(source.root/name) as im:
            if im.format!="PNG" or getattr(im,"n_frames",1)!=1:
                fail("held-cel edit bank requires single-frame PNGs")
        assets[name]=source.image(name)
    sizes={im.size for im in assets.values()}
    if len(sizes)!=1:
        fail("held-cel bank requires equal local drawing dimensions")
    return row,dict(sorted(events.items())),assets,next(iter(sizes))


def _held(events,frame):
    times=list(events)
    return events[times[bisect_right(times,frame)-1]]


def _spans(events,frames):
    starts=list(events)
    return [{"start":a,"end":min(starts[i+1],frames) if i+1<len(starts) else frames,
             "asset":events[a]} for i,a in enumerate(starts) if a<frames]


def _pins(raw,size,assets):
    if not isinstance(raw,list) or not 1<=len(raw)<=MAX_PINS:
        fail("declare 1–16 solid artist registration pins")
    out=[];ids=set();points=set()
    for p in raw:
        if (not isinstance(p,dict) or set(p)!={"id","point"} or
                not isinstance(p["id"],str) or not p["id"] or len(p["id"])>64 or p["id"] in ids or
                not isinstance(p["point"],list) or len(p["point"])!=2):
            fail("pin requires a unique ID and integer local [x,y]")
        x,y=(integer(v,"pin coordinate",1,limit-2) for v,limit in zip(p["point"],size))
        if (x,y) in points:fail("duplicate registration pin")
        samples={}
        for name,im in sorted(assets.items()):
            alpha=im.getchannel("A").crop((x-1,y-1,x+2,y+2)).getextrema()[0]
            if alpha<128:fail("drawing lacks solid 3×3 registration pin "+p["id"]+": "+name)
            samples[name]=alpha
        out.append({"id":p["id"],"point":[x,y],"minimum_alpha_by_asset":samples})
        ids.add(p["id"]);points.add((x,y))
    return out


def _request(doc,source,request):
    if (not isinstance(request,dict) or set(request)!={"version","layer","intervals","pins","preview_frames"} or
            type(request["version"]) is not int or request["version"]!=1):
        fail("request requires version 1, layer, intervals, pins and preview_frames")
    layer=request["layer"];row,events,assets,size=_eligible(doc,source,layer)
    ops=request["intervals"]
    if not isinstance(ops,list) or not 1<=len(ops)<=MAX_INTERVALS:
        fail("request requires 1–128 explicit half-open frame intervals")
    parsed=[]
    for op in ops:
        if not isinstance(op,dict) or set(op)!={"start","end","asset"}:
            fail("interval requires start, end and existing asset")
        a=integer(op["start"],"start frame",0,source.frames-1)
        b=integer(op["end"],"end frame",a+1,source.frames)
        name=op["asset"]
        if not isinstance(name,str) or name not in assets:
            fail("choose an existing asset from this same selected layer")
        parsed.append((a,b,name))
    parsed.sort(key=lambda v:v[0])
    if any(x[1]>y[0] for x,y in zip(parsed,parsed[1:])):
        fail("edit intervals must not overlap")
    before=[_held(events,f) for f in range(source.frames+1)]
    desired=before.copy();participating=set()
    for a,b,name in parsed:
        if all(v==name for v in before[a:b]):
            fail("each requested interval must change a held drawing")
        participating.update(before[a:b]);participating.add(name)
        desired[a:b]=[name]*(b-a)
    pins=_pins(request["pins"],size,{n:assets[n] for n in participating})
    # Retain every source event outside selected intervals, including a
    # redundant hold or terminal event. Add starts and explicit restoration
    # at each end, without shifting one frame or changing other tracks.
    result={f:v for f,v in events.items() if not any(a<=f<b for a,b,_ in parsed)}
    starts={a for a,_,_ in parsed}
    for a,b,name in parsed:
        result[a]=name
        if b not in starts and b not in result and desired[b]!=name:
            result[b]=desired[b]
    result=dict(sorted(result.items()))
    if len(result)>MAX_CELS:fail("edited held-cel track exceeds 1000 events")
    after=[_held(result,f) for f in range(source.frames+1)]
    if after!=desired:
        fail("held-cel edit would alter undeclared or terminal exposure")
    changed=[f for f in range(source.frames) if before[f]!=after[f]]
    ranges=[]
    for f in changed:
        if ranges and ranges[-1][1]==f:ranges[-1][1]=f+1
        else:ranges.append([f,f+1])
    previews=request["preview_frames"]
    if (not isinstance(previews,list) or not 1<=len(previews)<=MAX_FRAMES or
            any(type(f) is not int for f in previews) or len(set(previews))!=len(previews)):
        fail("preview_frames requires 1–8 distinct integer frames")
    for f in previews:integer(f,"preview frame",0,source.frames-1)
    if not set(previews)&set(changed):
        fail("preview at least one frame whose drawing changes")
    if 2*source.width*source.height*len(previews)>MAX_WORK_PIXELS:
        fail("selected native preview frames exceed review budget")
    out=copy.deepcopy(doc)
    new=next(r for r in out["layers"] if r["id"]==layer)
    new["cels"]=[{"t":f/source.fps,"asset":name} for f,name in result.items()]
    # Only the selected cels field is structurally eligible for change.
    proof=copy.deepcopy(out);next(r for r in proof["layers"] if r["id"]==layer)["cels"]=copy.deepcopy(row["cels"])
    if proof!=doc:fail("held-cel edit changed an unselected source field")
    facts={"layer":layer,"local_size":list(size),
           "before":_spans(events,source.frames),"after":_spans(result,source.frames),
           "before_terminal_asset":before[-1],"after_terminal_asset":after[-1],
           "changed_ranges":ranges,"changed_frame_count":len(changed),
           "unchanged_frame_count":source.frames-len(changed),
           "pins":pins}
    return out,facts


def _plan(doc,staged,files,request):
    s=Scene(staged)
    revised,facts=_request(doc,s,request)
    plan={"format":FORMAT,"source":staged.name,"files":files,
          "fps":s.fps,"frames":s.frames,"size":list(s.size),"request":request,"exposure":facts}
    plan["sha256"]=_digest(plan)
    if len(_canonical(plan))>MAX_RECORD_BYTES:fail("held-cel edit plan exceeds record budget")
    del s;gc.collect()
    return plan,revised


def inspect(scene,layer):
    with tempfile.TemporaryDirectory(prefix=".cel-edit-inspect-") as td:
        a,doc,files,staged=_snapshot(scene,Path(td)/"source")
        s=Scene(staged);_,events,assets,size=_eligible(doc,s,layer)
        result={"source":a.name,"source_sha256":files[a.name]["sha256"],
                "layer":layer,"fps":s.fps,"frames":s.frames,"canvas":list(s.size),
                "local_size":list(size),"assets":[{"asset":n,"sha256":files[n]["sha256"]} for n in sorted(assets)],
                "exposures":_spans(events,s.frames),"terminal_asset":_held(events,s.frames)}
        if _copy_and_fingerprint(a.parent,files)!=files:fail("source changed during inspection")
        return result


def create_plan(scene,request_path,target):
    target=_direct_json(target,existing=False);request_path=_direct_json(request_path)
    if request_path.stat().st_size>128*1024:fail("held-cel request exceeds byte limit")
    request,reqhash=_read_document(request_path)
    with tempfile.TemporaryDirectory(prefix=".cel-edit-plan-") as td:
        a,doc,files,staged=_snapshot(scene,Path(td)/"source")
        plan,revised=_plan(doc,staged,files,request)
        staged.write_bytes(_canonical(revised));Scene(staged)
        if _copy_and_fingerprint(a.parent,files)!=files or _read_document(request_path)[1]!=reqhash:
            fail("source or request changed during planning")
        _publish(plan,target)
    return plan


def apply(scene,plan_path,target):
    target=_target(target,folder=True);plan_path=_direct_json(plan_path)
    if plan_path.stat().st_size>MAX_RECORD_BYTES:fail("held-cel plan exceeds record budget")
    supplied,planhash=_read_document(plan_path)
    if not isinstance(supplied,dict) or supplied.get("format")!=FORMAT:fail("expected a generated held-cel edit plan")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".cel-edit-") as td:
        stage=Path(td)/"result";a,doc,files,staged=_snapshot(scene,stage)
        expected,revised=_plan(doc,staged,files,supplied.get("request"))
        if _canonical(expected)!=_canonical(supplied):fail("plan differs from source or explicit edits; regenerate")
        for name in (PLAN_NAME,"before-after"):
            if (stage/name).exists():fail("source dependency conflicts with edit output filename")
        staged.write_bytes(_canonical(revised));Scene(staged)
        _publish(expected,stage/PLAN_NAME)
        # Existing native pixel/pose review provides actual source and
        # output evidence. Unedited preview frames must be pixel-exact.
        visual=review(a,staged,expected["request"]["preview_frames"],stage/"before-after")
        structure=visual["structure"]
        if (structure["added_layers"] or structure["removed_layers"] or structure["layer_order_changed"] or structure["scene_fields_changed"] or
                [(r["layer"],r["changed_fields"]) for r in structure["changed_layers"]]!=[(expected["exposure"]["layer"],["cels"])]):
            fail("native revision contains an unexpected structural edit")
        changed=expected["exposure"]["changed_ranges"]
        for r in visual["frames"]:
            edited=any(a0<=r["frame"]<b0 for a0,b0 in changed)
            if not edited and r["before_rgba_sha256"]!=r["after_rgba_sha256"]:
                fail("unedited preview frame differs")
            if r["pose"]["changed_controls"]:fail("held-cel edit changed evaluated pose")
        if _copy_and_fingerprint(a.parent,files)!=files or _read_document(plan_path)[1]!=planhash:
            fail("source or plan changed during application")
        _rename_noreplace(stage,target)
    return {"valid":True,"scene":str(target/staged.name),"plan_sha256":expected["sha256"],
            "review":str(target/"before-after"),"changed_ranges":expected["exposure"]["changed_ranges"]}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="command",required=True)
    i=subs.add_parser("inspect");i.add_argument("scene");i.add_argument("--layer",required=True)
    q=subs.add_parser("plan");q.add_argument("scene");q.add_argument("request");q.add_argument("--out",required=True)
    a=subs.add_parser("apply");a.add_argument("scene");a.add_argument("plan");a.add_argument("--out",required=True)
    args=p.parse_args(argv)
    try:
        if args.command=="inspect":result=inspect(args.scene,args.layer)
        elif args.command=="plan":result=create_plan(args.scene,args.request,args.out)
        else:result=apply(args.scene,args.plan,args.out)
        print(json.dumps(result,indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:
        print("animei held-cel-edit: "+str(exc));return 2

if __name__=="__main__":raise SystemExit(main())
