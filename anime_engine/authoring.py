"""Turn an imported or painted layer stack into an explicitly posed sprite rig.

No vision model or automatic anatomy guessing; the artist provides control
pivots and named attachments in canvas coordinates.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image
from .core import Scene, fail, read_json, number, integer, local_file, MAX_TOTAL_PIXELS


def _name(value, field):
    if not isinstance(value, str) or not value.strip() or len(value)>256:
        fail(f"{field} requires a nonempty name of at most 256 characters")
    return value


def _pivot(value):
    if not isinstance(value,list) or len(value)!=2:
        fail("control pivot must be [x,y]")
    return [number(p,"pivot",-8192,8192) for p in value]


def make_rig(manifest, spec=None, output="scene.json", fps=24, duration=2.0):
    manifest=Path(manifest).resolve()
    root=manifest.parent
    output=Path(output)
    # Scene assets stay relative to the existing imported/painted artwork.
    if output.is_absolute():
        dst=output
    else:
        dst=root/output
    if dst.parent.resolve()!=root or dst.suffix.lower()!=".json" or dst.exists() or dst.is_symlink():
        fail("rig output must be a new .json file alongside layers.json")
    data=read_json(manifest)
    if not isinstance(data,dict):fail("layer manifest must be an object")
    w=integer(data.get("width"),"width",16,3840)
    h=integer(data.get("height"),"height",16,3840)
    rows=data.get("layers")
    if not isinstance(rows,list) or not 1<=len(rows)<=64 or w*h*len(rows)>MAX_TOTAL_PIXELS:
        fail("invalid manifest layer budget")
    fps=integer(fps,"fps",1,60)
    duration=number(duration,"duration",1/fps,300)
    config={} if spec is None else read_json(spec)
    if not isinstance(config,dict) or set(config)-{"controls","attachments","landmarks","draw_order","cel_tracks"}:
        fail("rig spec supports controls, attachments, landmarks, draw_order and cel_tracks")
    controls=config.get("controls",[])
    attachments=config.get("attachments",{})
    landmarks=config.get("landmarks",[])
    if not isinstance(controls,list) or not isinstance(landmarks,list) or len(controls)+len(landmarks)+len(rows)>100:
        fail("invalid rig control/landmark count")
    if not isinstance(attachments,dict):fail("attachments must map layer names to control IDs")

    layers=[];control_ids=set();art_names=set()
    for c in controls:
        if not isinstance(c,dict) or set(c)-{"id","pivot","parent"}:
            fail("control requires id and pivot, with optional parent")
        ident=_name(c.get("id"),"control id")
        if ident in control_ids:fail("duplicate control id")
        control_ids.add(ident)
        x,y=_pivot(c.get("pivot"))
        layer={"id":ident,"pivot":[x,y],"transform":{"x":x,"y":y}}
        if c.get("parent") is not None:layer["parent"]=_name(c["parent"],"parent id")
        layers.append(layer)
    for layer in layers:
        if "parent" in layer and layer["parent"] not in control_ids:fail("unknown control parent")
    landmark_ids=set()
    for marker in landmarks:
        if not isinstance(marker,dict) or set(marker)-{"id","point","parent"}:
            fail("landmark requires id, point and parent control")
        ident=_name(marker.get("id"),"landmark id")
        if ident in control_ids or ident in landmark_ids:fail("duplicate control/landmark id")
        parent=_name(marker.get("parent"),"landmark parent")
        if parent not in control_ids:fail("unknown landmark parent control")
        x,y=_pivot(marker.get("point"))
        # Unlike full-canvas artwork controls, an anchor is a null with
        # origin at the landmark, not a pivoted identity transform.
        layers.append({"id":ident,"parent":parent,"transform":{"x":x,"y":y}})
        landmark_ids.add(ident)
    art_layers={};art_meta={}
    for i,row in enumerate(rows):
        if not isinstance(row,dict):fail("layer must be an object")
        name=_name(row.get("name"),"layer name")
        if name in art_names or name in control_ids or name in landmark_ids:fail(f"duplicate layer/control/landmark name: {name}")
        art_names.add(name)
        asset=row.get("asset")
        path=local_file(root,asset)
        with Image.open(path) as im:
            if im.format!="PNG" or im.size!=(w,h):
                fail("rig template requires full-canvas PNG layers from paint/import-ora")
        opacity=number(row.get("opacity",1),"opacity",0,1)
        visible=row.get("visible",True)
        if not isinstance(visible,bool):fail("visible must be boolean")
        layer={"id":name,"asset":asset,"z":i,"transform":{"opacity":opacity if visible else 0}}
        if name in attachments:
            parent=_name(attachments[name],"attachment control")
            if parent not in control_ids:fail(f"unknown attachment control: {parent}")
            layer["parent"]=parent
        layers.append(layer)
        art_layers[name]=layer
        art_meta[name]=(visible,opacity)
    if set(attachments)-art_names:fail("attachment refers to an unknown artwork layer")
    if "draw_order" in config:
        order=config["draw_order"]
        if (not isinstance(order,list) or len(order)!=len(art_names) or
            any(not isinstance(name,str) for name in order) or set(order)!=art_names):
            fail("draw_order must list every artwork layer exactly once, back to front")
        z={name:i for i,name in enumerate(order)}
        for layer in layers:
            if layer["id"] in art_names:layer["z"]=z[layer["id"]]
    # Compile artist-named hidden alternative drawings into one held-cel
    # channel per visible artwork layer. The ORA and source stack stay intact.
    cel_tracks=config.get("cel_tracks",{})
    if not isinstance(cel_tracks,dict) or len(cel_tracks)>len(rows):
        fail("cel_tracks must map visible artwork names to bounded frame lists")
    variant_owner={}
    for name,cues in cel_tracks.items():
        if name not in art_layers or not art_meta[name][0]:
            fail("cel track needs a visible primary artwork layer")
        if not isinstance(cues,list) or not 1<=len(cues)<=1000:
            fail("cel track requires 1-1000 frame entries")
        previous=-1
        cels=[]
        for cue in cues:
            if not isinstance(cue,dict) or set(cue)!={"frame","layer"}:
                fail("cel entry requires frame and layer")
            frame=integer(cue["frame"],"cel frame",0,round(duration*fps)-1)
            alt=_name(cue["layer"],"cel artwork name")
            if alt not in art_layers:
                fail("unknown cel artwork layer")
            if frame<=previous or (previous==-1 and (frame!=0 or alt!=name)):
                fail("cel frames must increase, starting with primary artwork at frame zero")
            if alt!=name:
                visible,opacity=art_meta[alt]
                if (visible or opacity!=art_meta[name][1] or alt in attachments or
                    alt in cel_tracks):
                    fail("alternative cels must be hidden, unattached, and share primary opacity")
                if variant_owner.get(alt,name)!=name:
                    fail("alternative drawing cannot be shared by different cel tracks")
                variant_owner[alt]=name
            cels.append({"t":frame/fps,"asset":art_layers[alt]["asset"]})
            previous=frame
        del art_layers[name]["asset"]
        art_layers[name]["cels"]=cels
    # Alternative drawings are consumed by the channel, not separate hidden
    # scene nodes. The primary retains its parent, opacity and original depth.
    layers=[layer for layer in layers if layer["id"] not in variant_owner]
    scene={"version":1,"canvas":{"width":w,"height":h,"fps":fps,"duration":duration,"background":"#00000000"},"layers":layers}
    # Validate using the actual scene loader before atomically creating the
    # destination without an overwrite. Temporary file lives beside assets.
    temp=None
    try:
        with NamedTemporaryFile(mode="w",suffix=".json",dir=root,delete=False,encoding="utf-8") as f:
            temp=Path(f.name);json.dump(scene,f,indent=2);f.write("\n")
        Scene(temp)
        dst.hardlink_to(temp)
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
    return dst


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",help="layers.json emitted by paint/import-ora")
    p.add_argument("--spec",help="JSON controls, attachments, landmarks, draw order, cel tracks; omit for plain layered scene")
    p.add_argument("--out",default="scene.json",help="new JSON basename alongside manifest")
    p.add_argument("--fps",default=24,type=int)
    p.add_argument("--duration",default=2.0,type=float)
    a=p.parse_args(argv)
    try:print(make_rig(a.manifest,a.spec,a.out,a.fps,a.duration))
    except (ValueError,OSError,KeyError,TypeError) as e:p.exit(1,f"authoring: {e}\n")


if __name__=="__main__":main()
