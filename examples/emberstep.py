"""Emberstep — original grounded acting, illustrated dawn garden, editable cels.

An adult lantern keeper bends to collect her lamp, rises, takes a grounded
step and smiles. Original path artwork and locally authored silent animation.
Uses the Rainlight character face paths, not a raster from an older video.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from anime_engine.core import Scene, Track, matrix
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _rename_noreplace, _target
from anime_engine.rig import point
from examples import rainlight as r
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920); FPS=24; FRAMES=156; FLOOR=835
INK='#242c3a'; HEAD_SCALE=.25
NEAR_FOOT=(268.,817.); FAR_FOOT=(170.,817.); NEW_FAR_FOOT=(330.,817.)
THIGH=150.; SHIN=150.; UPPER=95.; LOWER=100.
LAMP_START=(423.,620.); CONTACT=42; STEP=(91,116)
# Continuous pelvis, body angle and grip path, sampled into registered cel holds.
PELVIS=((0,225,518,1),(14,225,529,3),(30,232,596,11),(42,242,637,18),
        (48,247,636,17),(60,249,594,10),(76,254,524,2),(85,254,520,-2),
        (91,266,526,2),(101,283,541,2),(110,299,527,3),
        (116,300,531,4),(127,298,520,1),(144,298,520,1),(156,298,520,1))
GRIP=((0,*LAMP_START),(42,*LAMP_START),(48,423,616),(59,416,562),
      (73,405,494),(82,416,480),(90,418,485),(101,437,490),
      (116,458,478),(128,452,485),(144,452,485))
REACH=((0,271,522),(12,273,523),(22,305,548),(30,354,597),(36,389,618),(42,404,621))
# On twos during high action and on threes during settles. Final motion is
# mostly secondary breathing/light. Every grip/foot pin is from actual exposure.
EXPOSURES=tuple(sorted(set(range(0,18,3))|set(range(18,84,2))|
                        set(range(84,118,2))|set(range(118,144,3))|{42,91,116,143}))
SAMPLES=(0,12,22,30,40,42,48,58,68,76,84,91,98,106,116,125,143,155)
FACIAL=((0,'down'),(10,'discover'),(20,'focus'),(34,'half'),(36,'closed'),
        (38,'focus'),(48,'focus'),(60,'relief'),(74,'lookup'),(84,'relief'),
        (96,'focus'),(117,'relief'),(124,'smile'),(134,'smile-half'),
        (136,'smile-closed'),(138,'smile-half'),(140,'smile'))
LIGHT=((0,.25),(27,.15),(42,.25),(55,.35),(68,.9),(75,1),(98,.92),(126,1),(144,.97))

def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def key(f,**kw):return {'t':f/FPS,'ease':'smooth',**kw}
def hold(f,**kw):return {'t':f/FPS,'ease':'hold',**kw}
def n(p):return [p[0]*2,p[1]*2]
def a(p,q,k=1):return (p[0]+q[0]*k,p[1]+q[1]*k)
def sub(p,q):return p[0]-q[0],p[1]-q[1]
def u(p,q):
    dx,dy=sub(q,p);m=math.hypot(dx,dy)
    if m<1e-8:raise ValueError('zero bone')
    return dx/m,dy/m
def normal(v):return -v[1],v[0]
def mix(p,q,t):return a(p,sub(q,p),t)
def track(keys,f,names):
    vals={name:v for name,v in zip(names,keys[0][1:])}
    t=Track(vals,[key(row[0],**dict(zip(names,row[1:]))) for row in keys],FRAMES/FPS).evaluate(f/FPS)
    return tuple(t[name] for name in names)
def ik(start,end,l1,l2,bend):
    dx,dy=sub(end,start);d=math.hypot(dx,dy)
    if not abs(l1-l2)<d<l1+l2:raise ValueError(f'unreachable joint: {start} -> {end}, d={d:.3f}')
    v=dx/d,dy/d;n0=normal(v)
    along=(l1*l1-l2*l2+d*d)/(2*d)
    h=math.sqrt(max(0,l1*l1-along*along))
    return a(a(start,v,along),n0,bend*h)
def xf(root,angle,p):
    t=math.radians(angle);x,y=p
    return root[0]+x*math.cos(t)-y*math.sin(t),root[1]+x*math.sin(t)+y*math.cos(t)
def pose(frame):
    # Geometry is locked to each cel's declared exposure; head, lamp, limbs
    # share those same explicit held coordinates, avoiding floating contact.
    f=max(i for i in EXPOSURES if i<=frame)
    x,y,angle=track(PELVIS,f,('x','y','rotation'));root=(x,y)
    far=FAR_FOOT
    if f>=STEP[1]:far=NEW_FAR_FOOT
    elif f>STEP[0]:
        t=(f-STEP[0])/(STEP[1]-STEP[0]);s=t*t*(3-2*t)
        far=(FAR_FOOT[0]+(NEW_FAR_FOOT[0]-FAR_FOOT[0])*s,817-45*math.sin(math.pi*t)**1.15)
    near=NEAR_FOOT
    hipfar=xf(root,angle,(-20,8));hipnear=xf(root,angle,(23,8))
    kneefar=ik(hipfar,far,THIGH,SHIN,-1)
    kneenear=ik(hipnear,near,THIGH,SHIN,-1)
    shfar=xf(root,angle,(-38,-178));shnear=xf(root,angle,(43,-180))
    head=xf(root,angle,(5,-208))
    grip=track(GRIP,f,('x','y'))
    wrist=track(REACH,f,('x','y')) if f<CONTACT else (grip[0]-19,grip[1]+1)
    # The far arm counterbalances the torso through the squat rather than
    # sticking to its original pose. Its hand crosses neither knee nor lamp.
    back_w=xf(root,angle,(-62,3))
    if f>12 and f<76:
        k=math.sin(math.pi*(f-12)/64)
        back_w=a(back_w,(-28,-12),k)
    if STEP[0]<f<STEP[1]:back_w=a(back_w,(-15,-10),math.sin(math.pi*(f-STEP[0])/(STEP[1]-STEP[0])))
    eb=ik(shfar,back_w,UPPER,LOWER,1)
    en=ik(shnear,wrist,UPPER,LOWER,1)
    # The independent head leans down toward the lamp and recovers ahead of
    # the fully upright torso. Fine eye changes continue on the held face.
    headrot=track(((0,7),(18,11),(34,22),(42,28),(58,14),(76,-3),
                  (90,4),(106,1),(117,7),(128,-4),(144,-2)),f,('rotation',))[0]
    return dict(f=f,root=root,angle=angle,head=head,headrot=headrot,
                near=(hipnear,kneenear,near),far=(hipfar,kneefar,far),
                arm=(shnear,en,wrist),back=(shfar,eb,back_w),grip=grip)

class Art(r.Art):
    """Draw only the explicit local source window, at native 2x coordinates."""
    def __init__(self,box=(0,0,1080,1920),ss=2):
        x0,y0,x1,y1=box;self.box=box
        self.ink=NativeInk(x1-x0,y1-y0,scale=2,offset=(-x0,-y0),supersample=ss)
    def done(self,im):return self.ink.finish(im)
    def p(self,im,path,fill,edge=INK,w=1.3):
        self.shape(im,path,fill,edge,w)
    def pg(self,im,path,c,edge=INK,w=1.3,axis='y'):
        self.g(im,path,c,axis,edge,w)

def bbox(points,pad=12):
    x=[p[0] for p in points];y=[p[1] for p in points]
    x0=math.floor((min(x)-pad)*2);y0=math.floor((min(y)-pad)*2)
    x1=math.ceil((max(x)+pad)*2);y1=math.ceil((max(y)+pad)*2)
    return x0,y0,x1,y1

def stage(a0):
    im=a0.canvas()
    a0.pg(im,[(0,0),(540,0),(540,960),(0,960)],('#192945','#e5a47f'),edge=None)
    # Sky bands follow cloud surfaces; soft tinted dawn and layered trees.
    for q,c in [
        (C((0,145),(108,105,168,135,260,115),(360,92,430,132,540,89),(540,167,418,166,324,181),(185,189,93,178,0,207)),('#445274','#6d6880')),
        (C((0,250),(103,234,166,268,259,232),(368,195,444,240,540,212),(540,270,416,284,324,271),(184,303,93,270,0,300)),('#847a88','#be8880'))]:
        a0.pg(im,q,c,edge=None)
    # Soft dawn bloom below the solid disc. Independent local radial wash.
    wash=a0.canvas()
    for k in range(10,0,-1):
        rr=49+k*9
        a0.oval(wash,(413.5-rr,257.5-rr,413.5+rr,257.5+rr),(245,194,145,4+3*(10-k)))
    im.alpha_composite(wash.filter(ImageFilter.GaussianBlur(7*a0.ink.ss)))
    a0.oval(im,(365,209,462,306),'#f7d4a3')
    # Irregular ridge outlines, interrupted by delicate light on the facets.
    terrain_rng=random.Random(743)
    for base,pts,c in [
       (500,[(0,322),(54,285),(110,303),(168,248),(209,312),(271,257),(316,316),(386,274),(440,319),(500,292),(540,320)],'#77858d'),
       (580,[(0,403),(55,337),(110,368),(182,299),(228,351),(300,317),(356,365),(420,328),(475,382),(540,353)],'#586e7a'),
       (640,[(0,503),(79,433),(140,467),(220,407),(280,473),(368,393),(459,447),(540,408)],'#3d5969')]:
        ridge=[]
        for z,(p0,p1) in enumerate(zip(pts,pts[1:])):
            for j in range(7):
                t=j/7;v=mix(p0,p1,t)
                ridge.append((v[0],v[1]+terrain_rng.uniform(-8,8)*math.sin(t*math.pi)))
        ridge.append(pts[-1])
        a0.pg(im,ridge+[(540,base),(0,base)],(c,'#455a68'),edge=None)
        for j in range(2,len(pts)-1,2):
            x0,y0=pts[j];x1,y1=pts[j+1]
            a0.pg(im,[(x0,y0),(x1,y1),(x1+12,y1+29),(x0+21,y0+50)],
                  ('#73858a','#5c747d') if base==500 else ('#617782','#405e70'),edge=None)
            a0.taper(im,C((x0,y0+4),(x0+11,y0+10,x0+14,y0+28,x0+31,y0+34)),
                     '#a1a4a0' if base==500 else '#758a8f',.8,.2)
    mist=a0.canvas()
    a0.shape(mist,C((0,390),(100,414,178,381,252,394),(354,413,420,374,540,387),
        (540,435,440,447,330,444),(195,465,99,440,0,471)),(178,161,153,34))
    im.alpha_composite(mist.filter(ImageFilter.GaussianBlur(8*a0.ink.ss)))
    # Distant narrow village, rendered as receding shapes not foreground wireframes.
    rng=random.Random(701)
    for xx,yy,w,h in [(27,456,74,90),(120,464,93,102),(258,434,70,107),(335,474,81,103),(449,450,89,122)]:
        a0.pg(im,[(xx,yy),(xx+w,yy-5),(xx+w,yy+h),(xx,yy+h+3)],('#52666e','#314757'),edge=None)
        roof=C((xx-9,yy+7),(xx+w*.22,yy+1,xx+w*.38,yy-23,xx+w*.5,yy-32),
               (xx+w*.63,yy-22,xx+w*.85,yy,xx+w+10,yy+3))
        a0.pg(im,roof+[(xx+w+3,yy+13),(xx-4,yy+15)],('#4d5366','#273b51'),edge='#25394b',w=.8)
        for i in range(3):
            x=xx+13+i*(w-23)/3
            a0.pg(im,[(x,yy+25),(x+9,yy+24),(x+9,yy+44),(x,yy+45)],('#d6b683','#907968'),edge='#344756',w=.7)
        for j in range(7):
            x=xx+rng.randrange(3,w-3);y=yy+rng.randrange(50,h-3)
            a0.line(im,[(x,y),(x+5,y-1)],'#61727a',.55)
    # Garden wall, low bridge path and worn paving. Deliberately open
    # illuminated center stage around the figure and clear ankle silhouette.
    wall=[(0,546),(540,565),(540,660),(0,647)]
    a0.pg(im,wall,('#657779','#354a55'),edge='#304553',w=1.25)
    a0.pg(im,[(0,535),(540,552),(540,569),(0,553)],('#9c9990','#5e757b'),edge='#43535d',w=1.0)
    for yy in (583,624):
        a0.line(im,[(0,yy),(540,yy+17)],'#354b53',1.3)
    for i in range(11):
        xx=8+i*49
        a0.line(im,[(xx,554+xx*.031),(xx,583+xx*.031)],'#354b53',1)
        a0.line(im,[(xx+20,583+xx*.031),(xx+20,624+xx*.031)],'#354b53',1)
    a0.pg(im,[(0,647),(540,660),(540,960),(0,960)],('#85877b','#394950'),edge=None)
    van=(350,643)
    for xx in (0,118,242,370,500,640):
        vx=van[0]+(xx-van[0])*.14
        a0.line(im,[(vx,651),(xx,960)],'#45585a',1.6)
        a0.line(im,[(vx+1,651),(xx+3,960)],'#8d8f82',.6)
    for y in (675,705,742,788,835,899):
        a0.taper(im,C((0,y+6),(146,y+8,345,y-4,540,y-11)),'#3a4e52',1.5,.9)
        a0.line(im,C((0,y+9),(146,y+11,345,y-1,540,y-8)),'#a3a395',.65)
    for j in range(75):
        x=rng.randrange(540);y=rng.randrange(668,960);w=rng.uniform(1.4,12)*(y-615)/345
        a0.taper(im,[(x,y),(x+w*.4,y-1.3),(x+w,y-.3)],'#8a9186' if j%3 else '#4b6268',.65,.25)
    # Scattered moss and grass along the oldest seams soften the angular
    # stage. Fine sparse strokes follow perspective rather than a uniform grid.
    for j in range(30):
        x=rng.uniform(0,540);y=645+x*.025+rng.uniform(-2,2)
        for dx,dy in [(-5,-6),(1,-9),(6,-4)]:
            a0.taper(im,C((x,y+3),(x+dx*.2,y+dy*.26,x+dx*.8,y+dy*.82,x+dx,y+dy)),
                    '#607976',.65,.2)
    # A tall gate pier on the far right catches dawn along the inner edge.
    a0.pg(im,[(488,189),(540,172),(540,696),(486,720)],('#5a6c72','#293d4c'),axis='x',edge='#283c4b',w=1.7)
    a0.pg(im,[(483,194),(539,176),(539,187),(484,208)],('#ad9990','#6b7c80'),edge='#526673',w=1.2)
    a0.line(im,[(491,212),(491,710)],'#a18e85',1.5)
    for y in (280,388,502,622):
        a0.line(im,[(489,y),(540,y-14)],'#2e4755',2)
    # Overhanging ornate beam frames the vertical stage, without touching head.
    a0.pg(im,[(0,0),(540,0),(540,74),(380,69),(220,92),(0,65)],('#172b3d','#344b5c'),edge='#243646',w=2)
    a0.line(im,C((0,63),(170,79,253,93,352,70),(433,56,485,65,540,62)),'#a39787',2.0)
    for x,y,dx,dy in [(0,108,116,93),(535,117,-102,109),(0,239,76,95),(536,273,-47,84)]:
        path=C((x,y),(x+dx*.25,y+dy*.2,x+dx*.6,y+dy*.66,x+dx,y+dy))
        a0.taper(im,path,'#293e51',3,.6)
        for t in (.18,.35,.54,.72,.88):
            p=path[int(t*(len(path)-1))]
            for side in (-1,1):
                q=(p[0]+dx*.23-side*2,p[1]+side*(22-6*t))
                vv=u(p,q);nn=normal(vv);m0=mix(p,q,.38);m1=mix(p,q,.69)
                leaf=C(p,(*a(m0,nn,5),*a(m1,nn,4),*q),
                       (*a(m1,nn,-6),*a(m0,nn,-8),*p))
                a0.pg(im,leaf,('#526d70','#293f4b'),edge=None)
                a0.taper(im,[p,q],'#81908a',.65,.25)
    # Bounded, deterministic pigment grain: independently generated L masks
    # tint the original path art lightly, no photo texture or external assets.
    finish=a0.done(im)
    rg=random.Random(3229);mw,mh=540,960
    noise=Image.frombytes('L',(mw,mh),bytes(rg.randrange(256) for _ in range(mw*mh)))
    n0=noise.resize(SIZE,Image.Resampling.BICUBIC)
    light=Image.new('RGBA',SIZE,'#e3cdb3');light.putalpha(n0.point(lambda x: max(0,(x-128)//24)))
    dark=Image.new('RGBA',SIZE,'#243746');dark.putalpha(n0.point(lambda x:max(0,(128-x)//22)))
    finish.alpha_composite(light);finish.alpha_composite(dark)
    return finish

def plinth(a0):
    im=a0.canvas()
    a0.pg(im,[(385,770),(410,747),(478,748),(459,770)],('#a29c87','#617575'),edge='#3b4e53',w=1.25)
    a0.pg(im,[(385,770),(459,770),(457,832),(389,835)],('#6f817f','#465b64'),edge='#344b57',w=1.4)
    a0.pg(im,[(459,770),(478,748),(473,812),(457,832)],('#505f61','#354d58'),axis='x',edge='#334b57',w=1.2)
    # Lamp base is actually supported at y770. Moss and seams sit below the rim.
    a0.line(im,[(388,777),(456,777)],'#afad94',1.8)
    for y in (789,817):
        a0.line(im,[(391,y),(455,y-1)],'#435b64',1.05)
    for x,y in [(389,780),(406,786),(442,777),(470,764)]:
        a0.pg(im,C((x-4,y),(x,y-6,x+7,y-6,x+10,y-2),(x+8,y+5,x+2,y+6,x-4,y)),('#82917b','#536f67'),edge=None)
    return a0.done(im)
def foreground(a0):
    im=a0.canvas();rng=random.Random(835)
    for root in [(3,894),(29,924),(72,952),(497,921),(525,890),(533,952)]:
        for j in range(6):
            d=(-1 if root[0]>250 else 1)*rng.uniform(-9,41);h=rng.uniform(33,118)
            end=(root[0]+d,root[1]-h)
            q=C(root,(root[0]+d*.28,root[1]-h*.5,end[0]-9,end[1]+18,*end),
                   (end[0]+6,end[1]+12,root[0]+10,root[1]-h*.3,*root))
            a0.pg(im,q,('#28444d','#1b313e'),edge=None)
            a0.taper(im,[root,end],'#75867d',.75,.12)
    return a0.done(im)

def torso(p,ss):
    root,ang,f=p['root'],p['angle'],p['f']
    t=lambda q:xf(root,ang,q)
    convert=lambda path:[t(q) for q in path]
    da=Art(bbox(convert([(-121,-222),(100,-222),(100,116),(-121,116)]),7),ss)
    im=da.canvas()
    def g(q,c,edge=INK,w=1.25,axis='y'):da.pg(im,convert(q),c,edge,w,axis)
    def shape(q,c,edge=None,w=1.0):da.shape(im,convert(q),c,edge,w)
    def line(q,c,w=1.2,end=.3):da.taper(im,convert(q),c,w,end)
    # A long tailored jacket; shoulder/waist contours, split side seams and
    # lapels are separately drawn each exposure in the moving body frame.
    q=C((-13,-211),(-32,-207,-64,-193,-70,-174),
         (-77,-139,-52,-98,-51,-60),(-47,-30,-56,9,-66,68),
         (-45,80,-22,78,-4,54),(16,69,45,82,68,61),
         (62,18,50,-20,52,-62),(53,-108,73,-137,72,-171),
         (58,-195,31,-203,17,-211),(7,-214,-3,-213,-13,-211))
    g(q,('#526a71','#263c4c'),w=1.8,axis='x')
    # Fitted inner robe gives clear neck and waist landmarks.
    q=C((-21,-207),(-13,-192,3,-177,11,-176),(26,-187,31,-201,27,-209),
         (36,-177,29,-110,30,-61),(31,-13,43,35,45,63),
         (17,65,-7,56,-19,54),(-9,13,-7,-23,-14,-61),(-18,-105,-31,-166,-21,-207))
    g(q,('#92666d','#493848'),w=1.05)
    g(C((-19,-213),(-10,-203,-1,-194,5,-188),(16,-196,26,-207,24,-215),
       (15,-223,-8,-220,-19,-213)),('#b87e64','#8c5853'),edge='#62474e',w=1.05)
    # Raised outside collar and broad diagonal embroidered lapels.
    g([(-40,-201),(-21,-215),(-1,-183),(-37,-105),(-52,-132)],('#bb9b72','#82675c'),edge='#402e3f',w=1.15)
    g([(18,-213),(44,-203),(53,-176),(18,-108),(-1,-183)],('#d0ab80','#846f62'),edge='#463943',w=1.2)
    line([(-38,-198),(-19,-209),(-3,-183),(-37,-112)],'#ead6a4',1.65,.45)
    line([(21,-207),(41,-199),(48,-178),(18,-116)],'#f0d1a0',1.65,.45)
    for x,y in [(-31,-177),(-38,-162),(-44,-145),(32,-173),(25,-158),(18,-143)]:
        shape([(x-3,y),(x,y-5),(x+3,y),(x,y+5)],'#c49a75','#705c54',.55)
    # Folds change with load and the forward lean rather than remain a baked
    # flat trapezoid. Thin bright hems and restrained broad cool shadow.
    load=max(0,min(1,(root[1]-540)/97))
    g(C((-68,-158),(-66,-117,-46,-94,-47,-65),(-45,-27,-55,14,-59,54),
        (-47,60,-38,58,-33,48),(-37,7,-34,-30,-31,-62),(-37,-108,-57,-137,-68,-158)),
      ('#6d8586','#3c5661'),edge=None,axis='y')
    g(C((60,-157),(71,-110,52,-73,45,-42),(44,-14,53,25,57,57),
        (42,56,26,40,25,14),(19,-29,34,-59,34,-91),(43,-122,54,-140,60,-157)),
      ('#364f60','#233748'),edge=None)
    for q,c,w in [
        (C((-58,-145),(-48,-119,-48,-103,-40,-89)),'#90a2a0',1.25),
        (C((-44,-74),(-28,-56-load*8,-29,-43,-41,-25)),'#243f51',1.8),
        (C((-43,-24),(-33,-10-load*9,-31,20,-43,42)),'#6a8589',1.5),
        (C((53,-144),(41,-120,34,-101,31,-85)),'#9b9d90',1.45),
        (C((35,-75),(44,-56-load*10,30,-43,30,-18)),'#243a4e',1.35),
        (C((31,10),(36,28,42,43,52,58)),'#889997',1.2)]:
        line(q,c,w,.22)
    g([(-51,-58),(53,-61),(51,-43),(-51,-39)],('#565163','#332e43'),edge='#3a303f',w=1.4)
    line([(-48,-55),(49,-58)],'#a28a7d',1.5,.7)
    g([(-9,-63),(12,-64),(18,-49),(11,-39),(-9,-38),(-16,-51)],('#d5b586','#826553'),edge='#533c3e',w=1)
    shape([(-6,-57),(9,-58),(12,-50),(7,-45),(-6,-45),(-9,-51)],'#465960')
    line([(-59,65),(-45,71),(-19,66),(-4,52),(17,65),(48,72),(64,61)],'#c0a283',1.35,.65)
    # The loose tied scarf end follows a delayed authored curve; it trails
    # across the far shoulder, pointing opposite acceleration during rise.
    lag=math.sin(f*.14)*2+load*24
    g(C((-12,-57),(-32,-35,-52,-21,-65-lag,-9),(-77-lag,-4,-83-lag,12,-75-lag,20),
        (-49-lag,10,-18,-15,1,-43),(1,-48,-4,-55,-12,-57)),
      ('#a67672','#594250'),edge='#513d4b',w=1.1)
    line(C((-11,-51),(-29,-27,-49,-13,-72-lag,15)),'#ddad83',1.15,.35)
    return da,im

def bone_outline(joints,widths):
    h,k,b=joints;w0,w1,w2=widths
    v1=u(h,k);v2=u(k,b)
    p1=normal(v1);p2=normal(v2)
    mid=a(p1,p2);z=math.hypot(*mid);mid=(mid[0]/z,mid[1]/z) if z>.01 else p2
    h0=a(a(h,v1,-8),p1,w0);h1=a(a(h,v1,-8),p1,-w0)
    k0=a(k,mid,w1);k1=a(k,mid,-w1)
    b0=a(b,p2,w2);b1=a(b,p2,-w2)
    return h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid

def rounded_side(start,corner,end,vin,vout,radius):
    before=a(corner,vin,-radius);after=a(corner,vout,radius)
    return C(start,(*mix(start,before,.34),*mix(start,before,.77),*before),
             (*a(before,vin,radius*.72),*a(after,vout,-radius*.72),*after),
             (*mix(after,end,.32),*mix(after,end,.68),*end))

def limb_outline(h0,h1,k0,k1,b0,b1,h,b,v1,v2,radius):
    left=rounded_side(h0,k0,b0,v1,v2,radius)
    cap=C(b0,(*a(b0,v2,4),*a(b1,v2,4),*b1))
    right=rounded_side(b1,k1,h1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),radius)
    upper=C(h1,(*a(h,v1,-16),*a(h,v1,-16),*h0))
    return left+cap[1:]+right[1:]+upper[1:]

def leg(p,which,ss):
    h,k,b=p[which];f=p['f'];far=which=='far'
    widths=(24,17,11) if far else (27,18,11.5)
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((h,k,b),widths)
    # Conservative bounds contain boot sole all orientations and thick fabric.
    da=Art(bbox([h,k,b,*[a(b,q) for q in [(-24,-23),(53,-24),(53,27),(-24,27)]]],30),ss)
    im=da.canvas()
    # Calf contour is curved outward into the upper shin and tapered
    # toward the boot, instead of a constant-width bent stick.
    r0=23
    def side(start,corner,end,vin,vout,perp,sig,reverse=False):
        before=a(corner,vin,-r0);after=a(corner,vout,r0)
        c1=a(mix(start,before,.28),perp,2*sig)
        c2=a(mix(start,before,.72),perp,2.5*sig)
        c3=a(mix(after,end,.26),perp,4.5*sig)
        c4=a(mix(after,end,.68),perp,2.8*sig)
        return C(start,(*c1,*c2,*before),
            (*a(before,vin,r0*.74),*a(after,vout,-r0*.74),*after),
            (*c3,*c4,*end))
    left=side(h0,k0,b0,v1,v2,p2,1)
    cap=C(b0,(*a(b0,v2,4),*a(b1,v2,4),*b1))
    right=side(b1,k1,h1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),p1,-1)
    top=C(h1,(*a(h,v1,-16),*a(h,v1,-16),*h0))
    q=left+cap[1:]+right[1:]+top[1:]
    da.pg(im,q,('#354857','#213743') if far else ('#586b71','#304653'),edge='#273745',w=1.4,axis='x')
    # Shaped narrow fabric highlight plane and tapered seam from hip to knee.
    hi0=a(h,p1,-12);hi1=a(h,p1,-18);hk0=a(k,mid,-4);hk1=a(k,mid,-12)
    hb0=a(b,p2,-4);hb1=a(b,p2,-8)
    highlight=rounded_side(hi0,hk0,hb0,v1,v2,15)+rounded_side(hb1,hk1,hi1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),15)
    da.pg(im,highlight,('#72888b','#4b646c') if not far else ('#546b73','#3a515d'),edge=None)
    da.taper(im,rounded_side(a(h,p1,-16),a(k,mid,-10),a(b,p2,-8),v1,v2,15),
             '#839793' if not far else '#657b82',1.0,.32)
    # Compression folds near each knee and just above ankle.
    for offset in (-12,0,11):
        q0=a(k,v2,offset);q1=a(a(q0,mid,11),v2,4);q2=a(a(q0,mid,-13),v2,-3)
        da.taper(im,C(q1,(*a(q0,v2,3),*a(q0,v2,-2),*q2)),'#263f4c',1.55,.25)
        da.taper(im,[a(q1,v2,2),a(q0,v2,4)],'#82918b',.9,.25)
    # Ankle pitch only during swing. Both planted boots have precisely
    # horizontal sole edge at y835; ankle pin y817 is inside the boot.
    pitch=0.
    if far and STEP[0]<f<STEP[1]:
        t=(f-STEP[0])/(STEP[1]-STEP[0]);pitch=-12*math.sin(math.pi*t)*(1-2*t)
    bt=lambda q:xf(b,pitch,q)
    def B(q):return [bt(v) for v in q]
    shell=C((-11,-15),(1,-19,11,-17,15,-10),(19,-2,27,0,34,3),
            (44,5,48,9,47,16),(42,19,22,18,4,18),(-8,18,-16,17,-17,14),
            (-17,3,-13,-3,-11,-15))
    da.pg(im,B(shell),('#6e6d6b','#303b45') if not far else ('#50595c','#263744'),edge='#202f3e',w=1.3)
    da.pg(im,B([(-17,13),(47,13),(47,18),(-16,18)]),('#293c45','#182c38'),edge='#22333d',w=.9)
    da.taper(im,B(C((-10,-10),(4,-10,16,-4,23,4),(30,6,39,6,43,9))),'#a69a82',1.35,.4)
    for xx in (4,10,16):
        da.line(im,B([(xx,-5),(xx+5,-1)]),'#cdb38c',.95)
    da.line(im,B([(-10,-13),(-11,7)]),'#82918b',.9)
    return da,im

def sleeve(p,which,ss):
    sh,e,w=p[which];far=which=='back'
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=bone_outline((sh,e,w),(20 if far else 21.5,14 if far else 15.5,9.5))
    da=Art(bbox((sh,e,w),39),ss);im=da.canvas()
    q=limb_outline(h0,h1,k0,k1,b0,b1,sh,w,v1,v2,15)
    # The proximal sleeve is sewn into the torso and the seam is not a
    # complete hard-edged cap; keep the exterior outline but let the shoulder
    # fold merge with the adjacent tailored coat.
    da.pg(im,q,('#415968','#263c4c') if far else ('#647d80','#3b5360'),
          edge=INK if far else None,w=1.45,axis='x')
    if not far:
        da.line(im,rounded_side(h0,k0,b0,v1,v2,15),INK,1.25)
        da.taper(im,rounded_side(k1,h1,a(sh,v1,-10),(-v1[0],-v1[1]),p1,9), '#405665',1.05,.15)
        da.line(im,rounded_side(b1,k1,mix(k1,h1,.62),(-v2[0],-v2[1]),(-v1[0],-v1[1]),13),INK,1.3)

    hi0=a(sh,p1,-12);hi1=a(sh,p1,-19);he0=a(e,mid,-3);he1=a(e,mid,-12)
    hw0=a(w,p2,-4);hw1=a(w,p2,-8)
    highlight=rounded_side(hi0,he0,hw0,v1,v2,13)+rounded_side(hw1,he1,hi1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),13)
    da.pg(im,highlight,('#627a82','#425a68') if far else ('#8b9e99','#54717b'),edge=None)
    for offset in [-11,0,9]:
        q0=a(e,v2,offset);q1=a(a(q0,mid,10),v2,4);q2=a(a(q0,mid,-13),v2,-4)
        da.taper(im,C(q1,(*a(q0,v2,2),*a(q0,v2,-3),*q2)),'#263f4c',1.4,.25)
    da.taper(im,rounded_side(a(sh,p1,-17),a(e,mid,-9),a(w,p2,-7),v1,v2,12),
             '#aab4a5' if not far else '#70878b',1.1,.35)
    # Turned cuff follows forearm. The last stroke overlaps the wrist; no
    # disconnected hand sprites at the foreshortened elbow.
    back=a(w,v2,-17);front=a(w,v2,3)
    da.pg(im,[a(back,p2,11),a(front,p2,10),a(front,p2,-10),a(back,p2,-11)],('#c4aa83','#715b5d'),edge='#543d44',w=1.1,axis='x')
    da.line(im,[a(back,p2,-10),a(back,p2,10)],'#e0c59b',1.3)
    da.line(im,[a(front,p2,-8),a(front,p2,8)],'#e4c6a0',.95)
    return da,im

def hand(p,which,ss):
    sh,e,w=p[which];f=p['f'];far=which=='back'
    closed=not far and f>=CONTACT
    if closed:ang=math.degrees(math.atan2(-1,19))
    elif far:ang=math.degrees(math.atan2(w[1]-e[1],w[0]-e[0]))
    else:
        ang=track(((0,75),(18,59),(30,22),(36,6),(42,-3)),f,('rotation',))[0]
    t=lambda q:xf(w,ang,q)
    def T(q):return [t(v) for v in q]
    da=Art(bbox(T([(-9,-18),(42,-19),(42,20),(-9,20)]),6),ss);im=da.canvas()
    if closed:
        # Side-on curled grip, four folded fingers and opposed thumb.
        q=C((-7,-6),(1,-9,8,-10,14,-10),(21,-17,29,-15,31,-9),
            (33,-4,31,4,29,8),(26,13,22,13,17,11),
            (12,15,7,12,1,8),(-3,8,-7,6,-7,-6))
        da.pg(im,T(q),('#ce9a7a','#976350'),edge='#63464b',w=1.05,axis='x')
        for i in range(4):
            y=-6+i*4.3
            da.taper(im,T(C((18,y),(22,y-3,26,y-1,28,y+2))),'#8d5b52',.68,.22)
        thumb=C((1,-5),(8,-10,11,-10,16,-6),(19,-2,19,2,15,4),(10,2,8,-1,5,-2))
        da.pg(im,T(thumb),('#e6b892','#b37b60'),edge='#895b53',w=.7)
        da.taper(im,T(C((21,-10),(26,-12,29,-8,29,-4))),'#ecc39c',.9,.24)
    elif far:
        q=C((-6,-6),(1,-8,7,-8,11,-7),(16,-8,24,-10,27,-6),
            (30,-3,31,1,29,3),(31,5,31,8,27,9),(26,12,22,13,18,11),
            (13,13,8,10,4,7),(-1,8,-5,6,-6,6),(-8,2,-8,-3,-6,-6))
        da.pg(im,T(q),('#bd8a71','#865b51'),edge='#684a4c',w=.95,axis='x')
        thumb=C((6,-6),(13,-6,15,-2,20,0),(22,3,19,6,16,4),(10,2,8,-2,6,-6))
        da.pg(im,T(thumb),('#d39f7f','#a36d59'),edge='#936458',w=.7)
        for yy in (-2,2,6):da.taper(im,T(C((20,yy),(24,yy+2,27,yy+2,28,yy+4))),'#89574d',.66,.18)
    else:
        # Open/reaching hand is slim and distinct, not a round mitten.
        q=C((-6,-6),(0,-7,6,-7,12,-7),(16,-12,20,-14,24,-14),
            (27,-13,26,-10,23,-8),(19,-5,17,-4,18,-2),
            (23,-3,31,-8,35,-8),(39,-7,38,-4,34,-2),
            (38,-3,41,-3,41,0),(40,3,35,4,31,5),
            (36,4,39,5,37,8),(34,11,29,11,25,12),
            (28,12,30,14,28,16),(24,18,18,13,12,10),
            (5,7,-2,8,-6,6),(-8,2,-8,-3,-6,-6))
        da.pg(im,T(q),('#d3a17e','#a3705b') if not far else ('#b6836c','#84594e'),edge='#684a4c',w=1.0,axis='x')
        for q in [C((14,1),(17,3,20,3,24,3)),C((23,-1),(26,-3,32,-5,34,-5)),C((24,5),(28,4,33,3,37,1)),C((23,9),(28,9,31,8,34,7))]:
            da.taper(im,T(q),'#8e6056',.65,.16)
        da.taper(im,T([(8,-6),(13,-5),(20,-1)]),'#edc19a',.9,.3)
    return da,im

def lantern(a0,lit):
    # Local pin (0,0) is the visible top-center handle contact; bottom is
    # 150 design pixels below, exactly on the plinth at rest.
    im=a0.canvas()
    ring=C((-22,39),(-23,18,-17,-1,0,-1),(17,-1,23,18,22,39))
    a0.line(im,ring,'#4e3937',5.9);a0.line(im,ring,'#b9956d',3.6)
    a0.taper(im,ring,'#e1c38c',1.9,.7)
    a0.pg(im,[(-23,32),(23,32),(37,53),(-37,53)],('#b29c78','#574c46'),edge='#463e3e',w=1.3)
    a0.pg(im,[(-36,52),(36,52),(32,62),(-33,62)],('#e0c293','#7a6555'),edge='#423b3d',w=1.2)
    a0.pg(im,[(-33,62),(32,62),(27,136),(-28,136)],
          ('#ffeab6','#d69560') if lit else ('#645b5d','#434951'),edge='#594841',w=1.4,axis='x')
    # Side glazing and panes suggest lantern's physical rectangular section.
    a0.pg(im,[(-33,64),(-22,67),(-20,132),(-28,135)],('#bb8e68','#6b5a51') if lit else ('#565459','#353f49'),edge=None)
    a0.pg(im,[(22,65),(32,62),(27,136),(19,132)],('#e9bb82','#93684f') if lit else ('#59626b','#3f4852'),edge=None)
    for x0,x1 in [(-34,-28),(26,32),(-12,-9),(10,13)]:
        a0.pg(im,[(x0,61),(x1,61),(x1-(x1+x0)*.06,136),(x0-(x1+x0)*.06,136)],('#ab946e','#554a45'),edge='#54453f',w=.65)
    for y in (70,128):
        a0.pg(im,[(-31,y),(30,y),(29,y+4),(-30,y+4)],('#aa916d','#685b4e'),edge='#594940',w=.65)
    a0.pg(im,[(-30,136),(29,136),(37,143),(34,150),(-34,150),(-37,143)],('#ae9473','#5e5350'),edge='#493e3d',w=1.3)
    a0.taper(im,[(-32,143),(32,143)],'#dfbd90',1.15,.35)
    if lit:
        a0.pg(im,C((-4,124),(-11,111,-4,105,-1,95),(11,108,11,115,4,122),(2,126,-1,127,-4,124)),('#fff3c5','#f2b964'),edge=None)
        a0.oval(im,(-4,113,5,126),'#fff4d6')
    for x,y in ((-26,57),(26,57),(-21,141),(21,141)):
        a0.oval(im,(x-1.5,y-1.5,x+1.5,y+1.5),'#e6c698','#5c4e47',.6)
    return a0.done(im)
def light_sprite():
    # A broad soft, bounded analytic aura with no third-party assets.
    w,h=480,500;m=Image.new('L',(w,h));q=m.load()
    for y in range(h):
        for x in range(w):
            d=((x-w/2)/(w/2))**2+((y-h/2)/(h/2))**2
            q[x,y]=round(110*max(0,1-d)**2.4)
    im=Image.new('RGBA',(w,h),'#ffcc84');im.putalpha(m);return im
def shadow_sprite():
    w,h=220,42;m=Image.new('L',(w,h));q=m.load()
    for y in range(h):
        for x in range(w):
            d=((x-w/2)/(w/2))**2+((y-h/2)/(h/2))**2
            q[x,y]=round(128*max(0,1-d)**1.7)
    im=Image.new('RGBA',(w,h),'#263b49');im.putalpha(m);return im

def write_cel(out,name,da,im):
    val=da.done(im);bb=val.getbbox()
    if not bb:raise ValueError('empty cel '+name)
    # Transparent margin to protect anti-aliasing and leave explicit
    # registration coordinates editable. Different exposure windows are
    # legal cels; both asset and exact native origin change on the same tick.
    if bb[0]==0 or bb[1]==0 or bb[2]==val.width or bb[3]==val.height:
        raise ValueError(f'drawing exceeds window: {name} {bb} {val.size}')
    box=max(0,bb[0]-3),max(0,bb[1]-3),min(val.width,bb[2]+3),min(val.height,bb[3]+3)
    val.crop(box).save(out/(name+'.png'))
    return (da.box[0]+box[0],da.box[1]+box[1])

def distal_overlay(out,frame,pose0,origin):
    # Respect native registration: select only the real distal ink, not a
    # newly drawn detached sleeve. Plane crosses approximately elbow center.
    src=out/f'near-sleeve-{frame:03}.png'
    with Image.open(src) as stored:im=stored.convert('RGBA')
    _,elbow,w=pose0['arm'];v=u(elbow,w);p0=normal(v)
    center=a(elbow,v,-5)
    # A half-plane rectangle sufficiently larger than the sprite. The
    # original upper sleeve is still present behind the coat at this seam.
    p1=a(center,p0,-180);p2=a(center,p0,180)
    q=[p1,p2,a(p2,v,260),a(p1,v,260)]
    mask=Image.new('L',im.size)
    ImageDraw.Draw(mask).polygon([(round(x*2-origin[0]),round(y*2-origin[1])) for x,y in q],fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    bb=im.getbbox()
    if not bb:raise ValueError('empty distal sleeve')
    box=(max(0,bb[0]-3),max(0,bb[1]-3),min(im.width,bb[2]+3),min(im.height,bb[3]+3))
    dest=out/f'near-forearm-{frame:03}.png';im.crop(box).save(dest)
    return (origin[0]+box[0],origin[1]+box[1]),(box[2]-box[0])*(box[3]-box[1])

def cel_layer(name,z,origins):
    return {'id':name,'z':z,'cels':[{'t':f/FPS,'asset':f'{name}-{f:03}.png'} for f,_ in origins],
            'keyframes':[hold(f,x=x,y=y) for f,(x,y) in origins]}
def layer(name,z,asset=None,parent=None,transform=None,keys=None,pivot=None,cels=None):
    d={'id':name,'z':z}
    if asset:d['asset']=asset+'.png'
    if parent:d['parent']=parent
    if transform is not None:d['transform']=transform
    if keys:d['keyframes']=keys
    if pivot:d['pivot']=pivot
    if cels:d['cels']=[{'t':f/FPS,'asset':an+'.png'} for f,an in cels]
    return d

def build_head(out,ss):
    ra=r.Art(ss)
    base=r.face_base(ra);back=r.back_hair(ra);front=r.fringe(ra)
    for name,art,region in [('hair-back',back,'hair-back'),
         ('neck',r.neck(ra),None),('face-base',base,'head'),
         ('fringe',front,'fringe'),('earring',r.earring(ra),'earring'),
         ('face-warm',r.clipped_warm(base),'head'),('hair-warm',r.hair_warm(back,front,base),'hair-back')]:
        if region:r.save(out,name,art,r.CROPS[region])
        else:
            box=art.getbbox();art.crop(box).save(out/(name+'.png'))
            neckbox=box
    for e in set(v for _,v in FACIAL):r.save(out,'face-'+e,r.expression(ra,e),r.CROPS['face-ink'])
    for i,tail in enumerate(((73,381),(65,380),(50,365),(62,390))):
        r.save(out,f'lock-{i}',r.loose_lock(ra,tail),r.CROPS['lock'])
    return neckbox

def document(origins,neckbox):
    coord=lambda f,n0:pose(f)[n0]
    lampkeys=[hold(f,x=coord(f,'grip')[0]*2,y=coord(f,'grip')[1]*2) for f in EXPOSURES]
    headkeys=[hold(f,x=pose(f)['head'][0]*2,y=pose(f)['head'][1]*2,
                    rotation=pose(f)['headrot']) for f in EXPOSURES]
    def assetorigin(which):return {'x':r.CROPS[which][0],'y':r.CROPS[which][1]}
    def shadow(which):
        # Alpha falls while the free foot passes airborne.
        rows=[]
        for f in EXPOSURES:
            foot=pose(f)[which][-1]
            alpha=max(.22,1-(817-foot[1])/58)
            rows.append(hold(f,x=foot[0]*2+30,y=FLOOR*2+6,opacity=alpha))
        return rows
    lock_cels=[(0,'lock-0'),(18,'lock-1'),(28,'lock-2'),(40,'lock-3'),
               (48,'lock-0'),(56,'lock-2'),(68,'lock-1'),(80,'lock-3'),
               (91,'lock-1'),(105,'lock-2'),(117,'lock-3'),(130,'lock-0')]
    return {'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS,'duration':FRAMES/FPS,
             'background':'#304451'},'layers':[
      layer('stage',-20,'stage'),
      layer('plinth',-18,'plinth',transform={'x':750,'y':1480}),
      layer('far-shadow',-17,'shadow',pivot=[110,21],keys=shadow('far')),
      layer('near-shadow',-16,'shadow',pivot=[110,21],keys=shadow('near')),
      layer('lamp-control',-9,keys=lampkeys),
      layer('lamp-light',-14,'aura','lamp-control',transform={'x':-240,'y':-70},
              keys=[key(f,opacity=v*.75) for f,v in LIGHT]),
      cel_layer('far-leg',-12,origins['far-leg']),
      cel_layer('near-leg',-11,origins['near-leg']),
      cel_layer('back-sleeve',-8,origins['back-sleeve']),
      cel_layer('back-hand',-7,origins['back-hand']),
      layer('head-control',-6,pivot=n(r.NECK),transform={'scale':HEAD_SCALE},keys=headkeys),
      layer('hair-back',-5,'hair-back','head-control',assetorigin('hair-back')),
      cel_layer('torso',0,origins['torso']),
      layer('neck',1,'neck','head-control',{'x':neckbox[0],'y':neckbox[1]}),
      layer('face-base',2,'face-base','head-control',assetorigin('head')),
      layer('face-warm',2.5,'face-warm','head-control',assetorigin('head'),
            keys=[key(f,opacity=v*.73) for f,v in LIGHT]),
      layer('face-ink',3,parent='head-control',transform=assetorigin('face-ink'),
         cels=[(f,'face-'+e) for f,e in FACIAL]),
      layer('fringe',4,'fringe','head-control',assetorigin('fringe')),
      layer('hair-warm',4.5,'hair-warm','head-control',assetorigin('hair-back'),
            keys=[key(f,opacity=v*.7) for f,v in LIGHT]),
      layer('side-lock',5,parent='head-control',transform=assetorigin('lock'),cels=lock_cels),
      layer('earring',6,'earring','head-control',assetorigin('earring')),
      # Both lamp artworks remain independent of hand and character.
      layer('lamp-dark',7,'lamp-dark','lamp-control',{'x':-90,'y':-16}),
      layer('lamp-lit',8,'lamp-lit','lamp-control',{'x':-90,'y':-16},keys=[key(f,opacity=v) for f,v in LIGHT]),
      cel_layer('near-sleeve',-2,origins['near-sleeve']),
      cel_layer('near-forearm',9,origins['near-forearm']),
      cel_layer('near-hand',10,origins['near-hand']),
      layer('hand-light',11,'aura','lamp-control',transform={'x':-240,'y':-70},
              keys=[key(f,opacity=v*.3) for f,v in LIGHT]),
      layer('foreground',12,'foreground'),
    ],'camera':{'keyframes':[key(0,scale=1,x=0,y=0),key(53,scale=1.015,x=-4,y=-8),
                             key(90,scale=1.025,x=-8,y=-3),
                             key(121,scale=1.035,x=-18,y=7),
                             hold(122,scale=1.72,x=-280,y=350),
                             key(156,scale=1.78,x=-310,y=375)]}}

def validate(s):
    rows=[];worst=0;min_alpha=255;feet=[];lamp=[];projected=[];projected_feet=[]
    for f in range(FRAMES):
        p=pose(f);m=s.world_matrices(f/FPS)[0]
        camera=s.camera.evaluate(f/FPS);camera['x']+=540;camera['y']+=960
        cm=matrix(camera,(540,960))
        def alpha_at(ids,q):
            x,y=point(cm,*q);x=round(x);y=round(y)
            if not(0<=x<1080 and 0<=y<1920):return 0
            return s.frame(f,layer_ids=set(ids),transparent=True).getpixel((x,y))[3]

        for which,l1,l2 in [('near',THIGH,SHIN),('far',THIGH,SHIN),('arm',UPPER,LOWER),('back',UPPER,LOWER)]:
            q,e,w=p[which]
            worst=max(worst,abs(math.dist(q,e)-l1),abs(math.dist(e,w)-l2))
        def sample(name,q):
            # Source pixel aligned with cel's declared world-registration
            # origin, no camera or resampling. For every held exposure.
            lay=s.ids[name];img=lay['cels'][max(i for i,t in enumerate(lay['times']) if t<=f/FPS)][1]
            tr=lay['track'].evaluate(f/FPS)
            x=round(q[0]*2-tr['x']);y=round(q[1]*2-tr['y'])
            if not(0<=x<img.width and 0<=y<img.height):return 0
            return img.getpixel((x,y))[3]
        vals=[]
        for which,sle,han in [('arm','near-sleeve','near-hand'),('back','back-sleeve','back-hand')]:
            sh,e,w=p[which];v=u(e,w)
            vals.extend((sample(sle,sh),sample(sle,a(w,v,-5)),sample(han,w),sample('torso',sh)))
        for which in ['far','near']:
            h,k,b=p[which]
            vals.extend((sample(which+'-leg',k),sample(which+'-leg',b)))
            planted=which=='near' or f<=STEP[0] or f>=STEP[1]
            if planted:
                alpha=sample(which+'-leg',(b[0]+15,FLOOR-1))
                if b[1]!=817 or alpha<150:raise ValueError(f'foot contact {f},{which}: {b}, {alpha}')
                feet.append({'frame':f,'foot':which,'pin':n((b[0]+15,FLOOR-1)),'alpha':alpha})
                if f in (0,30,42,60,76,91,116,121):
                    aa=alpha_at([which+'-leg'],n((b[0]+15,FLOOR-1)))
                    if aa<110:raise ValueError(f'projected planted boot {f},{which}: {aa}')
                    projected_feet.append({'frame':f,'foot':which,'alpha':aa})
        sh,e,w=p['arm'];vals.append(sample('near-forearm',a(w,u(e,w),-5)))
        min_alpha=min(min_alpha,*vals)
        if min(vals)<180:raise ValueError(f'attachment coverage at frame {f} {vals}')
        if f>=CONTACT:
            g=p['grip'];q=point(m['lamp-control'],0,0);err=math.dist(q,n(g))
            ha=sample('near-hand',g)
            la=s.ids['lamp-dark']['asset'].getpixel((90,16))[3]
            if err>1e-6 or min(ha,la)<110:raise ValueError(f'lamp contact {f} {err} {ha},{la}')
            lamp.append({'frame':f,'pin':q,'error':err,'alpha':(ha,la)})
            pa=(alpha_at(['near-hand'],q),alpha_at(['lamp-dark','lamp-lit'],q))
            if min(pa)<110:raise ValueError(f'projected grip coverage {f}: {pa}')
            projected.append({'frame':f,'alpha':pa})
        rows.append({'frame':f,'cel':p['f'],'joints':p,'attachment_alpha':vals})
        if f in (0,42):
            # The base is seated on the stone top before the lift.
            basepin=n((LAMP_START[0],LAMP_START[1]+150-.5))
            placed=(alpha_at(['lamp-dark'],basepin),alpha_at(['plinth'],basepin))
            if min(placed)<80:raise ValueError(f'plinth support contact {f}: {placed}')
            rows[-1]['plinth_support_alpha']=placed
    if worst>1e-6:raise ValueError('bone lengths drift')
    return {'frames':s.frames,'decoded_source_pixels':s.total_pixels,'exposures_each':len(EXPOSURES),
            'bone_length_error':worst,'min_attachment_alpha':min_alpha,'planted_sole_frames':feet,
            'held_lantern_frames':lamp,'projected_lantern_contact':projected,'projected_planted_feet':projected_feet,'pose_rows':rows,'sample_sha256':{str(f):sha(s.frame(f).tobytes()) for f in SAMPLES}}
def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.emberstep-') as td:
        out=Path(td)/'emberstep';out.mkdir()
        stage(Art(ss=ss)).save(out/'stage.png')
        foreground(Art(ss=ss)).save(out/'foreground.png')
        plinth(Art((750,1480,980,1700),ss)).save(out/'plinth.png')
        for lit in (False,True):
            lantern(Art((-90,-16,90,310),ss),lit).save(out/('lamp-lit.png' if lit else 'lamp-dark.png'))
        light_sprite().save(out/'aura.png');shadow_sprite().save(out/'shadow.png')
        neckbox=build_head(out,ss)
        writers={'far-leg':lambda p:leg(p,'far',ss),'near-leg':lambda p:leg(p,'near',ss),
          'back-sleeve':lambda p:sleeve(p,'back',ss),'back-hand':lambda p:hand(p,'back',ss),
          'torso':lambda p:torso(p,ss),'near-sleeve':lambda p:sleeve(p,'arm',ss),
          'near-hand':lambda p:hand(p,'arm',ss)}
        origins={k:[] for k in writers};origins['near-forearm']=[]
        total=0
        for f in EXPOSURES:
            p=pose(f)
            for name,maker in writers.items():
                da,im=maker(p);fn=f'{name}-{f:03}';xy=write_cel(out,fn,da,im)
                origins[name].append((f,xy))
                with Image.open(out/(fn+'.png')) as z:total+=z.width*z.height
                if name=='near-sleeve':
                    over,npx=distal_overlay(out,f,p,xy);total+=npx;origins['near-forearm'].append((f,over))
            if total>59_000_000:raise ValueError(f'cel pixel budget exhausted at {f}: {total}')
        write(out/'scene.json',document(origins,neckbox))
        write(out/'project.json',{'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},
             'shots':[{'id':'emberstep','scene':'scene.json','start':0,'end':FRAMES}]})
        report=validate(Scene(out/'scene.json'));write(out/'emberstep-report.json',report)
        _rename_noreplace(out,target)
    return target/'project.json'

def sheet(video,out,all_frames=False):
    frames=list(range(FRAMES)) if all_frames else list(SAMPLES)
    cols=8 if all_frames else 6;w,h=(135,240) if all_frames else (180,320)
    cell=h+22;grid=Image.new('RGB',(w*cols,cell*math.ceil(len(frames)/cols)),'#1c2938')
    draw=ImageDraw.Draw(grid);count=SIZE[0]*SIZE[1]*3;full=hashlib.sha256();hashes=[];nn=0
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
        '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        while True:
            data=p.stdout.read(count)
            if not data:break
            if len(data)!=count or nn>=FRAMES:raise ValueError('incomplete decode')
            full.update(data);hashes.append(sha(data))
            if nn in frames:
                i=frames.index(nn);x=i%cols*w;y=i//cols*cell
                grid.paste(Image.frombytes('RGB',SIZE,data).resize((w,h),Image.Resampling.LANCZOS),(x,y))
                draw.text((x+4,y+h+4),f'Frame {nn:03}',fill='white')
            nn+=1
        p.stdout.close()
        if p.wait(timeout=30) or nn!=FRAMES:raise ValueError('native video incomplete')
    finally:
        if p.poll() is None:p.kill();p.wait()
    target=_target(out,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.emberstep-sheet-') as td:
        dest=Path(td)/'sheet.png';grid.save(dest);_rename_noreplace(dest,target)
    return {'decoded_frames':nn,'distinct_frames':len(set(hashes)),'rgb24_sha256':full.hexdigest(),
            'sheet_sha256':sha(target.read_bytes())}
def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);subs=parser.add_subparsers(dest='cmd',required=True)
    b=subs.add_parser('build');b.add_argument('out');b.add_argument('--ss',type=int,choices=(1,2),default=2)
    s=subs.add_parser('sheet');s.add_argument('video');s.add_argument('out');s.add_argument('--all',action='store_true')
    x=parser.parse_args(argv)
    if x.cmd=='build':print(build(x.out,x.ss))
    else:print(json.dumps(sheet(x.video,x.out,x.all),indent=2))
if __name__=='__main__':main()
