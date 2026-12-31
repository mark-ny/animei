"""Two-joint IK and skinned 2D mesh deformation; no external models or services."""
from __future__ import annotations
import math
import os
from .core import number, integer, fail, multiply, matrix, Track, IDENTITY

def point(m,x,y):
    a,b,c,d,e,f=m
    return (a*x+c*y+e,b*x+d*y+f)

def inv_affine(m):
    a,b,c,d,e,f=m;det=a*d-b*c
    if abs(det)<1e-10:fail("singular bind matrix")
    A,B,C,D=d/det,-b/det,-c/det,a/det
    return (A,B,C,D,-A*e-C*f,-B*e-D*f)

def ik_angles(origin,target,upper,lower,bend=1):
    """Analytic planar two-bone solve; clamp reach without stretching."""
    dx=target[0]-origin[0];dy=target[1]-origin[1]
    dist=math.hypot(dx,dy);angle=math.atan2(dy,dx) if dist>1e-8 else 0.
    dist=max(abs(upper-lower)+1e-6,min(upper+lower-1e-6,dist))
    cos_elbow=(dist*dist-upper*upper-lower*lower)/(2*upper*lower)
    theta2=bend*math.acos(max(-1,min(1,cos_elbow)))
    theta1=angle-math.atan2(lower*math.sin(theta2),upper+lower*math.cos(theta2))
    return math.degrees(theta1),math.degrees(theta2)

class IK:
    def __init__(self,d,ids):
        self.upper=d["upper"];self.lower=d["lower"];self.target=d["target"];self.bend=d.get("bend",1)
        if self.bend not in (-1,1):fail("IK bend must be -1 or +1")
        if len({self.upper,self.lower,self.target})!=3 or not all(x in ids for x in (self.upper,self.lower,self.target)):fail("IK needs three different existing nodes")
        u,l,t=[ids[x] for x in (self.upper,self.lower,self.target)]
        if l["parent"]!=u["id"] or t["parent"]!=u["parent"]:fail("IK target must share upper's parent; lower must be its child")
        if any(node["pivot"]!=(0,0) for node in (u,l,t)):fail("IK bones and target require zero pivots")
        self.a=number(d["upper_length"],"upper length",1,4096);self.b=number(d["lower_length"],"lower length",1,4096)
        for node in (u,l):
            if node["track"].base["scale"]!=1 or any(v!=1 for _,v,_ in node["track"].channels["scale"]):fail("IK bones require unit scale")
        if l["track"].base["x"]!=self.a or l["track"].base["y"]!=0:fail("lower bone must start at upper_length,0")
        if any(v!=self.a for _,v,_ in l["track"].channels["x"]) or any(v!=0 for _,v,_ in l["track"].channels["y"]):fail("lower joint offset must remain fixed")
    def apply(self,locals_):
        u,l,t=(locals_[x] for x in (self.upper,self.lower,self.target))
        u["rotation"],l["rotation"]=ik_angles((u["x"],u["y"]),(t["x"],t["y"]),self.a,self.b,self.bend)

def mesh_array(points,name,max_len=2048):
    if not isinstance(points,list) or not 3<=len(points)<=max_len:fail(f"{name} must have 3-{max_len} points")
    if not all(isinstance(v,list) and len(v)==2 for v in points):fail("point requires [x,y]")
    return [(number(v[0],name,-8192,8192),number(v[1],name,-8192,8192)) for v in points]

def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

# Limit intermediate barycentric/sample arrays independently of triangle area.
# This is a scratch-cell budget, not a cap on the destination or texture.
MESH_TILE_CELLS = 65_536


def _raster_tiles(x0, y0, x1, y1, tiled):
    if not tiled:
        yield x0, y0, x1, y1
        return
    columns = min(MESH_TILE_CELLS, x1-x0)
    rows = max(1, MESH_TILE_CELLS//columns)
    for y in range(y0,y1,rows):
        for x in range(x0,x1,columns):
            yield x,y,min(x1,x+columns),min(y1,y+rows)


class Mesh:
    def __init__(self,d,image,ids,duration):
        self.image=image
        self.vertices=mesh_array(d["vertices"],"mesh vertices",1024)
        for x,y in self.vertices:
            if not 0<=x<=image.width or not 0<=y<=image.height:fail("mesh vertex outside artwork")
        triangles=d["triangles"]
        if not isinstance(triangles,list) or not 1<=len(triangles)<=2048:fail("invalid mesh triangle count")
        self.triangles=[]
        for tr in triangles:
            if not isinstance(tr,list) or len(tr)!=3:fail("triangle must have three indices")
            tr=tuple(integer(i,"vertex index",0,len(self.vertices)-1) for i in tr)
            if len(set(tr))!=3 or abs(cross(*(self.vertices[i] for i in tr)))<1e-5:fail("degenerate source triangle")
            self.triangles.append(tr)
        if len({tuple(sorted(t)) for t in self.triangles})!=len(self.triangles):fail("duplicate triangle")
        weights=d.get("weights")
        self.weights=None
        if weights is not None:
            if not isinstance(weights,list) or len(weights)!=len(self.vertices):fail("one weighted bone map per vertex required")
            self.weights=[]
            for v in weights:
                if not isinstance(v,dict) or not 1<=len(v)<=4 or not set(v).issubset(ids):fail("invalid mesh bone weights")
                w={k:number(a,"bone weight",0,1) for k,a in v.items()}
                if abs(sum(w.values())-1)>1e-5:fail("bone weights must sum to one")
                self.weights.append(w)
        self.morphs={}
        for name,coords in d.get("morphs",{}).items():
            if len(self.morphs)>=16 or not isinstance(name,str) or not name:fail("invalid/too many morphs")
            pts=mesh_array(coords,"morph deltas",1024)
            if len(pts)!=len(self.vertices):fail("morph deltas must match vertices")
            self.morphs[name]=pts
        self.morph_tracks={}
        for k,frames in d.get("morph_keys",{}).items():
            if k not in self.morphs:fail("unknown morph target")
            translated=[]
            for frame in frames:
                if set(frame)-{"t","value","ease"} or "value" not in frame:fail("morph key requires t,value")
                translated.append({"t":frame["t"],"opacity":number(frame["value"],"morph value",0,1),"ease":frame.get("ease","smooth")})
            self.morph_tracks[k]=Track({"opacity":0},translated,duration,{"opacity":0})
        # Optional bounded work tiles preserve the original texture, triangle
        # order and exact interpolation; the legacy path stays the default.
        tile_mode=os.environ.get("ANIMEI_MESH_RASTER_TILES","0")
        if tile_mode not in ("0","1"):fail("ANIMEI_MESH_RASTER_TILES must be 0 or 1")
        self._raster_tiled=tile_mode=="1"
        self._texture=None
        self._texture_origin=(0,0)
        # Source vertices remain in the full registered artwork coordinate
        # system. Only the private float32 sampling backing is windowed.
        # Barycentric interpolation admits a -1e-8 edge tolerance; legal
        # vertices are bounded to the original image and <=8192. A two-pixel
        # apron covers that tiny extrapolation, the -0.5 pixel-center offset
        # and the bilinear neighbor. Clamp to the original image boundary.
        # Opt in per process: measured memory is much lower on sparse
        # registered meshes, but the extra index guard/offset work may cost
        # throughput. Preserve the existing full backing by default.
        mode=os.environ.get("ANIMEI_MESH_TEXTURE_WINDOW","0")
        if mode not in ("0","1"):fail("ANIMEI_MESH_TEXTURE_WINDOW must be 0 or 1")
        self._texture_window=(0,0,image.width,image.height)
        if mode=="1":
            self._texture_window=(
                max(0,math.floor(min(x for x,y in self.vertices))-2),
                max(0,math.floor(min(y for x,y in self.vertices))-2),
                min(image.width,math.ceil(max(x for x,y in self.vertices))+2),
                min(image.height,math.ceil(max(y for x,y in self.vertices))+2))

    def _prepare_texture(self,np,*,full=False):
        left,top,right,bottom=(0,0,self.image.width,self.image.height) if full else self._texture_window
        source=self.image if (left,top,right,bottom)==(0,0,self.image.width,self.image.height) else self.image.crop((left,top,right,bottom))
        arr=np.asarray(source,dtype=np.float32)/255
        arr[:,:,:3]*=arr[:,:,3:4]
        self._texture=arr
        self._texture_origin=(left,top)

    def deform(self,t,layer,pose,bind,camera):
        qs=list(self.vertices)
        for k,track in self.morph_tracks.items():
            w=track.evaluate(t)["opacity"];ds=self.morphs[k]
            if w:
                qs=[(x+dx*w,y+dy*w) for (x,y),(dx,dy) in zip(qs,ds)]
        if self.weights is None:return [point(multiply(camera,pose[layer]),*p) for p in qs]
        used={bone for w in self.weights for bone in w}
        transforms={b:multiply(pose[b],inv_affine(bind[b])) for b in used}
        out=[]
        for v,w in zip(qs,self.weights):
            base=point(bind[layer],*v);x=y=0.
            for bone,value in w.items():
                X,Y=point(transforms[bone],*base);x+=X*value;y+=Y*value
            out.append(point(camera,x,y))
        return out

    def check_pose(self,dest):
        for i,tr in enumerate(self.triangles):
            sign=cross(*(self.vertices[j] for j in tr));denom=cross(*(dest[j] for j in tr))
            if abs(denom)<1e-5 or denom*sign<=0:fail(f"mesh foldover at triangle {i}; refine weights or animation")
    def rasterize(self,dest,canvas_size,opacity=1):
        """Piecewise-affine inverse mapping and premultiplied bilinear sampling.
        Mesh coordinates are pixel-edge coordinates; samples occur at pixel centers.
        CPU-only; no optional numerical dependency needed for non-mesh scenes.
        """
        try:import numpy as np
        except ImportError:fail("mesh rendering requires optional NumPy: pip install .[mesh]")
        from PIL import Image
        self.check_pose(dest)
        w,h=canvas_size
        left=max(0,math.floor(min(x for x,y in dest)));right=min(w,math.ceil(max(x for x,y in dest)))
        top=max(0,math.floor(min(y for x,y in dest)));bottom=min(h,math.ceil(max(y for x,y in dest)))
        if right<=left or bottom<=top:return None
        if (right-left)*(bottom-top)>16_777_216:fail("mesh render budget exceeded")
        if self._texture is None:self._prepare_texture(np)
        tex=self._texture;tex_left,tex_top=self._texture_origin
        th,tw=self.image.height,self.image.width
        cropped=(tex_left!=0 or tex_top!=0 or tex.shape[:2]!=(th,tw))
        image=np.zeros((bottom-top,right-left,4),np.uint8); covered=np.zeros(image.shape[:2],bool)
        for tr in self.triangles:
            s=[self.vertices[i] for i in tr];d=[dest[i] for i in tr]
            denom=cross(*d)
            x0=max(left,math.floor(min(x for x,y in d)));x1=min(right,math.ceil(max(x for x,y in d)))
            y0=max(top,math.floor(min(y for x,y in d)));y1=min(bottom,math.ceil(max(y for x,y in d)))
            if x1<=x0 or y1<=y0:continue
            # Tiles have disjoint integer destination cells. Every cell sees
            # the same triangle in the same order, pixel centers, float64
            # expressions, hidden-RGB handling and rounding as before.
            for tx0,ty0,tx1,ty1 in _raster_tiles(x0,y0,x1,y1,self._raster_tiled):
                yy,xx=np.ogrid[ty0+.5:ty1+.5:1,tx0+.5:tx1+.5:1]
                a,b,c=d
                u=((b[0]-xx)*(c[1]-yy)-(b[1]-yy)*(c[0]-xx))/denom
                v=((c[0]-xx)*(a[1]-yy)-(c[1]-yy)*(a[0]-xx))/denom
                q=1-u-v
                area=covered[ty0-top:ty1-top,tx0-left:tx1-left]
                mask=(u>=-1e-8)&(v>=-1e-8)&(q>=-1e-8)&~area
                if not np.any(mask):continue
                sx=(u*s[0][0]+v*s[1][0]+q*s[2][0])[mask]-.5
                sy=(u*s[0][1]+v*s[1][1]+q*s[2][1])[mask]-.5
                sx=np.clip(sx,0,tw-1);sy=np.clip(sy,0,th-1)
                ix=np.floor(sx).astype(int);iy=np.floor(sy).astype(int)
                fx=(sx-ix)[:,None];fy=(sy-iy)[:,None];nx=np.minimum(ix+1,tw-1);ny=np.minimum(iy+1,th-1)
                # Keep all source clipping, floors and interpolation fractions
                # in original full-image coordinates. Translate integer indices
                # only after those computations, never the floating samples.
                # A guard retains exact legacy behavior if a future unusual
                # numerical edge case leaves the conservative sampling window.
                if cropped and (int(ix.min())<tex_left or int(iy.min())<tex_top or
                        int(nx.max())>=tex_left+tex.shape[1] or int(ny.max())>=tex_top+tex.shape[0]):
                    self._prepare_texture(np,full=True)
                    tex=self._texture;tex_left=tex_top=0;cropped=False
                if cropped:
                    ix=ix-tex_left;nx=nx-tex_left;iy=iy-tex_top;ny=ny-tex_top
                rgba=(tex[iy,ix]*(1-fx)*(1-fy)+tex[iy,nx]*fx*(1-fy)+tex[ny,ix]*(1-fx)*fy+tex[ny,nx]*fx*fy)
                a=rgba[:,3:4];rgb=np.divide(rgba[:,:3],a,out=np.zeros_like(rgba[:,:3]),where=a>1e-7)
                pixels=np.clip(np.rint(np.concatenate([rgb,a*opacity],axis=1)*255),0,255).astype(np.uint8)
                region=image[ty0-top:ty1-top,tx0-left:tx1-left,:];region[mask]=pixels;area[mask]=True
        return Image.fromarray(image,"RGBA"),(left,top)
