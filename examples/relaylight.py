"""Relaylight: an original painted character, articulated lever pull & light reveal.

ImageGen source artwork is bundled as compact, original, hash-locked WebP.
All rig geometry, cropped layers, contact path, staging and rendering are
ordinary editable Animei scene data, generated locally with no model calls.
"""
from __future__ import annotations
import argparse, hashlib, json, math, tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageOps

from anime_engine.core import Scene, Track, matrix, multiply
from anime_engine.rig import point, ik_angles, cross
from anime_engine.project_bundle import _rename_noreplace, _target

SIZE=(1080,1920); FPS=24; FRAMES=120; SCALE=.62; ACTOR=(300.,620.)
HIP=(400.,730.); NECK=(525.,357.)
PIVOT=(922.,1106.); GRIP_OFFSET=(55.,-7.)
START_GRIP=(ACTOR[0]+SCALE*(885+GRIP_OFFSET[0]),ACTOR[1]+SCALE*(595+GRIP_OFFSET[1]))
START_ANGLE=math.degrees(math.atan2(START_GRIP[1]-PIVOT[1],START_GRIP[0]-PIVOT[0]))
LEVER_LENGTH=math.dist(PIVOT,START_GRIP)
SAMPLES=(0,10,18,26,34,42,48,56,64,72,80,88,98,108,119)
ASSETS=Path(__file__).with_name("relaylight_assets")
# Source pin coordinates manually inspected on the original RGBA drawing.
CHAINS={
 "front-arm":((625.,412.),(718.,550.),(885.,595.)),
 "rear-arm":((375.,345.),(210.,525.),(116.,790.)),
 "front-leg":((445.,749.),(704.,900.),(770.,1290.)),
 "rear-leg":((273.,751.),(327.,1007.),(120.,1283.)),
}
# Overlapping, hand-authored part boundaries preserve source texture at joints.
# These masks are authoring regions, not inferred anatomical segmentation.
POLY={
"torso":[(374,280),(484,263),(518,290),(584,320),(625,347),(648,392),
         (607,451),(598,514),(580,583),(549,640),(509,722),(455,768),
         (355,797),(274,757),(198,697),(214,634),(250,585),(283,516),
         (308,463),(341,398),(358,329)],
"head":[(382,0),(850,0),(850,385),(713,394),(652,365),(598,382),(559,412),
        (505,427),(476,394),(484,344),(478,298),(382,288)],
"front-arm":[(570,368),(626,347),(679,402),(722,480),(790,529),(855,552),
             (900,550),(915,633),(824,644),(744,651),(688,644),(641,602),
             (604,555),(574,503),(563,439)],
"rear-arm":[(351,274),(429,268),(459,327),(427,412),(371,464),(315,510),
            (250,552),(219,622),(168,718),(150,817),(70,817),(76,719),
            (100,600),(111,526),(161,479),(211,414),(280,342)],
"front-leg":[(343,697),(491,684),(651,730),(756,811),(790,875),(800,1008),
             (822,1098),(842,1205),(850,1292),(808,1320),(695,1320),
             (667,1246),(654,1167),(634,1072),(616,1016),(604,969),
             (544,943),(452,911),(400,877)],
"rear-leg":[(192,643),(378,689),(465,779),(425,947),(429,1024),(381,1089),
            (304,1164),(232,1243),(184,1315),(64,1311),(64,1245),
            (95,1161),(143,1077),(220,1004),(269,974),(217,932),
            (173,860),(145,775)],
"front-hand":[(860,552),(910,516),(1024,516),(1024,654),(862,655)],
"rear-hand":[(62,760),(138,762),(145,801),(156,829),(190,881),(191,900),(178,912),(163,949),(147,981),(60,990),(44,923)],
"front-boot":[(686,1236),(845,1227),(884,1364),(1024,1391),(1024,1491),
             (680,1492),(681,1350)],
"rear-boot":[(52,1258),(182,1256),(205,1362),(273,1408),(270,1488),
            (5,1487),(6,1397)],
}
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(path,d):path.write_text(json.dumps(d,indent=2)+"\n")
def unit(p):d=math.hypot(*p);return p[0]/d,p[1]/d
def sub(a,b):return a[0]-b[0],a[1]-b[1]
def add(a,b):return a[0]+b[0],a[1]+b[1]
def rotate(p,angle):
    a=math.radians(angle);return (p[0]*math.cos(a)-p[1]*math.sin(a),p[0]*math.sin(a)+p[1]*math.cos(a))
def clamp(v):return max(0.,min(1.,v))
def smooth(v):v=clamp(v);return v*v*(3-2*v)
def k(f,mode="smooth",**d):return {"t":f/FPS,"ease":mode,**d}
def track(rows,f,names):
    tr=Track(dict(zip(names,rows[0][1:])),[k(row[0],**dict(zip(names,row[1:]))) for row in rows],FRAMES/FPS)
    v=tr.evaluate(f/FPS);return [v[z] for z in names]
def layer(name,z,asset=None,parent=None,transform=None,pivot=None,keys=None,**extra):
    d={"id":name,"z":z,**extra}
    if asset:d["asset"]=asset
    if parent:d["parent"]=parent
    if transform:d["transform"]=transform
    if pivot:d["pivot"]=pivot
    if keys:d["keyframes"]=keys
    return d

def pose(f):
    # Deliberate load, resistant travel, and recoil at the detent.
    dx,dy,tilt=track(((0,0,0,0),(12,8,15,2),(20,2,35,0),
                     (36,-10,68,3),(48,-23,98,8),(55,-25,106,9),
                     (64,-18,90,7),(75,-14,81,6),(119,-12,78,5)),f,("x","y","rotation"))
    hip=(HIP[0]+dx,HIP[1]+dy)
    angle=track(((0,START_ANGLE),(16,START_ANGLE),(25,START_ANGLE-9),
                 (46,-162),(54,-170),(62,-166),(119,-166)),f,("rotation",))[0]
    # Exact angular lever path; hand's intrinsic offset from wrist is retained.
    gr=add(PIVOT,rotate((LEVER_LENGTH,0),angle))
    wrist_rot=track(((0,0),(16,0),(25,-3),(47,-22),(55,-26),(65,-14),(119,-12)),f,("rotation",))[0]
    offset=rotate(GRIP_OFFSET,wrist_rot)
    wrist=((gr[0]-ACTOR[0])/SCALE-offset[0],(gr[1]-ACTOR[1])/SCALE-offset[1])
    starts={};targets={}
    for name,(a,b,c) in CHAINS.items():
        # Arm and upper hip controls follow the moving torso/pelvis frame.
        starts[name]=add(hip,rotate(sub(a,HIP),tilt if name.endswith("arm") else tilt*.45))
        if name=="front-arm":targets[name]=wrist
        elif name=="rear-arm":
            targets[name]=add(hip,rotate(sub(c,HIP),tilt))
        else:targets[name]=c
    head_rot=track(((0,0),(12,3),(35,6),(54,9),(62,2),(78,-7),(96,-11),(119,-9)),f,("rotation",))[0]
    return {"hip":hip,"tilt":tilt,"headrot":head_rot,"lever_angle":angle,
            "grip":gr,"wrist_rot":wrist_rot,"starts":starts,"targets":targets}

def chainspec(name):
    a,b,c=CHAINS[name];l1=math.dist(a,b);l2=math.dist(b,c)
    # IK convention computes elbow angle from upper to lower directions.
    v1=sub(b,a);v2=sub(c,b)
    bend=1 if v1[0]*v2[1]-v1[1]*v2[0]>=0 else -1
    r1=math.degrees(math.atan2(v1[1],v1[0]));r2=math.degrees(math.atan2(v2[1],v2[0]))-r1
    r2=(r2+180)%360-180
    return l1,l2,bend,r1,r2

def check_reach():
    for f in range(FRAMES+1):
        p=pose(f)
        for name in CHAINS:
            l1,l2,bend,*_=chainspec(name);d=math.dist(p["starts"][name],p["targets"][name])
            if not abs(l1-l2)+1e-5<d<l1+l2-1e-5:raise ValueError(f"unreachable {name} frame {f}: {d:.2f} of {l1+l2:.2f}")

def crop_part(im,name,out,filename=None,box=None):
    mask=Image.new("L",im.size);ImageDraw.Draw(mask).polygon(POLY[name],fill=255)
    # Feather only the hand-authored internal segmentation edges. Original
    # generated alpha is multiplied, never filled by guessed opaque pixels.
    mask=mask.filter(ImageFilter.GaussianBlur(2.2))
    part=im.copy();part.putalpha(ImageChops.multiply(im.getchannel("A"),mask))
    if box is None:
        bb=part.getchannel("A").point(lambda v:255 if v>4 else 0).getbbox()
        if not bb:raise ValueError("empty part "+name)
        box=(max(0,bb[0]-8),max(0,bb[1]-8),min(im.width,bb[2]+8),min(im.height,bb[3]+8))
    asset=part.crop(box);asset.save(out/(filename or (name+".png")))
    return box,asset

def mesh_grid(name,box,size,alpha=None):
    """Regular crop-complete mesh with smooth three-bone anatomical bands."""
    sx,sy=box[:2];w,h=size
    a,b,c=CHAINS[name];v1=unit(sub(b,a));v2=unit(sub(c,b));v=unit(add(v1,v2))
    # Broad transition across bend, plus torso influence near joint cap.
    width=140. if name.endswith("leg") else 130.
    nx=8;ny=10;vertices=[];weights=[]
    for j in range(ny+1):
        for i in range(nx+1):
            x=w*i/nx;y=h*j/ny;P=(x+sx,y+sy)
            d=sub(P,b);s=d[0]*v[0]+d[1]*v[1]
            blend=smooth((s+width)/(2*width))
            start=sub(P,a);along=start[0]*v1[0]+start[1]*v1[1]
            # Influence from torso only within proximal 50 source pixels,
            # maintaining a continuous shoulder/hip even with sleeve motion.
            root=.45*(1-smooth((along+18)/150))*(1-blend)
            wm={"hips":root,name+"-upper":(1-blend)-root,name+"-lower":blend}
            wm={k:z for k,z in wm.items() if z>1e-9}
            q=sum(wm.values());weights.append({k:z/q for k,z in wm.items()})
            vertices.append([x,y])
    tri=[]
    for j in range(ny):
        for i in range(nx):
            A=j*(nx+1)+i;B=A+1;C=A+nx+1;D=C+1
            if (i+j)%2:tri.extend(([A,B,C],[B,D,C]))
            else:tri.extend(([A,B,D],[A,D,C]))
    # Drop only triangles whose entire conservatively expanded source
    # rectangle is genuinely zero-alpha; no authored visible ink discarded.
    if alpha is not None:
        kept=[]
        for tr in tri:
            pts=[vertices[i] for i in tr]
            bb=(max(0,math.floor(min(q[0] for q in pts))-2),max(0,math.floor(min(q[1] for q in pts))-2),
                min(w,math.ceil(max(q[0] for q in pts))+2),min(h,math.ceil(max(q[1] for q in pts))+2))
            if alpha.crop(bb).getextrema()[1]:kept.append(tr)
        tri=kept
    return {"vertices":vertices,"triangles":tri,"weights":weights}

def render_prop(out):
    # Ordinary independently editable copper/steel switch lever on a horizontal
    # shaft coordinate. The hand grips its distal registered point.
    s=3;w=round(LEVER_LENGTH+42);h=68;im=Image.new("RGBA",(w*s,h*s));d=ImageDraw.Draw(im)
    x0=19;y0=34;x1=x0+LEVER_LENGTH
    def box(coords):return tuple(round(z*s) for z in coords)
    d.ellipse(box((x0-17,y0-17,x0+17,y0+17)),fill="#352b2e",outline="#ab8560",width=2*s)
    d.ellipse(box((x0-11,y0-11,x0+11,y0+11)),fill="#98744f",outline="#2f3238",width=2*s)
    for yy,c in [(-7,"#4b3b36"),(-5,"#c29965"),(-2,"#eac093"),(1,"#ac7f53"),(4,"#674937")]:
        d.rounded_rectangle(box((x0,y0+yy,x1,y0+yy+4)),radius=2*s,fill=c)
    d.rounded_rectangle(box((x1-14,y0-15,x1+21,y0+15)),radius=6*s,fill="#473b35",outline="#d3ae7b",width=2*s)
    for xx in range(round(x1-10),round(x1+18),5):
        d.line(box((xx,y0-9,xx,y0+9)),fill="#836548",width=s)
    d.line(box((x0+12,y0-5,x1-16,y0-5)),fill="#f4cc8e",width=s)
    im.resize((w,h),Image.Resampling.LANCZOS).save(out/"lever.png")
    # Broad radial washes, editable lighting rather than permanently
    # grading the original artwork.
    def halo(name,w,h,col,alpha):
        a=Image.new("L",(w,h));p=a.load()
        for y in range(h):
            for x in range(w):
                t=((x-w/2)/(w/2))**2+((y-h/2)/(h/2))**2
                p[x,y]=round(alpha*max(0,1-t)**2.1)
        im=Image.new("RGBA",(w,h),col);im.putalpha(a);im.save(out/name)
    halo("lamp-aura.png",640,620,"#ffd187",208)
    halo("room-wash.png",1080,1240,"#e5a767",60)
    halo("socket-glow.png",140,140,"#ffc069",200)
    halo("shadow.png",290,72,"#1e2530",140)
    halo("face-light.png",600,520,"#f5b875",118)
    return [x0,y0]

def masks(out):
    # Source WebP preserves full resolution and alpha; generate exact
    # portable registered PNG cutouts locally from those committed bytes.
    focus=Image.open(ASSETS/"engineer-focus.webp").convert("RGBA")
    smile=Image.open(ASSETS/"engineer-smile.webp").convert("RGBA")
    result={}
    for name in POLY:
        box,im=crop_part(focus,name,out,"part-"+name+".png")
        result[name]={"box":box,"size":im.size,"rgba_sha256":sha(im.tobytes())}
        if name=="head":
            _,im2=crop_part(smile,name,out,"part-head-smile.png",box=box)
            result["head-smile"]={"box":box,"size":im2.size,"rgba_sha256":sha(im2.tobytes())}
    bg=Image.open(ASSETS/"station.webp").convert("RGB")
    # Fit exactly to native canvas without altering aspect ratio. Keep
    # the source background unchanged under camera and lighting edits.
    bg=ImageOps.fit(bg,SIZE,Image.Resampling.LANCZOS,centering=(.5,.5))
    bg.save(out/"station.png")
    return result

def scene_doc(parts,lever_pivot,source_folder):
    check_reach()
    scene={"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS,"duration":FRAMES/FPS,
             "background":"#182632"},"layers":[],"ik":[]}
    L=scene["layers"]
    L.append(layer("room",-40,"station.png"))
    L.append(layer("lamp-aura",-38,"lamp-aura.png",transform={"x":526,"y":328,"opacity":0},
                   pivot=[320,310],keys=[k(47,opacity=0),k(53,opacity=.9),k(58,opacity=.45),k(64,opacity=.78),k(119,opacity=.8)],blend_mode="screen"))
    L.append(layer("room-wash",-36,"room-wash.png",transform={"x":540,"y":790,"opacity":0},
                   pivot=[540,620],keys=[k(48,opacity=0),k(60,opacity=.7),k(119,opacity=.65)],blend_mode="screen"))
    # shadow footprints below two grounded boots; never move the planted boots.
    for name in ("front","rear"):
        q=CHAINS[name+"-leg"][2];at=(ACTOR[0]+SCALE*(q[0]+35),ACTOR[1]+SCALE*1462)
        L.append(layer(name+"-shadow",-25,"shadow.png",transform={"x":at[0],"y":at[1],"scale":.63},
                       pivot=[145,36]))
    L.append(layer("socket-glow",-3,"socket-glow.png",transform={"x":PIVOT[0],"y":PIVOT[1],"opacity":0},
                   pivot=[70,70],keys=[k(48,opacity=0),k(54,opacity=.85),k(65,opacity=.4),k(119,opacity=.45)],blend_mode="screen"))
    # Copper lever drawn and posed separately, with its tip registered to
    # actual fist-local contact. Behind the gripping hand.
    L.append(layer("lever",6,"lever.png",transform={"x":PIVOT[0],"y":PIVOT[1],"rotation":START_ANGLE},
                   pivot=lever_pivot,keys=[k(f,"linear",rotation=pose(f)["lever_angle"]) for f in range(FRAMES+1)]))
    L.append(layer("actor",-20,parent=None,transform={"x":ACTOR[0],"y":ACTOR[1],"scale":SCALE}))
    L.append(layer("hips",-19,parent="actor",transform={"x":HIP[0],"y":HIP[1]},
                   keys=[k(f,"linear",x=pose(f)["hip"][0],y=pose(f)["hip"][1],rotation=pose(f)["tilt"]) for f in range(FRAMES+1)]))
    zmap={"rear-leg":-14,"front-leg":-13,"rear-arm":-11,"front-arm":3}
    for name,(a,b,c) in CHAINS.items():
        l1,l2,bend,r1,r2=chainspec(name)
        L.append(layer(name+"-upper",-18,parent="actor",transform={"x":a[0],"y":a[1],"rotation":r1},
                       keys=[k(f,"linear",x=pose(f)["starts"][name][0],y=pose(f)["starts"][name][1]) for f in range(FRAMES+1)]))
        L.append(layer(name+"-lower",-17,parent=name+"-upper",transform={"x":l1,"y":0,"rotation":r2}))
        keys=[]
        for f in range(FRAMES+1):
            p=pose(f);x,y=p["targets"][name]
            rot=p["wrist_rot"] if name=="front-arm" else p["tilt"]*.5 if name=="rear-arm" else 0
            keys.append(k(f,"linear",x=x,y=y,rotation=rot))
        L.append(layer(name+"-target",-16,parent="actor",transform={"x":c[0],"y":c[1]},keys=keys))
        scene["ik"].append({"upper":name+"-upper","lower":name+"-lower","target":name+"-target",
                             "upper_length":l1,"lower_length":l2,"bend":bend})
        box=parts[name]["box"];size=parts[name]["size"]
        L.append(layer(name,zmap[name],"part-"+name+".png",parent="actor",transform={"x":box[0],"y":box[1]},
                       mesh=mesh_grid(name,box,size,Image.open(source_folder/("part-"+name+".png")).getchannel("A"))))
        distal=("front-hand" if name=="front-arm" else "rear-hand" if name=="rear-arm" else
                "front-boot" if name=="front-leg" else "rear-boot")
        bb=parts[distal]["box"]
        # Zero target pivot at anatomical wrist/ankle. Raw cutout origins
        # are expressed relative to that independent registered target.
        L.append(layer(distal,8 if distal=="front-hand" else -10 if distal=="rear-hand" else -12,
                       "part-"+distal+".png",parent=name+"-target",
                       transform={"x":bb[0]-c[0],"y":bb[1]-c[1]}))
    box=parts["torso"]["box"]
    L.append(layer("torso",0,"part-torso.png",parent="hips",transform={"x":box[0]-HIP[0],"y":box[1]-HIP[1]}))
    box=parts["head"]["box"];L.append(layer("neck-control",-2,parent="hips",
                   transform={"x":NECK[0]-HIP[0],"y":NECK[1]-HIP[1]},
                   keys=[k(f,"linear",rotation=pose(f)["headrot"]) for f in range(FRAMES+1)]))
    L.append(layer("head",2,parent="neck-control",transform={"x":box[0]-NECK[0],"y":box[1]-NECK[1]},
                   cels=[{"t":0,"asset":"part-head.png"},{"t":82/FPS,"asset":"part-head-smile.png"}]))
    # A soft warm face wash constrained to real expression sprite alpha.
    L.append(layer("reflected-face-light",9,"face-light.png",transform={"x":700,"y":760,"opacity":0},
                   pivot=[300,260],keys=[k(48,opacity=0),k(60,opacity=.65),k(119,opacity=.55)],
                   alpha_matte="head",blend_mode="screen"))
    # Wide shot through weight transfer, matched close on grip, then face
    # payoff. A deliberate cut is an ordinary camera hold, not video splice.
    scene["camera"]={"keyframes":[k(0,x=10,y=0,scale=1.03),k(42,x=0,y=-3,scale=1.08),
                     k(64,x=-12,y=-4,scale=1.09),
                     k(65,"hold",x=-525,y=-160,scale=2.15),
                     k(79,x=-525,y=-155,scale=2.2),
                     k(80,"hold",x=-220,y=205,scale=2.12),
                     k(119,x=-228,y=235,scale=2.21)]}
    return scene

def audit(s,parts,lever_pivot,draw_samples=True):
    worst_gap=0;worst_reach=0;min_area=1e9;tri=0;projected=[];seams=[];soles=[]
    # Every visible mesh-source pixel has a retained source triangle.
    coverage={}
    for name in CHAINS:
        mesh=s.ids[name]["mesh"];mask=Image.new("L",mesh.image.size);d=ImageDraw.Draw(mask)
        for tr in mesh.triangles:d.polygon([tuple(mesh.vertices[i]) for i in tr],fill=255)
        visible=mesh.image.getchannel("A").point(lambda v:255 if v>=128 else 0)
        missing=ImageChops.multiply(visible,ImageChops.invert(mask)).histogram()[255]
        if missing:raise ValueError(f"visible mesh source not covered: {name} {missing}")
        coverage[name]={"solid_source_pixels":visible.histogram()[255],"uncovered_solid_pixels":missing}
    # Whole solid hand silhouettes connect to their wrist, not detached
    # fingers or unrelated costume fragments.
    hands={}
    for name in ("front-hand","rear-hand"):
        im=s.ids[name]["asset"];bb=parts[name]["box"];w=CHAINS[name.replace("hand","arm")][2]
        mask=im.getchannel("A").point(lambda v:255 if v>=128 else 0)
        xy=(round(w[0]-bb[0]),round(w[1]-bb[1]));area=mask.histogram()[255]
        ImageDraw.floodfill(mask,xy,1,thresh=0)
        missing=mask.histogram()[255]
        if missing>10:raise ValueError(f"detached hand pixels {name}: {missing}")
        hands[name]={"solid_area":area,"disconnected_solid_pixels":missing}
    sole_points={"front-boot":[(720,1448),(760,1448),(805,1450),(850,1455),(900,1455),(950,1453),(978,1450)],
                 "rear-boot":[(45,1426),(72,1430),(100,1435),(130,1440),(160,1445),(200,1450),(240,1450)]}
    # Exact source sole footprints are independent of the knees and hips.
    for f in range(FRAMES):
        t=f/FPS;p=pose(f);world=s.world_matrices(t)[0]
        for name,chain in zip(CHAINS,s.ik):
            tip=point(world[chain.lower],chain.b,0);target=point(world[chain.target],0,0)
            worst_reach=max(worst_reach,math.dist(tip,target))
        hand=point(world["front-arm-target"],*GRIP_OFFSET)
        lever=point(world["lever"],lever_pivot[0]+LEVER_LENGTH,lever_pivot[1])
        worst_gap=max(worst_gap,math.dist(hand,lever),math.dist(lever,p["grip"]))
        # independent actual mesh topology check at all displayed samples.
        for name in CHAINS:
            m=s.ids[name]["mesh"];dest=m.deform(t,name,world,s.bind,(1,0,0,1,0,0));m.check_pose(dest)
            for a,b,c in m.triangles:
                src=cross(m.vertices[a],m.vertices[b],m.vertices[c]);dst=cross(dest[a],dest[b],dest[c])
                min_area=min(min_area,dst/src);tri+=1
        # Both boots stay fixed as the pelvis moves.
        for name in ("front-leg","rear-leg"):
            q=CHAINS[name][2];pos=point(world[name+"-target"],0,0)
            if math.dist(pos,(ACTOR[0]+q[0]*SCALE,ACTOR[1]+q[1]*SCALE))>1e-5:raise ValueError("planted ankle drift")
        if f in (0,34,48,64):
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960))
            for chain in CHAINS:
                distal=chain.replace("arm","hand").replace("leg","boot")
                x,y=map(round,point(cm,*point(world[chain+"-target"],0,0)))
                vals=[s.frame(f,layer_ids={n},transparent=True).getpixel((x,y))[3] for n in (chain,distal)]
                if min(vals)<128:raise ValueError(f"seam registration {f}/{chain}: {vals}")
                seams.append({"frame":f,"chain":chain,"alpha":vals})
            for name,qs in sole_points.items():
                plane=s.frame(f,layer_ids={name},transparent=True)
                bb=parts[name]["box"];av=[]
                for x,y in qs:
                    xx,yy=map(round,point(cm,*point(world[name],x-bb[0],y-bb[1])))
                    av.append(plane.getpixel((xx,yy))[3])
                if min(av)<128:raise ValueError(f"sole coverage {name} {av}")
                soles.append({"frame":f,"boot":name,"heel_toe_alpha":av})
        if f in (0,18,34,48,64,65,72,79):
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960))
            xx,yy=map(round,point(cm,*hand))
            if not(0<=xx<1080 and 0<=yy<1920):raise ValueError(f"grip outside camera {f} {(xx,yy)}")
            al=s.frame(f,layer_ids={"front-hand"},transparent=True).getpixel((xx,yy))[3]
            ap=s.frame(f,layer_ids={"lever"},transparent=True).getpixel((xx,yy))[3]
            projected.append({"frame":f,"point":[xx,yy],"hand_alpha":al,"lever_alpha":ap})
            if min(al,ap)<128:raise ValueError(f"actual grip coverage {f}: {al} {ap}")
    if max(worst_gap,worst_reach)>1e-4:raise ValueError(f"registration drift {worst_gap} {worst_reach}")
    return {"frames":s.frames,"assets":len(s.assets),"source_pixels":s.total_pixels,
            "minimum_triangle_ratio":min_area,"triangles_checked":tri,"max_wrist_target_gap_px":worst_reach,
            "max_lever_grip_gap_px":worst_gap,"actual_projected_grip":projected,
            "actual_projected_seams":seams,"actual_projected_soles":soles,
            "source_mesh_coverage":coverage,"whole_hand_connectivity":hands,"parts":parts,
            "sample_rgba_sha256":{str(f):sha(s.frame(f).tobytes()) for f in SAMPLES} if draw_samples else {}}

def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".relaylight-") as td:
        out=Path(td)/"relaylight";out.mkdir()
        parts=masks(out);pivot=render_prop(out)
        d=scene_doc(parts,pivot,out);dump(out/"scene.json",d)
        dump(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
                               "shots":[{"id":"relaylight","scene":"scene.json","start":0,"end":FRAMES}]})
        dump(out/"relaylight-report.json",audit(Scene(out/"scene.json"),parts,pivot,not quick))
        _rename_noreplace(out,target)
    return target/"project.json"

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("out");b.add_argument("--quick",action="store_true")
    args=p.parse_args()
    print(build(args.out,args.quick))
if __name__=="__main__":main()
