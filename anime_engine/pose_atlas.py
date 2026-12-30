"""Artist-authored registered multi-pose layer library, review, and exposure export."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image, ImageColor, ImageDraw, ImageFont

from .core import Scene, fail, integer, number, MAX_TOTAL_PIXELS, MAX_FRAMES
from .exposure_sheet import ExposureSheet, MAX_TOTAL_EXPOSURES
from .project_bundle import _rename_noreplace
from .project_history import _direct_json, _canonical
from .registration import _png, _point
from .timeline import read_manifest, _stamp, MAX_MANIFEST_BYTES

MAX_POSES=16
MAX_PARTS=24
MAX_LANDMARKS=24
MAX_REVIEW_POSES=8
MAX_REVIEW_WORK_PIXELS=128_000_000
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _id(value,label):
    if not isinstance(value,str) or not _ID.fullmatch(value):fail(f"{label} must be a local ID (1–64 characters)")
    return value


def _note(value):
    if not isinstance(value,str) or len(value)>1000:fail("pose note must be text up to 1000 characters")
    return value


class PoseAtlas:
    """A bounded set of independent full-canvas artist drawings.

    Logical part IDs are stable across poses, while their depth order and
    unlocked drawing choices may change. Fixed landmarks are declared by
    the artist, not inferred from artwork. Verify coordinate drift and
    require a visible alpha sample on each declared landmark's own layer.
    """
    def __init__(self,path):
        self.path=_direct_json(path);self.root=self.path.parent;self._atlas_stamp=_stamp(self.path)
        data=read_manifest(self.path)
        if (not isinstance(data,dict) or set(data)!={"version","canvas","locked_layers","landmarks","poses"} or
                type(data["version"]) is not int or data["version"]!=1):
            fail("pose atlas requires version 1, canvas, locked_layers, landmarks and poses")
        c=data["canvas"]
        if (not isinstance(c,dict) or not {"width","height","fps"}<=set(c)<={"width","height","fps","background"}):
            fail("pose atlas canvas requires width, height, fps, optionally background")
        self.width=integer(c["width"],"width",16,3840);self.height=integer(c["height"],"height",16,3840)
        self.size=self.width,self.height;self.fps=integer(c["fps"],"fps",1,60)
        self.background=c.get("background","#10131c")
        if not isinstance(self.background,str) or len(self.background)>100:fail("background must be a color string")
        ImageColor.getcolor(self.background,"RGBA")
        locked=data["locked_layers"]
        if not isinstance(locked,list) or not 1<=len(locked)<=MAX_PARTS:fail("select 1–24 locked logical layers")
        self.locked={_id(p,"locked layer") for p in locked}
        if len(self.locked)!=len(locked):fail("duplicate locked layer ID")
        landmarks=data["landmarks"]
        if not isinstance(landmarks,list) or not 2<=len(landmarks)<=MAX_LANDMARKS:fail("pose atlas needs 2–24 landmarks")
        self.landmarks={}
        for item in landmarks:
            if (not isinstance(item,dict) or not {"id","layer"}<=set(item)<={"id","layer","fixed","max_drift_px"}):
                fail("landmark requires id and layer, optionally fixed position and tolerance")
            ident=_id(item["id"],"landmark")
            if ident in self.landmarks:fail("duplicate landmark ID")
            row={"id":ident,"layer":_id(item["layer"],"landmark layer")}
            if "fixed" in item:
                row["fixed"]=list(_point(item["fixed"],self.size,"fixed landmark"))
                row["max_drift_px"]=number(item.get("max_drift_px",1.0),"max_drift_px",0,32)
            elif "max_drift_px" in item:fail("moving landmark must not declare fixed-position tolerance")
            self.landmarks[ident]=row
        if not any("fixed" in row for row in self.landmarks.values()):fail("pose atlas needs at least one fixed registration landmark")
        poses=data["poses"]
        if not isinstance(poses,list) or not 2<=len(poses)<=MAX_POSES:fail("pose atlas requires 2–16 artist-authored poses")
        self.poses={};self._locked_assets={};part_set=None;checks={};drawings=set()
        for item in poses:
            if (not isinstance(item,dict) or not {"id","layers","landmarks"}<=set(item)<={"id","layers","landmarks","note"}):
                fail("pose requires id, ordered layers, landmarks and optional note")
            ident=_id(item["id"],"pose")
            if ident in self.poses:fail("duplicate pose ID")
            layers=item["layers"]
            if not isinstance(layers,list) or not 1<=len(layers)<=MAX_PARTS:fail("pose requires 1–24 ordered layers")
            chosen={}
            for row in layers:
                if not isinstance(row,dict) or set(row)!={"id","drawing"}:fail("pose layer needs id and drawing")
                part=_id(row["id"],"logical part");drawing=row["drawing"]
                if part in chosen or not isinstance(drawing,str):fail("duplicate pose part or invalid drawing")
                chosen[part]=drawing;drawings.add(drawing)
                if len(drawings)*self.width*self.height>MAX_TOTAL_PIXELS:fail("pose atlas exceeds decoded asset pixel budget")
                if part in self.locked:
                    if part in self._locked_assets and self._locked_assets[part]!=drawing:
                        fail(f"locked part {part} must reuse exactly the same drawing in all poses")
                    self._locked_assets[part]=drawing
            if part_set is None:part_set=set(chosen)
            elif set(chosen)!=part_set:fail("every pose must have exactly the same logical part IDs")
            if not self.locked<=part_set:fail("locked layer absent from pose")
            anchors=item["landmarks"]
            if not isinstance(anchors,dict) or set(anchors)!=set(self.landmarks):fail("each pose must provide every declared landmark")
            reports=[]
            for name,marker in self.landmarks.items():
                if marker["layer"] not in chosen:fail("landmark refers to an unknown logical part")
                point=_point(anchors[name],self.size,f"pose {ident} landmark {name}")
                row={"id":name,"layer":marker["layer"],"point":list(point),"fixed":"fixed" in marker}
                if "fixed" in marker:
                    drift=math.dist(point,marker["fixed"]);row["drift_px"]=drift
                    if drift>marker["max_drift_px"]+1e-9:fail(f"fixed landmark {name} drift exceeds tolerance in pose {ident}")
                reports.append(row)
                checks.setdefault(chosen[marker["layer"]],[]).append((ident,row))
            self.poses[ident]={"id":ident,"layers":[dict(row) for row in layers],"landmarks":reports,"note":_note(item.get("note",""))}
        self._sources={}
        # Validate one ordinary PNG at a time; retain file identity only.
        # No hidden directory scan or reused image buffer across distinct assets.
        for drawing in sorted(drawings):
            image,path,stamp=_png(self.root,drawing)
            if image.size!=self.size:fail(f"pose drawing {drawing} must match full atlas canvas registration")
            for pose,row in checks.get(drawing,[]):
                x,y=map(round,row["point"]);alpha=image.getpixel((x,y))[3]
                row["alpha"]=alpha
                if alpha<16:fail(f"landmark {row['id']} in pose {pose} falls outside visible alpha of its own layer")
            self._sources[drawing]=(path,stamp)
            del image
        self._check_revision()

    def _check_revision(self):
        if _stamp(self.path)!=self._atlas_stamp:fail("pose atlas changed; reopen it")
        for drawing,(path,stamp) in self._sources.items():
            if (self.root/drawing).resolve(strict=True)!=path or _stamp(path)!=stamp:
                fail("pose drawing changed; reopen atlas")

    def summary(self):
        return {"valid":True,"size":list(self.size),"fps":self.fps,"pose_count":len(self.poses),
                "unique_drawings":len(self._sources),"locked_drawings":dict(self._locked_assets),
                "landmarks":list(self.landmarks.values()),"poses":list(self.poses.values())}

    def exposure_document(self,sequence):
        self._check_revision()
        if (not isinstance(sequence,dict) or set(sequence)!={"version","poses"} or
                type(sequence["version"]) is not int or sequence["version"]!=1 or
                not isinstance(sequence["poses"],list) or not 1<=len(sequence["poses"])<=1000):
            fail("pose sequence requires version 1 and 1–1000 held pose rows")
        slots=[{"id":f"depth-{n+1:02d}","note":"Physical draw-depth slot; pose and logical part retained in exposure notes.","exposures":[]}
               for n in range(len(next(iter(self.poses.values()))["layers"]))]
        if len(slots)*len(sequence["poses"])>MAX_TOTAL_EXPOSURES:
            fail("pose sequence exceeds exposure count budget")
        total=0
        for row in sequence["poses"]:
            if (not isinstance(row,dict) or not {"pose","hold"}<=set(row)<={"pose","hold","note"} or
                    not isinstance(row["pose"],str) or row["pose"] not in self.poses):
                fail("sequence entry requires existing pose ID, hold and optional note")
            hold=integer(row["hold"],"pose hold",1,MAX_FRAMES);total+=hold
            if total>min(MAX_FRAMES,300*self.fps):fail("pose sequence exceeds scene duration limit")
            note=_note(row.get("note",""))
            for slot,part in zip(slots,self.poses[row["pose"]]["layers"]):
                # Depth is represented by a slot in a normal Scene stack.
                # Logical identity remains in notes and the editable atlas.
                description=f"Pose {row['pose']} / part {part['id']}"+(f" / {note}" if note else "")
                slot["exposures"].append({"drawing":part["drawing"],"hold":hold,"note":_note(description)})
        return {"version":1,"canvas":{"width":self.width,"height":self.height,"fps":self.fps,
                    "frames":total,"background":self.background},"tracks":slots}

    def _frame(self,pose):
        self._check_revision()
        doc={"version":1,"canvas":{"width":self.width,"height":self.height,"fps":self.fps,
                 "duration":1/self.fps,"background":self.background},
             "layers":[{"id":row["id"],"asset":row["drawing"]} for row in pose["layers"]]}
        with tempfile.NamedTemporaryFile(dir=self.root,prefix=".pose-atlas-",suffix=".json",delete=False) as stream:
            temp=Path(stream.name)
            try:
                stream.write(_canonical(doc));stream.flush()
                image=Scene(temp).frame(0)
                self._check_revision()
                return image
            finally:temp.unlink(missing_ok=True)


def exposure_export(atlas_path,sequence_path,target):
    atlas=PoseAtlas(atlas_path)
    sequence_path=_direct_json(sequence_path)
    sequence_stamp=_stamp(sequence_path)
    sequence=read_manifest(sequence_path)
    data=atlas.exposure_document(sequence)
    target=_direct_json(target,root=atlas.root,existing=False)
    payload=_canonical(data)
    if len(payload)>MAX_MANIFEST_BYTES:fail("pose exposure sheet exceeds 1 MiB")
    with tempfile.NamedTemporaryFile(dir=atlas.root,prefix=".pose-atlas-",suffix=".json",delete=False) as stream:
        temp=Path(stream.name)
        try:
            stream.write(payload);stream.flush();os.fsync(stream.fileno())
            checked=ExposureSheet(temp)
            atlas._check_revision()
            if _stamp(sequence_path)!=sequence_stamp:fail("pose sequence changed; retry")
            os.link(temp,target)
        finally:temp.unlink(missing_ok=True)
    return {"output":str(target),**checked.summary()}


def _sheet(atlas,selected):
    if selected is None: selected=list(atlas.poses)
    if (not isinstance(selected,(list,tuple)) or not 1<=len(selected)<=MAX_REVIEW_POSES or
            any(not isinstance(n,str) or n not in atlas.poses for n in selected) or len(set(selected))!=len(selected)):
        fail("review needs 1–8 unique known pose IDs; use --pose for a larger atlas")
    poses=[p for name,p in atlas.poses.items() if name in selected]
    if sum(len(p["layers"]) for p in poses)*atlas.width*atlas.height>MAX_REVIEW_WORK_PIXELS:
        fail("review exceeds source pixel budget; select fewer poses")
    columns=min(4,len(poses));rows=(len(poses)+columns-1)//columns;tw,th=260,320;pad=10;card_h=th+60
    width=max(410,columns*(tw+pad)+pad);height=66+rows*(card_h+pad)+pad
    left=(width-(columns*tw+(columns-1)*pad))//2
    board=Image.new("RGB",(width,height),"#14202c");draw=ImageDraw.Draw(board)
    title=ImageFont.load_default(size=20);small=ImageFont.load_default(size=15);tiny=ImageFont.load_default(size=12)
    draw.text((pad,8),"POSE ATLAS / REGISTERED DRAWINGS",font=title,fill="#f1f7f8")
    draw.text((pad,36),"Mint = fixed landmark  |  Gold = moving landmark",font=tiny,fill="#b8ccd5")
    for i,pose in enumerate(poses):
        x=left+i%columns*(tw+pad);y=66+i//columns*(card_h+pad)
        draw.rectangle((x,y,x+tw-1,y+card_h-1),outline="#47616e",fill="#243342")
        image=atlas._frame(pose).convert("RGBA");scale=min(tw/image.width,th/image.height)
        image=image.resize((round(image.width*scale),round(image.height*scale)),Image.Resampling.LANCZOS)
        px=x+(tw-image.width)//2;py=y+(th-image.height)//2;board.paste(image,(px,py),image)
        for n,marker in enumerate(pose["landmarks"]):
            mx=px+marker["point"][0]*image.width/atlas.width;my=py+marker["point"][1]*image.height/atlas.height
            color="#76f3d0" if marker["fixed"] else "#ffd179"
            draw.ellipse((mx-4,my-4,mx+4,my+4),outline=color,width=2)
            draw.text((mx+5,my-11),str(n+1),font=tiny,fill=color,stroke_width=1,stroke_fill="#14202c")
        label=pose["id"] if len(pose["id"])<=26 else pose["id"][:23]+"..."
        draw.text((x+6,y+th+8),label,font=small,fill="#f1f7f8")
        draw.text((x+6,y+th+30),f"{len(pose['layers'])} layers / {len(pose['landmarks'])} landmarks",font=tiny,fill="#b8ccd5")
    return board,poses


def review_export(atlas_path,target,selected=None):
    target=Path(target).absolute();parent=target.parent.resolve(strict=True);target=parent/target.name
    if target.exists() or target.is_symlink() or not parent.is_dir():fail("pose review requires a fresh output folder")
    atlas=PoseAtlas(atlas_path);board,poses=_sheet(atlas,selected)
    report=atlas.summary();report["reviewed_poses"]=[p["id"] for p in poses]
    with tempfile.TemporaryDirectory(dir=parent,prefix=".pose-review-") as staging:
        folder=Path(staging)/"review";folder.mkdir(mode=0o700)
        board.save(folder/"atlas.png",format="PNG")
        (folder/"atlas.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
        atlas._check_revision();_rename_noreplace(folder,target)
    return {"output":str(target),"sheet":str(target/"atlas.png"),"report":str(target/"atlas.json"),"poses":report["reviewed_poses"]}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="command",required=True)
    for command in ("validate","review","exposures"):
        p=sub.add_parser(command);p.add_argument("atlas")
        if command!="validate":p.add_argument("--out",required=True)
        if command=="review":p.add_argument("--pose",action="append")
        if command=="exposures":p.add_argument("--sequence",required=True)
    args=parser.parse_args(argv)
    try:
        result=(PoseAtlas(args.atlas).summary() if args.command=="validate" else
            review_export(args.atlas,args.out,args.pose) if args.command=="review" else
            exposure_export(args.atlas,args.sequence,args.out))
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:
        print(f"animei pose atlas: {exc}",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
