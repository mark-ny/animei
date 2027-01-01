"""Skylatch — independently drawn original full-body courier leap.

The runner pushes off a broken viaduct, clears the gap, absorbs the landing
and recovers. All artwork is local original authored paths/cels, not AI media.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from anime_engine.core import Scene, Track, matrix
from anime_engine.project_bundle import _rename_noreplace, _target
from anime_engine.rig import point
from examples.emberstep import Art, bbox, ik, xf, a, u, normal, mix, sub, bone_outline, rounded_side, limb_outline, write_cel, distal_overlay
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920); FPS=24; FRAMES=120; FLOOR=796
INK="#18263c"; THIGH=114.; SHIN=118.; UPPER=68.; LOWER=72.
EXPOSURES=tuple(sorted(set(range(0,16,3))|set(range(16,74,2))|set(range(74,120,3))|{17,24,58,66,83,98,119}))
SAMPLES=(0,9,17,24,30,36,44,50,58,64,72,83,92,98,108,119)
# Pelvis, purposeful forward tilt. Contact coordinates in design pixels.
BODY=((0,133,565,2),(9,138,583,8),(17,143,622,22),(24,171,569,23),
      (32,214,504,29),(40,262,468,19),(48,307,499,8),(58,350,563,16),
      (64,352,610,25),(73,360,590,13),(83,369,578,5),(98,387,566,-2),(119,387,566,-2))
NEAR=((0,178,779,0),(24,178,779,0),(28,211,704,-24),(36,278,592,4),
      (44,349,578,8),(52,363,675,12),(58,367,779,0),(119,367,779,0))
FAR=((0,104,779,0),(21,104,779,0),(25,127,753,-24),(32,135,697,-38),
     (40,166,655,-27),(48,227,679,8),(58,307,711,18),(66,337,779,0),
     (83,337,779,0),(90,383,742,-16),(98,419,779,0),(119,419,779,0))
# Wrist offsets from shoulders in torso space, not beam-like constant arms.
ARMS=((0,6,119,-17,115),(9,-26,112,-43,103),(17,-62,77,-82,52),
      (24,86,79,-82,47),(32,101,42,-109,46),(40,103,22,-95,61),
      (48,91,65,-78,83),(58,68,96,-80,89),(64,93,68,-81,73),
      (73,49,106,-42,114),(83,15,121,-6,118),(98,9,119,-12,116),(119,9,119,-12,116))
HEAD=((0,3),(9,6),(17,16),(24,-9),(32,-12),(40,-15),(48,-2),(58,12),(64,19),
      (73,7),(83,-3),(98,-7),(119,-7))
FACIAL=((0,"focus"),(9,"focus"),(17,"strain"),(24,"focus"),(58,"strain"),(65,"blink"),
        (68,"focus"),(83,"relief"),(98,"smile"),(109,"blink"),(112,"smile"))

def track(rows,f,names):
    tr=Track(dict(zip(names,rows[0][1:])),[{"t":v[0]/FPS,**dict(zip(names,v[1:]))} for v in rows],FRAMES/FPS)
    t=tr.evaluate(f/FPS);return tuple(t[k] for k in names)
def pose(frame):
    f=max(i for i in EXPOSURES if i<=frame)
    x,y,ang=track(BODY,f,("x","y","rotation"))
    if 24 <= f <= 58:
        # Constant horizontal drift and ballistic arc through the air.
        # Avoid easing stops at each mid-air pose key.
        t=(f-24)/34;x=171+(350-171)*t;y=569+(563-569)*t-404*t*(1-t)
    root=(x,y)
    nx,ny,np=track(NEAR,f,("x","y","rotation"));fx,fy,fp=track(FAR,f,("x","y","rotation"))
    hn=xf(root,ang,(15,0));hf=xf(root,ang,(-15,0));n=(nx,ny);b=(fx,fy)
    kn=ik(hn,n,THIGH,SHIN,-1);kf=ik(hf,b,THIGH,SHIN,-1)
    sn=xf(root,ang,(20,-116));sf=xf(root,ang,(-20,-114))
    ax,ay=track(tuple((r[0],r[1],r[2]) for r in ARMS),f,("x","y"));bx,by=track(tuple((r[0],r[3],r[4]) for r in ARMS),f,("x","y"))
    wn=xf(sn,ang,(ax,ay));wf=xf(sf,ang,(bx,by))
    en=ik(sn,wn,UPPER,LOWER,1);ef=ik(sf,wf,UPPER,LOWER,1)
    head=xf(root,ang,(4,-127))
    hr=track(HEAD,f,("rotation",))[0]
    return dict(f=f,root=root,angle=ang,head=head,headrot=hr,near=(hn,kn,n),
                far=(hf,kf,b),arm=(sn,en,wn),back=(sf,ef,wf),near_pitch=np,far_pitch=fp)

def key(f,**kw):return {"t":f/FPS,"ease":"smooth",**kw}
def hold(f,**kw):return {"t":f/FPS,"ease":"hold",**kw}
def sha(x):return hashlib.sha256(x).hexdigest()
def write(path,d):path.write_text(json.dumps(d,indent=2)+"\n")
def layer(name,z,asset=None,transform=None,keys=None,pivot=None,parent=None,cels=None):
    d={"id":name,"z":z}
    if asset:d["asset"]=asset+".png"
    if transform:d["transform"]=transform
    if keys:d["keyframes"]=keys
    if pivot:d["pivot"]=pivot
    if parent:d["parent"]=parent
    if cels:d["cels"]=[{"t":f/FPS,"asset":n+".png"} for f,n in cels]
    return d

def stage(ss):
    # Wider background than the camera, moving through an illuminated narrow gorge.
    da=Art((-100,0,1180,1920),ss);im=da.canvas()
    da.pg(im,[(-50,0),(590,0),(590,960),(-50,960)],("#142338","#ecaa80"),edge=None)
    rng=random.Random(419)
    # Cloud wisps and broken warm sunset streaks, painted in irregular bands.
    # Layered soft clouds, with painterly broken illuminated undersides.
    clouds=da.canvas()
    for y,c in [(85,(60,75,96,150)),(130,(87,91,112,130)),(185,(144,111,117,135)),
                (231,(211,145,126,140)),(277,(245,185,147,165))]:
        for j in range(4):
            x=rng.randint(-95,430);w=rng.randint(100,250);dy=rng.randint(-13,17)
            q=C((x,y+dy),(x+w*.2,y-20+dy,x+w*.44,y-3+dy,x+w*.58,y-16+dy),
                (x+w*.73,y-9+dy,x+w*.85,y-3+dy,x+w,y+dy),
                (x+w*.65,y+15+dy,x+w*.26,y+6+dy,x,y+dy+6))
            da.shape(clouds,q,c)
    im.alpha_composite(clouds.filter(ImageFilter.GaussianBlur(3.5*ss)))
    # Analytic sunset bloom has a smooth feather, not a stamped halo disc.
    glow=da.canvas()
    for k in range(18,0,-1):
        rr=56+k*7
        da.oval(glow,(380-rr,245-rr,380+rr,245+rr),(255,195,120,int(5+(18-k)*4)))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18*ss)))
    da.oval(im,(325,190,435,300),"#ffdfa7")
    for j in range(25):
        y=271+j*.85;x=330+((y-245)**2)/95;w=100-2*((y-245)**2)/95
        if w>4:da.taper(im,[(x,y),(x+w,y)],"#f1bf92",.55,.25)
    # Distant atmospheric strata and irregular geological facets.
    for i,(base,palette) in enumerate([(530,("#887c86","#746f89")),(640,("#5f6c7a","#46576d")),(730,("#3b596d","#253f56"))]):
        ridge=[]
        for x in range(-60,620,55):
            y=base-115-rng.randint(0,42)-95*abs(math.sin(x*.012+i))
            if ridge:
                px,py=ridge[-1]
                for j in range(1,8):
                    t=j/8;ridge.append((px+(x-px)*t,py+(y-py)*t+rng.uniform(-5,5)*math.sin(math.pi*t)))
            ridge.append((x,y))
        da.pg(im,ridge+[(600,base+92),(-60,base+92)],palette,edge=None)
        for j in range(0,len(ridge)-9,8):
            x,y=ridge[j];xx,yy=ridge[j+8]
            da.pg(im,[*ridge[j:j+9],(xx+14,base+30),(x-4,base-22)],
                  (palette[0],palette[1]),edge=None)
            for q in range(3):
                ox=x+rng.uniform(2,25);oy=y+rng.uniform(9,37)
                da.taper(im,C((ox,oy),(ox+5,oy+17,ox+4,oy+25,ox+19,oy+55)),
                         ("#a49d9e" if i==0 else "#68808b" if i==1 else "#496879"),rng.uniform(.7,1.3),.15)
        fog=da.canvas()
        da.shape(fog,C((-60,base-22),(120,base-48,310,base-7,590,base-34),
                      (590,base+18,260,base+46,-60,base+22)),(167,176,169,24 if i<2 else 15))
        im.alpha_composite(fog.filter(ImageFilter.GaussianBlur(17*ss)))
    # Deep river below the gap, broken highlights and mist.
    da.pg(im,[(-60,730),(590,718),(590,960),(-60,960)],("#446a76","#182c45"),edge=None)
    for j in range(130):
        y=rng.uniform(743,953);x=rng.uniform(-50,590);w=rng.uniform(3,33)*(y-680)/150
        da.taper(im,[(x,y),(x+w,y-rng.uniform(0,2))],rng.choice(["#6b8790","#3d6275","#a1a19a"]),rng.uniform(.4,1.4),.17)
    # Ruined remote viaduct in perspective: tall broken supports and arch openings.
    for x,y,w,h in [(-25,529,70,245),(75,552,60,208),(455,535,60,250),(549,515,68,270)]:
        da.pg(im,[(x,y),(x+w,y+4),(x+w-7,y+h),(x+10,y+h)],("#57727a","#283f51"),edge="#4a6470",w=.5)
        da.pg(im,[(x-8,y-7),(x+w+7,y-4),(x+w+7,y+10),(x-8,y+9)],("#8c928c","#536d78"),edge=None)
        for j in range(12):
            yy=y+j*h/12;da.line(im,[(x+7,yy),(x+w-4,yy+3)],"#486270",.7)
    # painterly texture, fine distant flecks rather than repeated vector grid.
    texture=da.canvas()
    for j in range(2100):
        x=rng.uniform(-50,590);y=rng.uniform(80,960)
        col=(250,218,188,rng.randrange(4,21)) if j%3==0 else (16,35,50,rng.randrange(4,20))
        da.line(texture,[(x,y),(x+rng.uniform(.3,4),y+rng.uniform(-.9,.9))],col,rng.uniform(.35,1))
    im.alpha_composite(texture)
    return da.done(im)

def platforms(ss):
    da=Art((-100,0,1180,1920),ss);im=da.canvas();rng=random.Random(765)
    # Two clearly separated fractured slabs; near edge break is at x218/315.
    for x0,x1 in [(-50,224),(315,590)]:
        side=[(x0,796),(x1,796),(x1-7 if x0<0 else x1,813),(x1-13 if x0<0 else x1,833),
              (x1-24 if x0<0 else x1,862),(x1-20 if x0<0 else x1,960),(x0,960)]
        if x0>0:side=[(315,796),(590,796),(590,960),(329,960),(333,881),(323,846),(320,818)]
        da.pg(im,side,("#324c59","#172a40"),edge=INK,w=1.3)
        da.pg(im,[(x0,766),(x1,766),(x1,796),(x0,796)],("#9b9a88","#5c7778"),edge="#344b51",w=1.0)
        da.taper(im,[(x0,795),(x1,795)],"#d5b997",2,1.1)
        for x in range(int(x0+18),int(x1-10),37):
            da.line(im,[(x,766),(x-11,793)],"#4e6467",1.05)
        for j in range(160):
            x=rng.uniform(x0+3,x1-7);y=rng.uniform(768,954)
            da.taper(im,[(x,y),(x+rng.uniform(2,10),y+rng.uniform(-2,2))],
                     rng.choice(["#526a70","#82918a","#283e50"]),rng.uniform(.45,1.3),.2)
        for j in range(9):
            x=x0+20+j*(x1-x0-30)/9;y=810+rng.randrange(10,80)
            da.line(im,C((x,804),(x-5,y,x+6,y+7,x-4,y+20)),"#203747",.9)
    return da.done(im)

def foliage(ss):
    da=Art((-100,0,1180,1920),ss);im=da.canvas();rng=random.Random(76)
    # Framing grasses and foreground blossom stems, darker than protagonist.
    for x0,y0 in [(-22,880),(35,934),(509,921),(574,840)]:
        for j in range(13):
            ex=x0+rng.uniform(-38,48);ey=y0-rng.uniform(35,110);cx=x0+(ex-x0)*.32
            p=C((x0,y0),(cx,y0-25,ex,ey+18,ex,ey))
            da.taper(im,p,"#192e3e",rng.uniform(3,5),.3)
            for t in (.40,.62,.82):
                x,y=p[round(t*(len(p)-1))]
                q=C((x,y),(x-15,y-5,x-20,y-17,x-13,y-22),(x-3,y-17,x+2,y-8,x,y))
                da.shape(im,q,rng.choice(["#263e47","#344e50","#243c48"]))
    return da.done(im)

def torso(p,ss):
    # Re-ink fitted body and cloth flaps in the pelvis-relative pose.
    f=p["f"];root=p["root"];angle=p["angle"];T=lambda q:[xf(root,angle,v) for v in q]
    da=Art(bbox(T([(-155,-152),(65,-155),(80,42),(-150,64)]),12),ss);im=da.canvas()
    def pg(q,c,edge=INK,w=1.2):da.pg(im,T(q),c,edge,w)
    def line(q,c,w=1,b=.2):da.taper(im,T(q),c,w,b)
    # Warm lightweight jacket, structured shoulders, cropped tapered waist.
    q=C((-42,-118),(-27,-134,-7,-139,5,-136),(22,-136,40,-128,45,-113),
        (48,-94,33,-74,31,-51),(32,-33,40,-15,40,3),
        (20,19,-18,19,-39,5),(-45,-15,-38,-37,-41,-56),
        (-50,-76,-53,-105,-42,-118))
    pg(q,("#eeb871","#8f4e43"),w=1.55)
    pg(C((-37,-118),(-22,-126,-12,-130,-4,-132),(-9,-108,-14,-91,-17,-68),
         (-21,-43,-20,-17,-13,7),(-29,8,-36,3,-38,-5),(-43,-29,-35,-47,-42,-61),
         (-47,-81,-49,-100,-37,-118)),("#cb8d58","#a65b4b"),edge=None)
    pg(C((9,-136),(19,-127,26,-116,32,-101),(24,-79,20,-55,20,-32),(21,-13,28,2,28,10),
         (15,15,4,15,-9,11),(-16,-11,-17,-39,-11,-70),(-8,-96,-1,-118,9,-136)),
       ("#e9d6af","#b68b69"),edge="#78584f",w=.8)
    # Shadow under shoulder and seams; angular cel shadows separate planes.
    pg([(-40,-109),(-22,-98),(-31,-71),(-39,-47),(-45,-66)],("#a65d4b","#80464b"),edge=None)
    pg([(32,-104),(44,-111),(38,-84),(30,-69),(25,-83)],("#efc17f","#c48058"),edge=None)
    pg([(-12,-72),(11,-75),(13,-67),(-10,-64)],("#73554d","#4d3d43"),edge=None)
    for x,y in [(-15,-106),(-11,-83),(-10,-59),(-9,-34)]:
        da.oval(im,(*T([(x-1.6,y-1.6)])[0],*T([(x+1.6,y+1.6)])[0]),"#e9d8a5") if abs(angle)<8 else None
    line(C((-38,-116),(-30,-102,-30,-81,-36,-70)),"#ffd495",1.55,.4)
    line(C((39,-104),(30,-91,27,-75,27,-66)),"#ffe1a0",1.4,.25)
    for q in [C((-37,-52),(-26,-42,-27,-31,-35,-23)),C((33,-49),(24,-36,27,-28,34,-22)),C((-32,0),(-19,3,-10,4,-3,7))]:
        line(q,"#774849",1.3,.15)
    # Wide waist harness and seam under tension, cropped jacket over trousers.
    pg([(-36,-12),(34,-13),(39,1),(-38,4)],("#4d665f","#283f48"),edge="#1c3440",w=1)
    pg([(-8,-14),(7,-14),(11,-2),(5,3),(-8,2),(-13,-5)],("#ecd99f","#9d765a"),edge="#58453d",w=.9)
    da.shape(im,T([(-4,-10),(4,-10),(6,-4),(-4,-2)]),"#4f665f")
    # The orange scarf trails opposite travel, with a delayed swinging tip.
    k=math.sin(math.pi*max(0,min(1,(f-17)/65)))
    lag=12+54*k
    swing=9*math.sin(f*.29)*k
    tip=(-61-lag,-91+swing)
    q=C((-2,-127),(-23,-133,-49,-116,*a(tip,(15,-10))),
        (*a(tip,(3,-7)),*a(tip,(-2,-3)),*tip),
        (*a(tip,(10,6)),*a(tip,(18,3)),*a(tip,(21,1))),
        (-45-lag,-85+swing,-19,-112,8,-120),(6,-127,2,-130,-2,-127))
    pg(q,("#d77a55","#a75050"),edge="#70444b",w=1)
    line(C((-6,-127),(-26,-129,-40,-113,*a(tip,(6,-4)))),"#ffd295",1.35,.2)
    q2=C((-7,-124),(-31,-120,-42,-111,-53-lag,-95+swing),
         (-63-lag,-83+swing,-69-lag,-84+swing,-73-lag,-77+swing),
         (-63-lag,-78+swing,-49-lag,-79+swing,-41-lag,-90+swing),
         (-25,-112,-10,-120,9,-119))
    pg(q2,("#f3b873","#ba694e"),edge="#83464a",w=.8)
    line(C((-7,-124),(-32,-119,-47-lag,-98+swing,-65-lag,-81+swing)),"#edc48c",.9,.15)
    return da,im

def leg(p,which,ss):
    h,k,b=p[which];far=which=="far";pitch=p[which+"_pitch"]
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((h,k,b),(17 if far else 20,13 if far else 14,9.4))
    q=limb_outline(h0,h1,k0,k1,b0,b1,h,b,v1,v2,17)
    boot=lambda q:[xf(b,pitch,v) for v in q]
    da=Art(bbox([h,k,b,*boot([(-19,-21),(44,-20),(44,24),(-19,24)])],38),ss);im=da.canvas()
    da.pg(im,q,("#355763","#203746") if far else ("#578080","#294b58"),edge=INK,w=1.45,axis="x")
    # Shaped light planes track knee and calf, no uniform tube.
    q0=a(h,p1,-10);q1=a(k,mid,-8);q2=a(b,p2,-4)
    hi=rounded_side(q0,q1,q2,v1,v2,15)+rounded_side(a(b,p2,-8),a(k,mid,-13),a(h,p1,-17),(-v2[0],-v2[1]),(-v1[0],-v1[1]),15)
    da.pg(im,hi,("#6b8887","#4c6870") if not far else ("#48676e","#36545e"),edge=None)
    da.taper(im,rounded_side(a(h,p1,-15),a(k,mid,-11),a(b,p2,-7),v1,v2,14),"#acb7a2",.95,.2)
    # Distinct tapered folds and a thigh utility patch.
    patch=[a(a(h,v1,24),p1,7),a(a(h,v1,24),p1,17),a(a(h,v1,55),p1,15),a(a(h,v1,55),p1,4)]
    da.pg(im,patch,("#415d65","#263f53"),edge="#28434f",w=.6)
    for off in (-11,1,12):
        j=a(k,v2,off)
        da.taper(im,C(a(j,mid,12),(*a(j,v2,5),*a(j,v2,-2),*a(j,mid,-10))),"#263c4d",1.55,.18)
    # Solid boots with lace geometry, toe, heel, seam and actual level sole.
    shell=C((-12,-18),(-4,-21,8,-19,12,-10),(17,-5,31,1,40,5),(46,8,46,14,44,16),
            (32,18,10,17,-14,17),(-18,15,-18,1,-12,-18))
    da.pg(im,boot(shell),("#997457","#403e42") if not far else ("#735c53","#343a44"),edge="#252b36",w=1.3)
    da.pg(im,boot([(-17,12),(44,12),(44,17),(-17,17)]),("#514b47","#252e38"),edge="#25303b",w=.8)
    da.taper(im,boot(C((-11,-14),(2,-16,13,-5,23,1),(30,5,35,4,42,8))),"#d9bc8a",1.3,.2)
    for x in (4,10,16,22):
        da.line(im,boot([(x,-5),(x+5,2)]),"#d2b98c",.9)
    for x in (-8,3,14,25,36):
        da.line(im,boot([(x,14),(x,17)]),"#1e3040",.7)
    return da,im

def sleeve(p,which,ss):
    sh,e,w=p[which];far=which=="back"
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((sh,e,w),(16 if far else 17,11.5,7.9))
    da=Art(bbox((sh,e,w),29),ss);im=da.canvas()
    q=limb_outline(h0,h1,k0,k1,b0,b1,sh,w,v1,v2,13)
    da.pg(im,q,("#a96b55","#67444e") if far else ("#e9ad6c","#995447"),edge=INK if far else None,w=1.4,axis="x")
    if not far:
        da.taper(im,rounded_side(h0,k0,b0,v1,v2,13),INK,1.3,.9)
        da.line(im,rounded_side(b1,k1,mix(k1,h1,.67),(-v2[0],-v2[1]),(-v1[0],-v1[1]),11),INK,1.1)
    hi=rounded_side(a(sh,p1,-8),a(e,mid,-3),a(w,p2,-3),v1,v2,11)+rounded_side(a(w,p2,-7),a(e,mid,-9),a(sh,p1,-13),(-v2[0],-v2[1]),(-v1[0],-v1[1]),11)
    da.pg(im,hi,("#c18c60","#8c514d") if far else ("#ffd497","#c77d56"),edge=None)
    for off in (-10,0,8):
        j=a(e,v2,off);da.taper(im,C(a(j,mid,9),(*a(j,v2,3),*a(j,v2,-1),*a(j,mid,-8))),"#7b494a",1.2,.2)
    back=a(w,v2,-13);front=a(w,v2,2)
    da.pg(im,[a(back,p2,10),a(front,p2,9),a(front,p2,-9),a(back,p2,-10)],("#536b67","#354a53"),edge="#293d47",w=1)
    da.line(im,[a(back,p2,-8),a(back,p2,8)],"#e7c59b",1.1)
    return da,im

def hand(p,which,ss):
    _,e,w=p[which];f=p["f"];far=which=="back"
    # Natural hand size; during flight a spread palm, on landing fingers curl.
    ang=math.degrees(math.atan2(w[1]-e[1],w[0]-e[0]))
    open0=(24<=f<=58 and not far) or (58<=f<=70 and far)
    T=lambda q:[xf(w,ang,v) for v in q]
    da=Art(bbox(T([(-10,-13),(34,-19),(34,15),(-10,15)]),5),ss);im=da.canvas()
    if open0:
        q=C((-7,-5),(0,-7,5,-7,9,-6),(12,-9,14,-14,17,-15),(20,-15,20,-12,17,-8),
            (23,-9,28,-12,31,-11),(34,-10,31,-7,26,-4),(32,-6,35,-5,34,-2),
            (31,1,27,1,24,2),(29,0,33,1,32,4),(31,7,26,7,23,8),
            (26,8,29,10,27,12),(23,15,17,11,11,9),(5,7,-3,7,-7,5),(-9,1,-8,-2,-7,-5))
    else:
        q=C((-7,-5),(0,-7,6,-7,10,-7),(15,-9,20,-12,24,-8),(27,-6,28,-2,26,1),
            (29,3,29,6,25,8),(24,11,20,12,16,10),(11,12,5,8,-7,5),(-8,2,-9,-2,-7,-5))
    da.pg(im,T(q),("#e4b18a","#aa745d") if not far else ("#c79474","#9d685b"),edge="#67444a",w=.9,axis="x")
    for y in (-4,0,4,8):
        da.taper(im,T(C((15,y),(19,y-1,24,y+1,26,y+1))),"#955f55",.65,.15)
    thumb=C((1,-5),(6,-9,10,-7,15,-3),(18,0,17,3,13,2),(9,0,7,-2,4,-1))
    da.pg(im,T(thumb),("#f0bc92","#bb8465"),edge="#955f55",w=.65)
    # Wrist guard and fingertip/nail highlight read as structured articulated
    # hand rather than a single circular sprite.
    da.pg(im,T([(-7,-6),(2,-7),(4,7),(-7,6)]),("#647a6e","#384e54"),edge="#2f4146",w=.8)
    da.taper(im,T([(6,-5),(10,-4),(14,-1)]),"#f5d0a5",.9,.2)
    return da,im

def head_art(expression,ss):
    # Native original side-three-quarter profile. Local anchor at neck.
    da=Art((-110,-182,125,32),ss);im=da.canvas()
    # Long neck, adult jaw, asymmetrical face profile. Hair silhouette is a
    # short swept crop; richer cel shadow and small loose locks.
    da.pg(im,C((-13,-6),(-9,-17,-10,-26,-12,-34),(2,-36,12,-36,15,-32),
             (12,-19,15,-11,20,-4),(17,8,-4,9,-13,-6)),("#cc9871","#88564e"),edge="#66474b",w=1)
    hair=C((-31,-59),(-37,-76,-26,-92,-8,-95),(10,-102,30,-88,36,-70),
           (45,-58,27,-48,21,-43),(15,-31,-5,-29,-21,-39),(-30,-40,-40,-49,-31,-59))
    da.pg(im,hair,("#32475d","#15273f"),edge=INK,w=1.55)
    face=C((-15,-81),(-3,-90,15,-86,23,-71),(29,-64,29,-59,30,-54),
           (34,-50,36,-48,37,-46),(37,-43,33,-42,31,-41),(31,-36,32,-32,29,-30),
           (25,-23,16,-21,8,-23),(-2,-25,-11,-31,-14,-40),(-25,-46,-27,-70,-15,-81))
    da.pg(im,face,("#f0bd91","#cf936e"),edge="#66464b",w=1.05,axis="x")
    da.shape(im,C((-17,-66),(-12,-55,-8,-50,-6,-38),(0,-27,11,-25,18,-26),
                 (10,-20,1,-24,-8,-29),(-21,-40,-22,-48,-17,-66)),"#a8735d")
    da.shape(im,C((13,-47),(19,-52,26,-50,28,-44),(24,-38,17,-40,13,-47)),"#dc9274")
    # Ear set behind cheek and locks, clear anatomical contour.
    da.oval(im,(-19,-54,-7,-37),"#db9f76","#7d544d",.8)
    da.taper(im,C((-16,-50),(-13,-52,-11,-47,-14,-43)),"#a66c5b",.8,.2)
    da.oval(im,(-15,-41,-10,-36),None,"#e9c17c",.8)
    # Eyelid and iris in genuine profile. Expressions re-inked individually.
    if expression=="blink":
        da.taper(im,C((8,-59),(15,-55,23,-56,28,-59)),"#293246",1.55,.5)
    else:
        eye=C((8,-59),(14,-63,22,-63,28,-59),(23,-54,14,-53,8,-59))
        da.pg(im,eye,("#f8ebd0","#d3d8ca"),edge="#303747",w=.85)
        da.oval(im,(19,-62,26,-54),"#b68148","#5d4d48",.6)
        da.oval(im,(21,-61,24,-55),"#282c3c")
        da.oval(im,(22,-61,23.7,-59.3),"#fff8dc")
        da.taper(im,C((7,-59),(12,-64,21,-64,29,-59)),"#20293f",1.35,.5)
    browshift=2 if expression=="strain" else -1 if expression in ("relief","smile") else 0
    da.taper(im,C((8,-67+browshift),(14,-70,23,-69,27,-66+browshift)),"#354052",1.5,.35)
    da.taper(im,C((27,-52),(29,-48,34,-47,36,-46)),"#a56f59",.85,.3)
    if expression=="smile":
        da.taper(im,C((18,-35),(24,-32,29,-33,31,-36)),"#8c514e",1.2,.3)
    elif expression=="strain":
        da.shape(im,C((21,-34),(26,-36,29,-36,31,-35),(30,-32,27,-31,22,-33)),"#8d514e")
    else:
        da.taper(im,C((21,-35),(25,-34,28,-35,30,-35)),"#87534f",.95,.2)
    da.taper(im,C((13,-25),(18,-24,23,-26,25,-28)),"#e7ae80",.85,.2)
    # Angular hand-drawn fringe with distinct strands and rim-light.
    fringe=C((-31,-69),(-34,-88,-19,-98,-2,-98),(13,-99,29,-89,32,-78),
              (26,-79,19,-78,16,-74),(12,-66,9,-63,4,-61),
              (8,-69,8,-73,7,-76),(-1,-68,-8,-63,-15,-61),
              (-10,-68,-9,-75,-10,-77),(-17,-71,-24,-64,-26,-49),
              (-33,-49,-37,-58,-31,-69))
    da.pg(im,fringe,("#5b6e78","#20354b"),edge=INK,w=1.3,axis="y")
    da.shape(im,C((-26,-75),(-17,-88,-4,-90,14,-87),(17,-85,19,-82,19,-80),
                 (4,-82,-3,-79,-12,-74),(-18,-68,-21,-67,-26,-75)),"#72838a")
    for q in [C((-29,-77),(-19,-92,-1,-96,15,-91)),C((-16,-83),(-9,-88,0,-91,6,-90)),
              C((19,-82),(27,-78,28,-74,24,-70)),C((-34,-69),(-31,-58,-27,-55,-26,-51))]:
        da.taper(im,q,"#b6b9aa",1.1,.2)
    da.taper(im,C((-15,-97),(-22,-101,-28,-99,-30,-95)),"#d8aa70",1.3,.2)
    # Small trailing cloth/hair clasp; original costume identity.
    da.pg(im,[(-31,-67),(-24,-69),(-20,-63),(-29,-61)],("#ffce82","#c76d50"),edge="#9c5550",w=.7)
    return da.done(im)

def shadow_sprite():
    w,h=200,34;m=Image.new("L",(w,h));q=m.load()
    for y in range(h):
        for x in range(w):
            d=((x-w/2)/(w/2))**2+((y-h/2)/(h/2))**2;q[x,y]=round(145*max(0,1-d)**2)
    im=Image.new("RGBA",(w,h),"#172b3b");im.putalpha(m);return im

def cel_layer(name,z,origins):
    return layer(name,z,keys=[hold(f,x=x,y=y) for f,(x,y) in origins],cels=[(f,f"{name}-{f:03}") for f,_ in origins])

def doc(origins):
    layers=[layer("sky-depth",-30,"stage",transform={"x":-100}),
            layer("stone-platforms",-22,"platforms",transform={"x":-100}),
            layer("near-shadow",-19,"shadow",pivot=[100,17],keys=[hold(f,x=2*(pose(f)["near"][2][0]+12),y=FLOOR*2,opacity=(1 if f<=24 or f>=58 else 0)) for f in EXPOSURES]),
            layer("far-shadow",-19,"shadow",pivot=[100,17],keys=[hold(f,x=2*(pose(f)["far"][2][0]+12),y=FLOOR*2,opacity=(1 if f<=21 or 66<=f<=83 or f>=98 else 0)) for f in EXPOSURES]),
            cel_layer("far-leg",-10,origins["far-leg"]),cel_layer("near-leg",-9,origins["near-leg"]),
            cel_layer("back-sleeve",-8,origins["back-sleeve"]),cel_layer("back-hand",-7,origins["back-hand"]),
            cel_layer("near-sleeve",-1,origins["near-sleeve"]),cel_layer("torso",0,origins["torso"]),
            layer("head",-.5,pivot=[110,182],keys=[hold(f,x=pose(f)["head"][0]*2,y=pose(f)["head"][1]*2,rotation=pose(f)["headrot"]+pose(f)["angle"]*.45) for f in EXPOSURES],
                  cels=[(f,"head-"+exp) for f,exp in FACIAL]),
            cel_layer("near-forearm",5,origins["near-forearm"]),cel_layer("near-hand",6,origins["near-hand"]),
            layer("foreground",10,"foreground",transform={"x":-100})]
    return {"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS,"duration":FRAMES/FPS,"background":"#17263d"},
            "layers":layers,"camera":{"keyframes":[key(0,x=55,y=-8,scale=1.03),key(17,x=48,y=-5,scale=1.045),
                key(40,x=5,y=45,scale=1.035),key(58,x=-24,y=-5,scale=1.035),key(64,x=-31,y=-8,scale=1.045),
                key(98,x=-130,y=20,scale=1.16),key(119,x=-139,y=23,scale=1.18)]}}

def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".skylatch-") as td:
        out=Path(td)/"skylatch";out.mkdir()
        stage(ss).save(out/"stage.png");platforms(ss).save(out/"platforms.png");foliage(ss).save(out/"foreground.png")
        shadow_sprite().save(out/"shadow.png")
        for exp in sorted({e for _,e in FACIAL}):
            head_art(exp,ss).save(out/("head-"+exp+".png"))
        writers={"far-leg":lambda p:leg(p,"far",ss),"near-leg":lambda p:leg(p,"near",ss),
                 "back-sleeve":lambda p:sleeve(p,"back",ss),"back-hand":lambda p:hand(p,"back",ss),
                 "near-sleeve":lambda p:sleeve(p,"arm",ss),"near-hand":lambda p:hand(p,"arm",ss),
                 "torso":lambda p:torso(p,ss)}
        origins={k:[] for k in writers};origins["near-forearm"]=[]
        for f in EXPOSURES:
            p=pose(f)
            for name,maker in writers.items():
                da,im=maker(p);fn=f"{name}-{f:03}";xy=write_cel(out,fn,da,im);origins[name].append((f,xy))
                if name=="near-sleeve":
                    over,_=distal_overlay(out,f,p,xy);origins["near-forearm"].append((f,over))
        write(out/"scene.json",doc(origins))
        write(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
                                  "shots":[{"id":"skylatch","scene":"scene.json","start":0,"end":FRAMES}]})
        write(out/"skylatch-report.json",audit(Scene(out/"scene.json")))
        _rename_noreplace(out,target)
    return target/"project.json"

def audit(scene):
    # Native independent asset registration: sample wrist overlap, hand core,
    # ankle, whole planted sole from heel through toe, and arm/leg link lengths.
    worst=0.;min_alpha=255;feet=[];hands=[];poses=[];whole_hands={};projected=[]
    def sample(name,q,f):
        lay=scene.ids[name];im=lay["cels"][max(i for i,t in enumerate(lay["times"]) if t<=f/FPS)][1]
        tr=lay["track"].evaluate(f/FPS);x=round(q[0]*2-tr["x"]);y=round(q[1]*2-tr["y"])
        return im.getpixel((x,y))[3] if 0<=x<im.width and 0<=y<im.height else 0
    for f in range(FRAMES):
        p=pose(f);vals=[]
        for chain,l1,l2 in [("near",THIGH,SHIN),("far",THIGH,SHIN),("arm",UPPER,LOWER),("back",UPPER,LOWER)]:
            x,e,y=p[chain];worst=max(worst,abs(math.dist(x,e)-l1),abs(math.dist(e,y)-l2))
        for chain,sle,han in [("arm","near-sleeve","near-hand"),("back","back-sleeve","back-hand")]:
            sh,e,w=p[chain];v=u(e,w)
            av=[sample(sle,sh,f),sample(sle,a(w,v,-4),f),sample(han,w,f),sample(han,a(w,v,7),f),sample("torso",sh,f)]
            vals+=av;hands.append({"frame":f,"hand":chain,"alpha":av})
            # Full drawing connected to wrist; independent binary alpha test.
            ident=(han,p["f"])
            if ident not in whole_hands:
                lay=scene.ids[han];im=lay["cels"][max(i for i,t in enumerate(lay["times"]) if t<=f/FPS)][1]
                tr=lay["track"].evaluate(f/FPS)
                mask=im.getchannel("A").point(lambda v:255 if v>=128 else 0)
                xy=(round(w[0]*2-tr["x"]),round(w[1]*2-tr["y"]))
                area=mask.histogram()[255]
                ImageDraw.floodfill(mask,xy,1,thresh=0)
                disconnected=mask.histogram()[255]
                if disconnected>2:raise ValueError(f"detached hand ink {f}/{chain}: {disconnected}")
                whole_hands[ident]={"frame":p["f"],"hand":chain,"solid_area":area,"unconnected_pixels":disconnected}
            if f in SAMPLES:
                cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960))
                xx,yy=map(round,point(cm,2*w[0],2*w[1]))
                if not(0<=xx<1080 and 0<=yy<1920):raise ValueError("hand outside camera")
                aa=scene.frame(f,layer_ids={han},transparent=True).getpixel((xx,yy))[3]
                if aa<128:raise ValueError("actual projected wrist missing")
                projected.append({"frame":f,"kind":"hand","id":chain,"alpha":aa})
        for chain in ("near","far"):
            h,k,b=p[chain];vals += [sample(chain+"-leg",k,f),sample(chain+"-leg",b,f)]
            planted=(f<=24 or f>=58) if chain=="near" else (f<=21 or 66<=f<=83 or f>=98)
            if planted:
                av=[sample(chain+"-leg",(b[0]+x,FLOOR-.9),f) for x in range(-12,40)]
                if min(av)<128 or abs(b[1]-779)>1e-6 or abs(p[chain+"_pitch"])>1e-6:
                    raise ValueError(f"plant {f}/{chain}: {b} {av}")
                edge=[b[0]-15,b[0]+43]
                if not(edge[1]<=224 or edge[0]>=315):raise ValueError(f"support gap at {f}/{chain}")
                feet.append({"frame":f,"foot":chain,"minimum_sole_alpha":min(av),"whole_sole_samples":len(av),"edge":edge})
                if f in SAMPLES:
                    cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960))
                    plane=scene.frame(f,layer_ids={chain+"-leg"},transparent=True)
                    aa=[]
                    for x in (-10,0,14,27,38):
                        xx,yy=map(round,point(cm,2*(b[0]+x),2*(FLOOR-.9)))
                        if not(0<=xx<1080 and 0<=yy<1920):raise ValueError("planted sole outside camera")
                        aa.append(plane.getpixel((xx,yy))[3])
                    if min(aa)<128:raise ValueError(f"actual projected sole missing {f}/{chain} {aa}")
                    projected.append({"frame":f,"kind":"sole","id":chain,"alpha":min(aa)})
        if min(vals)<128:raise ValueError(f"attachment {f}: {vals}")
        min_alpha=min(min_alpha,*vals)
        poses.append({"frame":f,"cel":p["f"],"root":p["root"]})
    if worst>1e-6:raise ValueError("bone error")
    return {"frames":scene.frames,"source_pixels":scene.total_pixels,"exposures":len(EXPOSURES),
            "max_bone_error_design_px":worst,"min_attachment_alpha":min_alpha,"hands":hands,"planted_feet":feet,
            "poses":poses,"whole_hand_drawings":list(whole_hands.values()),"projected_registration":projected,"native_sample_sha256":{str(f):sha(scene.frame(f).tobytes()) for f in SAMPLES}}

if __name__=="__main__":
    parser=argparse.ArgumentParser();subp=parser.add_subparsers(dest="command",required=True)
    b=subp.add_parser("build");b.add_argument("out");b.add_argument("--ss",type=int,choices=[1,2],default=2)
    ar=parser.parse_args()
    if ar.command=="build":print(build(ar.out,ar.ss))
