"""Mothlight: upright, registered original performer and timed flight/reaction.

The original neutral full-body drawing from Relaylight's development is now
a new bundled source. The scene is authored locally; no models are called.
"""
from __future__ import annotations
import argparse, math, tempfile, random
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from anime_engine.core import Scene, Track, matrix
from anime_engine.rig import point, ik_angles, cross
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import relaylight as r, relay_release as rr

FPS=24; FRAMES=144; SIZE=(1080,1920); ACTOR=(70.,403.); SCALE=.83
HIP=(510.,646.); NECK=(495.,239.)
ASSET=Path(__file__).with_name("mothlight_assets")/"engineer-upright.webp"
SOURCE_HASH="1377b63384883960b4ea720e3a11d05cef4807a4b457d93578d2759a4ef9ed9f"
CHAINS={
 "near-arm":((369.,326.),(315.,506.),(239.,736.)),
 "far-arm":((617.,336.),(665.,537.),(748.,746.)),
 "near-leg":((450.,651.),(378.,1007.),(320.,1354.)),
 "far-leg":((583.,646.),(592.,1008.),(582.,1344.)),
}
# Internal overlap boundaries deliberately traverse body/sleeve etc. Source
# artwork alpha remains the outside contour; no generated opaque edge pixels.
POLY={
 "torso":[(400,229),(494,216),(557,248),(604,273),(643,319),(666,377),
          (658,453),(659,531),(649,603),(657,648),(614,699),(543,709),(445,707),
          (380,669),(386,620),(391,571),(413,518),(417,457),(397,417),
          (384,352),(379,288)],
 "head":[(285,0),(660,0),(660,230),(583,239),(554,226),(541,242),(530,275),(514,281),(472,272),(421,261),
         (398,230),(310,236)],
 "near-arm":[(348,264),(409,267),(434,310),(428,352),(412,406),(401,463),
             (373,504),(365,558),(326,591),(295,654),(275,708),(270,770),
             (222,785),(191,750),(210,675),(238,595),(252,536),(266,491),
             (289,433),(302,362)],
 "near-hand":[(210,693),(271,700),(275,756),(270,806),(263,871),(221,903),(154,900),(154,790)],
 "far-arm":[(611,307),(648,308),(675,337),(675,401),(682,470),(703,517),
            (721,566),(742,636),(763,691),(793,761),(755,790),(711,748),
            (681,689),(664,647),(643,601),(629,554),(622,509),(618,449)],
 "far-hand":[(717,710),(772,703),(811,773),(831,833),(823,901),(740,908),(707,839)],
 "near-leg":[(384,600),(508,600),(549,658),(531,751),(511,850),(478,945),(453,1040),
             (405,1135),(376,1254),(390,1356),(371,1381),(265,1384),(247,1306),
             (253,1205),(271,1100),(312,1015),(328,934),(344,829),(357,724)],
 "far-leg":[(512,599),(644,601),(668,692),(682,788),(665,895),(658,1013),
            (648,1116),(637,1206),(651,1334),(615,1378),(524,1378),(505,1293),
            (489,1195),(505,1095),(520,1009),(519,911),(510,817),(509,728)],
 "near-boot":[(265,1320),(376,1320),(392,1401),(457,1455),(466,1536),(258,1536),(254,1458)],
 "far-boot":[(526,1310),(646,1310),(662,1401),(770,1453),(780,1511),(520,1516),(511,1450)],
}
SAMPLES=(0,12,24,34,44,56,68,80,92,103,114,124,136,143)
FACIAL=((0,"watch"),(16,"half"),(18,"blink"),(20,"half"),(22,"watch"),
        (25,"surprise"),(38,"half"),(41,"watch"),(81,"smile"),(116,"smile-half"),
        (118,"smile-blink"),(120,"smile-half"),(122,"smile"))

def k(f,mode="smooth",**kw):return {"t":f/FPS,"ease":mode,**kw}
def track(rows,f,names):
    v=Track(dict(zip(names,rows[0][1:])),[k(a[0],**dict(zip(names,a[1:]))) for a in rows],FRAMES/FPS).evaluate(f/FPS)
    return [v[n] for n in names]
def spec(name):
    a,b,c=CHAINS[name];v1=r.sub(b,a);v2=r.sub(c,b)
    t1=math.degrees(math.atan2(v1[1],v1[0]));t2=(math.degrees(math.atan2(v2[1],v2[0]))-t1+180)%360-180
    return math.dist(a,b),math.dist(b,c),1 if t2>0 else -1,t1,t2

# source-space control coordinates. Rapid recoil (26–35) is motivated
# by flight into the actor's personal space, followed by cautious interest.
BODY=((0,0,0,0),(12,-2,3,0),(24,-6,11,-2),(31,-24,32,-6),(36,-30,41,-7),
      (46,-25,32,-5),(60,-10,19,-2),(78,7,19,3),(91,15,23,4),(106,7,18,2),
      (123,-4,13,0),(143,-3,9,-1))
FAR=((0,748,746),(12,750,745),(24,758,731),(31,779,672),
     (36,817,619),(48,828,580),(62,815,553),(78,815,538),(92,828,537),
     (104,835,558),(118,795,652),(132,751,742),(143,746,744))
NEAR=((0,239,736),(12,234,735),(24,222,725),(31,195,710),(36,184,712),
      (48,196,731),(62,218,730),(82,240,727),(103,243,735),(125,231,740),(143,234,736))
HEAD=((0,0),(12,0),(24,-5),(31,8),(36,13),(47,11),(61,8),(79,-2),(91,-13),
      (104,-18),(123,-15),(143,-9))

def pose(f):
    dx,dy,tilt=track(BODY,f,("x","y","rotation"));hip=(HIP[0]+dx,HIP[1]+dy)
    starts={};targets={};rot={}
    for name,(a,b,c) in CHAINS.items():
        starts[name]=r.add(hip,r.rotate(r.sub(a,HIP),tilt if name.endswith("arm") else .3*tilt))
        targets[name]=tuple(track(FAR if name=="far-arm" else NEAR,f,("x","y"))) if name.endswith("arm") else c
        l1,l2,bend,t1,t2=spec(name)
        d=math.dist(starts[name],targets[name])
        if not abs(l1-l2)+1e-5<d<l1+l2-1e-5:raise ValueError(f"unreachable {name} at {f}: {d}/{l1+l2}")
        n1,n2=ik_angles(starts[name],targets[name],l1,l2,bend)
        rot[name]=(n1+n2-t1-t2+180)%360-180 if name.endswith("arm") else 0
    return dict(hip=hip,tilt=tilt,head=track(HEAD,f,("rotation",))[0],starts=starts,targets=targets,rot=rot)

def cut(src,name,out):
    mask=Image.new("L",src.size);ImageDraw.Draw(mask).polygon(POLY[name],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(2))
    a=ImageChops.multiply(src.getchannel("A"),mask)
    bb=a.point(lambda v:255 if v>4 else 0).getbbox()
    box=(max(0,bb[0]-8),max(0,bb[1]-8),min(src.width,bb[2]+8),min(src.height,bb[3]+8))
    im=src.copy();im.putalpha(a);im=im.crop(box);im.save(out/f"part-{name}.png")
    return box,im

def mesh(name,box,im):
    a,b,c=CHAINS[name];v1=r.unit(r.sub(b,a));v2=r.unit(r.sub(c,b));v=r.unit(r.add(v1,v2))
    w,h=im.size;nx=7;ny=12;verts=[];weights=[];tris=[]
    for j in range(ny+1):
        for i in range(nx+1):
            x=w*i/nx;y=h*j/ny;P=(x+box[0],y+box[1]);d=r.sub(P,b)
            along=d[0]*v[0]+d[1]*v[1];width=160 if name.endswith("arm") else 160
            blend=r.smooth((along+width)/(2*width))
            prox=r.sub(P,a);s=prox[0]*v1[0]+prox[1]*v1[1]
            root=.55*(1-r.smooth((s+12)/160))*(1-blend)
            ws={"hips":root,name+"-upper":1-blend-root,name+"-lower":blend};ws={k:z for k,z in ws.items() if z>1e-9}
            total=sum(ws.values());weights.append({k:z/total for k,z in ws.items()});verts.append([x,y])
    alpha=im.getchannel("A")
    for j in range(ny):
        for i in range(nx):
            A=j*(nx+1)+i;B=A+1;C=A+nx+1;D=C+1
            for tr in ([A,B,C],[B,D,C]) if (i+j)%2 else ([A,B,D],[A,D,C]):
                pts=[verts[q] for q in tr]
                bb=(max(0,math.floor(min(p[0] for p in pts)-2)),max(0,math.floor(min(p[1] for p in pts)-2)),
                    min(w,math.ceil(max(p[0] for p in pts)+2)),min(h,math.ceil(max(p[1] for p in pts)+2)))
                if alpha.crop(bb).getextrema()[1]:tris.append(tr)
    return dict(vertices=verts,triangles=tris,weights=weights)

def faces(out,box):
    orig=Image.open(out/"part-head.png").convert("RGBA")
    def p(P):return (P[0]-box[0],P[1]-box[1])
    # Source-coordinate measured eye openings in this new upright head.
    defs=(
      ([(514,110),(526,105),(537,105),(548,108),(557,113),(557,124),(551,132),(540,135),(527,131),(515,123)],(519,116),(538,128),(552,120),(-3,25)),
      ([(570,123),(578,119),(585,119),(591,124),(591,135),(584,142),(577,140),(570,132)],(574,129),(582,137),(588,129),(-15,12)))
    eyes=[([p(q) for q in outline],p(a),p(b),p(c),delta) for outline,a,b,c,delta in defs]
    # Subtle cheek/lip smile warp, tightly feathered and source textured.
    # Move corner up by 4 source px, with the center of the lip still anchored.
    src=orig.copy();w,h=orig.size
    quads=[]
    def uv(x,y):
        sx=x+box[0];sy=y+box[1]
        weight=math.exp(-((sx-549)/13)**2-((sy-170)/13)**2)
        return (x,y+7.0*weight)
    for y in range(0,h,4):
        for x in range(0,w,4):
            X=min(w,x+4);Y=min(h,y+4)
            quads.append(((x,y,X,Y),tuple(z for q in (uv(x,y),uv(x,Y),uv(X,Y),uv(X,y)) for z in q)))
    warped=src.transform(src.size,Image.Transform.MESH,quads,Image.Resampling.BICUBIC)
    m=Image.new("L",orig.size);ImageDraw.Draw(m).ellipse((*p((530,151)),*p((594,194))),fill=255)
    m=m.filter(ImageFilter.GaussianBlur(5));smile=Image.composite(warped,orig,m);smile.putalpha(orig.getchannel("A"))
    # A measured, localized eyebrow raise is separately registered; eye
    # openings and head contour remain unchanged. Offset field is feathered.
    brow_quads=[]
    def buv(x,y):
        sx=x+box[0];sy=y+box[1]
        z=math.exp(-((sx-544)/24)**2-((sy-101)/7)**2)
        return (x,y+4.5*z)
    for y in range(0,h,4):
        for x in range(0,w,4):
            X=min(w,x+4);Y=min(h,y+4)
            brow_quads.append(((x,y,X,Y),tuple(z for q in (buv(x,y),buv(x,Y),buv(X,Y),buv(X,y)) for z in q)))
    surprise=src.transform(src.size,Image.Transform.MESH,brow_quads,Image.Resampling.BICUBIC)
    mask=Image.new("L",orig.size);ImageDraw.Draw(mask).ellipse((*p((512,83)),*p((569,113))),fill=255)
    surprise=Image.composite(surprise,orig,mask.filter(ImageFilter.GaussianBlur(3)))
    surprise.putalpha(orig.getchannel("A"));surprise.save(out/"head-surprise.png")
    for base,im in (("watch",orig),("smile",smile)):
        im.save(out/f"head-{base}.png")
        for name,v in (("half","half"),("blink","closed")):
            obj=im.copy()
            for eye in eyes:obj=rr._lid_patch(obj,eye,v)
            obj.putalpha(orig.getchannel("A"))
            obj.save(out/f"head-{base+'-' if base=='smile' else ''}{name}.png")

# Flight track in scene coordinates: the moth has a continuous path with a
# held circling beat, never teleports or collides with the character.
FLIGHT=((0,1088,480,-15),(12,1000,518,-9),(24,895,575,-14),(32,822,685,-55),
        (40,784,806,-70),(50,812,902,-125),(60,868,850,-170),(71,849,756,-145),
        (82,811,670,-105),(92,782,590,-75),(102,758,499,-60),
        (112,815,393,-25),(124,891,283,-15),(143,1088,210,-5))
def flight(f):return track(FLIGHT,f,("x","y","rotation"))

def props(out):
    # Original four curved painted wing exposures. Pigment and veins are
    # masked to each actual wing silhouette; texture is deterministic.
    ss=4;N=120*ss
    def bezier(p0,p1,p2,p3):
        return [tuple((1-t)**3*p0[i]+3*(1-t)**2*t*p1[i]+3*(1-t)*t*t*p2[i]+t**3*p3[i] for i in (0,1)) for t in (q/24 for q in range(25))]
    for j,w in enumerate((43,28,10,31)):
        im=Image.new("RGBA",(N,N))
        rng=random.Random(800+j)
        for side in (-1,1):
            def pp(points):return [(round((60+side*x)*ss),round(y*ss)) for x,y in points]
            for kind in (0,1):
                if kind==0:
                    curve=bezier((2,56),(w*.38,33),(w*.94,19),(w,30))+bezier((w,30),(w*.99,44),(w*.65,64),(2,67))+bezier((2,67),(0,63),(0,59),(2,56))
                    tone=(177,125,71);highlight=(242,213,148)
                else:
                    curve=bezier((2,63),(w*.62,54),(w*.81,63),(w*.69,76))+bezier((w*.69,76),(w*.56,97),(w*.2,88),(2,72))+bezier((2,72),(0,68),(1,66),(2,63))
                    tone=(141,89,54);highlight=(226,179,103)
                a=Image.new("L",(N,N));ImageDraw.Draw(a).polygon(pp(curve),fill=255)
                fill=Image.new("RGBA",(N,N));px=fill.load();bb=a.getbbox()
                for y in range(bb[1],bb[3]):
                    for x in range(bb[0],bb[2]):
                        if not a.getpixel((x,y)):continue
                        u=abs(x/ss-60)/max(w,1);v=y/ss
                        band=.25+.65*math.exp(-((u-.55)/.40)**2)
                        band*=.7+.3*math.cos(v*.13)
                        noise=rng.randrange(-8,9)
                        col=tuple(max(0,min(255,round(c*(1-band)+d*band)+noise)) for c,d in zip(tone,highlight))
                        px[x,y]=(*col,255)
                d=ImageDraw.Draw(fill)
                dev=[((3,61),(w*.4,49),(w*.8,35)),((3,63),(w*.5,60),(w*.8,49))] if not kind else [((3,69),(w*.36,73),(w*.52,84))]
                for vein in dev:d.line(pp(vein),fill="#ad804e",width=max(1,ss//2))
                for _ in range(9):
                    x=rng.uniform(w*.22,w*.83);y=rng.uniform(36,60) if kind==0 else rng.uniform(67,83)
                    u,v=pp([(x,y)])[0];rad=rng.uniform(.35,1.3)*ss
                    d.ellipse((u-rad,v-rad,u+rad,v+rad),fill="#93673f")
                d.line(pp(curve),fill="#82603c",width=ss)
                fill.putalpha(a);im.alpha_composite(fill)
            d=ImageDraw.Draw(im);d.line(pp([(1,51),(4,40),(8,35)]),fill="#59432d",width=max(1,ss//2))
        d=ImageDraw.Draw(im);d.ellipse((56*ss,48*ss,64*ss,76*ss),fill="#705135",outline="#4c392b",width=ss)
        d.line((60*ss,51*ss,60*ss,70*ss),fill="#bd9565",width=ss)
        im.resize((120,120),Image.Resampling.LANCZOS).save(out/f"wing-{j}.png")
    a=Image.new("L",(260,68));d=ImageDraw.Draw(a);d.ellipse((15,12,245,58),fill=137);a=a.filter(ImageFilter.GaussianBlur(11))
    im=Image.new("RGBA",a.size,"#16232a");im.putalpha(a);im.save(out/"shadow.png")

def sources(out):
    if r.sha(ASSET.read_bytes())!=SOURCE_HASH:raise ValueError("mothlight source hash mismatch")
    src=Image.open(ASSET).convert("RGBA")
    parts={}
    for name in POLY:
        box,im=cut(src,name,out);parts[name]={"box":box,"size":im.size,"rgba_sha256":r.sha(im.tobytes())}
    faces(out,parts["head"]["box"])
    bg=Image.open(r.ASSETS/"station.webp").convert("RGB")
    ImageOps.fit(bg,SIZE,Image.Resampling.LANCZOS,centering=(.5,.5)).save(out/"station.png")
    props(out)
    return parts

def doc(parts,out):
    L=[r.layer("station",-40,"station.png"),r.layer("actor",-20,transform={"x":ACTOR[0],"y":ACTOR[1],"scale":SCALE})]
    for n in ("near","far"):
        p=CHAINS[n+"-leg"][-1]
        L.append(r.layer(n+"-shadow",-25,"shadow.png",pivot=[130,34],transform={"x":ACTOR[0]+SCALE*(p[0]+42),"y":ACTOR[1]+SCALE*(1511 if n=="near" else 1495),"scale":.9}))
    poses=[pose(f) for f in range(FRAMES+1)]
    L.append(r.layer("hips",-21,parent="actor",transform={"x":HIP[0],"y":HIP[1]},keys=[k(f,"linear",x=p["hip"][0],y=p["hip"][1],rotation=p["tilt"]) for f,p in enumerate(poses)]))
    ik=[];z={"near-leg":-11,"far-leg":-14,"near-arm":4,"far-arm":-6}
    for n,(a,b,c) in CHAINS.items():
        l1,l2,bend,t1,t2=spec(n)
        L.append(r.layer(n+"-upper",-19,parent="actor",transform={"x":a[0],"y":a[1],"rotation":t1},keys=[k(f,"linear",x=p["starts"][n][0],y=p["starts"][n][1]) for f,p in enumerate(poses)]))
        L.append(r.layer(n+"-lower",-18,parent=n+"-upper",transform={"x":l1,"y":0,"rotation":t2}))
        L.append(r.layer(n+"-target",-17,parent="actor",transform={"x":c[0],"y":c[1]},keys=[k(f,"linear",x=p["targets"][n][0],y=p["targets"][n][1],rotation=p["rot"][n]) for f,p in enumerate(poses)]))
        ik.append(dict(upper=n+"-upper",lower=n+"-lower",target=n+"-target",upper_length=l1,lower_length=l2,bend=bend))
        bb=parts[n]["box"];im=Image.open(out/f"part-{n}.png").convert("RGBA")
        L.append(r.layer(n,z[n],f"part-{n}.png",parent="actor",transform={"x":bb[0],"y":bb[1]},mesh=mesh(n,bb,im)))
        distal=n.replace("arm","hand").replace("leg","boot");bb=parts[distal]["box"]
        L.append(r.layer(distal,z[n]+1,f"part-{distal}.png",parent=n+"-target",transform={"x":bb[0]-c[0],"y":bb[1]-c[1]}))
    bb=parts["torso"]["box"];L.append(r.layer("torso",0,"part-torso.png",parent="hips",transform={"x":bb[0]-HIP[0],"y":bb[1]-HIP[1]}))
    L.append(r.layer("neck",-2,parent="hips",transform={"x":NECK[0]-HIP[0],"y":NECK[1]-HIP[1]},
                     keys=[k(f,"linear",rotation=p["head"]) for f,p in enumerate(poses)]))
    bb=parts["head"]["box"];L.append(r.layer("head",3,parent="neck",transform={"x":bb[0]-NECK[0],"y":bb[1]-NECK[1]},
                     cels=[{"t":f/FPS,"asset":f"head-{name}.png"} for f,name in FACIAL]))
    L.append(r.layer("moth",9,pivot=[60,60],keys=[k(f,"linear",x=flight(f)[0],y=flight(f)[1],rotation=flight(f)[2],scale=.48+.09*math.sin(f/18)) for f in range(FRAMES+1)],
                     cels=[{"t":f/FPS,"asset":f"wing-{(f//2)%4}.png"} for f in range(0,FRAMES,2)]))
    camera={"keyframes":[k(0,x=0,y=0,scale=1.02),k(34,x=-9,y=-3,scale=1.05),
                         k(74,x=-22,y=4,scale=1.08),k(75,"hold",x=-118,y=385,scale=1.78),
                         k(105,x=-110,y=430,scale=1.87),k(113,x=-91,y=445,scale=1.89),
                         k(114,"hold",x=96,y=850,scale=2.62),k(143,x=105,y=870,scale=2.68)]}
    return dict(version=1,canvas=dict(width=1080,height=1920,fps=FPS,duration=FRAMES/FPS,background="#202c34"),layers=L,ik=ik,camera=camera)

def audit(s,parts,draw=True):
    worst=0.;ratio=1e9;count=0;boot_drift=0.;samples=[];hand_conn={};wide=[];soles=[];coverage={};head_margin=1080.;head_points=[]
    for n in ("near-hand","far-hand"):
        im=s.ids[n]["asset"];bb=parts[n]["box"];p=CHAINS[n.replace("hand","arm")][-1]
        mask=im.getchannel("A").point(lambda v:255 if v>=128 else 0)
        area=mask.histogram()[255];anchor=(round(p[0]-bb[0]),round(p[1]-bb[1]))
        if mask.getpixel(anchor)!=255:raise ValueError(f"hand anchor missing {n}")
        ImageDraw.floodfill(mask,anchor,1,thresh=0);missing=mask.histogram()[255]
        if missing>15:raise ValueError(f"disconnected hand {n}: {missing}")
        hand_conn[n]={"solid_pixels":area,"disconnected":missing}
    for n in CHAINS:
        mesh=s.ids[n]["mesh"];mask=Image.new("L",mesh.image.size);d=ImageDraw.Draw(mask)
        for tr in mesh.triangles:d.polygon([mesh.vertices[i] for i in tr],fill=255)
        visible=mesh.image.getchannel("A").point(lambda v:255 if v>=128 else 0)
        missing=ImageChops.multiply(visible,ImageChops.invert(mask)).histogram()[255]
        if missing:raise ValueError(f"uncovered mesh source {n}: {missing}")
        coverage[n]=dict(solid_pixels=visible.histogram()[255],uncovered_solid_pixels=missing)
    # Every row's two extreme solid head pixels suffices for affine screen
    # bounds; expressions preserve head alpha exactly.
    a=s.ids["head"]["cels"][0][1].getchannel("A")
    for y in range(a.height):
        row=a.crop((0,y,a.width,y+1)).point(lambda v:255 if v>=128 else 0).getbbox()
        if row:head_points.extend(((row[0],y),(row[2]-1,y)))
    sole_points={"near-boot":((280,1490),(308,1502),(350,1506),(390,1510),(430,1513),(444,1514)),
                 "far-boot":((550,1470),(580,1485),(620,1490),(660,1490),(710,1490),(748,1487))}
    for f in range(FRAMES):
        t=f/FPS;W=s.world_matrices(t)[0]
        cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960;C=matrix(cam,(540,960))
        for x,y in head_points:
            xx,yy=point(C,*point(W["head"],x,y));head_margin=min(head_margin,xx,yy,1080-xx,1920-yy)
        for n,chain in zip(CHAINS,s.ik):
            dest=point(W[chain.target],0,0);tip=point(W[chain.lower],chain.b,0)
            worst=max(worst,math.dist(dest,tip));m=s.ids[n]["mesh"]
            q=m.deform(t,n,W,s.bind,(1,0,0,1,0,0));m.check_pose(q)
            if f<75:
                for i in set(j for tr in m.triangles for j in tr):
                    xx,yy=point(C,*q[i]);margin=min(xx,yy,1080-xx,1920-yy)
                    if margin<0:raise ValueError(f"wide mesh clip {f}/{n} {margin}")
                    wide.append(margin)
            for a,b,c in m.triangles:
                ratio=min(ratio,cross(q[a],q[b],q[c])/cross(m.vertices[a],m.vertices[b],m.vertices[c]));count+=1
            if n.endswith("leg"):
                expected=(ACTOR[0]+SCALE*CHAINS[n][-1][0],ACTOR[1]+SCALE*CHAINS[n][-1][1])
                boot_drift=max(boot_drift,math.dist(dest,expected))
            if f in (0,24,36,60,74,80,102,130) and (f<75 or (f<114 and n=="far-arm")):
                x,y=map(round,point(C,*dest))
                if not (0<=x<1080 and 0<=y<1920):raise ValueError(f"projected joint outside {f}/{n}")
                distal=n.replace("arm","hand").replace("leg","boot")
                al=[s.frame(f,layer_ids={name},transparent=True).getpixel((x,y))[3] for name in (n,distal)]
                if min(al)<128:raise ValueError(f"seam {f}/{n} {al}")
                samples.append(dict(frame=f,chain=n,point=[x,y],alpha=al))
        if f in (0,36,62,74):
            for n,qs in sole_points.items():
                plane=s.frame(f,layer_ids={n},transparent=True);bb=parts[n]["box"];al=[]
                for x,y in qs:
                    xx,yy=map(round,point(C,*point(W[n],x-bb[0],y-bb[1])))
                    al.append(plane.getpixel((xx,yy))[3])
                if min(al)<128:raise ValueError(f"sole coverage {f}/{n}: {al}")
                soles.append(dict(frame=f,boot=n,heel_toe_alpha=al))
        if f<75:
            for n in ("head","torso","near-boot","far-boot","near-hand","far-hand"):
                im=s.ids[n]["asset"] if n!="head" else s.ids["head"]["cels"][0][1]
                bb=im.getchannel("A").getbbox()
                for x,y in ((bb[0],bb[1]),(bb[2],bb[1]),(bb[0],bb[3]),(bb[2],bb[3])):
                    xx,yy=point(C,*point(W[n],x,y));margin=min(xx,yy,1080-xx,1920-yy)
                    if margin<0:raise ValueError(f"wide clip {f}/{n} {margin}")
                    wide.append(margin)
    if worst>1e-5 or boot_drift>1e-5 or ratio<=0 or head_margin<10:raise ValueError("invalid registration")
    return dict(frames=s.frames,layers=len(s.ids),assets=len(s.assets),source_pixels=s.total_pixels,
                triangles_checked=count,min_triangle_ratio=ratio,max_ik_gap_px=worst,max_planted_ankle_drift_px=boot_drift,
                minimum_wide_body_margin_px=min(wide),wide_body_bounds_checks=len(wide),
                minimum_solid_head_margin_px=head_margin,head_boundary_samples=len(head_points)*FRAMES,hand_connectivity=hand_conn,
                source_mesh_coverage=coverage,actual_projected_soles=soles,
                actual_projected_joint_seams=samples,parts=parts,
                specimen_sha256={str(f):r.sha(s.frame(f).tobytes()) for f in SAMPLES} if draw else {})

def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".mothlight-") as td:
        out=Path(td)/"mothlight";out.mkdir()
        parts=sources(out);r.dump(out/"scene.json",doc(parts,out))
        r.dump(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
            "shots":[{"id":"mothlight","scene":"scene.json","start":0,"end":FRAMES}]})
        r.dump(out/"mothlight-report.json",audit(Scene(out/"scene.json"),parts,not quick));_rename_noreplace(out,target)
    return target/"project.json"
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("out");b.add_argument("--quick",action="store_true")
    args=p.parse_args();print(build(args.out,args.quick))
if __name__=="__main__":main()
