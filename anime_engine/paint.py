"""Small declarative ink-and-paint layer authoring tool; writes standard OpenRaster."""
from __future__ import annotations
import io
import json
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw
from .core import read_json, integer, number, rgba, fail

def png(im):
    b=io.BytesIO();im.save(b,format="PNG");return b.getvalue()

def pos(point):
    if len(point)!=2: fail("point must have two coordinates")
    return tuple(number(v,"coordinate",-8192,8192) for v in point)

def flatten(commands):
    """Build a single path from M, L, C and Z. Cubics sampled for antialiased ink."""
    out=[]
    for c in commands:
        if c[0]=="M" and len(c)==3:
            if out: fail("use separate commands for separate subpaths")
            out.append(pos(c[1:]))
        elif c[0]=="L" and len(c)==3 and out:out.append(pos(c[1:]))
        elif c[0]=="C" and len(c)==7 and out:
            a=out[-1];b=pos(c[1:3]);d=pos(c[3:5]);e=pos(c[5:7])
            for j in range(1,25):
                t=j/24;u=1-t
                out.append(tuple(u**3*a[k]+3*u*u*t*b[k]+3*u*t*t*d[k]+t**3*e[k] for k in (0,1)))
        elif c[0]=="Z" and len(c)==1 and out:out.append(out[0])
        else:fail("invalid path command")
    if len(out)<2:fail("path requires two points")
    return out

def render_layer(layer,size,ss):
    w,h=size;im=Image.new("RGBA",(w*ss,h*ss));draw=ImageDraw.Draw(im)
    strokes=layer.get("shapes",[])
    if not isinstance(strokes,list) or len(strokes)>2000:fail("invalid or too many shapes")
    for s in strokes:
        kind=s["type"];fill=rgba(s["fill"]) if s.get("fill") else None
        stroke=rgba(s["stroke"]) if s.get("stroke") else None
        width=max(1,round(number(s.get("width",1),"stroke width",.1,256)*ss))
        if kind in ("rect","ellipse"):
            b=s["box"]
            if len(b)!=4:fail("box requires four coordinates")
            box=tuple(round(number(v,"box coordinate",-8192,8192)*ss) for v in b)
            if kind=="ellipse":draw.ellipse(box,fill=fill,outline=stroke,width=width)
            else:draw.rounded_rectangle(box,radius=round(number(s.get("radius",0),"radius",0,2048)*ss),fill=fill,outline=stroke,width=width)
        elif kind in ("line","polygon","path"):
            points=flatten(s["commands"]) if kind=="path" else [pos(x) for x in s["points"]]
            if not 2<=len(points)<=10000:fail("invalid point count")
            points=[(round(x*ss),round(y*ss)) for x,y in points]
            if kind=="polygon":
                if fill:draw.polygon(points,fill=fill)
                if stroke:draw.line(points+[points[0]],fill=stroke,width=width,joint="curve")
            else:
                if fill:draw.polygon(points,fill=fill)
                if stroke:draw.line(points,fill=stroke,width=width,joint="curve")
        else:fail(f"unsupported paint shape {kind}")
    return im.resize(size,Image.Resampling.LANCZOS) if ss!=1 else im

def paint(document,out):
    d=read_json(document);w=integer(d["width"],"width",16,2048);h=integer(d["height"],"height",16,2048)
    ss=integer(d.get("supersampling",2),"supersampling",1,4)
    if w*h*ss*ss>16_777_216:fail("paint pixel budget exceeded")
    layers=d["layers"]
    if not isinstance(layers,list) or not 1<=len(layers)<=64 or w*h*len(layers)>64_000_000:fail("invalid paint layer budget")
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):fail("paint output directory must be empty")
    merged=Image.new("RGBA",(w,h));root=ET.Element("image",w=str(w),h=str(h),name=d.get("name","Animei artwork"),version="0.0.3")
    stack=ET.SubElement(root,"stack");data=[]
    for i,layer in enumerate(layers):
        im=render_layer(layer,(w,h),ss);name=layer.get("name",f"Layer {i:03d}")
        file=f"layer-{i:03d}.png";im.save(out/file)
        visible=layer.get("visible",True)
        if not isinstance(visible,bool):fail("visible must be boolean")
        if visible:merged.alpha_composite(im)
        data.append((name,im,file,visible))
    merged.save(out/"merged.png")
    # OpenRaster stores the topmost layer first; canvas drawing order is bottom-to-top.
    with zipfile.ZipFile(out/"artwork.ora","w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype","image/openraster",compress_type=zipfile.ZIP_STORED)
        for name,im,file,visible in reversed(data):
            src="data/"+file
            ET.SubElement(stack,"layer",name=name,src=src,x="0",y="0",opacity="1.0",visibility="visible" if visible else "hidden",**{"composite-op":"svg:src-over"})
            z.writestr(src,png(im))
        z.writestr("stack.xml",ET.tostring(root,encoding="utf-8"))
        z.writestr("mergedimage.png",png(merged))
        thumb=merged.copy();thumb.thumbnail((256,256));z.writestr("Thumbnails/thumbnail.png",png(thumb))
    (out/"layers.json").write_text(json.dumps({"width":w,"height":h,"layers":[{"name":n,"asset":f} for n,_,f,_ in data]},indent=2))
    return out/"artwork.ora"
