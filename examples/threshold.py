"""Threshold — original grounded turn, a door opening cue and three weight transfers.

Independent authored source cels, using the original Firstlight character artwork
for continuity. No external media, sound, learned models or raster from a video.
"""
from __future__ import annotations
import argparse, math, random, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from anime_engine.core import Scene, matrix
from anime_engine.rig import point
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import firstlight as f0, skylatch as s
from examples.emberstep import Art,bbox,ik,xf,a,u,normal,bone_outline,rounded_side,limb_outline,write_cel
from examples.registration_portrait_demo import curve as C

FPS=24;FRAMES=144;SIZE=(1080,1920);FLOOR=825
INK="#252b38";THIGH=116.;SHIN=120.;UPPER=f0.UPPER;LOWER=f0.LOWER
BODY=((0,178,570,0,0.0),(13,177,572,-1,0.0),(23,188,585,0,.15),
      (30,204,583,2,.44),(40,205,574,2,.71),(52,211,581,4,.82),
      (62,233,575,5,.88),(74,260,582,3,.92),(83,270,576,3,.92),
      (96,292,580,2,.95),(109,294,570,1,.92),(126,296,570,-1,.87),(143,295,570,0,.87))
# Alternating left pivot-step, right progression, left recovery. Planted
# contacts hold exact world positions; swing has a squared sine lift arc.
STEPS={"left":((28,50,140,191,31),(76,98,191,266,38)),
       "right":((52,74,220,320,46),)}
START={"left":140.,"right":220.}
EXPOSURES=tuple(sorted(set(range(0,24,3))|set(range(24,104,2))|set(range(104,144,3))|
                       {28,50,52,74,76,98,143}))
FACES=((0,"F,front,watch"),(9,"F,right,watch"),(18,"F,right,blink"),
       (21,"R1,right,watch"),(32,"R2,right,watch"),(79,"R2,right,relief"),
       (104,"R2,up,relief"),(118,"R1,up,relief"),(126,"R1,front,smile"),
       (132,"R1,front,smile-half"),(134,"R1,front,smile-blink"),(136,"R1,front,smile"))
# wrists are relative to individually projected shoulder pins; counter-swing,
# turn anticipation and a small bent-elbow palm toward the open doorway.
ARMS=((0,-5,164,7,164),(18,-12,160,-9,160),(28,-21,154,19,155),
      (42,33,153,-27,154),(50,13,162,-8,162),(62,-27,157,41,147),
      (74,-7,162,14,162),(86,30,152,-24,153),(98,0,163,15,162),
      (107,-3,164,17,155),(117,-3,163,77,42),(126,-5,163,55,85),(143,-4,164,7,164))
HEAD=((0,0),(12,-3),(21,-4),(32,2),(44,3),(62,5),(76,3),(95,1),(111,-3),(124,-4),(143,-1))
SAMPLES=(0,12,24,28,36,48,50,60,66,74,84,98,110,118,126,143)

def track(rows,f,names):
    if f<=rows[0][0]:return rows[0][1:]
    for l,r in zip(rows,rows[1:]):
        if f<=r[0]:
            t=(f-l[0])/(r[0]-l[0]);q=t*t*(3-2*t)
            return tuple(x+(y-x)*q for x,y in zip(l[1:],r[1:]))
    return rows[-1][1:]
def foot(name,f):
    x=START[name];y=805. if name=="right" else 801.;pitch=0.
    for lo,hi,start,end,lift in STEPS[name]:
        if f>=hi:x=end;continue
        if f<=lo:break
        t=(f-lo)/(hi-lo);smooth=t*t*(3-2*t);arc=math.sin(math.pi*t)**2
        x=start+(end-start)*smooth;y-=lift*arc;pitch= -18*arc+10*arc*math.sin(2*math.pi*t);break
    return (x,y),pitch

def pose(frame):
    f=max(z for z in EXPOSURES if z<=frame)
    x,y,ang,yaw=track(BODY,f,("x","y","angle","yaw"));root=(x,y)
    # Individual shoulder-pelvis planes converge as the body rotates;
    # near shoulder stays wider, far shoulder recedes and rides slightly.
    shl=xf(root,ang,(-47*(1-.48*yaw),-157-3*yaw))
    shr=xf(root,ang,(47*(1-.29*yaw),-157+2*yaw))
    hl=xf(root,ang,(-24*(1-.44*yaw),-2*yaw))
    hr=xf(root,ang,(24*(1-.34*yaw),3*yaw))
    b0,lp=foot("left",f);b1,rp=foot("right",f)
    lx,ly,rx,ry=track(ARMS,f,("lx","ly","rx","ry"))
    wl=xf(shl,ang,(lx,ly));wr=xf(shr,ang,(rx,ry))
    return dict(f=f,root=root,angle=ang,yaw=yaw,head=xf(root,ang,(7*yaw,-192)),
                headrot=track(HEAD,f,("rot",))[0],
                left=(hl,ik(hl,b0,THIGH,SHIN,-1),b0),right=(hr,ik(hr,b1,THIGH,SHIN,-1),b1),
                la=(shl,ik(shl,wl,UPPER,LOWER,1),wl),ra=(shr,ik(shr,wr,UPPER,LOWER,1),wr),
                lp=lp,rp=rp)

def torso(p):
    # New source silhouette and asymmetric seam geometry. Paths are projected
    # separately to the near/far side, not an affine turn of a raster.
    root,ang,yaw=p["root"],p["angle"],p["yaw"]
    def P(q):
        x,y=q
        width=1-yaw*(.44 if x<0 else .27)
        near=(1-max(0,min(1,abs(x)/52)))*14*yaw
        return xf(root,ang,(x*width+near,y))
    T=lambda q:[P(v) for v in q]
    d=Art(bbox(T([(-85,-207),(85,-207),(85,28),(-85,28)]),13),2);im=d.canvas()
    def pg(q,c,edge=INK,w=1.1):d.pg(im,T(q),c,edge,w,"x")
    def ln(q,c,w=1.2,end=.22):d.taper(im,T(q),c,w,end)
    # Sleeved jacket opens toward the threshold, with separate front
    # panels and contours tied to the shoulder roots.
    jacket=C((-17,-196),(-40,-196,-60,-182,-58,-165),
             (-54,-139,-45,-120,-41,-85),(-38,-50,-45,-10,-44,11),
             (-17,23,21,23,44,10),(43,-17,36,-49,40,-89),
             (46,-125,59,-142,57,-166),(55,-187,31,-194,15,-197),
             (-3,-201,-9,-200,-17,-196))
    pg(jacket,("#a87648","#d8a269"),INK,1.5)
    pg(C((-20,-190),(-13,-180,13,-178,18,-191),(27,-154,19,-87,23,-42),
        (23,-14,25,5,23,12),(-24,16,-26,10,-24,-15),
        (-21,-61,-19,-114,-25,-157),(-25,-172,-23,-181,-20,-190)),
        ("#c0b69f","#eadfc3"),"#746b5d",.85)
    pg(C((-53,-174),(-54,-118,-38,-90,-38,-58),(-36,-25,-41,-3,-42,8),
         (-38,13,-29,15,-22,10),(-25,-25,-18,-65,-23,-98),(-24,-132,-27,-157,-53,-174)),
         ("#a47649","#74543e"),None)
    pg(C((43,-177),(47,-142,36,-120,36,-91),(32,-57,33,-29,40,9),
         (35,14,28,16,24,11),(24,-24,23,-53,23,-89),(29,-122,25,-159,43,-177)),
         ("#f1c98b","#a97446"),None)
    for side in (-1,1):
        pg([(side*2,-171),(side*25,-185),(side*39,-169),(side*15,-124),(side*7,-152)],
           ("#eac082","#ad7849"),"#936a46",.8)
        # Far pocket recedes and appears narrower rather than mirroring.
        pocket=[(side*18,-80),(side*39,-87),(side*40,-56),(side*18,-53)]
        pg(pocket,("#a9784e","#d9a76b"),"#815d46",.7)
        ln([(side*17,-81),(side*39,-88)],"#f2d199",1.1)
        ln(C((side*48,-151),(side*42,-134,side*37,-112,side*31,-99)),"#f1c688")
        for yy in (-44,-30,-18):
            ln(C((side*35,yy),(side*30,yy+2,side*26,yy+6,side*22,yy+5)),"#96654d",1.05)
    for yy in (-96,-66,-35,-4):
        px,py=P((5,yy));d.oval(im,(px-1.6,py-1.6,px+1.6,py+1.6),"#d9bb83","#6a5445",.5)
    pg([(-44,5),(44,5),(42,16),(-43,18)],("#6a6153","#424651"),"#4e4948",.85)
    ln([(-43,6),(42,6)],"#ceba94",.85)
    pg(C((-20,-194),(-12,-202,13,-202,24,-193),(22,-179,7,-170,-5,-171),
        (-21,-172,-26,-182,-20,-194)),("#4c7777","#284f5d"),"#293e4d",1.1)
    ln(C((-19,-189),(-8,-180,10,-180,21,-190)),"#a0ad9c")
    lag=min(1,abs(math.sin(p["f"]*.14)))*7*yaw if 28<=p["f"]<100 else 0
    pg(C((8,-178),(23,-173,32,-157,36-lag,-143),(37-lag,-132,25-lag,-117,11-lag,-125),
        (13,-145,8,-159,1,-171),(0,-176,4,-179,8,-178)),("#638b7b","#2f5264"),"#304851",1)
    ln(C((11,-174),(25,-160,32-lag,-142,24-lag,-131)),"#a1aa89")
    return d,im

def leg(p,n):
    h,k,b=p[n];far=n=="left";yaw=p["yaw"]
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((h,k,b),(21 if far else 23,15 if far else 16,11))
    d=Art(bbox((h,k,b),43),2);im=d.canvas()
    q=limb_outline(h0,h1,k0,k1,b0,b1,h,b,v1,v2,15)
    d.pg(im,q,("#425d69","#273d50") if far else ("#5f7880","#2b4357"),edge="#263746",w=1.15,axis="x")
    hi=rounded_side(a(h,p1,-11),a(k,mid,-7),a(b,p2,-5),v1,v2,14)+rounded_side(a(b,p2,-9),a(k,mid,-12),a(h,p1,-18),(-v2[0],-v2[1]),(-v1[0],-v1[1]),14)
    d.pg(im,hi,("#627f86","#3c5365") if far else ("#7a9696","#456273"),edge=None)
    d.taper(im,rounded_side(a(h,p1,-16),a(k,mid,-11),a(b,p2,-8),v1,v2,14),"#9da89c",.85,.15)
    for off in (-7,3,11):
        z=a(k,v2,off);d.taper(im,C(a(z,mid,10),(*a(z,v2,3),*a(z,v2,-3),*a(z,mid,-8))),"#344d60",1.2,.24)
    # Draw an actual progressively side-facing boot contour. The ankle/
    # sole contact is kept in original coordinates; pitch only while lifted.
    forward = 18+14*yaw
    back = -20+2*yaw
    if far:forward -= 2
    pitch=p["lp"] if far else p["rp"]
    T=lambda vs:[xf(b,pitch,(x,y-(4 if far else 0))) for x,y in vs]
    # A small boot depth offset makes the far sole sit on the same floor;
    # compensate its four-pixel higher ankle with a four-pixel longer sole.
    ext=8 if far else 0
    boot=C((back+5,-13),(back,-6,back-1,9,back+2,15+ext),
           (back+12,20+ext,forward-8,20+ext,forward-1,17+ext),
           (forward+4,15+ext,forward+3,7,forward-1,4),
           (forward-9,-1,13,-6,7,-12),(1,-16,back+8,-17,back+5,-13))
    d.pg(im,T(boot),("#806651","#3c4655"),edge="#303641",w=1.15)
    d.pg(im,T([(back+2,13+ext),(forward+1,13+ext),(forward-1,19+ext),(back+3,19+ext)]),("#514c4b","#292f3c"),edge="#28333e",w=.8)
    d.taper(im,T(C((back+8,-11),(0,-13,10,-8,19,1),(forward-5,3,forward-2,7,forward,10))),"#cbaa7c",1.15,.22)
    for yy in (-7,-2,3,8):
        d.line(im,T([(-3,yy),(9+4*yaw,yy+1)]),"#c6ad8a",.72)
    for xx in range(-12,int(forward)-2,9):
        d.line(im,T([(xx,15+ext),(xx,19+ext)]),"#28303d",.7)
    return d,im

def hand(p,n):
    # Same character's original inked relaxed/open hand contours, now
    # assigned to meaningful turn/stride and threshold shielding.
    q=dict(p);q["f"]=43 if n=="ra" and 111<=p["f"]<=130 else 0
    return f0.hand(q,n)

def stage(out):
    d=Art((-40,-20,1120,1940),2);im=d.canvas();rng=random.Random(65101)
    # Painterly, original transit vestibule in cool indigo with asymmetric
    # deep copper beams and an opening warm sliver toward the garden.
    d.pg(im,[(-20,-10),(560,-10),(560,970),(-20,970)],("#233449","#6c707a"),edge=None)
    d.pg(im,[(-20,99),(560,99),(560,740),(-20,740)],("#46566a","#2a3c51"),edge=None)
    # Far stained glass panes and stone pillars, perspective vanishing near door.
    for x in (-16,60,136,212,288):
        d.pg(im,[(x,180),(x+64,175),(x+67,520),(x-1,525)],("#66808a","#34485e"),edge="#2c3d4f",w=2)
        d.pg(im,[(x+7,193),(x+56,190),(x+60,505),(x+6,510)],("#879998","#47647a"),edge="#4c6573",w=.8)
        d.line(im,[(x+7,344),(x+57,340)],"#435765",1.5)
        d.line(im,[(x+32,191),(x+33,509)],"#435765",1.5)
        d.taper(im,[(x+8,207),(x+12,493)],"#b8bbae",.9,.2)
        # scattered narrow diagonal reflections, distinct pane art
        d.pg(im,[(x+8,216),(x+18,210),(x+53,291),(x+52,316)],("#a0b0a8","#6a8591"),edge=None)
    for x in (47,123,199,275,351):
        d.pg(im,[(x,150),(x+13,149),(x+19,740),(x-4,740)],("#697078","#303f50"),edge="#2d3b4c",w=1.5)
        d.taper(im,[(x+2,169),(x+2,731)],"#a1a39b",1.4,.4)
    # Solid open archway. The landscape inside is a true static layer,
    # revealed by a separate sliding wood-metal panel.
    d.pg(im,[(350,227),(519,227),(519,805),(350,805)],("#a6b1aa","#efc38f"),edge="#403d44",w=2)
    for yy,col in ((482,"#b6b9a3"),(566,"#798c86"),(645,"#607c79")):
        ridge=[(350,yy)]+[(x,yy-20-rng.randrange(0,42)) for x in range(355,518,12)]+[(519,yy),(519,805),(350,805)]
        d.pg(im,ridge,(col,"#78938a"),edge=None)
    d.pg(im,[(350,760),(519,760),(519,805),(350,805)],("#c0b196","#8c9b91"),edge=None)
    # Level foreground floor with perspective seams and subtle grain.
    d.pg(im,[(-20,740),(560,740),(560,970),(-20,970)],("#817d75","#424e61"),edge="#3e4b5c",w=1.2)
    for yy in (765,825,889,951):
        d.line(im,[(-20,yy),(560,yy)],"#455262",1.0)
        d.taper(im,[(-20,yy+2),(560,yy+2)],"#a09b82",.7,.18)
    for x in range(-90,660,66):
        d.line(im,[(390+(x-390)*.42,740),(x,970)],"#46515d",.95)
    for i in range(440):
        x=rng.uniform(-20,558);y=rng.uniform(743,966)
        d.taper(im,[(x,y),(x+rng.uniform(1,9),y)],rng.choice(("#a69e83","#777f79","#465669")),rng.uniform(.28,.85),.1)
    # Ceiling rib geometry and ironwork at the edges frame the actor.
    for y in (40,78,118,150):
        d.pg(im,[(-20,y),(560,y-18),(560,y+4),(-20,y+23)],("#4d5766","#2a394d"),edge="#2c3b50",w=1.2)
        d.taper(im,[(-20,y+3),(560,y-15)],"#807f82",1.1,.35)
    f0.grain(d.done(im),651,5).save(out/"stage.png")
    # Panel true separate registered drawing, translated across aperture.
    d=Art((0,0,344,1156),2);im=d.canvas()
    d.pg(im,[(0,0),(172,0),(172,578),(0,578)],("#72564d","#3d4653"),edge="#293b4b",w=2)
    for x in range(5,172,34):
        d.pg(im,[(x,5),(x+29,5),(x+29,570),(x,570)],("#7a665a","#414956"),edge="#3b4855",w=1.1)
        d.taper(im,[(x+3,10),(x+3,567)],"#aa927a",.9,.25)
    for yy in (24,270,540):
        d.pg(im,[(0,yy),(172,yy),(172,yy+11),(0,yy+11)],("#9a8b70","#545660"),edge="#454b56",w=.8)
    d.pg(im,[(23,228),(32,228),(32,290),(23,290)],("#c4ac7c","#625d58"),edge="#424b53",w=.8)
    f0.grain(d.done(im),652,8).save(out/"panel.png")
    # Jamb masks translated panel. Foreground pillar outside opening.
    d=Art((0,0,1120,1920),2);im=d.canvas()
    for q,col in [
        ([(337,214),(351,214),(351,810),(334,810)],("#b29b80","#505761")),
        ([(519,214),(560,206),(560,810),(517,810)],("#80756b","#354557")),
        ([(333,207),(560,207),(560,237),(333,237)],("#aa987b","#545f68"))]:
        d.pg(im,q,col,edge="#394958",w=1.7)
    d.taper(im,[(342,240),(341,806)],"#d5bd95",1.35,.4)
    d.taper(im,[(520,239),(520,805)],"#d1b58e",1.4,.4)
    for xx in (341,526):d.oval(im,(xx-2,226,xx+2,230),"#c1b99d","#4f575f",.5)
    # Fixed gate aperture indicator (warm only when active).
    d.pg(im,[(388,168),(479,168),(479,198),(388,198)],("#4a5966","#2d3c51"),edge="#263b4f",w=1.5)
    d.oval(im,(428,175,442,189),"#8f6a5b","#b18e70",.7)
    f0.grain(d.done(im),653,4).save(out/"jamb.png")
    # Warm light on floor (soft only, independent controllable scene layer).
    d=Art((0,0,1080,1920),2);im=d.canvas()
    d.shape(im,[(350,797),(519,797),(554,960),(248,960)],(255,207,137,89))
    im=im.filter(ImageFilter.GaussianBlur(11*d.ink.ss));d.done(im).save(out/"floorlight.png")
    b=Image.new("RGBA",(58,58),"#ffd17d");al=Image.new("L",b.size);ImageDraw.Draw(al).ellipse((9,9,49,49),fill=190);b.putalpha(al.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(b).ellipse((23,23,35,35),fill="#fff2bc");b.save(out/"indicator.png")
    f0shadow=Image.new("RGBA",(126,40),"#283347");al=Image.new("L",f0shadow.size);ImageDraw.Draw(al).ellipse((13,10,113,30),fill=150)
    f0shadow.putalpha(al.filter(ImageFilter.GaussianBlur(6)));f0shadow.save(out/"shadow.png")
    # Subtle warm alpha-matted face light from the threshold.
    w,h=240,250;al=Image.new("L",(w,h));pa=al.load()
    for yy in range(h):
        for xx in range(w):
            t=((xx-w*.48)/(w*.49))**2+((yy-h*.5)/(h*.51))**2
            pa[xx,yy]=round(80*max(0,1-t)**1.5)
    light=Image.new("RGBA",(w,h),"#eec78e");light.putalpha(al);light.save(out/"facewarm.png")

def doc(origins):
    L=[s.layer("vestibule",-30,"stage",transform={"x":-40,"y":-20}),
       s.layer("door",-29,"panel",keys=[s.key(0,x=700,y=454),s.key(15,x=700,y=454),
               s.key(52,x=1038,y=454),s.key(143,x=1038,y=454)]),
       s.layer("jamb",-28,"jamb"),
       s.layer("threshold-light",-27,"floorlight",keys=[s.key(0,opacity=0),s.key(16,opacity=0),s.key(52,opacity=.9),s.key(143,opacity=.83)]),
       s.layer("open-indicator",-26,"indicator",pivot=[29,29],keys=[s.key(0,x=870,y=364,opacity=0),s.key(8,opacity=0),s.key(12,opacity=1),s.key(143,opacity=.85)])]
    for n in ("left","right"):
        keys=[]
        for f in EXPOSURES:
            b=pose(f)[n][-1];lift=(801 if n=="left" else 805)-b[1]
            keys.append(s.hold(f,x=2*(b[0]+6),y=FLOOR*2,opacity=max(.15,1-lift/52),scale=1+lift/90))
        L.append(s.layer(n+"-shadow",-18,"shadow",pivot=[63,20],keys=keys))
    # Far arm is occluded by body in the turned pose and near arm remains in
    # front; sole and wrist art are separate editable source cels.
    for n,z in (("left-leg",-10),("right-leg",-9),("la-sleeve",-3),("la-hand",-2),("torso",0),("ra-sleeve",3),("ra-hand",4)):
        L.append(s.cel_layer(n,z,origins[n]))
    L.append(s.layer("head",1,pivot=[264,528],
        keys=[s.hold(f,x=2*pose(f)["head"][0],y=2*pose(f)["head"][1],rotation=pose(f)["headrot"],scale=.5) for f in EXPOSURES],
        cels=[(f,"face-"+name.replace(",","-")) for f,name in FACES]))
    L.append(s.layer("face-warm",5,"facewarm",pivot=[120,125],
        keys=[s.hold(f,x=2*(pose(f)["head"][0]+18),y=2*(pose(f)["head"][1]-57)) for f in EXPOSURES]))
    L[-1]["alpha_matte"]="head";L[-1]["blend_mode"]="screen"
    L[-1]["keyframes"] += [s.key(f,opacity=z) for f,z in ((0,0),(15,0),(52,.55),(98,.85),(143,.75))]
    L[-1]["keyframes"].sort(key=lambda q:q["t"])
    return {"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS,"duration":FRAMES/FPS,"background":"#233448"},
            "layers":L,"camera":{"keyframes":[s.key(0,x=0,y=0,scale=1),s.key(143,x=-13,y=-5,scale=1.025)]}}

def sources(out):
    stage(out)
    for token in sorted(set(n for _,n in FACES)):
        f0.face_art(token).save(out/("face-"+token.replace(",","-")+".png"))
    origins={n:[] for n in ("left-leg","right-leg","torso","la-sleeve","ra-sleeve","la-hand","ra-hand")}
    for f in EXPOSURES:
        p=pose(f)
        for n,(d,im) in (("left-leg",leg(p,"left")),("right-leg",leg(p,"right")),("torso",torso(p)),
            ("la-sleeve",f0.sleeve(p,"la")),("ra-sleeve",f0.sleeve(p,"ra")),("la-hand",hand(p,"la")),("ra-hand",hand(p,"ra"))):
            xy=write_cel(out,f"{n}-{f:03}",d,im);origins[n].append((f,xy))
    return origins

def geometry():
    worst=0.;planted=0;min_clear=999.;contacts=[]
    for i in range(FRAMES):
        p=pose(i)
        for n,l1,l2 in (("left",THIGH,SHIN),("right",THIGH,SHIN),("la",UPPER,LOWER),("ra",UPPER,LOWER)):
            q,e,w=p[n];worst=max(worst,abs(math.dist(q,e)-l1),abs(math.dist(e,w)-l2))
            if n in STEPS:
                b,_=foot(n,p["f"]);active=any(lo<p["f"]<hi for lo,hi,*_ in STEPS[n])
                if w!=b:raise ValueError("ankle/foot mismatch")
                if not active:planted+=1
                else:min_clear=min(min_clear,(801 if n=="left" else 805)-w[1])
                contacts.append((i,n,not active,w))
    if worst>1e-7:raise ValueError("limb length drift")
    if any(not any(c[0]==i and c[2] for c in contacts) for i in range(FRAMES)):
        raise ValueError("no planted foot")
    return dict(max_limb_length_error=worst,planted_foot_frames=planted,min_lift_design_px=min_clear)

def audit(scene,draw=True):
    report=geometry();hands={};samples=[];margin=1e6
    def actual(n,f):
        l=scene.ids[n];i=max(i for i,t in enumerate(l["times"]) if t<=f/FPS)
        return l["cels"][i][1],l["track"].evaluate(f/FPS)
    for f in EXPOSURES:
        p=pose(f)
        for n in ("la","ra"):
            im,tr=actual(n+"-hand",f);x,y=p[n][-1];xy=(round(x*2-tr["x"]),round(y*2-tr["y"]))
            mask=im.getchannel("A").point(lambda v:255 if v>=128 else 0)
            if mask.getpixel(xy)!=255:raise ValueError("missing wrist pin")
            ImageDraw.floodfill(mask,xy,1,thresh=0)
            remain=mask.histogram()[255]
            if remain>6:raise ValueError("disconnected hand ink")
            hands[f"{n}:{f}"]=remain
        W=scene.world_matrices(f/FPS)[0];cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960;CM=matrix(cam,(540,960))
        for n in ("left-leg","right-leg","torso","la-sleeve","ra-sleeve","la-hand","ra-hand","head"):
            im,_=actual(n,f);bb=im.getchannel("A").getbbox()
            for x,y in ((bb[0],bb[1]),(bb[2],bb[1]),(bb[0],bb[3]),(bb[2],bb[3])):
                xx,yy=point(CM,*point(W[n],x,y));margin=min(margin,xx,yy,1080-xx,1920-yy)
        if draw and f in (0,28,50,52,74,76,98,110,122,143):
            for n in ("la","ra"):
                x,y=map(round,point(CM,2*p[n][-1][0],2*p[n][-1][1]))
                al=[scene.frame(f,layer_ids={n+suffix},transparent=True).getpixel((x,y))[3] for suffix in ("-sleeve","-hand")]
                if min(al)<128:raise ValueError(f"wrist seam {n}/{f}/{al}")
                samples.append({"frame":f,"part":n,"alpha":al})
    if margin<10:raise ValueError(f"body clipped {margin}")
    report.update(frames=scene.frames,layers=len(scene.ids),assets=len(scene.assets),source_pixels=scene.total_pixels,
                 exposures=len(EXPOSURES),minimum_body_margin_px=margin,hand_connectivity=hands,actual_wrist_samples=samples,
                 sample_rgba_sha256={str(f):s.sha(scene.frame(f).tobytes()) for f in SAMPLES} if draw else {})
    return report

def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".threshold-") as td:
        out=Path(td)/"threshold";out.mkdir();origins=sources(out);s.write(out/"scene.json",doc(origins))
        s.write(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
                  "shots":[{"id":"threshold","scene":"scene.json","start":0,"end":FRAMES}]})
        s.write(out/"threshold-report.json",audit(Scene(out/"scene.json"),not quick));_rename_noreplace(out,target)
    return target/"project.json"
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True);b=sub.add_parser("build")
    b.add_argument("out");b.add_argument("--quick",action="store_true");args=p.parse_args();print(build(args.out,args.quick))
if __name__=="__main__":main()
