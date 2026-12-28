"""Bounded OpenRaster import for original / authorized layered artwork."""
from __future__ import annotations
import io,json
from pathlib import Path,PurePosixPath
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image
from .core import integer, number, fail, MAX_ASSET_PIXELS, MAX_TOTAL_PIXELS

LIMIT=64*1024*1024
def parse_opacity(v):
    try:return number(float(v),"ORA opacity",0,1)
    except (ValueError,TypeError):fail("invalid ORA opacity")
def parse_offset(v):
    try:return integer(int(v),"ORA offset",-8192,8192)
    except (ValueError,TypeError):fail("invalid ORA offset")

def import_ora(src,out):
    src=Path(src);out=Path(out)
    if not src.is_file() or src.stat().st_size>LIMIT:fail("missing or oversized ORA")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):fail("ORA output must be an empty directory")
    with zipfile.ZipFile(src) as z:
        info=z.infolist()
        if len(info)>256 or sum(x.file_size for x in info)>LIMIT or len({x.filename for x in info})!=len(info):
            fail("ORA unpacked size/entry budget exceeded or duplicate member")
        if any(x.flag_bits & 1 for x in info):fail("encrypted ORA unsupported")
        if z.read("mimetype")!=b"image/openraster":fail("not an OpenRaster document")
        xml=z.read("stack.xml")
        if len(xml)>512*1024 or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():fail("unsafe or oversized ORA XML")
        try:root=ET.fromstring(xml)
        except ET.ParseError:fail("invalid ORA XML")
        if root.tag!="image" or root.find("stack") is None:fail("invalid ORA root")
        w=integer(int(root.attrib["w"]),"ORA width",16,4096);h=integer(int(root.attrib["h"]),"ORA height",16,4096)
        if w*h>MAX_ASSET_PIXELS:fail("ORA canvas too large")
        rows=[]
        def visit(node,prefix="",dx=0,dy=0,visible=True,depth=0):
            if depth>16:fail("ORA group nesting limit")
            for ch in node:
                name=ch.get("name","layer");path_name=f"{prefix}/{name}" if prefix else name
                mode=ch.get("composite-op","svg:src-over")
                if mode not in ("svg:src-over","src-over"):fail("only standard alpha-over ORA layers supported")
                alpha=parse_opacity(ch.get("opacity","1"))
                x=dx+parse_offset(ch.get("x","0"));y=dy+parse_offset(ch.get("y","0"))
                vis=visible and ch.get("visibility","visible")!="hidden"
                if ch.tag=="stack":
                    if alpha!=1:fail("non-opaque group requires explicit flattening in source editor")
                    visit(ch,path_name,x,y,vis,depth+1)
                elif ch.tag=="layer":
                    image=ch.get("src","");part=PurePosixPath(image)
                    if not image or part.is_absolute() or ".." in part.parts or part.suffix.lower()!=".png":fail("invalid ORA layer member")
                    rows.append((path_name,image,x,y,alpha,vis))
                else:fail("unsupported ORA layer node")
        visit(root.find("stack"))
        if not rows or len(rows)>64 or w*h*len(rows)>MAX_TOTAL_PIXELS:fail("ORA layer/pixel budget exceeded")
        # Read and validate before writing any output; no ZIP extraction or executable content.
        decoded=[]
        for name,member,x,y,alpha,visible in reversed(rows):
            with Image.open(io.BytesIO(z.read(member))) as im:
                if im.format!="PNG" or im.width*im.height>MAX_ASSET_PIXELS:fail("invalid ORA PNG")
                bg=Image.new("RGBA",(w,h));bg.alpha_composite(im.convert("RGBA"),dest=(x,y))
            decoded.append((name,bg,alpha,visible))
    out.mkdir(parents=True,exist_ok=True)
    merged=Image.new("RGBA",(w,h));layers=[]
    for i,(name,im,alpha,vis) in enumerate(decoded):
        asset=f"layer-{i:03d}.png";im.save(out/asset)
        layers.append({"name":name,"asset":asset,"opacity":alpha,"visible":vis})
        if vis:
            temp=im.copy()
            if alpha<1:temp.putalpha(temp.getchannel("A").point(lambda x:round(x*alpha)))
            merged.alpha_composite(temp)
    merged.save(out/"merged.png")
    (out/"layers.json").write_text(json.dumps({"width":w,"height":h,"layers":layers},indent=2)+"\n")
    return {"output":str(out),"width":w,"height":h,"layers":len(layers)}
