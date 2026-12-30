"""Register an artist's local cel drawing by explicit corresponding landmarks."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .core import MAX_FILE, MAX_ASSET_PIXELS, fail, number
from .project_bundle import _open_contained, _fdstamp, _rename_noreplace
from .project_history import _direct_json, _relative
from .timeline import read_manifest, _stamp

MAX_ANCHORS = 16
MAX_COMBINED_PIXELS = 24_000_000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}\Z")


def _png(root, name, max_pixels=MAX_ASSET_PIXELS):
    _relative(name)
    if len(name.encode("utf-8")) > 1024 or not name.lower().endswith(".png"):
        fail("registration artwork must be an ordinary local PNG")
    lexical = root/name
    path = lexical.resolve(strict=True)
    if path != lexical or not path.is_relative_to(root) or not path.is_file():
        fail("registration image must remain within the specification folder, without symlinks")
    stamp = _stamp(path)
    if stamp[2] > MAX_FILE:
        fail("registration image exceeds file size limit")
    with _open_contained(root, name) as source:
        if _fdstamp(source) != stamp:
            fail("registration image changed before validation")
        try:
            with Image.open(source) as image:
                if image.format != "PNG" or getattr(image, "n_frames", 1) != 1:
                    fail("registration requires single-frame PNG artwork")
                if (not 16 <= image.width <= 3840 or not 16 <= image.height <= 3840 or
                        image.width*image.height > min(MAX_ASSET_PIXELS,max_pixels)):
                    fail("registration image dimensions exceed engine limits")
                raster = image.convert("RGBA")
        except Image.DecompressionBombError as exc:
            raise ValueError("registration image exceeds safe image dimensions") from exc
        if _fdstamp(source) != stamp:
            fail("registration image changed during validation")
    if _stamp(path) != stamp or path.resolve(strict=True) != path:
        fail("registration image changed during validation")
    if raster.getbbox(alpha_only=True) is None:
        fail("registration image is completely transparent")
    return raster, path, stamp


def _point(values, size, label):
    if not isinstance(values, list) or len(values) != 2:
        fail(f"{label} must be [x,y] in pixel coordinates")
    return tuple(number(v, label, 0, bound-1) for v,bound in zip(values,size))


def _fit(anchors, tolerance):
    n = len(anchors)
    cx = sum(a["source"][0] for a in anchors)/n
    cy = sum(a["source"][1] for a in anchors)/n
    dx = sum(a["target"][0] for a in anchors)/n
    dy = sum(a["target"][1] for a in anchors)/n
    pairs = [(a["source"][0]-cx,a["source"][1]-cy,a["target"][0]-dx,a["target"][1]-dy)
             for a in anchors]
    spread = sum(x*x+y*y for x,y,_,_ in pairs)
    target_spread = sum(u*u+v*v for _,_,u,v in pairs)
    if spread < 4 or target_spread < 4:
        fail("landmarks are too close together for a stable registration")
    a = sum(x*u+y*v for x,y,u,v in pairs)/spread
    b = sum(x*v-y*u for x,y,u,v in pairs)/spread
    scale = math.hypot(a,b)
    if not 0.25 <= scale <= 4:
        fail("registration scale must be within 0.25–4; check landmark correspondences")
    tx,ty = dx-a*cx+b*cy, dy-b*cx-a*cy
    def apply(point):
        x,y=point
        return a*x-b*y+tx,b*x+a*y+ty
    results=[]
    for anchor in anchors:
        fitted=apply(anchor["source"])
        residual=math.dist(fitted,anchor["target"])
        results.append({**anchor,"fitted":list(fitted),"error_px":residual})
    worst=max(row["error_px"] for row in results)
    if worst > tolerance+1e-9:
        fail(f"registration residual {worst:.3f}px exceeds {tolerance:.3f}px; verify landmarks or redraw variant")
    return (a,b,tx,ty),apply,results,scale


class Registration:
    """One explicit, validated artist registration job. No automatic anatomy inference."""
    def __init__(self, specification):
        self.path = _direct_json(specification)
        self.root = self.path.parent
        self._stamp = _stamp(self.path)
        spec = read_manifest(self.path)
        if (not isinstance(spec, dict) or not {"version","reference","drawing","anchors"} <= set(spec) <=
                {"version","reference","drawing","anchors","max_error_px"} or
                type(spec["version"]) is not int or spec["version"] != 1):
            fail("registration requires version 1, reference, drawing, anchors and optional max_error_px")
        self.reference,self.reference_path,self.reference_stamp = _png(self.root,spec["reference"])
        self.drawing,self.drawing_path,self.drawing_stamp = _png(self.root,spec["drawing"],
            MAX_COMBINED_PIXELS-self.reference.width*self.reference.height)
        if self.reference.width*self.reference.height+self.drawing.width*self.drawing.height > MAX_COMBINED_PIXELS:
            fail("registration inputs exceed combined pixel budget")
        self.tolerance=number(spec.get("max_error_px",1.5),"max_error_px",0,32)
        raw=spec["anchors"]
        if not isinstance(raw,list) or not 2<=len(raw)<=MAX_ANCHORS:
            fail("registration needs 2–16 corresponding landmarks")
        anchors=[];ids=set();source_points=set();target_points=set()
        for row in raw:
            if (not isinstance(row,dict) or set(row)!={"id","source","target"} or
                    not isinstance(row["id"],str) or not _ID.fullmatch(row["id"]) or row["id"] in ids):
                fail("landmark requires a unique ID, source and target point")
            source=_point(row["source"],self.drawing.size,"source landmark")
            target=_point(row["target"],self.reference.size,"target landmark")
            if source in source_points or target in target_points:
                fail("landmarks must have unique source and target positions")
            ids.add(row["id"]);source_points.add(source);target_points.add(target)
            anchors.append({"id":row["id"],"source":list(source),"target":list(target)})
        # This positive-determinant fit never mirrors the drawing or shears it.
        self.coefficients,apply,self.anchors,self.scale=_fit(anchors,self.tolerance)
        x0,y0,x1,y1=self.drawing.getbbox(alpha_only=True)
        corners=[apply((x,y)) for x,y in ((x0,y0),(x1,y0),(x0,y1),(x1,y1))]
        left,top,right,bottom=(min(x for x,y in corners),min(y for x,y in corners),
                               max(x for x,y in corners),max(y for x,y in corners))
        # Conservative geometric bounding rectangle check. Refuse clipping
        # rather than silently cropping any nontransparent original content.
        if left < -1e-6 or top < -1e-6 or right > self.reference.width+1e-6 or bottom > self.reference.height+1e-6:
            fail("registered drawing alpha bounds extend beyond reference canvas; adjust registration")
        self.bounds=[left,top,right,bottom]
        self._check_revision()

    def _check_revision(self):
        if _stamp(self.path)!=self._stamp:
            fail("registration specification changed; reopen it")
        for path,stamp in ((self.reference_path,self.reference_stamp),(self.drawing_path,self.drawing_stamp)):
            if path.resolve(strict=True)!=path or _stamp(path)!=stamp:
                fail("registration artwork changed; reopen specification")

    def report(self):
        a,b,tx,ty=self.coefficients
        return {"valid":True,"reference":self.reference_path.relative_to(self.root).as_posix(),
                "drawing":self.drawing_path.relative_to(self.root).as_posix(),"canvas":list(self.reference.size),
                "source_size":list(self.drawing.size),"scale":self.scale,
                "rotation_degrees":math.degrees(math.atan2(b,a)),"translation":[tx,ty],
                "matrix":[a,-b,tx,b,a,ty],"max_error_px":max(x["error_px"] for x in self.anchors),
                "rms_error_px":math.sqrt(sum(x["error_px"]**2 for x in self.anchors)/len(self.anchors)),
                "tolerance_px":self.tolerance,"geometric_alpha_bounds":self.bounds,
                "landmarks":self.anchors}

    def aligned(self):
        self._check_revision()
        a,b,tx,ty=self.coefficients
        determinant=a*a+b*b
        inverse=(a/determinant,b/determinant,-(a*tx+b*ty)/determinant,
                 -b/determinant,a/determinant,(b*tx-a*ty)/determinant)
        result=self.drawing.transform(self.reference.size,Image.Transform.AFFINE,inverse,
                                      Image.Resampling.BICUBIC,fillcolor=(0,0,0,0))
        if result.getbbox(alpha_only=True) is None:
            fail("aligned cel is empty")
        self._check_revision()
        return result


def _review(registration, aligned):
    # One reference panel, one aligned overlay, one cel-only panel. The
    # review uses bounded thumbnails. The actual aligned PNG is full canvas.
    tile=(320,340); pad=12; header=64; footer=42
    width=3*tile[0]+4*pad;height=header+tile[1]+footer
    board=Image.new("RGB",(width,height),"#14202c");draw=ImageDraw.Draw(board)
    big=ImageFont.load_default(size=22);small=ImageFont.load_default(size=15);tiny=ImageFont.load_default(size=12)
    draw.text((pad,8),"CEL REGISTRATION / ARTIST REVIEW",font=big,fill="#f6f9fc")
    report=registration.report()
    draw.text((pad,37),f"{len(registration.anchors)} landmarks | Scale {report['scale']:.4f} | Rotation {report['rotation_degrees']:.2f} deg | Max residual {report['max_error_px']:.3f}px",
              font=small,fill="#b8d2dd")
    factor=min(tile[0]/registration.reference.width,tile[1]/registration.reference.height)
    size=(round(registration.reference.width*factor),round(registration.reference.height*factor))
    reference_thumb=registration.reference.resize(size,Image.Resampling.LANCZOS)
    cel_thumb=aligned.resize(size,Image.Resampling.LANCZOS)
    overlay=reference_thumb.copy()
    marking=cel_thumb.copy();marking.putalpha(marking.getchannel("A").point(lambda a:round(a*.78)))
    overlay.alpha_composite(marking)
    full=[reference_thumb,overlay,cel_thumb]
    labels=["REFERENCE / target landmarks","ALIGNED / fitted vs target","CEL ONLY / registered canvas"]
    for i,(raster,label) in enumerate(zip(full,labels)):
        x=pad+i*(tile[0]+pad);y=header
        draw.rectangle((x,y,x+tile[0]-1,y+tile[1]-1),fill="#213140",outline="#496371")
        small_image=raster
        sx=x+(tile[0]-small_image.width)//2;sy=y+(tile[1]-small_image.height)//2
        board.paste(small_image,(sx,sy),small_image)
        for index,anchor in enumerate(registration.anchors):
            def mark(point,color,radius):
                px=sx+point[0]*small_image.width/registration.reference.width;py=sy+point[1]*small_image.height/registration.reference.height
                draw.ellipse((px-radius,py-radius,px+radius,py+radius),outline=color,width=2)
                return px,py
            px,py=mark(anchor["target"],"#6df6cf",5)
            if i:
                mark(anchor["fitted"],"#ffd074",2)
            draw.text((px+7,py-13),str(index+1),font=tiny,fill="#fff5c5",stroke_width=1,stroke_fill="#111820")
        draw.text((x,y+tile[1]+8),label,font=small,fill="#f6f9fc")
    return board


def export(specification,target):
    target=Path(target).absolute()
    parent=target.parent.resolve(strict=True);target=parent/target.name
    if not parent.is_dir() or target.exists() or target.is_symlink():
        fail("registration output must be a fresh folder in an existing directory")
    registration=Registration(specification);aligned=registration.aligned()
    report=registration.report();report["raster_alpha_bounds"]=list(aligned.getbbox(alpha_only=True))
    review=_review(registration,aligned)
    with tempfile.TemporaryDirectory(dir=parent,prefix=".registration-") as staging:
        folder=Path(staging)/"registered";folder.mkdir(mode=0o700)
        aligned.save(folder/"aligned.png",format="PNG")
        review.save(folder/"review.png",format="PNG")
        (folder/"registration.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        registration._check_revision()
        _rename_noreplace(folder,target)
    return {"output":str(target),"aligned":str(target/"aligned.png"),"review":str(target/"review.png"),
            "report":str(target/"registration.json"),**report}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="command",required=True)
    check=sub.add_parser("inspect");check.add_argument("specification")
    align=sub.add_parser("align");align.add_argument("specification");align.add_argument("--out",required=True)
    args=parser.parse_args(argv)
    try:
        result=Registration(args.specification).report() if args.command=="inspect" else export(args.specification,args.out)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:
        print(f"animei registration: {exc}",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
