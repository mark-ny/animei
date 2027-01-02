"""Bounded local scene loader, keyframe evaluator and affine sprite compositor."""
from __future__ import annotations
import bisect
import json
import math
import os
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

def _source_identity(stat):
    """Bounded local source metadata; no content digest or filesystem lock."""
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def _source_stamp(path):
    return _source_identity(path.stat())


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
    def __init__(self,path,*,_render_compact=False):
        if type(_render_compact) is not bool:fail("render compact mode must be boolean")
        self._render_compact=_render_compact
        source=Path(path).absolute()
        self.path=source.resolve();self.root=self.path.parent
        # Capture before parsing/decoding, not a fresh stamp of already
        # loaded (and potentially stale) source bytes just before export.
        self._source_stamps={self.path:_source_stamp(self.path)}
        self._source_aliases={} if source==self.path else {source:self.path}
        d=read_json(self.path)
        self._check_source(self.path)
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
        self._original_sizes={};self._mesh_asset_paths=set()
        self._retained_pixels=0;self._compact_assets=0
        affine_mode=os.environ.get("ANIMEI_AFFINE_WINDOW","0")
        if affine_mode not in ("0","1"):fail("ANIMEI_AFFINE_WINDOW must be 0 or 1")
        self._affine_window=affine_mode=="1"
        self.audio=self._capture_source(d["audio"]) if "audio" in d else None
        self.layers=[];self.ids={}
        layers=d.get("layers",[])
        if not isinstance(layers,list) or not 1<=len(layers)<=100: fail("scene requires 1-100 layers")
        if self._render_compact:
            # Mesh geometry/texture sampling uses the actual original image
            # dimensions and nonzero hidden RGB may matter to that path.
            # Resolve all mesh sources before any affine alias is loaded.
            self._mesh_asset_paths={self._capture_source(entry["asset"])
                                    for entry in layers if isinstance(entry,dict)
                                    and "mesh" in entry and "asset" in entry}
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
                if len({self._original_sizes[id(im)] for im in layer["mouths"].values()})>1: fail("mouth cels must have matching dimensions")
                cues=self._capture_source(entry["cues"])
                layer["cues"]=MouthCues(read_json(cues))
                self._check_source(cues)
                layer["offset"]=number(entry.get("cue_offset",0),"cue offset",-300,300)
            if "cels" in entry:
                if not isinstance(entry["cels"],list) or not entry["cels"] or len(entry["cels"])>1000: fail("cels require a bounded array")
                cels=sorted((number(x["t"],"cel time",0,self.duration),str(x["asset"])) for x in entry["cels"])
                if len({x[0] for x in cels})!=len(cels) or cels[0][0]!=0: fail("unique cel times must begin at zero")
                layer["cels"]=[(t,self.image(name)) for t,name in cels]
                layer["times"]=[t for t,_ in cels]
            if "mesh" in entry:
                if "asset" not in layer:fail("mesh needs a single asset")
                layer["mesh_spec"]=entry["mesh"]
            if "blend_mode" in entry:
                from .compositing import BLEND_MODES
                mode=entry["blend_mode"]
                if not isinstance(mode,str) or mode not in BLEND_MODES:
                    fail("blend_mode must be normal, multiply, screen or add")
                if mode!="normal":layer["blend_mode"]=mode
            if "alpha_matte" in entry:
                matte=entry["alpha_matte"]
                if not isinstance(matte,str) or not matte:fail("alpha_matte requires a layer id")
                layer["alpha_matte"]=matte
            if "matte_only" in entry:
                if type(entry["matte_only"]) is not bool:fail("matte_only must be boolean")
                if entry["matte_only"]:layer["matte_only"]=True
            self.layers.append(layer);self.ids[ident]=layer
        for l in self.layers:
            seen=set();key=l["id"]
            while key is not None:
                if key in seen or key not in self.ids: fail("parent cycle or missing parent")
                seen.add(key);key=self.ids[key]["parent"]
        from .matte import MAX_MATTE_SOURCES
        from .compositing import MAX_BLEND_LAYERS
        self._matte_sources=set()
        if sum("blend_mode" in layer for layer in self.layers)>MAX_BLEND_LAYERS:
            fail("nonnormal blend layer count exceeds 16")
        for layer in self.layers:
            drawable=any(k in layer for k in ("asset","mouths","cels"))
            if "blend_mode" in layer and (not drawable or layer.get("matte_only")):
                fail("nonnormal blend_mode requires a visible drawable layer")
            if layer.get("matte_only") and (not drawable or "alpha_matte" in layer):
                fail("matte_only requires drawable artwork and cannot use another alpha matte")
            if "alpha_matte" in layer:
                source=layer["alpha_matte"]
                if not drawable:fail("alpha_matte target must contain drawable artwork")
                if source == layer["id"] or source not in self.ids:
                    fail("alpha_matte requires another existing layer")
                mask=self.ids[source]
                if not any(k in mask for k in ("asset","mouths","cels")):
                    fail("alpha_matte source must contain drawable artwork")
                if "alpha_matte" in mask:fail("nested or cyclic alpha mattes are not supported")
                self._matte_sources.add(source)
        if len(self._matte_sources)>MAX_MATTE_SOURCES:
            fail("alpha matte source count exceeds 8")
        for layer in self.layers:
            if layer.get("matte_only") and layer["id"] not in self._matte_sources:
                fail("matte_only layer must be referenced by an alpha_matte")
        self.layers.sort(key=lambda l:(l["z"],l["order"]))
        from .rig import Mesh, IK
        self.ik=[]
        constraints=d.get("ik",[])
        if not isinstance(constraints,list) or len(constraints)>16:fail("invalid IK constraint count")
        controlled=set()
        for spec in constraints:
            c=IK(spec,self.ids)
            if {c.upper,c.lower}&controlled:fail("overlapping IK chains")
            controlled.update([c.upper,c.lower]);self.ik.append(c)
        for l in self.layers:
            if "mesh_spec" in l:
                if self._render_compact and l["asset"].size!=self._original_sizes[id(l["asset"])]:
                    fail("mesh source identity changed during render validation")
                l["mesh"]=Mesh(l.pop("mesh_spec"),l["asset"],self.ids,self.duration)
                if l["mesh"].weights is not None and any(len(ch)>1 for ch in l["track"].channels.values()):fail("skinned mesh transforms follow bones; animate the bones instead")
        self.bind,_=self.world_matrices(0,rest=True)
        self._guard_render_sources()

    def _capture_source(self,name):
        path=local_file(self.root,name)
        stamp=_source_stamp(path)
        old=self._source_stamps.setdefault(path,stamp)
        if old!=stamp:
            fail("scene dependency changed during validation; reopen scene")
        alias=self.root/name
        if alias!=path:
            if self._source_aliases.setdefault(alias,path)!=path:
                fail("scene dependency path changed during validation; reopen scene")
        return path

    def _check_source(self,path):
        # Resolve once more so an observable retarget of an originally
        # canonical source is also rejected (including symlink replacement).
        try:
            unchanged=(path.resolve(strict=True)==path and
                       _source_stamp(path)==self._source_stamps[path])
        except (OSError,RuntimeError):
            unchanged=False
        if not unchanged:
            fail("scene dependency changed after validation; reopen scene")

    def _guard_render_sources(self):
        for path in self._source_stamps:
            self._check_source(path)
        for alias,path in self._source_aliases.items():
            try:
                unchanged=alias.resolve(strict=True)==path
            except (OSError,RuntimeError):
                unchanged=False
            if not unchanged:
                fail("scene dependency path changed after validation; reopen scene")

    def world_matrices(self,t,rest=False):
        locals_={l["id"]:(dict(l["track"].base) if rest else l["track"].evaluate(t)) for l in self.layers}
        if not rest:
            for c in self.ik:c.apply(locals_)
        world={};opacity={}
        def resolve(ident):
            if ident not in world:
                l=self.ids[ident];tr=locals_[ident]
                a=matrix(tr,l["pivot"]);alpha=tr["opacity"]
                if l["parent"] is not None:
                    resolve(l["parent"]);a=multiply(world[l["parent"]],a);alpha*=opacity[l["parent"]]
                world[ident]=a;opacity[ident]=alpha
        for ident in locals_:resolve(ident)
        return world,opacity

    def image(self,name):
        p=self._capture_source(name)
        if p not in self.assets:
            # Bind the decoded image to the captured open-file metadata too.
            # This rejects a detected path replacement between stat and open.
            with p.open("rb") as stream, Image.open(stream) as im:
                if _source_identity(os.fstat(stream.fileno()))!=self._source_stamps[p]:
                    fail("scene asset changed during image open; reopen scene")
                if im.format not in ("PNG","JPEG","WEBP"): fail("unsupported sprite format")
                n=im.width*im.height
                if n>MAX_ASSET_PIXELS or self.total_pixels+n>MAX_TOTAL_PIXELS: fail("decoded asset pixel budget exceeded")
                source=im.convert("RGBA")
                if _source_identity(os.fstat(stream.fileno()))!=self._source_stamps[p]:
                    fail("scene asset changed during image decode; reopen scene")
                self._check_source(p)
                self.total_pixels+=n
                bounds=source.getbbox(alpha_only=True)
                original_size=source.size
                # Rendering-only backing store: the established zero-origin
                # affine window preserves the exact transform coefficients,
                # keeps a transparent apron and never changes the north/west
                # boundary. Decode and charge the FULL source before cropping;
                # source pixel limits and original cel dimension validation
                # remain unchanged. Ordinary artist Scene images stay full.
                if self._render_compact and p not in self._mesh_asset_paths:
                    from .affine import source_window
                    box=source_window(source,bounds)
                    if box is not None:
                        source=source.crop(box)
                        self._compact_assets+=1
                self.assets[p]=source
                self._original_sizes[id(source)]=original_size
                self.bboxes[id(source)]=bounds
                self._retained_pixels+=source.width*source.height
        return self.assets[p]

    def _source_storage_report(self):
        # Pixel-buffer ledger only, not real peak process RSS.
        return dict(assets=len(self.assets),compacted_assets=self._compact_assets,
                    original_rgba_bytes=self.total_pixels*4,
                    retained_rgba_bytes=self._retained_pixels*4)
    def _layer_patch(self,layer,t,camera,world,opacities,index,patch_cache):
        """Render one positioned, opacity-applied patch without compositing it."""
        im=layer.get("asset")
        if "mouths" in layer: im=layer["mouths"][layer["cues"].at(t-layer["offset"])]
        if "cels" in layer: im=layer["cels"][bisect.bisect_right(layer["times"],t)-1][1]
        if im is None:return None
        tr,opacity=world[layer["id"]],opacities[layer["id"]]
        if opacity<=0:return None
        if "mesh" in layer:
            mesh=layer["mesh"];dest=mesh.deform(t,layer["id"],world,self.bind,camera)
            try:return mesh.rasterize(dest,self.size,opacity)
            except ValueError as e:fail(f"frame {index}, {layer['id']}: {e}")
        bounds=self.bboxes[id(im)]
        if not bounds:return None
        m=multiply(camera,tr);a,b,c,d,e,f=m
        if patch_cache is not None:
            key=(id(im),m,opacity)
            cached=patch_cache.get_patch(key)
            if cached is not None:return cached
        x0,y0,x1,y1=bounds
        corners=[(a*x+c*y+e,b*x+d*y+f) for x,y in ((x0,y0),(x1,y0),(x0,y1),(x1,y1))]
        margin=math.ceil(3*math.sqrt(a*a+b*b))+1
        left=max(0,math.floor(min(q[0] for q in corners))-margin)
        top=max(0,math.floor(min(q[1] for q in corners))-margin)
        right=min(self.width,math.ceil(max(q[0] for q in corners))+margin)
        bottom=min(self.height,math.ceil(max(q[1] for q in corners))+margin)
        if right<=left or bottom<=top:return None
        inv=inverse(m);A,C,E,B,D,F=inv
        inv=(A,C,E+A*left+C*top,B,D,F+B*left+D*top)
        size=(right-left,bottom-top)
        if patch_cache is not None:
            moved=patch_cache.transform(im,size,inv)
        elif self._affine_window:
            from .affine import transform_window
            moved=transform_window(im,size,inv,bounds)
        else:
            moved=im.transform(size,Image.Transform.AFFINE,inv,Image.Resampling.BICUBIC)
        if opacity<1:moved.putalpha(moved.getchannel("A").point(lambda x: round(x*opacity)))
        if patch_cache is not None:patch_cache.put_patch(key,moved,(left,top))
        return moved,(left,top)

    def frame(self,index,layer_ids=None,transparent=False,*,patch_cache=None,show_matte_only=False):
        integer(index,"frame",0,self.frames-1)
        # Hidden masks remain hidden in every ordinary render. This one
        # explicit pass-only option exposes exactly one hidden matte on
        # a transparent canvas for compositor interchange.
        if type(show_matte_only) is not bool:fail("show_matte_only must be boolean")
        if show_matte_only:
            if (not transparent or not isinstance(layer_ids,(tuple,list,set,frozenset)) or len(layer_ids)!=1 or
                    not any(self.ids.get(i,{}).get("matte_only") for i in layer_ids)):
                fail("matte pass requires one hidden matte-only layer on a transparent canvas")
        if patch_cache is not None:patch_cache.bind(self)
        t=index/self.fps
        cam=self.camera.evaluate(t)
        # camera x/y is screen-space translation relative to canvas center.
        cam["x"]+=self.width/2;cam["y"]+=self.height/2
        camera=matrix(cam,(self.width/2,self.height/2))
        output=Image.new("RGBA",self.size,(0,0,0,0) if transparent else self.background)
        world,opacities=self.world_matrices(t)
        from .matte import clip_patch, MAX_MATTE_PIXELS
        from .compositing import blend_patch, MAX_BLEND_PIXELS
        matte_patches={}
        matte_pixels=0
        blend_pixels=0
        def patch_for(layer):
            nonlocal matte_pixels
            ident=layer["id"]
            if ident in matte_patches:return matte_patches[ident]
            patch=self._layer_patch(layer,t,camera,world,opacities,index,patch_cache)
            if ident in self._matte_sources:
                if patch is not None:
                    matte_pixels+=patch[0].width*patch[0].height
                    if matte_pixels>MAX_MATTE_PIXELS:
                        fail(f"frame {index}: alpha matte patch pixel budget exceeded")
                matte_patches[ident]=patch
            return patch
        for layer in self.layers:
            if layer_ids is not None and layer["id"] not in layer_ids:continue
            if layer.get("matte_only") and not show_matte_only:continue
            patch=patch_for(layer)
            if patch is not None and "alpha_matte" in layer:
                patch=clip_patch(patch,patch_for(self.ids[layer["alpha_matte"]]))
            if patch is not None:
                mode=layer.get("blend_mode","normal")
                if mode=="normal":
                    output.alpha_composite(patch[0],dest=patch[1])
                else:
                    blend_pixels+=patch[0].width*patch[0].height
                    if blend_pixels>MAX_BLEND_PIXELS:
                        fail(f"frame {index}: nonnormal blend pixel budget exceeded")
                    blend_patch(output,patch,mode)
        return output
