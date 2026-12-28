"""Bounded local scene loader, keyframe evaluator and affine sprite compositor."""
from __future__ import annotations
import bisect
import json
import math
from pathlib import Path
from PIL import Image, ImageColor

MAX_FILE = 32 * 1024 * 1024
MAX_ASSET_PIXELS = 16_777_216
MAX_TOTAL_PIXELS = 64_000_000
MAX_FRAMES = 18_000
SHAPES = frozenset("ABCDEFGHX")
IDENTITY = (1., 0., 0., 1., 0., 0.)
DEFAULT = dict(x=0., y=0., scale=1., rotation=0., opacity=1.)
EASINGS = {"linear", "smooth", "ease-in", "ease-out", "hold"}

def fail(message):
    raise ValueError(message)

def number(value, name, lo=-1e6, hi=1e6):
    if isinstance(value, bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not lo <= value <= hi:
        fail(f"{name}: expected finite number in [{lo}, {hi}]")
    return float(value)

def integer(value, name, lo, hi):
    if isinstance(value,bool) or not isinstance(value,int) or not lo <= value <= hi:
        fail(f"{name}: expected integer in [{lo}, {hi}]")
    return value

def read_json(path):
    path = Path(path)
    if path.stat().st_size > MAX_FILE:
        fail("JSON file exceeds 32 MiB")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=lambda v: fail(f"invalid scalar: {v}"))

def local_file(root, name):
    if not isinstance(name,str) or not name or "://" in name or Path(name).is_absolute():
        fail("asset paths must be nonempty relative paths")
    p = (root / name).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        fail(f"missing or out-of-project asset: {name}")
    if p.stat().st_size > MAX_FILE:
        fail(f"asset too large: {name}")
    return p

def ease(curve, t):
    if curve == "hold": return 0.
    if curve == "smooth": return t*t*(3-2*t)
    if curve == "ease-in": return t*t
    if curve == "ease-out": return 1-(1-t)**2
    return t

# Affine (a,b,c,d,e,f) maps (x,y) -> (ax+cy+e, bx+dy+f).
def multiply(a,b):
    x,y,z,w,e,f=a; X,Y,Z,W,E,F=b
    return (x*X+z*Y,y*X+w*Y,x*Z+z*W,y*Z+w*W,x*E+z*F+e,y*E+w*F+f)

def matrix(t, pivot=(0,0)):
    a=math.radians(t["rotation"]); s=t["scale"]
    c=math.cos(a)*s; q=math.sin(a)*s; px,py=pivot
    return (c,q,-q,c,t["x"]-c*px+q*py,t["y"]-q*px-c*py)

def inverse(m):
    a,b,c,d,e,f=m; det=a*d-b*c
    if abs(det)<1e-10: fail("singular transform")
    x,y,z,w=d/det,-b/det,-c/det,a/det
    # Pillow maps output coordinates to input (a,c,e,b,d,f).
    return (x,z,-x*e-z*f,y,w,-y*e-w*f)

def rgba(color):
    try: return ImageColor.getcolor(color,"RGBA")
    except (ValueError,TypeError): fail(f"invalid color {color!r}")

class Track:
    """Sparse property tracks; a missing key does not stomp other properties."""
    def __init__(self, base=None, keys=None, duration=60, defaults=None):
        self.base = dict(DEFAULT if defaults is None else defaults)
        if base is not None and not isinstance(base,dict): fail("transform must be an object")
        for k,v in (base or {}).items(): self._set(self.base,k,v)
        if keys is not None and (not isinstance(keys,list) or len(keys)>10_000): fail("keyframes must be a bounded array")
        self.channels={k:[] for k in self.base}
        for key in (keys or []):
            if not isinstance(key,dict) or "t" not in key: fail("keyframe needs t")
            t=number(key["t"], "keyframe time",0,duration)
            mode=key.get("ease","smooth")
            if mode not in EASINGS: fail("unknown easing")
            for prop,v in key.items():
                if prop in ("t","ease"): continue
                tmp={}; self._set(tmp,prop,v)
                self.channels[prop].append((t,tmp[prop],mode))
        for prop,chan in self.channels.items():
            chan.sort()
            if len({k[0] for k in chan}) != len(chan): fail(f"duplicate {prop} keyframe")
            if not chan or chan[0][0]!=0: chan.insert(0,(0.,self.base[prop],"linear"))
    def _set(self, target, prop, value):
        if prop not in self.base: fail(f"unknown transform channel {prop}")
        lo,hi={"scale":(.01,16),"opacity":(0,1)}.get(prop,(-100000,100000))
        target[prop]=number(value, prop, lo,hi)
    def evaluate(self,t):
        result={}
        for p,chan in self.channels.items():
            i=bisect.bisect_right(chan,(t,math.inf,""))-1
            i=max(0,i)
            t0,v0,_=chan[i]
            if i+1==len(chan): result[p]=v0;continue
            t1,v1,curve=chan[i+1]
            k=ease(curve,max(0,min(1,(t-t0)/(t1-t0))))
            result[p]=v0+(v1-v0)*k
        return result

class MouthCues:
    def __init__(self,data):
        if not isinstance(data,dict) or not isinstance(data.get("mouthCues"),list): fail("expected Rhubarb-compatible mouthCues")
        rows=data["mouthCues"]
        if len(rows)>100_000: fail("too many mouth cues")
        self.cues=[];previous=0.
        for item in rows:
            a=number(item["start"],"cue start",0,7200)
            b=number(item["end"],"cue end",0,7200)
            value=item["value"]
            if value not in SHAPES or b<=a or a<previous-1e-6: fail("invalid, unsorted or overlapping mouth cues")
            self.cues.append((a,b,value));previous=b
        self.starts=[c[0] for c in self.cues]
    def at(self,t):
        i=bisect.bisect_right(self.starts,t)-1
        return self.cues[i][2] if i>=0 and t<self.cues[i][1] else "X"

class Scene:
    def __init__(self,path):
        self.path=Path(path).resolve();self.root=self.path.parent;d=read_json(self.path)
        if not isinstance(d,dict) or d.get("version")!=1: fail("scene version must be 1")
        c=d["canvas"]
        self.width=integer(c["width"],"width",16,3840);self.height=integer(c["height"],"height",16,3840)
        self.fps=integer(c.get("fps",24),"fps",1,60)
        self.duration=number(c["duration"],"duration",1/self.fps,300)
        self.frames=round(self.duration*self.fps)
        if self.frames<1 or self.frames>MAX_FRAMES: fail("invalid frame count")
        # Integer frame count is authoritative and avoids audio drift.
        self.duration=self.frames/self.fps
        self.size=(self.width,self.height);self.background=rgba(c.get("background","#10131c"))
        self.camera=Track(d.get("camera",{}).get("transform"), d.get("camera",{}).get("keyframes"), self.duration)
        self.assets={};self.bboxes={};self.total_pixels=0
        self.audio=local_file(self.root,d["audio"]) if "audio" in d else None
        self.layers=[];self.ids={}
        layers=d.get("layers",[])
        if not isinstance(layers,list) or not 1<=len(layers)<=100: fail("scene requires 1-100 layers")
        for j,entry in enumerate(layers):
            ident=entry.get("id")
            if not isinstance(ident,str) or not ident or ident in self.ids: fail("invalid/duplicate layer id")
            layer={"id":ident,"parent":entry.get("parent"),"track":Track(entry.get("transform"), entry.get("keyframes"),self.duration),"z":number(entry.get("z",j),"z"),"order":j}
            pivot=entry.get("pivot",[0,0])
            if len(pivot)!=2: fail("pivot needs two coordinates")
            layer["pivot"]=tuple(number(x,"pivot") for x in pivot)
            if sum(k in entry for k in ("asset","mouths","cels"))>1: fail("choose asset, mouths, or cels")
            if "asset" in entry: layer["asset"]=self.image(entry["asset"])
            if "mouths" in entry:
                if set(entry["mouths"]) != SHAPES: fail("mouth rig needs A-H and X artwork")
                layer["mouths"]={k:self.image(v) for k,v in entry["mouths"].items()}
                if len({im.size for im in layer["mouths"].values()})>1: fail("mouth cels must have matching dimensions")
                layer["cues"]=MouthCues(read_json(local_file(self.root,entry["cues"])))
                layer["offset"]=number(entry.get("cue_offset",0),"cue offset",-300,300)
            if "cels" in entry:
                if not isinstance(entry["cels"],list) or not entry["cels"] or len(entry["cels"])>1000: fail("cels require a bounded array")
                cels=sorted((number(x["t"],"cel time",0,self.duration),str(x["asset"])) for x in entry["cels"])
                if len({x[0] for x in cels})!=len(cels) or cels[0][0]!=0: fail("unique cel times must begin at zero")
                layer["cels"]=[(t,self.image(name)) for t,name in cels]
                layer["times"]=[t for t,_ in cels]
            self.layers.append(layer);self.ids[ident]=layer
        for l in self.layers:
            seen=set();key=l["id"]
            while key is not None:
                if key in seen or key not in self.ids: fail("parent cycle or missing parent")
                seen.add(key);key=self.ids[key]["parent"]
        self.layers.sort(key=lambda l:(l["z"],l["order"]))
    def image(self,name):
        p=local_file(self.root,name)
        if p not in self.assets:
            with Image.open(p) as im:
                if im.format not in ("PNG","JPEG","WEBP"): fail("unsupported sprite format")
                n=im.width*im.height
                if n>MAX_ASSET_PIXELS or self.total_pixels+n>MAX_TOTAL_PIXELS: fail("decoded asset pixel budget exceeded")
                self.assets[p]=im.convert("RGBA");self.total_pixels+=n
                self.bboxes[id(self.assets[p])]=self.assets[p].getbbox(alpha_only=True)
        return self.assets[p]
    def frame(self,index,layer_ids=None,transparent=False):
        integer(index,"frame",0,self.frames-1)
        t=index/self.fps
        cam=self.camera.evaluate(t)
        # camera x/y is screen-space translation relative to canvas center.
        cam["x"]+=self.width/2;cam["y"]+=self.height/2
        camera=matrix(cam,(self.width/2,self.height/2))
        output=Image.new("RGBA",self.size,(0,0,0,0) if transparent else self.background)
        memo={}
        def world(layer):
            ident=layer["id"]
            if ident not in memo:
                tr=layer["track"].evaluate(t);a=matrix(tr,layer["pivot"]);op=tr["opacity"]
                if layer["parent"] is not None:
                    parent,alpha=world(self.ids[layer["parent"]]);a=multiply(parent,a);op*=alpha
                memo[ident]=(a,op)
            return memo[ident]
        for layer in self.layers:
            if layer_ids is not None and layer["id"] not in layer_ids:continue
            im=layer.get("asset")
            if "mouths" in layer: im=layer["mouths"][layer["cues"].at(t-layer["offset"])]
            if "cels" in layer: im=layer["cels"][bisect.bisect_right(layer["times"],t)-1][1]
            if im is None: continue
            tr,opacity=world(layer)
            if opacity<=0:continue
            bounds=self.bboxes[id(im)]
            if not bounds:continue
            m=multiply(camera,tr);a,b,c,d,e,f=m
            x0,y0,x1,y1=bounds
            corners=[(a*x+c*y+e,b*x+d*y+f) for x,y in ((x0,y0),(x1,y0),(x0,y1),(x1,y1))]
            margin=math.ceil(3*math.sqrt(a*a+b*b))+1
            left=max(0,math.floor(min(q[0] for q in corners))-margin)
            top=max(0,math.floor(min(q[1] for q in corners))-margin)
            right=min(self.width,math.ceil(max(q[0] for q in corners))+margin)
            bottom=min(self.height,math.ceil(max(q[1] for q in corners))+margin)
            if right<=left or bottom<=top:continue
            inv=inverse(m);A,C,E,B,D,F=inv
            inv=(A,C,E+A*left+C*top,B,D,F+B*left+D*top)
            moved=im.transform((right-left,bottom-top),Image.Transform.AFFINE,inv,Image.Resampling.BICUBIC)
            if opacity<1:moved.putalpha(moved.getchannel("A").point(lambda x: round(x*opacity)))
            output.alpha_composite(moved,dest=(left,top))
        return output
