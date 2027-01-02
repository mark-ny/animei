"""Firstlight — original front-facing lookout, multi-angle facial acting.

All original local path art, fictional character, no asset/model calls.
Native per-pose raster cels and actual authored head-angle banks.
"""
from __future__ import annotations
import argparse, math, random, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from anime_engine.core import Scene, Track, matrix
from anime_engine.native_ink import NativeInk
from anime_engine.rig import point
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import skylatch as s
from examples.emberstep import Art,bbox,ik,xf,a,u,sub,normal,mix,bone_outline,rounded_side,limb_outline,write_cel
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920);FPS=24;FRAMES=132;FLOOR=825
INK="#252b38";THIGH=119.;SHIN=121.;UPPER=82.;LOWER=85.
FEET={"left":(220.,805.),"right":(313.,805.)}
EXPOSURES=tuple(sorted(set(range(0,16,3))|set(range(16,54,2))|set(range(54,132,3))|{131}))
SAMPLES=(0,12,20,28,36,44,54,62,72,80,88,100,114,131)
BODY=((0,264,570,0),(9,263,571,0),(18,262,574,-1),(26,251,582,-4),
      (36,252,585,-3),(46,260,580,-1),(59,276,579,3),(70,282,576,4),
      (83,278,575,2),(98,269,572,0),(115,265,573,-1),(131,265,574,-1))
RIGHT=((0,330,573),(12,332,572),(20,332,562),(26,313,536),(34,278,480),
       (42,278,452),(52,293,449),(63,290,451),(72,302,474),(84,320,537),
       (96,332,573),(115,331,574),(131,331,573))
LEFT=((0,194,573),(12,194,571),(20,190,567),(28,184,564),(38,190,565),
      (50,197,570),(66,213,569),(84,207,569),(100,195,570),(131,194,572))
HEAD=((0,-1),(12,-3),(20,-4),(27,5),(36,7),(46,3),(58,-5),(74,-8),(82,-3),
      (94,0),(104,2),(116,-1),(131,-2))
# Explicit source drawings (orientation, gaze, expression). Eyes lead both
# turns; the head passes through multiple independently inked orientations.
FACES=((0,"L1,left,watch"),(10,"L1,right,watch"),(14,"L1,right,blink"),
       (16,"F,right,watch"),(19,"R1,right,watch"),(22,"R2,right,surprise"),
       (32,"R2,up,surprise"),(44,"R2,up,watch"),(60,"R1,up,relief"),
       (70,"R1,front,relief"),(75,"R1,front,half"),(77,"F,front,blink"),
       (79,"F,front,relief"),(87,"F,front,smile"),(108,"F,front,smile-half"),
       (110,"F,front,smile-blink"),(112,"F,front,smile-half"),(114,"F,front,smile"))

def track(rows,f,names):
    t=Track(dict(zip(names,rows[0][1:])),[s.key(row[0],**dict(zip(names,row[1:]))) for row in rows],FRAMES/FPS).evaluate(f/FPS)
    return tuple(t[n] for n in names)
def pose(frame):
    f=max(k for k in EXPOSURES if k<=frame)
    x,y,angle=track(BODY,f,("x","y","rotation"));root=(x,y)
    l=xf(root,angle,(-24,0));r=xf(root,angle,(24,0))
    sl=xf(root,angle,(-47,-157));sr=xf(root,angle,(47,-157))
    wl=track(LEFT,f,("x","y"));wr=track(RIGHT,f,("x","y"))
    return dict(f=f,root=root,angle=angle,head=xf(root,angle,(0,-192)),headrot=track(HEAD,f,("rotation",))[0],
                left=(l,ik(l,FEET["left"],THIGH,SHIN,1),FEET["left"]),
                right=(r,ik(r,FEET["right"],THIGH,SHIN,-1),FEET["right"]),
                la=(sl,ik(sl,wl,UPPER,LOWER,1),wl),ra=(sr,ik(sr,wr,UPPER,LOWER,-1),wr))

def grain(im,seed,strength=7):
    # Fine deterministic pigment grain. The existing source alpha is exact.
    rng=random.Random(seed);alpha=im.getchannel("A")
    noise=Image.frombytes("L",im.size,bytes(rng.randrange(256) for _ in range(im.width*im.height)))
    for color,sgn in (( "#e4d4a9",1),("#2a303e",-1)):
        mask=noise.point(lambda v:round(max(0,sgn*(v-128))*strength/128))
        ov=Image.new("RGBA",im.size,color);ov.putalpha(ImageChops.multiply(mask,alpha));im.alpha_composite(ov)
    im.putalpha(alpha)
    return im

class FaceArt(Art):
    # Native 4x registered source, intentionally larger than the wide
    # display size; close-up is painted detail, not a crop of a proxy video.
    def __init__(self):
        self.box=(-66,-132,66,16);self.ink=NativeInk(528,592,scale=4,offset=(264,528),supersample=2)

# Artist-measured front and two distinct 3/4 angles, plus the opposite glance.
# (cheek-L, cheek-R, chin-x, nose-x, L-eye x/half-width, R-eye x/half-width,
#  L-ear x, R-ear x). Each changes the silhouette and landmark geometry.
ANGLES={
 "L1":(-38,37,-6,-13,-23,9,13,12,-39,37),
 "F":(-38,38,0,0,-19,12,19,12,-39,39),
 "R1":(-37,38,6,13,-13,12,23,9,-37,39),
 "R2":(-35,40,12,24,-6,13,28,6.5,-36,39),
}

def face_art(token):
    orientation,gaze,expression=token.split(",");d=FaceArt();im=d.canvas()
    l,r0,jaw,nose,lx,lw,rx,rw,le,re=ANGLES[orientation]
    yaw={"L1":-.32,"F":0,"R1":.32,"R2":.62}[orientation]
    smile=expression.startswith("smile") or expression=="relief"
    blink=expression in ("blink","smile-blink")
    half=expression in ("half","smile-half")
    surprise=expression=="surprise"
    def pg(q,c,edge=INK,w=.8,axis="x"):d.pg(im,q,c,edge,w,axis)
    def ln(q,col,w=1.1,end=.25):d.taper(im,q,col,w,end)
    # Stable neck pivot. Contoured jaw/cranium actually redrawn by angle.
    pg(C((-13,2),(-10,-9,-12,-18,-14,-27),(2,-35,15,-32,18,-26),
         (13,-14,13,-5,15,3),(8,12,-11,10,-13,2)),("#86513e","#ce9871"),"#49383b",1)
    pg(C((-13,-24),(-3,-22,8,-22,16,-25),(14,-16,10,-12,5,-10),
         (-6,-10,-12,-17,-13,-24)),("#5a3740","#8b5445"),None)
    # Back hair silhouette: distinct thick swept natural curls/locs and
    # short bob; visible undercut and silhouette change are source drawings.
    hair=C((l-7,-55),(l-17,-68,l-17,-92,l-4,-107),
           (l+5,-125,-9,-129,7,-125),(30,-132,r0+9,-119,r0+12,-102),
           (r0+24,-81,r0+15,-57,r0+5,-43),(r0+7,-30,r0-2,-21,r0-17,-27),
           (jaw-18,-25,l-10,-34,l-7,-55))
    pg(hair,("#283949","#141d2c"),"#222936",1.35)
    # Ears are visible on different sides according to the drawing angle.
    for side,ex in ((-1,le),(1,re)):
        if (orientation=="R2" and side==1):continue
        ef=1.0 if orientation=="F" or (yaw*side)<0 else .70
        w=7*ef
        ear=C((ex-side*2,-64),(ex+side*w,-68,ex+side*(w+2),-55,ex+side*5,-46),
              (ex+side*2,-39,ex-side*4,-42,ex-side*4,-50),
              (ex-side*6,-58,ex-side*4,-62,ex-side*2,-64))
        pg(ear,("#8c5544","#c28662"),"#5c3c3e",.65)
        ln(C((ex+side*3,-61),(ex+side*5,-56,ex+side*2,-51,ex,-49)),"#69443e",.8,.2)
        d.oval(im,(ex-1.7,-47,ex+1.7,-43.6),"#ecca87","#906b50",.5)
        d.oval(im,(ex-.8,-46.4,ex+.3,-45.3),"#fff0c0")
    face=C((l+3,-92),(l+9,-106,-9,-109,9,-107),(r0-9,-111,r0+2,-94,r0,-75),
           (r0+2,-61,r0-1,-49,r0-7,-41),(r0-12,-28,jaw+13,-17,jaw,-14),
           (jaw-16,-17,l+8,-28,l+3,-44),(l-1,-56,l-3,-77,l+3,-92))
    pg(face,("#995f47","#d09c75"),"#4d3639",.95)
    # Directional shadow and cheek/nose planes. Smooth source-texture
    # washes clipped to actual face perimeter, not globally graded.
    mask=d.canvas();d.shape(mask,face,"white");face_a=mask.getchannel("A")
    wash=d.canvas()
    for box,col in [((l-5,-102,l+19,-22),(66,44,63,95)),
                    ((nose-16,-103,nose+19,-72),(246,193,136,48)),
                    ((r0-23,-84,r0+4,-31),(238,168,106,58)),
                    ((lx-14,-63,lx+16,-39),(181,88,75,45)),
                    ((rx-13,-62,rx+14,-39),(216,120,86,45))]:
        d.oval(wash,box,col)
    wash=wash.filter(ImageFilter.GaussianBlur(14*d.ink.ss));wash.putalpha(ImageChops.multiply(wash.getchannel("A"),face_a));im.alpha_composite(wash)
    pg(C((l+6,-69),(l+7,-53,l+12,-39,l+25,-30),(jaw-12,-20,jaw-5,-16,jaw,-14),
         (jaw-15,-17,l+8,-28,l+3,-44),(l-1,-52,l-1,-63,l+6,-69)),("#865140","#a5684f"),None)
    ln(C((r0-5,-45),(r0-9,-33,jaw+14,-21,jaw+5,-17)),"#e3ac7d",.9,.2)
    # Nose bridge, nostrils and tip vary with actual drawn yaw.
    bridge=nose-2.5*yaw
    q=C((bridge-3,-78),(bridge-6,-68,bridge-6,-59,nose-6,-53),
         (nose-8,-48,nose-3,-45,nose+5,-48),(nose+10,-51,nose+6,-56,nose+3,-63),
         (bridge+2,-71,bridge+2,-75,bridge-3,-78))
    for bb,col,intensity in [
       ((bridge-6,-72,nose+1,-49),"#8d594b",78),
       ((bridge-1,-68,nose+6,-49),"#e5b386",53)]:
        m=d.canvas();d.oval(m,bb,"white")
        al=m.getchannel("A").filter(ImageFilter.GaussianBlur(1.7*d.ink.scale*d.ink.ss)).point(lambda z:round(z*intensity/255))
        ov=Image.new("RGBA",im.size,col);ov.putalpha(ImageChops.multiply(al,face_a));im.alpha_composite(ov)
    ln(C((bridge-2.5,-60),(bridge-3.4,-56,nose-5,-54,nose-3.7,-51)),"#95614e",.65,.16)
    ln(C((nose-3,-50),(nose-1,-48,nose+2,-49,nose+4,-50)),"#704741",.7,.18)
    d.oval(im,(nose-3.5,-50.5,nose-1.8,-49.4),"#805043")
    ln(C((nose+2.3,-51.5),(nose+4,-53,nose+3.5,-55,nose+3,-56)),"#e9b486",.43,.08)
    for ix,hw,side in ((lx,lw,-1),(rx,rw,1)):
        yy=-71+(1.3*yaw*side);height=4.1+(1 if surprise else 0)-(.7 if smile else 0)
        # Upper line and actual lower lid define shape; far eye narrower.
        left=(ix-hw,yy+.4);right=(ix+hw,yy)
        if blink:
            ln(C(left,(ix-hw*.45,yy+3.8,ix+hw*.45,yy+3.4,*right)),"#2d2831",1.5,.35)
            ln(C((ix-hw*.6,yy-4),(ix,yy-6,ix+hw*.6,yy-5,ix+hw*.8,yy-3)),"#855345",.65,.14)
        else:
            eh=2.0 if half else height
            eye=C(left,(ix-hw*.6,yy-eh,ix+hw*.5,yy-eh-1,*right),
                  (ix+hw*.45,yy+3.6,ix-hw*.48,yy+4,*left))
            pg(eye,("#d5d7c9","#fff0d5"),"#493e40",.55)
            off={"left":-2.7,"right":2.5,"front":0.,"up":1.5}[gaze]
            ey=-.9 if gaze=="up" else 0.
            ir=min(4.6,hw*.66)
            cx=ix+off*(hw/12);cy=yy+ey
            # Clip iris and pupil to actual eye artwork, preventing overflow.
            eyes=d.canvas()
            d.oval(eyes,(cx-ir,cy-ir,cx+ir,cy+ir),"#b27b4d","#654b3a",.52)
            d.oval(eyes,(cx-ir*.58,cy-ir*.65,cx+ir*.58,cy+ir*.65),"#2e2935")
            d.oval(eyes,(cx-1.3,cy-2.4,cx+.1,cy-1),"#fff0cc")
            d.oval(eyes,(cx+1,cy+.5,cx+1.7,cy+1.2),"#e6b27b")
            m=d.canvas();d.shape(m,eye,"white");eyes.putalpha(ImageChops.multiply(eyes.getchannel("A"),m.getchannel("A")));im.alpha_composite(eyes)
            ln(C(left,(ix-hw*.54,yy-eh-1,ix+hw*.56,yy-eh-1,*right)),"#292832",1.5,.45)
            ln(C((ix-hw*.76,yy+3.4),(ix-hw*.15,yy+5,ix+hw*.43,yy+4.8,ix+hw*.77,yy+2.6)),"#95614e",.65,.15)
            if not half:ln(C((ix-hw*.65,yy-eh-3),(ix,yy-eh-5,ix+hw*.68,yy-eh-4,ix+hw*.88,yy-eh-1)),"#97614d",.65,.1)
        # Shaped brow with independent surprise/relief/departure angles.
        by=yy-11-(3 if surprise else 0)+(1 if smile else 0)
        arch=C((ix-hw*.8,by+2),(ix-hw*.45,by-2,ix+hw*.3,by-2,ix+hw*.85,by+1.4))
        ln(arch,"#2f2930",2.0,.48)
        ln(C((ix-hw*.58,by+.1),(ix,by-1.4,ix+hw*.33,by-.8,ix+hw*.58,by+.2)),"#58403c",.7,.15)
        # A few consistent freckles on the nearer cheek.
        for z in range(3):
            cx=ix+(z-1)*3.5
            d.oval(im,(cx-.4,yy+8+(z%2),cx+.4,yy+8.8+(z%2)),"#885447")
    mx=nose*.65+jaw*.35;ml=mx-10.5*(1-.25*abs(yaw));mr=mx+10.5*(1-.15*abs(yaw));my=-35
    if smile:
        mouth=C((ml,my-2),(mx-6,my+1,mx+5,my+1,mr,my-3),
                (mx+8,my+6,mx-6,my+7,ml,my-2))
        pg(mouth,("#6d3a3c","#a86458"),"#5d3b3c",.62)
        d.shape(im,C((ml+2,my-1),(mx-3,my+.8,mx+5,my+.2,mr-2,my-2),
                  (mx+5,my+2,mx-3,my+2,ml+2,my-1)),"#f4d5b1")
        ln(C((mx-5,my+5),(mx,my+6,mx+3,my+5,mx+5,my+4)),"#d39b83",.85,.17)
    elif surprise:
        q=C((ml+3,my),(mx-4,my-3,mx+4,my-3,mr-3,my),(mx+5,my+6,mx-5,my+6,ml+3,my))
        pg(q,("#673e43","#985b54"),"#5b3b40",.6)
        ln(C((mx-4,my+4),(mx,my+4.5,mx+3,my+4.5,mx+5,my+3)),"#d69c81",.65,.1)
    else:
        ln(C((ml,my),(mx-5,my-2,mx+4,my-1,mr,my-.5)),"#653b3d",1.25,.35)
        ln(C((mx-5,my+3),(mx,my+4,mx+4,my+3,mx+6,my+2)),"#d99c80",.7,.14)
    # Hairline and frontal styled curls: curved panels and fine ink
    # highlights, not repeated circles. Stable identity across yaw banks.
    hx=4*yaw
    fringe=C((l-8,-72),(l-15,-93,l-9,-111,l+7,-119),
      (l+13,-126,-13,-129,2,-123),(14,-129,r0+5,-124,r0+12,-108),
      (r0+18,-94,r0+11,-72,r0+3,-65),
      (r0-1,-76,r0-6,-91,r0-17,-95),
      (r0-22,-90,hx+5,-90,hx,-95),
      (hx-11,-86,hx-21,-90,l+12,-96),
      (l+6,-85,l+2,-71,l-3,-66),(l-8,-65,l-10,-70,l-8,-72))
    pg(fringe,("#52606a","#1e3040"),INK,1.1,"y")
    # Individually shaped hair locks with distinct shadow curves.
    locks=[
      C((l-8,-96),(l-7,-112,l+7,-123,l+20,-118),(l+8,-109,l+11,-99,l+16,-93),(l+6,-91,l-7,-92,l-8,-96)),
      C((l+14,-118),(l+31,-130,hx+3,-123,hx+8,-114),(hx+1,-106,hx-1,-98,hx-5,-96),(hx-12,-103,l+14,-105,l+14,-118)),
      C((hx+5,-123),(hx+21,-129,r0+4,-120,r0+8,-109),(r0+7,-101,r0-6,-99,r0-17,-98),(r0-9,-108,hx+12,-113,hx+5,-123)),
      C((r0-4,-111),(r0+12,-103,r0+16,-92,r0+4,-77),(r0+2,-88,r0-7,-93,r0-12,-97),(r0-9,-103,r0-8,-106,r0-4,-111)),
    ]
    for i,q in enumerate(locks):pg(q,("#67717a","#293e50") if i%2==0 else ("#465c70","#263849"),None)
    for q,col in [
      (C((l-6,-102),(l+4,-117,l+12,-121,l+19,-119)),"#9caaa6"),
      (C((l+18,-118),(l+28,-126,hx-5,-122,hx+1,-115)),"#93a4a3"),
      (C((hx+9,-121),(hx+22,-124,r0-3,-118,r0+4,-109)),"#a6a9a2"),
      (C((r0+8,-108),(r0+17,-98,r0+11,-86,r0+5,-79)),"#adaba0"),
      (C((l-10,-89),(l-14,-75,l-8,-60,l-4,-55)),"#728a91")]:ln(q,col,1.15,.2)
    # Secondary narrow curved strands follow the hand-authored lock flow.
    # Break the broad highlight into soft shaded curl ridges; not static
    # repeated circles or a single helmet-like broad shine.
    strands=[
       (C((l-8,-98),(l-2,-108,l+7,-119,l+18,-119)), "#78909a"),
       (C((l-5,-102),(l+6,-116,l+11,-115,l+16,-116)), "#667c89"),
       (C((l-3,-96),(l+6,-105,l+12,-108,l+15,-113)), "#41586a"),
       (C((l+18,-120),(l+27,-127,hx-7,-120,hx,-116)), "#728a93"),
       (C((l+20,-116),(l+31,-122,hx-4,-116,hx-2,-110)), "#5d727f"),
       (C((l+23,-113),(l+32,-114,hx-8,-106,hx-7,-101)), "#394f63"),
       (C((hx+8,-123),(hx+18,-125,r0-9,-116,r0-6,-114)), "#83969c"),
       (C((hx+10,-120),(hx+21,-118,r0-5,-113,r0-3,-109)), "#667e8c"),
       (C((hx+9,-115),(hx+16,-111,r0-13,-105,r0-15,-100)), "#40586c"),
       (C((r0+6,-106),(r0+12,-96,r0+10,-91,r0+4,-83)), "#758e99"),
       (C((r0+4,-103),(r0+9,-96,r0+6,-90,r0+1,-85)), "#49647a"),
       (C((l-7,-86),(l-12,-77,l-7,-69,l-4,-63)), "#738591"),
       (C((l-3,-89),(l-8,-81,l-4,-75,l-1,-72)), "#536c80"),
       (C((r0+10,-83),(r0+11,-68,r0+3,-55,r0-1,-46)), "#506578"),
    ]
    for q,col in strands:ln(q,col,.65,.1)
    # Tiny twin copper clips distinguish this original technician.
    clipx=l+3 if orientation!="L1" else l+6
    for dy in (0,3.5):ln([(clipx,-94+dy),(clipx+11,-99+dy)],"#deb477",1.5,.7)
    art=d.done(im);return grain(art,99,5)

def stage(out):
    d=Art((-40,-10,1120,1930),2);im=d.canvas()
    d.pg(im,[(-20,-5),(560,-5),(560,965),(-20,965)],("#17233e","#c58c76"),edge=None)
    # A quiet seacoast observatory: concentric architectural braces,
    # wind-swept cloud banks, distant city lights and foreground depth.
    rng=random.Random(173)
    for y,col in [(113,(68,74,105,125)),(192,(98,85,111,120)),(272,(153,111,124,115)),(335,(224,154,123,112))]:
        lay=d.canvas()
        for j in range(3):
            x=-75+j*210+rng.randint(-20,20);w=rng.randint(160,260)
            q=C((x,y),(x+w*.22,y-13,x+w*.48,y+2,x+w*.65,y-9),(x+w*.83,y-6,x+w,y-10,x+w+12,y-4),
              (x+w*.8,y+14,x+w*.28,y+13,x,y+15))
            d.shape(lay,q,col)
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(9*d.ink.ss)))
    # Deliberately placed crescent moon, small distant lights.
    moon=d.canvas();d.oval(moon,(415,98,465,148),"#f4d6a2");d.oval(moon,(434,90,474,135),(0,0,0,0));im.alpha_composite(moon)
    for i in range(46):
        x=rng.uniform(7,532);y=rng.uniform(20,280);r0=rng.uniform(.28,1.1)
        if not (406<x<474 and 80<y<155):d.oval(im,(x-r0,y-r0,x+r0,y+r0),(240,223,197,rng.randint(100,220)))
    for i,(y,colors) in enumerate([(575,("#777b86","#6a6b80")),(622,("#525e74","#42556c")),(682,("#384d63","#263c54"))]):
        ridge=[]
        for x in range(-20,580,46):
            h=y-60-rng.uniform(0,80)-32*math.sin(x*.014+i)
            if ridge:
                px,py=ridge[-1]
                for j in range(1,7):
                    t=j/7;ridge.append((px+(x-px)*t,py+(h-py)*t+rng.uniform(-4,4)*math.sin(math.pi*t)))
            ridge.append((x,h))
        d.pg(im,ridge+[(560,750),(-20,750)],colors,edge=None)
    # Water and tiny harbor reflections in perspective.
    d.pg(im,[(-20,643),(560,643),(560,799),(-20,799)],("#526377","#34495d"),edge=None)
    for j in range(145):
        x=rng.uniform(-18,558);y=rng.uniform(648,777);w=rng.uniform(3,32)*(y-610)/140
        d.taper(im,[(x,y),(x+w,y-.5)],rng.choice(("#73828b","#647785","#b79285","#455c71")),.8,.18)
    for i in range(35):
        x=rng.uniform(-12,552);y=rng.uniform(620,649);h=rng.uniform(10,32);w=rng.uniform(8,24)
        d.pg(im,[(x,y),(x+w,y),(x+w,y-h),(x+w*.6,y-h-4),(x,y-h)],("#3b4c60","#2d4157"),edge=None)
        for j in range(2):d.oval(im,(x+3+j*5,y-h+5,x+4.7+j*5,y-h+7.2),"#e3ae81")
    # Distant signal tower independent from character; visible luminous cue.
    d.pg(im,[(407,641),(433,641),(430,439),(412,439)],("#5b6470","#333f55"),edge="#35465b",w=1)
    d.pg(im,[(407,450),(433,450),(437,426),(403,426)],("#536273","#2a3a51"),edge="#34455a",w=.8)
    d.oval(im,(411,430,429,448),"#766f65","#c0a48e",.7)
    d.line(im,[(420,410),(420,426)],"#65737d",1.3)
    # Foreground rooftop parapet and stone floor offer a stable contact plane.
    d.pg(im,[(-20,708),(560,695),(560,965),(-20,965)],("#706c6e","#3a4355"),edge="#404a5a",w=1.4)
    d.pg(im,[(-20,707),(560,695),(560,715),(-20,730)],("#b7a692","#757b81"),edge="#53616e",w=1)
    d.taper(im,[(-20,712),(560,699)],"#e1c6a1",1.45,.7)
    for y in (766,825,891,955):
        d.line(im,[(-20,y),(560,y-7)],"#4b525f",1.0)
        d.taper(im,[(-20,y+2),(560,y-5)],"#88908e",.7,.25)
    for x in range(-60,620,68):d.line(im,[(270+(x-270)*.58,717),(x,965)],"#4b5360",.85)
    # Side framing posts leave an uncluttered stage and separate depths.
    for x in (-15,520):
        d.pg(im,[(x,52),(x+21,52),(x+27,713),(x-6,716)],("#555c6c","#293a50"),edge="#27384e",w=1.5)
        d.taper(im,[(x+3,74),(x+7,708)],"#a1a097",1.1,.45)
        for y in (220,383,552):d.line(im,[(x+1,y),(x+22,y-2)],"#34475b",1.5)
    d.pg(im,[(-20,-5),(560,-5),(560,38),(438,32),(220,48),(-20,36)],("#334052","#202e45"),edge="#293a50",w=1.7)
    d.taper(im,C((-20,38),(140,48,263,49,410,35),(470,30,520,40,560,38)),"#a6a698",1.8,.4)
    grain(d.done(im),441,6).save(out/"stage.png")
    # A small luminous lens and real radial glow separate from source.
    a0=Art((0,0,220,220),2);lens=a0.canvas()
    for j in range(14,0,-1):
        rad=6+j*3;a0.oval(lens,(55-rad,55-rad,55+rad,55+rad),(255,211,142,4+(14-j)*3))
    lens=lens.filter(ImageFilter.GaussianBlur(7*a0.ink.ss))
    a0.oval(lens,(50.2,50.2,59.8,59.8),"#ffeac2");a0.oval(lens,(53,52,57,56),"#fffbe3")
    a0.done(lens).save(out/"beacon.png")
    w,h=310,330;al=Image.new("L",(w,h));px=al.load()
    for yy in range(h):
        for xx in range(w):
            t=((xx-w*.5)/(w*.50))**2+((yy-h*.50)/(h*.50))**2
            px[xx,yy]=round(100*max(0,1-t)**1.7)
    wash=Image.new("RGBA",(w,h),"#eabe82");wash.putalpha(al);wash.save(out/"face-glow.png")
    shadow=Image.new("RGBA",(210,54),"#242e42");al=Image.new("L",shadow.size);ImageDraw.Draw(al).ellipse((12,10,198,44),fill=146)
    shadow.putalpha(al.filter(ImageFilter.GaussianBlur(9)));shadow.save(out/"shadow.png")

def torso(p):
    root,ang=p["root"],p["angle"];T=lambda q:[xf(root,ang,v) for v in q]
    d=Art(bbox(T([(-82,-206),(83,-206),(83,28),(-82,28)]),10),2);im=d.canvas()
    def pg(q,c,edge=INK,w=1.1,axis="x"):d.pg(im,T(q),c,edge,w,axis)
    def ln(q,col,w=1,end=.2):d.taper(im,T(q),col,w,end)
    # Short ochre work jacket, frontal shoulders, overlapping scarf,
    # waist, buttons, embroidered seam and individual folds.
    jacket=C((-14,-197),(-40,-195,-62,-182,-57,-165),(-54,-146,-46,-120,-41,-91),
             (-38,-50,-42,-13,-45,12),(-18,24,20,24,44,10),
             (43,-20,35,-56,40,-90),(46,-124,59,-146,57,-166),
             (56,-185,31,-193,14,-197),(-1,-200,-5,-200,-14,-197))
    pg(jacket,("#b2814b","#dfaf69"),INK,1.4)
    pg(C((-18,-192),(-12,-180,12,-180,18,-192),(27,-147,20,-92,22,-40),
         (23,-17,24,3,23,12),(-23,17,-25,10,-24,-17),(-23,-68,-18,-110,-25,-159),
         (-23,-176,-21,-186,-18,-192)),("#c7c5ad","#ece2c6"),"#746c60",.85)
    pg(C((-43,-178),(-48,-122,-36,-98,-36,-63),(-34,-31,-39,-8,-41,7),
         (-35,13,-26,11,-22,10),(-26,-18,-20,-52,-23,-88),(-22,-133,-29,-165,-43,-178)),("#d0a262","#9a663f"),None)
    pg(C((43,-176),(48,-139,35,-120,36,-92),(32,-63,32,-29,40,8),
         (35,14,28,15,24,10),(24,-24,22,-52,23,-87),(28,-122,25,-160,43,-176)),("#eabd7a","#ad784b"),None)
    for side in (-1,1):
        pg([(-side*1,-174),(side*26,-184),(side*37,-169),(side*15,-124),(side*7,-151)],
           ("#efc58a","#b38151"),"#906543",.85)
        # Small pocket + seam, with raised edges.
        q=[(side*18,-78),(side*39,-86),(side*40,-54),(side*18,-51)]
        pg(q,("#b9854e","#d8a761"),"#815d46",.7)
        ln([(side*17,-79),(side*39,-87)],"#edcf94",1.25,.3)
        ln(C((side*49,-153),(side*42,-132,side*39,-112,side*31,-97)),"#f0c68e",1.2,.22)
        for y in (-46,-31,-17):
            ln(C((side*34,y),(side*29,y+1,side*23,y+7,side*22,y+6)),"#96634c",1.2,.25)
    pg([(-45,6),(45,6),(44,16),(-44,18)],("#6d6155","#454753"),"#4b494c",1)
    ln([(-43,7),(42,7)],"#d2ba8d",1,.25)
    for y in (-95,-64,-33,-2):
        q=xf(root,ang,(5,y));d.oval(im,(q[0]-1.7,q[1]-1.7,q[0]+1.7,q[1]+1.7),"#aa845c","#6e604f",.45)
    # Saturated petrol scarf at neck, drape and taper follow the pose.
    pg(C((-20,-193),(-13,-202,12,-203,24,-193),(22,-179,8,-171,-6,-171),
      (-20,-172,-26,-183,-20,-193)),("#477b7c","#254b60"),"#283c50",1.1)
    ln(C((-19,-189),(-9,-179,9,-180,21,-189)),"#8fa89b",1.2,.25)
    q=C((8,-177),(24,-172,33,-158,36,-143),(37,-130,25,-117,11,-125),
        (13,-145,8,-160,1,-170),(1,-174,4,-178,8,-177))
    pg(q,("#547f78","#2d5364"),"#2c4555",1)
    ln(C((11,-174),(24,-160,32,-142,24,-132)),"#8ea49b",1.1,.2)
    return d,im

def leg(p,n):
    h,k,b=p[n];side=-1 if n=="left" else 1
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((h,k,b),(23,16,11))
    d=Art(bbox((h,k,b),39),2);im=d.canvas()
    q=limb_outline(h0,h1,k0,k1,b0,b1,h,b,v1,v2,15)
    d.pg(im,q,("#54707a","#253d53"),edge="#253647",w=1.25,axis="x")
    q0=a(h,p1,-12);q1=a(k,mid,-7);q2=a(b,p2,-5)
    hi=rounded_side(q0,q1,q2,v1,v2,15)+rounded_side(a(b,p2,-9),a(k,mid,-12),a(h,p1,-18),(-v2[0],-v2[1]),(-v1[0],-v1[1]),15)
    d.pg(im,hi,("#75949a","#405d70"),edge=None)
    d.taper(im,rounded_side(a(h,p1,-16),a(k,mid,-11),a(b,p2,-8),v1,v2,14),"#9eaaa1",.9,.15)
    for off in (-8,3,11):
        z=a(k,v2,off);d.taper(im,C(a(z,mid,11),(*a(z,v2,3),*a(z,v2,-3),*a(z,mid,-9))),"#30485b",1.4,.25)
    # Front-view foot with a credible toe/heel and planted level sole.
    T=lambda v:[(b[0]+side*x,b[1]+y) for x,y in v]
    boot=C((-12,-14),(-5,-17,9,-17,12,-9),(17,-5,29,1,30,9),
           (30,15,21,20,9,20),(-7,21,-16,18,-18,13),(-18,6,-16,-5,-12,-14))
    d.pg(im,T(boot),("#816452","#3e4655"),edge="#303541",w=1.15)
    d.pg(im,T([(-18,13),(30,13),(29,20),(-16,20)]),("#4f4d4e","#292f3d"),edge="#293240",w=.75)
    d.taper(im,T(C((-8,-11),(3,-15,9,-9,19,2),(25,6,28,7,29,11))),"#ceaa7f",1.25,.2)
    for y in (-8,-3,2,7):d.line(im,T([(-3,y),(10,y+2)]),"#c6ad8a",.85)
    for x in (-11,0,10,21):d.line(im,T([(x,16),(x,20)]),"#232f3d",.7)
    return d,im

def sleeve(p,n):
    sh,e,w=p[n];v1=u(sh,e);v2=u(e,w);p1=normal(v1);p2=normal(v2)
    d=Art(bbox((sh,e,w),32),2);im=d.canvas()
    # Distinct upper and lower textile drawings overlap a rounded elbow
    # cap. The tight hand-to-chest bend never creates a miter spike.
    def tube(start,end,v,pp,ra,rb,lead,tail):
        j=a(start,v,-lead);k=a(end,v,tail)
        A=a(j,pp,ra);B=a(k,pp,rb);D=a(j,pp,-ra);E=a(k,pp,-rb)
        return C(A,(*a(A,v,18),*a(B,v,-18),*B),
                 (*a(B,v,rb*.45),*a(E,v,rb*.45),*E),
                 (*a(E,v,-18),*a(D,v,18),*D),
                 (*a(D,v,-ra*.45),*a(A,v,-ra*.45),*A))
    up=tube(sh,e,v1,p1,17.5,13,8,1)
    d.pg(im,up,("#d9a965","#9f6b4b"),edge="#795843",w=1.1,axis="x")
    d.taper(im,C(a(a(sh,v1,2),p1,-9),(*a(a(sh,v1,23),p1,-10),*a(a(e,v1,-18),p1,-9),*a(e,p1,-6))),"#eec187",1.45,.32)
    lo=tube(e,w,v2,p2,12.8,8.7,6,3)
    d.pg(im,lo,("#e2ab68","#a36b49"),edge="#8c6048",w=.88,axis="x")
    d.taper(im,C(a(e,p2,-6),(*a(a(e,v2,22),p2,-7),*a(a(w,v2,-18),p2,-5),*a(w,p2,-4))),"#f2cb8c",1.35,.28)
    for off in (0,6,12):
        q=a(e,v2,off);d.taper(im,C(a(q,p2,9),(*a(q,v2,5),*a(q,v2,-1),*a(q,p2,-8))),"#946649",1.05,.2)
    back=a(w,v2,-12);front=a(w,v2,3)
    d.pg(im,[a(back,p2,9),a(front,p2,9),a(front,p2,-9),a(back,p2,-9)],("#647273","#394d5b"),edge="#4b4a48",w=.85)
    d.line(im,[a(back,p2,-7),a(back,p2,7)],"#ccb58d",1.05)
    return d,im

def hand(p,n):
    _,e,w=p[n];f=p["f"];side=-1 if n=="la" else 1
    ang=math.degrees(math.atan2(w[1]-e[1],w[0]-e[0]))
    open0=n=="ra" and 24<=f<=80
    T=lambda q:[xf(w,ang,(x,side*y)) for x,y in q]
    d=Art(bbox(T([(-9,-18),(39,-18),(39,18),(-9,18)]),6),2);im=d.canvas()
    # Anatomical palm and four distinct fingertips, thumb root separately
    # contoured. The palm and wrist pivot stay connected across open/relax.
    if open0:
        q=C((-8,-5),(-1,-7,5,-8,10,-7),(12,-9,14,-14,17,-15),(19,-16,21,-13,19,-9),
            (24,-10,28,-12,32,-11),(35,-10,33,-7,29,-5),
            (35,-6,38,-3,36,-1),(34,1,29,2,26,2),
            (31,2,34,4,32,6),(30,9,25,8,22,9),
            (25,10,28,13,25,14),(20,15,16,12,12,10),
            (5,8,-2,7,-8,5),(-9,2,-9,-2,-8,-5))
    else:
        q=C((-8,-5),(-1,-7,5,-8,10,-7),(13,-10,18,-10,22,-8),(26,-6,29,-3,27,0),
            (30,2,28,5,26,7),(26,10,22,12,17,10),(11,12,5,8,-8,5),(-9,1,-9,-2,-8,-5))
    d.pg(im,T(q),("#d49c76","#965b48"),edge="#63443e",w=.85,axis="x")
    for y in (-4,0,4,7):d.taper(im,T(C((15,y),(20,y-1,24,y,27,y+1))),"#875247",.62,.15)
    thumb=C((1,-5),(5,-9,10,-7,15,-3),(18,0,16,3,13,2),(8,0,6,-2,3,-1))
    d.pg(im,T(thumb),("#e4b38a","#b87958"),edge="#8d584a",w=.65)
    d.taper(im,T([(15,-4),(19,-3),(22,-3)]),"#efc2a0",.75,.16)
    d.pg(im,T([(-8,-6),(1,-7),(3,7),(-8,6)]),("#687777","#40525c"),edge="#3d4850",w=.7)
    return d,im

def doc(origins):
    L=[s.layer("stage",-30,"stage",transform={"x":-40,"y":-10}),
       s.layer("beacon",-20,"beacon",pivot=[110,110],keys=[s.key(0,x=840,y=878,opacity=.12),s.key(13,opacity=.12),
          s.key(23,opacity=.92),s.key(34,opacity=.58),s.key(46,opacity=.95),s.key(131,opacity=.7)])]
    for n,(x,y) in FEET.items():L.append(s.layer(n+"-floor-shadow",-15,"shadow",pivot=[105,27],transform={"x":2*x,"y":FLOOR*2,"scale":.65}))
    for n,z in (("left-leg",-10),("right-leg",-9),("torso",0),("la-sleeve",2),("ra-sleeve",3),("la-hand",4),("ra-hand",5)):
        L.append(s.cel_layer(n,z,origins[n]))
    # Native stored face art: 4x source, one common registered neck pivot,
    # source orientation cels and independent smooth in-plane acting rotation.
    L.append(s.layer("head",1,pivot=[264,528],keys=[s.hold(f,x=2*pose(f)["head"][0],y=2*pose(f)["head"][1],
                rotation=pose(f)["headrot"],scale=.5) for f in EXPOSURES],
                cels=[(f,"face-"+name.replace(",","-")) for f,name in FACES]))
    L.append(s.layer("face-reflection",6,"face-glow",pivot=[155,165],
              keys=[s.hold(f,x=2*(pose(f)["head"][0]+22),y=2*(pose(f)["head"][1]-57)) for f in EXPOSURES]))
    L[-1]["alpha_matte"]="head";L[-1]["blend_mode"]="screen"
    L[-1]["keyframes"]+= [s.key(f,opacity=z) for f,z in ((0,0),(14,0),(23,.65),(33,.24),(46,.50),(65,.3),(92,.12),(131,.1))]
    L[-1]["keyframes"].sort(key=lambda q:q["t"])
    return {"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS,"duration":FRAMES/FPS,"background":"#213048"},"layers":L,
            "camera":{"keyframes":[s.key(0,x=0,y=0,scale=1),s.key(50,x=-7,y=-2,scale=1.06),
              {"t":51/FPS,"ease":"hold","x":-25,"y":270,"scale":1.6},s.key(79,x=-30,y=285,scale=1.67),
              {"t":80/FPS,"ease":"hold","x":45,"y":535,"scale":2.35},s.key(131,x=33,y=558,scale=2.43)]}}

def sources(out):
    stage(out)
    for name in sorted(set(token for _,token in FACES)):
        face_art(name).save(out/("face-"+name.replace(",","-")+".png"))
    origins={n:[] for n in ("left-leg","right-leg","torso","la-sleeve","ra-sleeve","la-hand","ra-hand")}
    for f in EXPOSURES:
        p=pose(f)
        for n,(d,im) in (("left-leg",leg(p,"left")),("right-leg",leg(p,"right")),("torso",torso(p)),
                   ("la-sleeve",sleeve(p,"la")),("ra-sleeve",sleeve(p,"ra")),("la-hand",hand(p,"la")),("ra-hand",hand(p,"ra"))):
            xy=write_cel(out,f"{n}-{f:03}",d,im);origins[n].append((f,xy))
    return origins

def audit(scene,draw=True):
    worst=0.;samples=[];margins=[];feet=[];hands={};head_margin=1080.;head_checks=0
    def actual(n,f):
        l=scene.ids[n];i=max(i for i,t in enumerate(l["times"]) if t<=f/FPS)
        return l["cels"][i][1],l["track"].evaluate(f/FPS)
    for f in EXPOSURES:
        p=pose(f)
        # Every actual registered source hand is connected to its wrist.
        for n in ("la","ra"):
            im,tr=actual(n+"-hand",f);x,y=p[n][-1];xy=(round(x*2-tr["x"]),round(y*2-tr["y"]))
            mask=im.getchannel("A").point(lambda v:255 if v>=128 else 0);area=mask.histogram()[255]
            if mask.getpixel(xy)!=255:raise ValueError(f"hand pin absent {f}/{n}")
            ImageDraw.floodfill(mask,xy,1,thresh=0);rem=mask.histogram()[255]
            if rem>6:raise ValueError(f"hand disconnected {f}/{n}: {rem}")
            hands[f"{n}:{f}"]={"solid":area,"disconnected":rem}
    for f in range(FRAMES):
        p=pose(f);W=scene.world_matrices(f/FPS)[0]
        cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960;CM=matrix(cam,(540,960))
        for n,l1,l2 in (("left",THIGH,SHIN),("right",THIGH,SHIN),("la",UPPER,LOWER),("ra",UPPER,LOWER)):
            q,e,w=p[n];worst=max(worst,abs(math.dist(q,e)-l1),abs(math.dist(e,w)-l2))
            if n in FEET and math.dist(w,FEET[n])>1e-7:raise ValueError("foot drift")
        if f<51:
            for n in ("left-leg","right-leg","torso","la-sleeve","ra-sleeve","la-hand","ra-hand"):
                im,tr=actual(n,f);bb=im.getchannel("A").getbbox()
                for x,y in ((bb[0],bb[1]),(bb[2],bb[1]),(bb[0],bb[3]),(bb[2],bb[3])):
                    xx,yy=point(CM,*point(W[n],x,y));margin=min(xx,yy,1080-xx,1920-yy)
                    if margin<0:raise ValueError(f"wide clipped {n}/{f}")
                    margins.append(margin)
        # Track actual visible solid head boundary through all camera cuts.
        im,_=actual("head",f);alpha=im.getchannel("A")
        for y in range(0,alpha.height,2):
            bb=alpha.crop((0,y,alpha.width,y+1)).point(lambda z:255 if z>=128 else 0).getbbox()
            if bb:
                for x in (bb[0],bb[2]-1):
                    xx,yy=point(CM,*point(W["head"],x,y));head_margin=min(head_margin,xx,yy,1080-xx,1920-yy);head_checks+=1
        if f in (0,24,36,50):
            for n,(x,y) in FEET.items():
                plane=scene.frame(f,layer_ids={n+"-leg"},transparent=True)
                av=[]
                for dx in (-11,-3,5,14,21):
                    xx,yy=map(round,point(CM,2*(x+(-1 if n=="left" else 1)*dx),2*(y+17)))
                    av.append(plane.getpixel((xx,yy))[3])
                if min(av)<128:raise ValueError(f"sole coverage {n}/{f}: {av}")
                feet.append({"f":f,"foot":n,"alpha":av})
        if f in (0,24,36,44,50,62,72):
            for n in ("la","ra"):
                if f>=51 and n=="la":continue
                x,y=map(round,point(CM,2*p[n][-1][0],2*p[n][-1][1]))
                if not (0<=x<1080 and 0<=y<1920):raise ValueError(f"hand out of planned camera {f}/{n}")
                av=[scene.frame(f,layer_ids={n+t},transparent=True).getpixel((x,y))[3] for t in ("-sleeve","-hand")]
                if min(av)<128:raise ValueError(f"wrist coverage {n}/{f}: {av}")
                samples.append({"f":f,"hand":n,"alpha":av})
    if worst>1e-6 or head_margin<10:raise ValueError(f"acting bounds error {worst}/{head_margin}")
    return dict(frames=scene.frames,layers=len(scene.ids),assets=len(scene.assets),source_pixels=scene.total_pixels,
                exposures=len(EXPOSURES),hand_connectivity=hands,max_limb_length_error=worst,
                planted_frames=2*FRAMES,wide_body_min_margin_px=min(margins),wide_body_checks=len(margins),
                head_boundary_min_margin_px=head_margin,head_boundary_checks=head_checks,
                sole_samples=feet,actual_wrist_samples=samples,
                sample_rgba_sha256={str(f):s.sha(scene.frame(f).tobytes()) for f in SAMPLES} if draw else {})

def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".firstlight-") as td:
        out=Path(td)/"firstlight";out.mkdir();origins=sources(out);s.write(out/"scene.json",doc(origins))
        s.write(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
             "shots":[{"id":"firstlight","scene":"scene.json","start":0,"end":FRAMES}]})
        s.write(out/"firstlight-report.json",audit(Scene(out/"scene.json"),not quick));_rename_noreplace(out,target)
    return target/"project.json"
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True);b=sub.add_parser("build")
    b.add_argument("out");b.add_argument("--quick",action="store_true");args=p.parse_args();print(build(args.out,args.quick))
if __name__=="__main__":main()
