"""Validate and compile an artist's registered articulated part and variant library."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile

from PIL import ImageColor
from .core import (Scene, IDENTITY, MAX_TOTAL_PIXELS, MAX_FRAMES, fail, integer, number)
from .project_history import _direct_json, _canonical
from .registration import _png, _point
from .timeline import read_manifest, _stamp, MAX_MANIFEST_BYTES

MAX_CONTROLS=32
MAX_PARTS=64
MAX_VARIANTS=32
MAX_ANCHORS=16
MAX_CELS=1000
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _id(value,label):
    if not isinstance(value,str) or not _ID.fullmatch(value):fail(f"{label} must be a local ID")
    return value


def _order(value,parts):
    if (not isinstance(value,list) or len(value)!=len(parts) or any(not isinstance(x,str) for x in value) or
            len(set(value))!=len(value) or set(value)!=set(parts)):
        fail("draw_order must list every logical part exactly once, back to front")
    return list(value)


class RigParts:
    """Artist-specified full-canvas drawings, pivots, anchors and variants.

    A part's local drawing coordinates are the canonical canvas coordinate
    system. Null controls pivot in that system and are identity transforms at
    rest. An explicit anchor optionally references a control's pivot. This
    makes adjacent articulated part endpoints checkable before any animation.
    """
    def __init__(self,path):
        self.path=_direct_json(path);self.root=self.path.parent;self._spec_stamp=_stamp(self.path)
        data=read_manifest(self.path)
        if (not isinstance(data,dict) or set(data)!={"version","canvas","controls","parts","draw_order"} or
                type(data["version"]) is not int or data["version"]!=1):
            fail("rig-parts requires version 1, canvas, controls, parts and draw_order")
        c=data["canvas"]
        if (not isinstance(c,dict) or not {"width","height","fps","frames"}<=set(c)<={"width","height","fps","frames","background"}):
            fail("rig-parts canvas requires width, height, fps, frames, optionally background")
        self.width=integer(c["width"],"width",16,3840);self.height=integer(c["height"],"height",16,3840)
        self.size=self.width,self.height;self.fps=integer(c["fps"],"fps",1,60)
        self.frames=integer(c["frames"],"frames",1,min(MAX_FRAMES,300*self.fps))
        self.background=c.get("background","#10131c")
        if not isinstance(self.background,str) or len(self.background)>100:fail("background must be a color string")
        ImageColor.getcolor(self.background,"RGBA")
        self.controls={};raw=data["controls"]
        if not isinstance(raw,list) or not 1<=len(raw)<=MAX_CONTROLS:fail("rig-parts requires 1–32 controls")
        for row in raw:
            if not isinstance(row,dict) or not {"id","pivot"}<=set(row)<={"id","pivot","parent"}:
                fail("control requires id, pivot, optionally parent")
            ident=_id(row["id"],"control")
            if ident in self.controls:fail("duplicate control ID")
            control={"id":ident,"pivot":list(_point(row["pivot"],self.size,"control pivot"))}
            if "parent" in row:control["parent"]=_id(row["parent"],"parent control")
            self.controls[ident]=control
        for ident in self.controls:
            seen=set();cursor=ident
            while cursor is not None:
                if cursor in seen or cursor not in self.controls:fail("unknown or cyclic parent control")
                seen.add(cursor);cursor=self.controls[cursor].get("parent")
        raw=data["parts"]
        if not isinstance(raw,list) or not 1<=len(raw)<=MAX_PARTS or len(raw)+len(self.controls)>100:
            fail("rig-parts requires 1–64 parts and at most 100 total nodes")
        self.parts={};self._sources={};checks={};drawings=set()
        for row in raw:
            if (not isinstance(row,dict) or not {"id","drawing"}<=set(row)<={"id","drawing","control","anchors","variants"}):
                fail("part needs id, drawing, optional control, anchors and variants")
            ident=_id(row["id"],"part")
            if ident in self.parts or ident in self.controls:fail("duplicate part/control ID")
            if not isinstance(row["drawing"],str):fail("part drawing must be a local PNG path")
            part={"id":ident,"drawing":row["drawing"],"anchors":{},"variants":{}}
            if "control" in row:
                parent=_id(row["control"],"part control")
                if parent not in self.controls:fail("part has unknown control")
                part["control"]=parent
            anchors=row.get("anchors",[])
            if not isinstance(anchors,list) or len(anchors)>MAX_ANCHORS:fail("part supports up to 16 anchors")
            for anchor in anchors:
                if (not isinstance(anchor,dict) or not {"id","point"}<=set(anchor)<={"id","point","control","visible","max_error_px"}):
                    fail("anchor requires id and point, optional pivot control, visibility and tolerance")
                name=_id(anchor["id"],"anchor")
                if name in part["anchors"]:fail("duplicate part anchor")
                value={"id":name,"point":list(_point(anchor["point"],self.size,"anchor point")),"visible":anchor.get("visible",True)}
                if not isinstance(value["visible"],bool):fail("anchor visible must be boolean")
                if "control" in anchor:
                    control=_id(anchor["control"],"anchor pivot control")
                    if control not in self.controls:fail("anchor references an unknown pivot control")
                    value["control"]=control;value["max_error_px"]=number(anchor.get("max_error_px",0.75),"anchor max_error_px",0,16)
                elif "max_error_px" in anchor:fail("unbound anchor must not declare pivot tolerance")
                part["anchors"][name]=value
            variants=row.get("variants",[])
            if not isinstance(variants,list) or len(variants)>MAX_VARIANTS:fail("part supports up to 32 artist-drawn variants")
            entries=[{"id":"base","drawing":row["drawing"]}]+variants
            for i,variant in enumerate(entries):
                if (not isinstance(variant,dict) or not {"id","drawing"}<=set(variant)<={"id","drawing","anchors"} or
                        not isinstance(variant["drawing"],str)):
                    fail("variant requires id, drawing and optional explicit anchor overrides")
                vid=_id(variant["id"],"variant")
                if vid in part["variants"] or i and vid=="base":fail("duplicate or reserved variant ID")
                overrides=variant.get("anchors",{})
                if not isinstance(overrides,dict) or not set(overrides)<=set(part["anchors"]):fail("unknown variant anchor override")
                drawing=variant["drawing"];drawings.add(drawing)
                if len(drawings)*self.width*self.height>MAX_TOTAL_PIXELS:fail("rig art exceeds cumulative decoded pixel budget")
                points=[]
                for key,anchor in part["anchors"].items():
                    point=list(_point(overrides[key],self.size,"variant anchor") if key in overrides else anchor["point"])
                    report={"id":key,"point":point,"visible":anchor["visible"]}
                    if "control" in anchor:
                        report["control"]=anchor["control"]
                        owner=part.get("control")
                        report["relationship"]=("own" if owner==anchor["control"] else "child" if owner is not None and self.controls[anchor["control"]].get("parent")==owner else "reference")
                        error=math.dist(point,self.controls[anchor["control"]]["pivot"]);report["pivot_error_px"]=error
                        if error>anchor["max_error_px"]+1e-9:fail(f"part {ident} variant {vid} anchor {key} disagrees with control pivot")
                    points.append(report)
                    if anchor["visible"]:checks.setdefault(drawing,[]).append((ident,vid,report))
                part["variants"][vid]={"id":vid,"drawing":drawing,"anchors":points}
            self.parts[ident]=part
        self.order=_order(data["draw_order"],self.parts)
        # Validate one raster at a time, retaining stamps only. Explicit
        # per-variant anchors are alpha checked on their own drawing.
        for drawing in sorted(drawings):
            image,path,stamp=_png(self.root,drawing)
            if image.size!=self.size:fail(f"part {drawing} must preserve full-canvas registration")
            for ident,vid,report in checks.get(drawing,[]):
                alpha=image.getpixel(tuple(round(x) for x in report["point"]))[3];report["alpha"]=alpha
                if alpha<16:fail(f"part {ident} variant {vid} anchor {report['id']} is outside visible alpha")
            self._sources[drawing]=(path,stamp);del image
        self._check_revision()

    def _check_revision(self):
        if _stamp(self.path)!=self._spec_stamp:fail("rig-parts specification changed; reopen it")
        for drawing,(path,stamp) in self._sources.items():
            if (self.root/drawing).resolve(strict=True)!=path or _stamp(path)!=stamp:
                fail("rig drawing changed; reopen library")

    def summary(self):
        return {"valid":True,"size":list(self.size),"fps":self.fps,"frames":self.frames,
                "unique_drawings":len(self._sources),"controls":list(self.controls.values()),
                "draw_order":self.order,"parts":list(self.parts.values())}

    def scene_document(self,plan=None):
        self._check_revision()
        if plan is None:plan={"version":1}
        if (not isinstance(plan,dict) or not {"version"}<=set(plan)<={"version","cels","draw_order"} or
                type(plan["version"]) is not int or plan["version"]!=1):fail("rig plan needs version 1, optional cels and draw_order")
        order=_order(plan["draw_order"],self.parts) if "draw_order" in plan else self.order
        cels=plan.get("cels",{})
        if not isinstance(cels,dict) or not set(cels)<=set(self.parts):fail("rig plan has an unknown cel part")
        layers=[]
        for control in self.controls.values():
            x,y=control["pivot"];row={"id":control["id"],"pivot":[x,y],"transform":{"x":x,"y":y}}
            if "parent" in control:row["parent"]=control["parent"]
            layers.append(row)
        for depth,ident in enumerate(order):
            part=self.parts[ident];row={"id":ident,"z":depth}
            if "control" in part:row["parent"]=part["control"]
            if ident in cels:
                entries=cels[ident]
                if not isinstance(entries,list) or not 1<=len(entries)<=MAX_CELS:fail("rig cel plan requires 1–1000 exposures")
                previous=-1;compiled=[]
                for entry in entries:
                    if not isinstance(entry,dict) or set(entry)!={"frame","variant"} or not isinstance(entry["variant"],str) or entry["variant"] not in part["variants"]:
                        fail("cel exposure requires frame and known variant")
                    frame=integer(entry["frame"],"variant frame",0,self.frames-1)
                    if frame<=previous or previous<0 and frame!=0:fail("cel frames must strictly increase from zero")
                    compiled.append({"t":frame/self.fps,"asset":part["variants"][entry["variant"]]["drawing"]});previous=frame
                row["cels"]=compiled
            else:row["asset"]=part["drawing"]
            layers.append(row)
        return {"version":1,"canvas":{"width":self.width,"height":self.height,"fps":self.fps,
                                        "duration":self.frames/self.fps,"background":self.background},"layers":layers}


def compile_rig(specification,target,plan_path=None):
    rig=RigParts(specification);plan=None
    if plan_path is not None:
        plan_path=_direct_json(plan_path);plan_stamp=_stamp(plan_path);plan=read_manifest(plan_path)
    target=_direct_json(target,root=rig.root,existing=False)
    document=rig.scene_document(plan);payload=_canonical(document)
    if len(payload)>MAX_MANIFEST_BYTES:fail("compiled rig document exceeds 1 MiB")
    with tempfile.NamedTemporaryFile(dir=rig.root,prefix=".rig-parts-",suffix=".json",delete=False) as stream:
        temp=Path(stream.name)
        try:
            stream.write(payload);stream.flush();os.fsync(stream.fileno())
            checked=Scene(temp);world,_=checked.world_matrices(0,rest=True)
            if checked.frames!=rig.frames or checked.size!=rig.size or checked.fps!=rig.fps:fail("compiled rig timing or canvas mismatch")
            if any(any(abs(a-b)>1e-8 for a,b in zip(world[ident],IDENTITY)) for ident in rig.controls):
                fail("rig control rest transform is not a registered identity")
            rig._check_revision()
            if plan_path is not None and _stamp(plan_path)!=plan_stamp:fail("rig plan changed; retry")
            os.link(temp,target)
        finally:temp.unlink(missing_ok=True)
    return {"output":str(target),"valid":True,"frames":checked.frames,"size":list(checked.size),"fps":checked.fps,
            "layers":len(checked.layers),"rest_identity_controls":len(rig.controls)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="command",required=True)
    check=sub.add_parser("validate");check.add_argument("specification")
    compile=sub.add_parser("compile");compile.add_argument("specification");compile.add_argument("--out",required=True);compile.add_argument("--plan")
    args=parser.parse_args(argv)
    try:
        result=RigParts(args.specification).summary() if args.command=="validate" else compile_rig(args.specification,args.out,args.plan)
        print(json.dumps(result,indent=2,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:
        print(f"animei rig-parts: {exc}",file=sys.stderr);return 2


if __name__=="__main__":raise SystemExit(main())
