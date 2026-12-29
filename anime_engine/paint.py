"""Small declarative ink-and-paint layer authoring tool; writes standard OpenRaster."""
from __future__ import annotations
import io
import json
import math
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageChops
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


def smooth_brush_points(points, passes):
    """Corner-cut the sampled centers and radii, preserving both endpoint samples.

    Convex interpolation keeps pressure nonnegative and within the input range;
    no extrapolation overshoot. Each pass at most doubles the sample count.
    Straight one/two-sample strokes need no smoothing.
    """
    if len(points)<3:return points
    for _ in range(passes):
        smooth=[points[0]]
        for a,b in zip(points,points[1:]):
            smooth.append(tuple((3*x+y)/4 for x,y in zip(a,b)))
            smooth.append(tuple((x+3*y)/4 for x,y in zip(a,b)))
        smooth.append(points[-1])
        points=smooth
    return points


def brush(im, shape, ss, remaining_pixels, remaining_samples):
    """Paint one pressure stroke as a union of variable-radius segments and round caps.

    The mask gives even opacity at overlapping points and joints. Tangent quads
    join discs without a row-of-beads artifact, even with sparse samples.
    """
    raw=shape.get("points")
    if not isinstance(raw,list) or not 1<=len(raw)<=4096:fail("brush requires 1-4096 pressure points")
    stroke=rgba(shape.get("stroke"))
    width=number(shape.get("width",1),"brush width",.1,256)
    points=[]
    for point in raw:
        if not isinstance(point,list) or len(point)!=3:fail("brush point requires [x,y,pressure]")
        x,y=pos(point[:2]);pressure=number(point[2],"brush pressure",0,1)
        points.append((x*ss,y*ss,width*ss*pressure/2))
    passes=integer(shape.get("smoothing",0),"brush smoothing passes",0,2)
    samples=len(points)*(2**passes if len(points)>=3 else 1)
    if samples>remaining_samples:fail("brush sample work budget exceeded")
    points=smooth_brush_points(points,passes)
    if not any(r>0 for _,_,r in points):return 0,samples
    left=max(0,math.floor(min(x-r for x,y,r in points))-1)
    top=max(0,math.floor(min(y-r for x,y,r in points))-1)
    right=min(im.width,math.ceil(max(x+r for x,y,r in points))+2)
    bottom=min(im.height,math.ceil(max(y+r for x,y,r in points))+2)
    if right<=left or bottom<=top:return 0,samples
    pixels=(right-left)*(bottom-top)
    if pixels>remaining_pixels:fail("brush raster work budget exceeded")
    mask=Image.new("L",(right-left,bottom-top));d=ImageDraw.Draw(mask)
    points=[(x-left,y-top,r) for x,y,r in points]
    for x,y,r in points:
        if r>0:d.ellipse((x-r,y-r,x+r,y+r),fill=255)
    for (x,y,r),(X,Y,R) in zip(points,points[1:]):
        dx,dy=X-x,Y-y;length=math.hypot(dx,dy)
        if length<=abs(r-R):continue # smaller disc lies within larger disc
        ux,uy=dx/length,dy/length
        a=(r-R)/length;b=math.sqrt(max(0,1-a*a))
        nx,ny=ux*a-uy*b,uy*a+ux*b
        mx,my=ux*a+uy*b,uy*a-ux*b
        d.polygon([(x+r*nx,y+r*ny),(X+R*nx,Y+R*ny),(X+R*mx,Y+R*my),(x+r*mx,y+r*my)],fill=255)
    if stroke[3]!=255:mask=mask.point(lambda a:round(a*stroke[3]/255))
    patch=Image.new("RGBA",mask.size,stroke);patch.putalpha(mask)
    im.alpha_composite(patch,dest=(left,top))
    return pixels,samples

def render_layer(layer,size,ss):
    w,h=size;im=Image.new("RGBA",(w*ss,h*ss));draw=ImageDraw.Draw(im)
    strokes=layer.get("shapes",[])
    if not isinstance(strokes,list) or len(strokes)>2000:fail("invalid or too many shapes")
    # Limit expensive per-stroke mask work even for an adversarial document.
    brush_budget=8*w*h*ss*ss
    sample_budget=262144
    for s in strokes:
        if not isinstance(s,dict):fail("paint shape must be an object")
        kind=s.get("type")
        if kind=="brush":
            pixels,samples=brush(im,s,ss,brush_budget,sample_budget)
            brush_budget-=pixels;sample_budget-=samples
            continue
        fill=rgba(s["fill"]) if s.get("fill") else None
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

def layer_layout(layers):
    """Resolve one backward alpha-clip edge per layer before writing files.

    Backward-only dependencies are acyclic. For compatibility, existing
    documents with no clip edges may still use duplicate names. A clip-enabled
    document must have unique names so references are unambiguous.
    """
    seen=set();layout=[]
    uses_clips=any(isinstance(layer,dict) and "clip_to" in layer for layer in layers)
    for i,layer in enumerate(layers):
        if not isinstance(layer,dict):fail("paint layer must be an object")
        name=layer.get("name",f"Layer {i:03d}")
        if not isinstance(name,str) or not name.strip() or len(name)>256:
            fail("paint layer requires a nonempty name of at most 256 characters")
        visible=layer.get("visible",True)
        if not isinstance(visible,bool):fail("visible must be boolean")
        clip=layer.get("clip_to")
        if "clip_to" in layer and (not isinstance(clip,str) or clip not in seen):
            fail("clip_to must name an earlier layer")
        if uses_clips and name in seen:fail("clip-enabled paint layers require unique names")
        seen.add(name);layout.append((name,visible,clip))
    return layout


def paint(document,out):
    d=read_json(document);w=integer(d["width"],"width",16,2048);h=integer(d["height"],"height",16,2048)
    ss=integer(d.get("supersampling",2),"supersampling",1,4)
    if w*h*ss*ss>16_777_216:fail("paint pixel budget exceeded")
    layers=d["layers"]
    if not isinstance(layers,list) or not 1<=len(layers)<=64 or w*h*len(layers)>64_000_000:fail("invalid paint layer budget")
    layout=layer_layout(layers)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):fail("paint output directory must be empty")
    merged=Image.new("RGBA",(w,h));root=ET.Element("image",w=str(w),h=str(h),name=d.get("name","Animei artwork"),version="0.0.3")
    stack=ET.SubElement(root,"stack");data=[];rendered={}
    for i,(layer,(name,visible,clip)) in enumerate(zip(layers,layout)):
        im=render_layer(layer,(w,h),ss)
        if clip is not None:
            # This is a paint-time mask, using the referenced layer's effective
            # alpha (including any earlier clip). Its visibility is independent.
            im.putalpha(ImageChops.multiply(im.getchannel("A"),rendered[clip].getchannel("A")))
        rendered[name]=im
        file=f"layer-{i:03d}.png";im.save(out/file)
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
    (out/"layers.json").write_text(json.dumps({"width":w,"height":h,"layers":[{"name":n,"asset":f,"opacity":1.0,"visible":v} for n,_,f,v in data]},indent=2))
    return out/"artwork.ora"
