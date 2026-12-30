"""Explicit, non-destructive local keyframe edit plans for existing scenes."""
from __future__ import annotations

import argparse
import copy
import gc
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw

from .core import DEFAULT, EASINGS, Scene, Track, fail, integer, number
from .project_bundle import _target, _rename_noreplace
from .project_history import _direct_json, _digest, _publish, _canonical, MAX_RECORD_BYTES
from .scene_revision import (_snapshot, _copy_and_fingerprint, _read_document,
                             review, MAX_FRAMES, MAX_WORK_PIXELS)
from .timeline import read_manifest

FORMAT = "animei-keyframe-edit-plan-1"
MAX_OPERATIONS = 1000
MAX_TRACKS = 8
MAX_PLAN_KEYS = 4000
FRAME_EPSILON = 1e-7


def _frame(time, fps):
    frame = round(time*fps)
    return frame if abs(time*fps-frame) <= FRAME_EPSILON else None


def _keys(layer, channel, fps):
    return [{"row": i, "frame": _frame(row["t"], fps), "time": row["t"],
             "value": row[channel], "ease": row.get("ease", "smooth")}
            for i, row in sorted(enumerate(layer.get("keyframes", [])), key=lambda x:x[1]["t"])
            if channel in row]


def _channel(scene, layers, layer, channel):
    if not isinstance(layer, str) or layer not in layers:
        fail("edit requires an existing layer ID")
    if not isinstance(channel, str) or channel not in DEFAULT:
        fail("edit requires a numeric transform channel")
    if "weights" in layers[layer].get("mesh", {}):
        fail("animate weighted mesh controls, not the mesh layer")
    # IK may overwrite a numeric rotation track at evaluation time.
    if channel == "rotation" and any(layer in (r["upper"], r["lower"]) for r in scene.get("ik", [])):
        fail("IK rotation is controlled by the target; edit the target instead")
    return layer, channel


def _select(rows, layer, channel, frame):
    candidates = [r for r in rows if r["frame"] == frame]
    if len(candidates) != 1:
        fail(f"{layer}.{channel}: select one explicit integer-frame key at {frame}")
    return candidates[0]


def _request(scene_doc, source, request):
    """Resolve all operations against the original source, then apply atomically."""
    if (not isinstance(request, dict) or set(request) != {"version","operations","preview_frames"} or
            type(request["version"]) is not int or request["version"] != 1):
        fail("request requires version 1, operations and preview_frames")
    operations = request["operations"]
    if not isinstance(operations,list) or not 1 <= len(operations) <= MAX_OPERATIONS:
        fail("request requires 1–1000 explicit operations")
    frames = request["preview_frames"]
    if not isinstance(frames,list) or not 1 <= len(frames) <= MAX_FRAMES or any(type(f) is not int for f in frames) or len(set(frames)) != len(frames):
        fail("preview_frames requires 1–8 distinct integer frames")
    for f in frames:integer(f,"preview frame",0,source.frames-1)
    if 2*source.width*source.height*len(frames)>MAX_WORK_PIXELS:
        fail("selected native before/after frames exceed review budget")
    original = {l["id"]:l for l in scene_doc["layers"]}
    selected = {}
    processed = set()
    changes = {}
    for op in operations:
        if not isinstance(op,dict):fail("operation must be an object")
        common = {"op","layer","channel","frame"}
        name = op.get("op")
        if name in ("move","copy"):
            if set(op)!=common|{"to"}:fail("move/copy requires layer, channel, frame and to")
        elif name == "set":
            if not common <= set(op) <= common|{"value","ease"} or not set(op)&{"value","ease"}:
                fail("set requires layer, channel, frame and value or ease")
        else:fail("supported operations are set, move and copy")
        pair = _channel(scene_doc, original, op.get("layer"), op.get("channel"))
        layer,channel=pair
        frame=integer(op.get("frame"),"key frame",0,source.frames)
        if pair not in selected:
            selected[pair]=_keys(original[layer],channel,source.fps)
            if len(selected)>MAX_TRACKS:fail("choose at most eight layer/channel tracks")
        row=_select(selected[pair],layer,channel,frame)
        marker=(pair,row["row"])
        if marker in processed:fail("one operation per selected source key")
        processed.add(marker)
        replacement={"time":row["time"],"frame":frame,"value":row["value"],"ease":row["ease"]}
        if name in ("move","copy"):
            dest=integer(op["to"],"destination key frame",0,source.frames)
            if dest==frame:fail("destination must differ from source")
            if name=="move" and frame==0:fail("cannot move frame-zero key; set or copy it")
            replacement["time"]=dest/source.fps;replacement["frame"]=dest
        else:
            if "value" in op:
                lo,hi={"scale":(.01,16),"opacity":(0,1)}.get(channel,(-100000,100000))
                replacement["value"]=number(op["value"],channel,lo,hi)
            if "ease" in op:
                mode=op["ease"]
                if not isinstance(mode,str) or mode not in EASINGS:fail("invalid easing")
                replacement["ease"]=mode
            if replacement["value"]==row["value"] and replacement["ease"]==row["ease"]:
                fail("set must change value or easing")
        changes.setdefault(pair,[]).append((row,replacement,name))
    if sum(len(v) for v in selected.values())>MAX_PLAN_KEYS:
        fail("selected channels contain too many explicit keys for one plan")

    # Each selected channel is independent even if multiple values shared a
    # source JSON row and its interpolation mode.
    changed=copy.deepcopy(scene_doc)
    new_layers={l["id"]:l for l in changed["layers"]}
    additions={}
    removals={}
    report=[]
    for pair in sorted(changes):
        layer,channel=pair
        affected=changes[pair]
        removed={old["row"] for old,_,op in affected if op!="copy"}
        retained=[r for r in selected[pair] if r["row"] not in removed]
        times=[r["time"] for r in retained]
        for old,new,op in affected:
            # The frame grid tolerance also catches near-grid source keys;
            # do not create a numerically adjacent accidental duplicate.
            if any(abs(t-new["time"])*source.fps <= FRAME_EPSILON for t in times):
                fail(f"{layer}.{channel}: destination occupied at frame {new['frame']}")
            times.append(new["time"])
            additions.setdefault(layer,[]).append({"t":new["time"],channel:new["value"],"ease":new["ease"]})
            if op!="copy":removals.setdefault(layer,{}).setdefault(old["row"],set()).add(channel)
    for layer, rows in additions.items():
        current=new_layers[layer].get("keyframes",[])
        stripped=[]
        for i,row in enumerate(current):
            if i in removals.get(layer,{}):
                retained={k:v for k,v in row.items() if k not in removals[layer][i]}
                if retained.keys()-{"t","ease"}:stripped.append(retained)
            else:stripped.append(row)
        new_layers[layer]["keyframes"]=stripped+sorted(rows,key=lambda r:(r["t"],next(k for k in r if k not in {"t","ease"})))
    for pair in sorted(changes):
        layer,channel=pair
        before=selected[pair];after=_keys(new_layers[layer],channel,source.fps)
        # Row indices are implementation details, not edit semantics.
        clean=lambda values:[{k:v for k,v in r.items() if k!="row"} for r in values]
        report.append({"layer":layer,"channel":channel,"before":clean(before),"after":clean(after)})
    return changed,report


def _plan(doc, staged, files, request):
    source=Scene(staged)
    revised,channels=_request(doc,source,request)
    plan={"format":FORMAT,"source":staged.name,"files":files,"fps":source.fps,
          "frames":source.frames,"size":list(source.size),"request":request,"channels":channels}
    plan["sha256"]=_digest(plan)
    del source;gc.collect()
    return plan,revised


def inspect(scene, layer, channel):
    with tempfile.TemporaryDirectory(prefix=".keyframe-inspect-") as td:
        a,doc,files,staged=_snapshot(scene,Path(td)/"source")
        s=Scene(staged)
        layers={l["id"]:l for l in doc["layers"]}
        _channel(doc,layers,layer,channel)
        result={"source":a.name,"source_sha256":files[a.name]["sha256"],"layer":layer,
                "channel":channel,"fps":s.fps,"frames":s.frames,
                "base_value":s.ids[layer]["track"].base[channel],
                "explicit_keys":[{k:v for k,v in r.items() if k!="row"} for r in _keys(layers[layer],channel,s.fps)]}
        if _copy_and_fingerprint(a.parent,files)!=files:fail("source changed during inspection")
        return result


def create_plan(scene, request_path, target):
    target=_direct_json(target,existing=False)
    request=read_manifest(_direct_json(request_path))
    with tempfile.TemporaryDirectory(prefix=".keyframe-plan-") as td:
        a,doc,files,staged=_snapshot(scene,Path(td)/"source")
        plan,revised=_plan(doc,staged,files,request)
        # Validate actual proposed Scene, not just the numeric edit document.
        staged.write_text(json.dumps(revised,ensure_ascii=False,allow_nan=False),encoding="utf-8")
        Scene(staged)
        if _copy_and_fingerprint(a.parent,files)!=files:fail("source changed during planning")
        _publish(plan,target)
    return plan


def _timeline(plan, before, after, output):
    """Read-only sampled curve sheet, with exact native frame index labels."""
    channels=plan["channels"];frames=plan["frames"];fps=plan["fps"]
    first,second=({l["id"]:l for l in d["layers"]} for d in (before,after))
    image=Image.new("RGB",(1080,72+144*len(channels)),"#101a25")
    draw=ImageDraw.Draw(image)
    draw.text((18,12),"KEYFRAME EDIT / evaluated curve samples",fill="#e3f0f5")
    draw.text((18,34),"before = blue   after = amber   diamonds = explicit keys",fill="#a8c1d4")
    sample=sorted(set(round(i*frames/min(800,frames)) for i in range(min(800,frames)+1)))
    for i,row in enumerate(channels):
        y=72+i*144;channel=row["channel"];layer=row["layer"]
        tracks=[Track(d[layer].get("transform"),d[layer].get("keyframes"),frames/fps) for d in (first,second)]
        values=[[t.evaluate(f/fps)[channel] for f in sample] for t in tracks]
        extrema=[v for a in values for v in a]
        extrema.extend(k["value"] for n in ("before","after") for k in row[n])
        lo,hi=min(extrema),max(extrema)
        if hi-lo<1e-9:lo-=.5;hi+=.5
        draw.text((18,y+2),f"{layer[:68]}.{channel}   [{lo:.4g} … {hi:.4g}]",fill="#e3f0f5")
        x0,x1=70,1054;yt,yb=y+28,y+112
        def xy(t,v):return (x0+(x1-x0)*t/frames,yb-(yb-yt)*(v-lo)/(hi-lo))
        for f in sorted(set(round(k*frames/4) for k in range(5))):
            x,_=xy(f,lo);draw.line((x,yt,x,yb),fill="#30404f");draw.text((x-5,yb+4),str(f),fill="#a8c1d4")
        for n,points,col in zip(("before","after"),values,("#72a8df","#ffb66c")):
            draw.line([xy(f,v) for f,v in zip(sample,points)],fill=col,width=2)
            for k in row[n]:
                x,z=xy(k["time"]*fps,k["value"])
                draw.polygon([(x,z-3),(x+3,z),(x,z+3),(x-3,z)],fill=col)
    image.save(output,format="PNG")


def apply(scene, plan_path, target):
    target=_target(target,folder=True)
    plan_path=_direct_json(plan_path)
    if plan_path.stat().st_size>MAX_RECORD_BYTES:fail("edit plan exceeds record byte limit")
    supplied, _=_read_document(plan_path)
    if not isinstance(supplied,dict) or supplied.get("format")!=FORMAT:
        fail("expected generated edit plan")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".keyframe-edit-") as td:
        stage=Path(td)/"result"
        a,doc,files,staged=_snapshot(scene,stage)
        expected,revised=_plan(doc,staged,files,supplied.get("request"))
        if _canonical(expected)!=_canonical(supplied):fail("plan differs from source or explicit edits; regenerate it")
        for name in ("keyframe-edit-plan.json","keyframe-timeline.png","before-after"):
            if (stage/name).exists():fail("source dependency conflicts with edit output filename")
        staged.write_text(json.dumps(revised,ensure_ascii=False,allow_nan=False,indent=2)+"\n",encoding="utf-8")
        Scene(staged)
        _publish(expected,stage/"keyframe-edit-plan.json")
        _timeline(expected,doc,revised,stage/"keyframe-timeline.png")
        # Reuse the existing actual native pixel review rather than creating
        # another conflicting image/diff implementation.
        review(a,staged,expected["request"]["preview_frames"],stage/"before-after")
        if _copy_and_fingerprint(a.parent,files)!=files:fail("source changed during editing")
        if _canonical(_read_document(plan_path)[0])!=_canonical(supplied):fail("edit plan changed during application")
        _rename_noreplace(stage,target)
    return {"valid":True,"scene":str(target/staged.name),"plan_sha256":expected["sha256"],
            "review":str(target/"before-after"),"timeline":str(target/"keyframe-timeline.png")}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("inspect");p.add_argument("scene");p.add_argument("--layer",required=True);p.add_argument("--channel",required=True)
    p=sub.add_parser("plan");p.add_argument("scene");p.add_argument("request");p.add_argument("--out",required=True)
    p=sub.add_parser("apply");p.add_argument("scene");p.add_argument("plan");p.add_argument("--out",required=True)
    a=parser.parse_args(argv)
    try:
        if a.command=="inspect":result=inspect(a.scene,a.layer,a.channel)
        elif a.command=="plan":result=create_plan(a.scene,a.request,a.out)
        else:result=apply(a.scene,a.plan,a.out)
        print(json.dumps(result,indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(f"animei keyframe-edit: {exc}",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
