"""Rainlight: original anime-style character acting and a luminous moth.

Authored vector contours rasterized directly at native resolution; ordinary
editable registered cels, separate wardrobe, jewelry and light layers.
No external visual assets, prompts, audio, or renderer changes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import tempfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from anime_engine.core import Scene, Track, matrix, multiply
from anime_engine.rig import point
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _target, _rename_noreplace
from examples.lockbox_insert_demo import Drawing
from examples.registration_portrait_demo import curve as C

SIZE = (1080, 1920); FPS = 24; FRAMES = 132
INK='#202334'
# The authoring grid is 540x960; every curve is rasterized at native 2x.
NECK=(210,469); SHOULDER=(118,552)
WRIST=(335,533); UPPER=155.; LOWER=148.
LAMP=(433,314)
HAND_TIP=(365,464)
SAMPLE=(0,7,14,20,26,32,38,44,50,56,62,68,76,84,92,100,110,120,131)

def native(p): return [p[0]*2,p[1]*2]
def key(f,**v): return {'t':f/FPS,'ease':'smooth',**v}
def sha(b): return hashlib.sha256(b).hexdigest()
def write(p,d): p.write_text(json.dumps(d,indent=2)+'\n')
def add(a,b,k=1): return (a[0]+b[0]*k,a[1]+b[1]*k)
def unit(a,b):
    l=math.dist(a,b);return ((b[0]-a[0])/l,(b[1]-a[1])/l)
def norm(a):return (-a[1],a[0])
def seg(a,b,c):return (*a,*b,*c)

class Art(Drawing):
    def __init__(self,ss=2):
        self.ink=NativeInk(*SIZE,scale=2,supersample=ss)
    def taper(self,im,p,c,a,b=.3):
        # variable-weight line with narrower ends
        for i,(v,u) in enumerate(zip(p,p[1:])):
            self.line(im,[v,u],c,a+(b-a)*i/max(1,len(p)-2))
    def g(self,im,p,c,axis='y',edge=INK,w=1.4):
        self.grad(im,p,c,axis)
        if edge:self.line(im,p+[p[0]],edge,w)
    def clip(self,im,paint,path):
        mask=self.canvas();self.shape(mask,path,'white')
        paint.putalpha(ImageChops.multiply(paint.getchannel('A'),mask.getchannel('A')))
        im.alpha_composite(paint)
    def finish(self,im):return self.ink.finish(im)

def halo(center,rx,ry,col,peak):
    # analytic smooth light mask, no composition-sized supersampled temp
    w,h=135,240;cx,cy=center[0]/4,center[1]/4
    m=Image.new('L',(w,h));p=m.load()
    for y in range(h):
        for x in range(w):
            d=((x-cx)/(rx/4))**2+((y-cy)/(ry/4))**2
            p[x,y]=round(peak*max(0,1-d)**2)
    im=Image.new('RGBA',SIZE,col);im.putalpha(m.resize(SIZE,Image.Resampling.BICUBIC));return im

def background(a):
    im=a.canvas()
    a.g(im,[(-2,-2),(542,-2),(542,962),(-2,962)],('#202b48','#697f88'),edge=None)
    # Broad dry-brush-like weather bands, moonlit clouds, muted unlike hero art.
    for p,colors in [
       (C((0,127),(114,93,225,149,329,109),(435,76,478,113,540,98),(540,144,421,169,340,161),(217,181,92,145,0,170)),('#394d6c','#344661')),
       (C((0,215),(114,170,163,224,266,189),(382,156,440,186,540,165),(540,208,438,232,339,230),(223,263,114,218,0,262)),('#4d617b','#485e72'))]:
        a.g(im,p,colors,edge=None)
    # True crescent alpha: do not paint an opaque disc across the clouds.
    moon=a.canvas();a.oval(moon,(361,73,444,156),'#c7ccd2')
    block=a.canvas();a.oval(block,(376,63,451,139),'white')
    moon.putalpha(ImageChops.subtract(moon.getchannel('A'),block.getchannel('A')))
    im.alpha_composite(moon)
    # Distant ridge silhouettes with clear atmospheric depth.
    for base,col,pts in [
      (460,'#536b7c',[(0,285),(63,248),(105,267),(156,233),(203,286),(264,247),(315,275),(377,218),(432,277),(485,250),(540,290)]),
      (540,'#3d596b',[(0,398),(80,339),(135,365),(212,305),(255,348),(310,335),(364,293),(404,350),(460,324),(540,368)])]:
        # Offset receding tree line cuts and rounded ridge contours.
        a.shape(im,pts+[(540,base),(0,base)],col)
        for i,(x,y) in enumerate(pts[1:-1]):
            k=(i%3)+1
            a.taper(im,C((x,y+2),(x+8,y+6,x+15,y+17,x+23,y+19)),
              '#6b8190' if base==460 else '#4f6a7a',.9+k*.2,.18)
    # Mist softens the broad horizon behind detailed foreground architecture.
    mist=a.canvas();a.shape(mist,C((0,366),(141,340,262,361,355,343),
       (439,330,504,352,540,339),(540,399,352,393,213,400),
       (110,413,41,399,0,416)),(140,167,174,31))
    im.alpha_composite(mist.filter(ImageFilter.GaussianBlur(10*a.ink.ss)))
    # Mid-ground wet slate rooftops and staggered lantern windows.
    rng=random.Random(905)
    for x,y,w,h in [(8,389,118,137),(155,404,101,153),(324,400,137,184),(434,457,106,157)]:
        a.g(im,[(x,y),(x+w,y-7),(x+w,y+h),(x,y+h+9)],('#354856','#202d43'),axis='x',edge=None)
        # Curved clay roof planes and individually receding tile marks.
        ridge=C((x-12,y+2),(x+w*.17,y-7,x+w*.33,y-26,x+w*.53,y-48),
              (x+w*.71,y-22,x+w*.86,y-12,x+w+13,y-1))
        lower=C((x+w+3,y+8),(x+w*.82,y-6,x+w*.65,y-24,x+w*.53,y-34),
                 (x+w*.38,y-21,x+w*.23,y-1,x-6,y+11))
        a.g(im,ridge+lower,('#3a4b60','#283749'),'y',edge='#27384a',w=1.1)
        a.taper(im,ridge,'#7a8992',1.6,.5)
        for k in range(11):
            t=k/10;xx=x+w*t;yy=y-47*(1-abs(2*t-1))
            a.taper(im,[(xx,yy),(xx+3,yy+9)],'#506578',.75,.2)
        a.line(im,[(x+5,y+h*.6),(x+w-4,y+h*.6-5)],'#263f51',1.4)
        for i in range(4):
            xx=x+13+i*(w-24)/4
            a.g(im,[(xx,y+29),(xx+11,y+28),(xx+11,y+53),(xx,y+54)],('#e5b171','#82695e'),edge='#324253',w=1)
            a.line(im,[(xx+5,y+29),(xx+5,y+52)],'#5a5358',.8)
        for n in range(7):
            xx=x+rng.uniform(3,w-3);yy=y+rng.uniform(62,h-4)
            a.line(im,[(xx,yy),(xx+5,yy-.7)],'#4a5b66',.6)
    # The receding stone garden path: perspective seams, reflections.
    a.g(im,[(0,554),(540,560),(540,960),(0,960)],('#3d5866','#172837'),edge=None)
    vp=(382,562)
    # Irregular courses with dark water-filled joints rather than a wireframe
    # grid. Faint reflected vertical window light stretches across courses.
    courses=(593,626,670,729,816,931)
    for n,y in enumerate(courses):
        a.taper(im,C((0,y+9),(130,y+6,332,y-4,540,y-10)),'#536e7a',.9,.55)
        a.line(im,C((0,y+12),(138,y+8,335,y-1,540,y-7)),'#253f50',1.5)
        h=18+9*n
        for j in range(8):
            xx=(377+(j-3.7)*(18+20*n)+(n%2)*19)
            if 0<xx<540:a.taper(im,[(xx,y+12),(xx+(xx-382)*.08,y+h)],'#304b59',1.1,.35)
    for x,y,w in [(370,583,3),(406,626,6),(495,679,8),(316,724,16),(458,811,22)]:
        a.taper(im,C((x-w,y),(x-2,y-1,x+2,y+2,x+w,y+1)),'#a6a5a1',1.6,.45)
    for x,y,l in [(384,572,28),(471,612,60),(499,650,76),(420,690,85),(334,637,42)]:
        a.taper(im,C((x,y),(x-1,y+l*.26,x+3,y+l*.7,x,y+l)), '#82766c',1.35,.35)
    # Low nearest stone wall, small plants silhouetted under the lantern.
    a.g(im,[(391,735),(540,705),(540,790),(389,820)],('#394f59','#243b4a'),'y',edge='#1d3140',w=1)
    a.g(im,[(383,725),(540,695),(540,714),(390,746)],('#72818a','#435e6b'),'y',edge='#304b57',w=.9)
    for x,y,h in [(414,727,20),(453,718,36),(478,713,52),(522,705,26)]:
        a.taper(im,C((x,y),(x-7,y-h*.7,x+7,y-h*.9,x+3,y-h)),'#2a4550',1.4,.3)
        for s0 in (-1,1):
            q=C((x,y-h*.35),(x+s0*13,y-h*.6,x+s0*16,y-h*.75,x+s0*17,y-h*.9),
                (x+s0*4,y-h*.9,x+s0*2,y-h*.5,x,y-h*.35))
            a.g(im,q,('#3d6264','#2b444f'),'y',edge=None)
    # Nearest pavilion column and rain eave, clear foreground framing.
    a.g(im,[(0,0),(540,0),(540,44),(380,61),(227,45),(0,79)],('#101d30','#28354a'),edge='#111d2c',w=2)
    a.shape(im,[(0,51),(231,27),(384,43),(540,29),(540,41),(383,58),(227,46),(0,69)],'#6a7480')
    a.g(im,[(504,48),(532,46),(536,773),(511,790)],('#394b58','#142335'),axis='x',edge='#18283a',w=2)
    a.line(im,[(508,60),(513,772)],'#688087',1.5)
    # Bamboo leaves, expressive bent silhouettes with individual tapered veins.
    for root,tip,col in [((538,140),(444,229),'#263d4e'),((536,236),(452,340),'#2d4653'),((541,94),(475,149),'#324a5a')]:
        a.line(im,C(root,seg(add(root,(-29,24)),add(tip,(30,-34)),tip)),col,2.6)
        for t in (.12,.24,.39,.55,.68,.83):
            p=(root[0]*(1-t)+tip[0]*t,root[1]*(1-t)+tip[1]*t)
            for side in (-1,1):
                q=(p[0]-29-side*4,p[1]+side*(21-8*t))
                leaf=C(p,seg(add(p,(-8,side*14)),add(q,(8,side*3)),q),
                       seg(add(q,(14,-side*6)),add(p,(-8,-side*3)),p))
                a.shape(im,leaf,col)
                a.taper(im,[p,q],'#57716f',.65,.12)
    return a.finish(im).filter(ImageFilter.GaussianBlur(1.1))

def coat(a):
    im=a.canvas()
    # Asymmetric raised collar, actual anatomy broader shoulders than neck.
    body=C((181,457),(123,467,71,487,48,548),(26,605,28,702,4,776),
        (-13,847,-15,930,-10,985),(122,983,265,982,372,975),
        (358,878,347,761,339,658),(333,568,304,501,254,477),
        (223,461,203,460,181,457))
    a.g(im,body,('#475966','#182c3e'),'x',edge='#172433',w=2.5)
    # Far cape panel with long, gravity-driven folds.
    far=C((249,480),(297,507,314,560,319,620),(326,738,345,852,367,966),
        (328,982,284,977,253,970),(266,867,277,781,275,684),(274,600,258,538,249,480))
    a.g(im,far,('#4d6970','#253b4b'),'x',edge='#233445',w=1.6)
    a.g(im,C((59,542),(83,510,126,497,163,488),(127,558,121,633,131,696),
        (144,785,171,871,151,979),(66,984,20,982,-10,980),(2,821,16,725,28,636),
        (35,594,43,562,59,542)),('#647e80','#304b5b'),'x',edge=None)
    # Warm plum inner robe and wrap lapels, embroidered hems.
    a.g(im,[(177,474),(218,493),(257,479),(290,960),(161,980),(134,676)],('#7b555b','#392d45'),'y',edge='#2e263b',w=1.7)
    a.g(im,[(139,492),(178,472),(218,520),(164,733),(130,687),(100,587)],('#d1a274','#705b53'),'x',edge='#302b36',w=1.4)
    a.g(im,[(257,478),(289,519),(309,624),(252,690),(219,520)],('#997f69','#554853'),'x',edge='#302b36',w=1.4)
    a.line(im,[(149,498),(204,525),(168,683)],'#f1c695',1.3)
    a.line(im,[(264,491),(277,526),(297,618),(255,668)],'#d5b58b',1.1)
    # Visible cloth weave accents and long tapered folds, not a grid overlay.
    for p,c,w in [
      (C((55,543),(47,600,39,642,41,708)), '#8ba4a2',2.2),
      (C((95,538),(75,595,72,644,85,689)), '#26394b',2.3),
      (C((104,695),(116,760,125,802,117,878)), '#203442',2.5),
      (C((78,742),(80,797,86,851,72,940)), '#59757b',1.6),
      (C((311,615),(330,704,321,774,338,857)), '#74918e',1.4),
      (C((271,741),(288,809,282,887,271,960)), '#1d3343',2.2),
      (C((182,711),(189,806,182,885,184,970)), '#af7471',.9)]:
        a.taper(im,p,c,w,.45)
    # Pattern follows the sloping lapel; small petals in gold thread.
    for x,y in [(151,527),(162,544),(172,561),(181,578),(174,601),(167,625),(160,649)]:
        for sig in (-1,1):
            a.taper(im,C((x,y),(x+sig*8,y-7,x+sig*11,y-9,x+sig*4,y-16)),'#e8c295',1.2,.3)
        a.oval(im,(x-1.5,y-2,x+1.5,y+1),'#ddbc8a')
    # Belt clasp and tied ribbon across lower torso.
    a.g(im,[(80,823),(268,804),(302,825),(302,858),(80,875)],('#573d4d','#2c3348'),'y',edge='#252a3b',w=2)
    a.g(im,[(168,818),(206,814),(216,836),(205,856),(167,860),(155,842)],('#e2bd81','#80604b'),'x',edge='#584443',w=1.8)
    a.shape(im,[(174,826),(197,823),(204,836),(194,848),(174,851),(166,839)],'#394b55','#ceb78b',1.0)
    return a.finish(im)

def neck(a):
    im=a.canvas()
    p=C((165,388),(173,423,170,452,159,479),(177,503,205,526,234,522),
        (258,513,272,491,265,475),(244,451,246,419,252,394),(227,419,196,415,165,388))
    a.g(im,p,('#764e47','#c88f6c'),'x',edge='#50383d',w=1.6)
    a.shape(im,C((166,408),(191,432,222,440,247,421),(228,456,221,479,229,499),
        (207,498,183,487,167,476),(174,451,178,428,166,408)),'#704a45')
    a.taper(im,C((249,433),(247,451,249,468,260,480)),'#edb98b',2.0,.5)
    return a.finish(im)

# Figure facing screen right in three-quarter view. Distinct adult nose/jaw,
# articulated eyelid bank, tonal warm/cool skin planes and hair strand design.
FACE = C((124,194),(155,157,206,151,241,169),(273,180,291,218,295,249),
 (296,271,295,289,304,304),(309,313,320,324,315,329),
 (311,334,305,334,301,338),(303,348,305,357,302,364),
 (306,372,301,385,291,394),(275,417,252,435,226,439),
 (199,438,174,422,153,403),(125,379,109,347,103,306),
 (96,245,104,217,124,194))

def back_hair(a):
    im=a.canvas()
    p=C((116,126),(143,84,191,70,239,83),(304,98,330,153,330,227),
        (329,302,310,379,335,449),(346,484,363,504,355,535),
        (333,553,306,553,281,525),(296,577,261,588,225,557),
        (191,591,123,583,88,548),(60,525,52,490,60,456),
        (77,414,63,377,61,334),(51,247,66,171,116,126))
    a.g(im,p,('#17253c','#303b53'),'x',edge='#152133',w=2.6)
    for q,colors in [
       (C((80,236),(67,367,100,440,87,492),(86,538,110,562,143,572),
          (122,531,124,496,126,455),(119,369,117,296,80,236)),('#314a63','#172b43')),
       (C((306,222),(334,319,290,377,313,449),(325,492,336,518,350,529),
          (327,529,303,503,289,464),(261,360,288,291,306,222)),('#465b72','#22384c')),
       (C((145,378),(124,442,142,522,168,554),(190,575,213,571,225,555),
          (191,531,169,456,170,410),(168,399,155,377,145,378)),('#364b62','#203149'))]:
        a.g(im,q,colors,edge=None)
    for q,col,w in [
       (C((75,211),(65,290,78,387,98,452),(104,485,88,521,113,547)), '#7794a6',1.4),
       (C((91,254),(85,327,97,385,108,429)), '#486a83',1.2),
       (C((288,153),(318,230,304,291,297,344)), '#587387',1.4),
       (C((304,353),(297,430,314,489,341,520)), '#a89d88',1.6),
       (C((140,442),(141,501,161,543,189,558)), '#597588',1.3)]:
        a.taper(im,q,col,w,.25)
    return a.finish(im)

def face_base(a):
    im=a.canvas()
    a.g(im,FACE,('#976552','#dba275'),'x',edge='#523b43',w=1.7)
    paint=a.canvas()
    # warm cheek plane and forehead planes with broad cel shadows
    a.shape(paint,C((115,196),(107,228,118,271,132,292),
       (140,321,153,351,174,379),(185,403,207,427,226,438),
       (187,432,161,408,144,388),(111,356,101,293,102,247),(104,222,107,208,115,196)),'#825751')
    # Soft pigment clipped to face, not a circular opaque cheek stamp.
    wash=a.canvas()
    a.oval(wash,(164,164,287,272),(231,174,128,90))
    a.oval(wash,(149,287,250,383),(219,146,111,70))
    a.oval(wash,(237,245,307,331),(243,193,140,52))
    a.oval(wash,(162,316,223,364),(177,85,89,42))
    paint.alpha_composite(wash.filter(ImageFilter.GaussianBlur(14*a.ink.ss)))
    # Subtle nose plane and concise nostril ink; the tip is a small
    # change in outline, not a bright geometric wedge.
    a.g(paint,C((278,271),(282,293,290,310,309,326),(305,332,294,335,287,329),
      (278,315,274,289,278,271)),('#bb8269','#ce9675'),'x',edge=None)
    a.taper(paint,C((287,290),(291,306,299,318,310,326)),'#e9b58f',1.7,.3)
    a.taper(paint,C((295,330),(299,332,305,331,310,329)),'#81554d',1.4,.35)
    jawwash=a.canvas()
    a.oval(jawwash,(236,371,294,437),(240,189,142,45))
    paint.alpha_composite(jawwash.filter(ImageFilter.GaussianBlur(7*a.ink.ss)))
    a.taper(paint,C((281,390),(270,409,248,427,230,436)),'#edba92',1.2,.25)
    # freckles, lower lash soft pigment; exact facial features are separate cels.
    for x,y,r in [(192,337,.8),(199,339,1),(205,336,.7),(213,336,.9),(220,340,.65),(227,334,.7),(287,325,.7),(280,329,.8)]:
        a.oval(paint,(x-r,y-r,x+r,y+r),'#89584c')
    a.clip(im,paint,FACE)
    ear=C((112,278),(95,263,91,279,95,299),(97,322,113,343,129,334),
          (139,325,136,307,130,292),(124,284,118,281,112,278))
    a.g(im,ear,('#8b5d52','#c68c70'),'x',edge='#5b4046',w=1.4)
    a.taper(im,C((107,286),(97,291,104,314,117,325)),'#764c49',1.5,.4)
    a.taper(im,C((111,295),(117,287,125,299,121,308)),'#e0ab86',1.3,.3)
    a.oval(im,(111,328,120,337),'#efc584','#6c5447',1.2)
    return a.finish(im)

def fringe(a):
    im=a.canvas()
    p=C((77,256),(61,194,90,120,141,98),(192,70,253,84,291,120),
      (323,149,336,202,320,250),(314,269,306,273,295,286),
      (296,253,284,222,263,199),(248,175,231,158,213,154),
      (202,192,179,225,151,243),(134,259,122,288,119,308),
      (104,298,91,277,77,256))
    a.g(im,p,('#192b40','#41526a'),'x',edge='#152134',w=2.4)
    for q,colors in [
      (C((78,220),(85,160,134,114,177,105),(146,130,115,166,109,209),
        (99,242,103,266,110,279),(91,265,80,241,78,220)),('#3d5b76','#293d56')),
      (C((130,146),(157,103,199,100,228,106),(199,126,166,157,157,182),
        (143,208,127,229,103,241),(127,205,119,177,130,146)),('#49677e','#273e58')),
      (C((193,104),(230,89,268,109,292,139),(310,160,322,187,324,212),
         (300,176,276,148,250,135),(227,124,208,117,193,104)),('#5c7485','#334e66')),
      (C((216,155),(254,163,278,194,294,224),(301,245,306,264,296,283),
         (290,251,277,222,263,199),(246,178,230,164,216,155)),('#526b82','#283f58'))]:
        a.g(im,q,colors,edge=None)
    for path,c,w in [
      (C((82,220),(96,167,130,128,170,115)),'#7f9caf',1.5),
      (C((92,224),(104,176,137,144,176,123)),'#577d98',1.1),
      (C((132,162),(155,130,193,108,214,108)),'#9caab3',1.6),
      (C((142,187),(159,158,177,137,201,123)),'#6c899e',1.1),
      (C((198,103),(235,94,270,111,289,137)),'#91a3ad',1.9),
      (C((215,114),(247,115,279,139,298,169)),'#74899b',1.25),
      (C((268,166),(293,194,309,226,302,260)),'#c1aa87',1.4),
      (C((107,250),(100,269,108,284,116,291)),'#7090a2',.9)]:
        a.taper(im,path,c,w,.28)
    # Fine separated strands, following the hand-authored lock curves,
    # rather than generic parallel lines across the face.
    for q,c,w in [
       (C((113,134),(102,153,97,170,95,190)),'#45647b',.9),
       (C((170,109),(149,126,133,150,126,172)),'#8799a5',.95),
       (C((175,123),(155,146,141,164,136,192)),'#58768d',.8),
       (C((187,139),(171,162,159,184,152,207)),'#647f95',1),
       (C((220,113),(254,120,280,148,293,174)),'#c2b6a1',.85),
       (C((231,130),(268,147,287,174,297,199)),'#859bab',.8),
       (C((247,157),(279,182,289,214,293,241)),'#688698',.85),
       (C((163,213),(151,237,138,253,134,268)),'#617e94',1.1)]:
        a.taper(im,q,c,w,.18)
    # Hairpin enamel plum blossom with gold inlay and chain mount.
    for p0,p1 in [((109,194),(150,155)),((103,193),(144,153))]:
        a.line(im,[p0,p1],'#523a3c',3.4);a.line(im,[p0,p1],'#cab682',2.2)
        a.taper(im,[p0,p1],'#f6dba2',1.1,.25)
    for i in range(5):
        theta=2*math.pi*i/5;x=137+7*math.cos(theta);y=163+7*math.sin(theta)
        a.oval(im,(x-6,y-6,x+6,y+6),'#a96777','#724d55',.9)
    a.oval(im,(133,159,141,167),'#eac48a','#806049',.7)
    return a.finish(im)

def loose_lock(a,tail):
    im=a.canvas()
    # Registered root at (96,210), deliberately different curved tail,
    # first two control segments remain beneath the unchanged fringe.
    q=C((100,205),(87,217,78,250,82,283),
      (87,318,89,350,*tail),(tail[0]+15,tail[1]-1,106,348,111,321),
      (117,294,110,264,115,239),(116,224,109,211,100,205))
    a.g(im,q,('#1b3149','#3e5972'),'x',edge='#162639',w=1.7)
    a.taper(im,C((97,225),(86,266,103,310,91,346),
                  (87,362,tail[0]+10,tail[1]-8,*tail)),'#7c9bad',1.3,.28)
    return a.finish(im)

def earring(a):
    im=a.canvas()
    a.line(im,[(116,334),(110,349),(119,369)],'#9a744d',2)
    a.line(im,[(116,334),(110,349),(119,369)],'#e2ba7b',1)
    for p,q in [((111,349),(116,355)),((116,355),(118,368))]:a.line(im,[p,q],'#eccc93',.7)
    a.g(im,[(119,365),(126,380),(120,395),(112,380)],('#a95c68','#683c58'),'x',edge='#c7a772',w=1.3)
    a.taper(im,[(119,368),(122,380),(119,389)],'#e6adaa',1,.25)
    return a.finish(im)

# Lid and iris drawings for a real expression sequence. Eye asymmetry matches
# three-quarter facial perspective, rather than two copies resized in place.
EXPRS={
 'down':(.54,.54,.77,6,'tense',0),
 'lookup':(.66,.67,1.08,-3,'soft',1),
 'discover':(.71,.71,1.47,5,'raised',2),
 'surprise':(.67,.66,1.47,-1,'raised',2),
 'focus':(.70,.69,.90,5,'intent',3),
 'half':(.68,.68,.45,1,'soft',1),
 'closed':(.78,.78,0,0,'soft',1),
 'relief':(.68,.68,1.05,-1,'soft',4),
 'smile':(.65,.65,.86,-1,'happy',5),
 'smile-half':(.76,.78,.32,1,'happy',5),
 'smile-closed':(.76,.78,0,0,'happy',5),
}
def expression(a,name):
    near,far,opening,dy,brow,mouth=EXPRS[name];im=a.canvas()
    for n,(x0,y0,x1,y1,ratio) in enumerate(((145,280,217,297,near),(251,282,289,297,far))):
        w=x1-x0;cy=(y0+y1)/2
        # Lower lid and subtle under-eye crease; lashes and iris clip.
        if opening==0:
            a.taper(im,C((x0,cy),(x0+w*.23,cy+5,x0+w*.68,cy+8,x1,cy-1)),'#382b3a',2.8 if n==0 else 2,.4)
            a.taper(im,C((x0+3,cy+5),(x0+w*.27,cy+9,x0+w*.65,cy+10,x1-2,cy+3)),'#a56c5e',.8,.22)
        else:
            top=cy-(15 if n==0 else 10)*opening;low=cy+(8.3 if n==0 else 5.8)*opening
            contour=C((x0,cy),(x0+w*.20,top-3,x0+w*.65,top-1,x1,cy-2),
                       (x0+w*.69,low+3,x0+w*.24,low+3,x0,cy))
            a.g(im,contour,('#c8b6aa','#f4e7d7'),'y',edge=None)
            detail=a.canvas();cx=x0+w*ratio;yy=cy+dy
            rx=w*.180;ry=15 if n==0 else 10
            a.oval(detail,(cx-rx,yy-ry,cx+rx,yy+ry),'#344f54','#273b49',1.0)
            a.oval(detail,(cx-rx*.78,yy-ry*.78,cx+rx*.78,yy+ry*.78),'#67928b')
            a.oval(detail,(cx-rx*.48,yy-ry*.83,cx+rx*.47,yy+ry*.65),'#263641')
            for i in range(10):
                t=.1+math.pi*.92*i/9
                a.taper(detail,[(cx+rx*.52*math.cos(t),yy+ry*.58*math.sin(t)),
                      (cx+rx*.88*math.cos(t),yy+ry*.88*math.sin(t))],'#b9c8a7',.55,.2)
            a.oval(detail,(cx-rx*.44,yy-ry*.55,cx-rx*.03,yy-ry*.15),'#f3e7cf')
            a.oval(detail,(cx+rx*.27,yy+ry*.26,cx+rx*.53,yy+ry*.51),'#a8cfcc')
            a.clip(im,detail,contour)
            a.taper(im,C((x0,cy),(x0+w*.20,top-3,x0+w*.65,top-1,x1,cy-2)),'#38283b',3.7 if n==0 else 2.8,.65)
            a.taper(im,C((x0+2,cy+1),(x0+w*.24,low+3,x0+w*.69,low+3,x1-1,cy-1)),'#8c5b57',1.1,.3)
            a.taper(im,C((x0+5,top-3),(x0+w*.21,top-7,x0+w*.66,top-5,x1-2,top+4)),'#875d53',1.05,.25)
            a.taper(im,C((x0+5,cy-2),(x0-2,cy-2,x0-6,cy-4,x0-7,cy-8)),'#372938',1.5,.2)
            if n==0:a.taper(im,[(x0+9,cy-4),(x0+3,cy-11)],'#382938',1.1,.2)
        by=cy-28
        vals={'tense':(3,-6,3),'soft':(1,-5,0),'raised':(-8,-11,-5),
              'intent':(0,-6,6),'happy':(-1,-4,-1)}[brow]
        a.taper(im,C((x0-1,by+vals[0]),(x0+w*.28,by+vals[1],x0+w*.66,by+vals[1],x1+1,by+vals[2])),
                '#46323d',4.4 if n==0 else 3.1,.65)
        a.taper(im,C((x0+2,by+vals[0]+1),(x0+w*.28,by+vals[1]+1,x0+w*.66,by+vals[1]+2,x1-3,by+vals[2]+1)),
                '#6b4d4c',1.0,.25)
    # Different lip contours, not subtitles or a scaled smile mask.
    x,y=280,367
    if mouth==2:
        q=C((x-8,y-1),(x-2,y-5,x+6,y-3,x+9,y+2),
            (x+9,y+8,x+4,y+13,x-3,y+11),(x-9,y+8,x-10,y+4,x-8,y-1))
        a.g(im,q,('#5f3544','#9b5960'),'y',edge='#7b4950',w=.8)
        a.taper(im,C((x-3,y+12),(x+2,y+15,x+6,y+13,x+9,y+9)),'#e9ab8a',1,.25)
    elif mouth==5:
        q=C((x-20,y-2),(x-8,y+3,x+6,y+4,x+15,y-5),
               (x+9,y+9,x-1,y+12,x-10,y+7),(x-15,y+4,x-17,y,x-20,y-2))
        a.shape(im,q,'#6a3b48','#824b50',1)
        a.shape(im,C((x-13,y+1),(x-2,y+4,x+8,y+2,x+12,y-2),
                      (x+7,y+4,x-3,y+6,x-13,y+1)),'#e8d6c3')
        a.taper(im,C((x-9,y+10),(x-2,y+12,x+5,y+10,x+9,y+7)),'#edb18c',1.5,.35)
        a.taper(im,C((x+12,y-6),(x+15,y-7,x+17,y-9,x+17,y-12)),'#976358',1.1,.25)
    else:
        v={0:0,1:1,3:-1,4:5}[mouth]
        a.taper(im,C((x-16,y+v),(x-3,y-2+v,x+4,y+2+v,x+13,y-v*.4)),
                '#80514d',1.9,.6)
        a.taper(im,C((x-8,y+5+v),(x-2,y+7+v,x+4,y+6+v,x+9,y+4+v)),'#edb18a',1.4,.35)
    return a.finish(im)

def scarf(a,end):
    # Tail hangs independently off the brass brooch. Moving endpoint and
    # separately drawn folds keep the knot fixed and avoid affine cardboard.
    im=a.canvas()
    p=C((173,473),(149,468,126,488,124,523),(117,578,116,621,*end),
        (end[0]-23,end[1]-13,end[0]-35,end[1]-32,end[0]-23,end[1]-63),
        (end[0]+19,end[1]-111,78,535,104,497),(123,470,147,465,173,473))
    a.g(im,p,('#a9696b','#4b344c'),'x',edge='#3d2d43',w=1.8)
    a.taper(im,C((144,489),(128,529,128,585,117,613),
       (111,634,end[0]+10,end[1]-13,*end)),'#e6b08b',1.7,.45)
    a.taper(im,C((125,505),(111,557,113,592,end[0]-10,end[1]-31)),'#6d455b',1.5,.4)
    # decorative fine piping and short stitched fringe
    for i in range(5):
        x=end[0]-15+i*4;y=end[1]-5-i*.6
        a.line(im,[(x,y),(x-3,y+8)],'#bf8b72',.9)
    return a.finish(im)

def collar(a):
    im=a.canvas()
    p=C((152,452),(168,459,186,471,207,479),(231,475,244,464,260,452),
        (278,454,285,470,275,490),(260,517,229,532,198,531),
        (176,529,159,522,144,505),(131,488,130,468,152,452))
    a.g(im,p,('#cb8d7d','#6b485b'),'x',edge='#443245',w=1.8)
    a.shape(im,C((139,470),(160,484,184,502,209,503),(236,502,260,486,275,470),
      (269,489,247,513,217,520),(187,520,151,496,139,470)),'#855467')
    a.taper(im,C((151,458),(167,470,193,491,211,488),(238,480,254,469,266,460)),'#f2c6a0',2,.45)
    a.oval(im,(135,486,159,510),'#76524f','#d9b283',1.3)
    a.oval(im,(138,489,156,507),'#c09b73','#efd5a1',1)
    a.shape(im,[(147,490),(154,498),(148,506),(141,498)],'#5f7378','#967b61',.8)
    return a.finish(im)

# Hand lifts on a constant-length two-link arc. Each sleeve exposure is
# re-inked as one continuous piece of cloth, not two rotating cutouts.
POSE_KEYS=((0,244,688),(8,239,692),(14,247,675),(20,268,638),
           (26,291,597),(32,315,550),(38,330,533),(44,335,533),
           (60,335,533),(64,330,539),(72,310,567),(84,271,622),
           (96,247,676),(108,244,684),(132,247,686))
ARM_FRAMES=(0,8,14,18,20,22,24,26,28,30,32,34,36,38,40,42,44,
            62,64,68,72,76,80,84,88,92,96,104,112,120)
HAND_TIP=(336,442)
CONTACT_START=44; CONTACT_END=61
def wrist_track():
    f,x,y=POSE_KEYS[0]
    return Track({'x':x,'y':y},[key(f,x=x,y=y) for f,x,y in POSE_KEYS],FRAMES/FPS)

def arm_pose(f):
    t=wrist_track().evaluate(f/FPS);w=(t['x'],t['y'])
    d=math.dist(SHOULDER,w)
    if not abs(UPPER-LOWER)<d<UPPER+LOWER:raise ValueError('wrist outside two-link reach')
    u=unit(SHOULDER,w);along=(UPPER**2-LOWER**2+d*d)/(2*d)
    h=math.sqrt(UPPER**2-along**2)
    e=add(add(SHOULDER,u,along),norm(u),h)
    v=unit(e,w)
    return w,e,math.degrees(math.atan2(v[1],v[0]))+90

def sleeve(a,w,e):
    im=a.canvas();s=SHOULDER;u,v=unit(s,e),unit(e,w);n,m=norm(u),norm(v)
    # Width changes through the sleeve; rounded shoulder, tucked elbow,
    # narrow wristband and neutral hand overlap at the cuff registration.
    sv=add(s,u,-27)
    p1=add(sv,n,30);p2=add(add(s,u,40),n,34)
    outer=add(e,n,29);outer2=add(add(e,v,27),m,25)
    cw=add(w,m,15);cv=add(w,m,-15)
    inside2=add(add(e,v,51),m,-20);inside1=add(add(e,u,-46),n,-21)
    upper=add(add(s,u,32),n,-32);p3=add(sv,n,-23)
    p=C(p1,seg(add(p1,u,22),add(p2,u,-20),p2),
          seg(add(p2,u,52),add(outer,u,-34),outer),
          seg(add(e,n,33),add(e,m,31),outer2),
          seg(add(outer2,v,37),add(cw,v,-39),cw),
          seg(add(w,v,5),add(w,v,5),cv),
          seg(add(cv,v,-37),add(inside2,v,17),inside2),
          seg(add(inside2,v,-16),add(inside1,u,16),inside1),
          seg(add(inside1,u,-28),add(upper,u,28),upper),
          seg(add(upper,u,-30),add(p3,u,12),p3),
          seg(add(sv,u,-16),add(sv,u,-19),p1))
    a.g(im,p,('#57757c','#2c4658'),'x',edge='#203246',w=1.8)
    q=a.canvas()
    # rolling broad highlight and directional seams, registered to arm pose
    h=C(add(add(s,u,-12),n,13),
        seg(add(add(s,u,38),n,27),add(e,n,22),add(e,n,16)),
        seg(add(e,m,19),add(add(e,v,65),m,20),add(w,m,11)),
        seg(add(add(w,v,-32),m,9),add(add(e,v,57),m,3),add(add(e,v,27),m,2)),
        seg(add(e,n,4),add(add(s,u,72),n,0),add(add(s,u,26),n,9)),
        seg(add(add(s,u,1),n,7),add(add(s,u,-3),n,7),add(add(s,u,-12),n,13)))
    a.g(q,h,('#77958f','#456773'),'x',edge=None)
    for j in range(3):
        aa=add(add(e,u,-25-j*13),n,-12-j*3);bb=add(add(e,v,25+j*13),m,-13-j*2)
        a.taper(q,C(aa,seg(add(aa,u,17),add(bb,v,-10),bb)),'#243c4b',1.8-j*.4,.35)
        if j<2:a.taper(q,C(add(aa,n,4),seg(add(add(aa,u,16),n,4),add(add(bb,v,-8),m,3),add(bb,m,3))),'#8eaaa0',.8,.25)
    a.taper(q,C(add(add(s,u,1),n,22),seg(add(add(s,u,68),n,25),add(e,n,24),add(e,n,20)),
               seg(add(e,m,21),add(add(w,v,-47),m,13),add(w,m,11))),'#9fb3a7',1.3,.35)
    a.clip(im,q,p)
    # Double band and actual embroidered cuff, width follows forearm.
    cuff=[add(add(w,v,-30),m,17),cw,cv,add(add(w,v,-30),m,-17)]
    a.g(im,cuff,('#9b7970','#4f4258'),'x',edge='#343245',w=1.5)
    for k in (-25,-6):
        a.line(im,[add(add(w,v,k),m,15),add(add(w,v,k),m,-15)],'#e5bd8b',1)
    for k in (-8,0,8):
        p0=add(add(w,v,-15),m,k)
        a.line(im,[add(p0,v,-5),add(p0,m,3),add(p0,v,5),add(p0,m,-3),add(p0,v,-5)],'#e0b88c',.65)
    return a.finish(im)

def hand(a,kind):
    # Five distinct digits in an open palm and a slightly cupped recovery.
    # The neutral hand points up in the local frame. Wrist registration is
    # unchanged across the drawings.
    im=a.canvas()
    if kind=='open':
        p=C((321,542),(320,533,320,525,318,517),
           (315,507,310,498,304,490),(298,483,294,475,299,472),
           (304,468,310,475,317,482),(321,486,323,492,325,493),
           (327,477,324,462,322,454),(320,445,323,440,327,441),
           (332,442,332,450,334,457),(335,451,333,440,336,437),
           (340,434,343,438,344,445),(348,449,348,464,350,472),
           (352,464,352,452,356,452),(362,452,362,464,361,477),
           (360,480,360,485,359,488),(364,484,369,479,373,482),
           (378,487,370,498,366,504),(360,514,353,522,349,533),
           (346,541,348,542,349,543),(338,549,329,546,321,542))
    elif kind=='unfurl':
        p=C((321,542),(319,532,320,525,316,516),
           (312,506,305,499,301,492),(297,485,299,478,304,479),
           (309,479,314,485,320,491),(322,494,324,495,326,495),
           (326,479,322,467,324,459),(325,453,330,453,332,459),
           (335,465,335,471,337,473),(336,458,337,446,341,446),
           (346,445,347,456,349,467),(350,472,351,476,352,480),
           (354,472,354,459,359,460),(364,461,362,475,360,485),
           (361,488,361,490,360,491),(365,487,370,483,374,488),
           (377,494,369,503,365,509),(359,519,351,525,349,533),
           (346,541,348,542,349,543),(338,549,329,546,321,542))
    elif kind=='half':
        p=C((321,542),(318,528,319,519,314,510),
           (309,502,303,497,299,491),(296,485,298,481,302,481),
           (307,481,312,486,318,493),(321,496,324,497,326,498),
           (325,481,321,469,324,465),(328,460,331,465,333,470),
           (336,473,337,477,339,479),(338,465,339,457,344,458),
           (350,459,349,474,352,480),(355,475,357,466,361,470),
           (364,476,361,485,360,491),(364,487,370,486,373,491),
           (377,497,366,505,364,510),(359,520,351,524,349,533),
           (346,541,348,542,349,543),(338,549,329,546,321,542))
    else:raise ValueError(kind)
    a.g(im,p,('#9e6658','#dca27b'),'x',edge='#643f4a',w=1.15)
    shading=a.canvas()
    a.shape(shading,C((321,537),(320,521,326,513,320,503),(328,494,331,487,330,475),
       (337,486,332,496,340,507),(346,515,344,526,340,538),
       (332,542,327,542,321,537)),'#ab715f')
    a.g(shading,C((333,504),(340,490,351,490,358,495),(362,507,351,522,348,529),
        (340,531,333,524,333,504)),('#ddb08b','#c6896e'),'x',edge=None)
    a.clip(im,shading,p)
    # Finger separation creases, palm planes, nails and wrist folds.
    for q,c,w in [
       (C((325,494),(328,500,337,504,342,514)),'#8d5b55',1.2),
       (C((328,511),(333,512,339,514,343,518)),'#805451',1.1),
       (C((326,528),(334,526,342,528,346,530)),'#8c5b55',.8),
       (C((342,505),(348,499,351,495,352,489)),'#edb58b',1.1),
       (C((336,479),(335,488,337,494,341,499)),'#8f6056',.8)]:
        a.taper(im,q,c,w,.22)
    # The finger creases move with the distinct bent state.
    if kind=='open':
        for x,y in ((327,456),(340,451),(356,465),(368,490),(306,482)):
            a.oval(im,(x-2,y-4,x+2,y+3),'#e5ac92','#b77769',.45)
            a.line(im,[(x-2,y+7),(x+2,y+8)],'#a56b5d',.65)
    elif kind=='unfurl':
        for x,y in ((328,462),(342,454),(359,469),(370,492),(305,486)):
            a.oval(im,(x-2,y-3,x+2,y+3),'#e1a98d','#a97064',.45)
    else:
        for x,y in ((327,470),(344,465),(361,476),(370,494),(304,487)):
            a.oval(im,(x-2,y-3,x+2,y+3),'#e0a88d','#a97064',.45)
    return a.finish(im)

def lantern(a,lit):
    im=a.canvas();x,y=LAMP
    # Recessed six-sided rain lantern. Deliberate perspective and etched ribs.
    a.line(im,[(x,56),(x,y-111)],'#182e40',3.4)
    a.line(im,[(x-1,56),(x-1,y-111)],'#7e8b88',.7)
    a.oval(im,(x-8,y-118,x+8,y-97),None,'#bba17a',2)
    cap=[(x-55,y-83),(x,y-107),(x+54,y-83),(x+39,y-74),(x-41,y-74)]
    a.g(im,cap,('#b1946c','#4e5660'),'x',edge='#263c49',w=1.8)
    a.line(im,[(x-51,y-83),(x,y-103),(x+51,y-83)],'#d9bc8c',1.2)
    pane=[(x-43,y-76),(x+26,y-78),(x+41,y-57),(x+40,y+53),
          (x+20,y+72),(x-38,y+69),(x-46,y+46)]
    a.g(im,pane,('#ffe2a0','#ac694f') if lit else ('#526f78','#223848'),'x',edge='#1f3646',w=1.9)
    far=[(x+26,y-78),(x+41,y-57),(x+40,y+53),(x+20,y+72),(x+21,y-57)]
    a.g(im,far,('#c48c63','#684854') if lit else ('#415a67','#202f43'),'x',edge='#304452',w=1.1)
    inner=[(x-35,y-65),(x+17,y-66),(x+24,y+60),(x-29,y+59)]
    a.g(im,inner,('#fff1b6','#e7b379') if lit else ('#64808a','#364c5b'),'y',edge='#aca182',w=.9)
    if lit:
        # Hand-inked core behind the translucent paper, not a flat yellow square.
        a.shape(im,C((x-12,y+43),(x-24,y+23,x-7,y+6,x-10,y-20),
             (x-3,y-12,x-2,y+2,x+1,y+13),(x+7,y+5,x+10,y-5,x+8,y-18),
             (x+29,y+7,x+20,y+31,x+14,y+43),(x+5,y+55,x-8,y+51,x-12,y+43)),'#fff5c8')
    for xx in (x-39,x-7,x+22):
        a.line(im,[(xx,y-71),(xx+4,y+65)],'#3b4b50',3.8)
        a.line(im,[(xx+1,y-70),(xx+5,y+64)],'#b5a27e',.9)
    for yy in (y-52,y-1,y+48):
        a.line(im,[(x-39,yy),(x+24,yy-1),(x+39,yy-6)],'#394a50',2.6)
        a.line(im,[(x-37,yy-1),(x+23,yy-2),(x+37,yy-7)],'#c0ae84',.75)
    # Art deco floral motif cut into lower panel; repeated intentional shape.
    for s in (-1,1):
        a.taper(im,C((x-8,y+11),(x-8+s*18,y-5,x-8+s*18,y+15,x-8,y+36)),
                '#997c63' if lit else '#89958b',1.2,.3)
    base=[(x-44,y+65),(x+20,y+68),(x+43,y+53),(x+47,y+79),(x+20,y+93),(x-50,y+83)]
    a.g(im,base,('#8d896e','#304957'),'y',edge='#293b49',w=1.5)
    a.line(im,[(x-48,y+77),(x+18,y+86),(x+43,y+74)],'#c6ad84',1)
    for xx,yy in ((x-41,y-73),(x+33,y-70),(x-46,y+82),(x+27,y+87)):
        a.oval(im,(xx-2,yy-2,xx+2,yy+2),'#ead1a1','#5e574b',.7)
    a.line(im,[(x-7,y+91),(x-7,y+113)],'#7e6b5d',1.5)
    a.g(im,[(x-11,y+111),(x-3,y+111),(x+1,y+135),(x-15,y+135)],('#6d4654','#b17e6d'),'x',edge='#4e4250',w=.7)
    return a.finish(im)

MOTH_ORIGIN=(433,314); MOTH_PIN=(433,324)
def moth(a,kind):
    im=a.canvas();x,y=MOTH_ORIGIN
    # Three separately inked transparent wing states with natural asymmetric
    # wing lobes and vein patterns; center/body and lower pin are unchanged.
    wide={'wide':24,'mid':15,'folded':5}[kind]
    for s in (-1,1):
        p=C((x+s*2,y-3),(x+s*wide*.55,y-18,x+s*wide,y-22,x+s*wide,y-7),
            (x+s*wide,y+1,x+s*wide*.78,y+5,x+s*wide*.46,y+5),
            (x+s*wide*.81,y+13,x+s*wide*.49,y+17,x+s*3,y+7),
            (x+s*1,y+3,x+s*1,y,x+s*2,y-3))
        a.g(im,p,('#ffefb0','#cb8260'),'x',edge='#6d5b52',w=.85)
        a.taper(im,C((x+s*3,y),(x+s*wide*.44,y-7,x+s*wide*.7,y-14,x+s*wide*.86,y-14)),
                '#fff0be',1.2,.22)
        a.taper(im,C((x+s*4,y+3),(x+s*wide*.25,y+5,x+s*wide*.6,y+10,x+s*wide*.45,y+12)),
                '#9f6f60',.85,.22)
        a.oval(im,(x+s*wide*.64-1.8,y-8,x+s*wide*.64+1.8,y-4),'#8d6656')
    a.oval(im,(x-2.6,y-8,x+2.6,y+11),'#9b6a52','#564b49',.85)
    a.oval(im,(x-1.5,y-7,x+1.2,y+3),'#f2bc7d')
    for s in (-1,1):
        a.taper(im,C((x+s,y-7),(x+s*4,y-13,x+s*8,y-13,x+s*8,y-15)),'#f0dfac',.95,.2)
    return a.finish(im)

def clipped_warm(face):
    # A directional warm reflection clipped to hand-inked face source alpha.
    im=halo((312,294),187,235,'#ffd09c',127)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),face.getchannel('A')))
    return im

def hair_warm(back,front,face):
    a=halo((318,285),125,230,'#ffc995',80)
    support=ImageChops.lighter(ImageChops.subtract(back.getchannel('A'),face.getchannel('A')),front.getchannel('A'))
    # Back hair runs behind the coat. This near-head highlight ends
    # above collar level so it cannot leave a ghost on top of the coat.
    mask=Image.new('L',SIZE)
    ImageDraw.Draw(mask).rectangle((0,0,SIZE[0],874),fill=255)
    support=ImageChops.multiply(support,mask.filter(ImageFilter.GaussianBlur(7)))
    a.putalpha(ImageChops.multiply(a.getchannel('A'),support))
    return a

def body_warm(im):
    o=halo((328,522),225,270,'#ffc68a',92)
    o.putalpha(ImageChops.multiply(o.getchannel('A'),im.getchannel('A')));return o

# Several rain layers painted at different focus and opacity; isolated depth
# so droplets behind the character cannot cut through its facial drawing.
def rain(a,near=False):
    im=a.canvas();rng=random.Random(286 if near else 2864)
    for i in range(42 if near else 110):
        x=rng.uniform(-70,610);y=rng.uniform(-200,1140)
        length=rng.uniform(16,36) if near else rng.uniform(6,20)
        a.taper(im,[(x,y),(x-3.5-length*.12,y+length)],
                (160,190,203,rng.randint(36,84)) if near else (134,180,196,rng.randint(35,94)),
                rng.uniform(.65,1.15) if near else rng.uniform(.35,.75),.1)
    z=a.finish(im)
    return z.filter(ImageFilter.GaussianBlur(.7 if near else .3))

# Stable shared crops for cels: art is drawn at full native dimensions then
# cropped, never enlarged from a low-res source.
CROPS={
    'head':(160,300,665,885),
    'hair-back':(96,136,740,1190),
    'fringe':(116,146,685,655),
    'lock':(70,390,240,800),
    'face-ink':(260,455,635,805),
    'earring':(200,650,265,800),
    'scarf':(0,916,370,1420),
    'sleeve':(106,920,770,1500),
    'hand':(580,860,766,1110),
    'moth':(804,570,928,684),
}
def save(out,name,im,region=None):
    # Guard exact crops against losing nonzero source alpha.
    if region:
        bx=im.getbbox()
        if bx and not (region[0]<=bx[0] and region[1]<=bx[1] and region[2]>=bx[2] and region[3]>=bx[3]):
            raise ValueError(f'{name} asset exceeds crop {region}: {bx}')
        im=im.crop(region)
    im.save(out/f'{name}.png')

EXPRESSIONS=((0,'down'),(11,'lookup'),(18,'discover'),(28,'focus'),
             (36,'half'),(38,'closed'),(40,'half'),(42,'focus'),
             (50,'relief'),(62,'lookup'),(72,'surprise'),(84,'relief'),
             (92,'smile'),(108,'smile-half'),(110,'smile-closed'),
             (112,'smile-half'),(114,'smile'))
LOCK_KEYS=((0,73,381),(12,62,384),(19,48,368),(28,62,384),(36,73,381),
           (54,62,384),(66,48,368),(76,62,384),(88,73,381),(106,62,384),(120,73,381),(132,73,381))
SCARF_KEYS=((0,92,679),(15,70,668),(24,46,644),(40,70,668),(52,92,679),
            (68,70,668),(78,46,644),(94,70,668),(106,92,679),(132,92,679))
SECONDARY_FRAMES=tuple(range(0,129,4))
def endpoint(keys,f):
    ff,x,y=keys[0]
    t=Track({'x':x,'y':y},[key(i,x=u,y=v) for i,u,v in keys],FRAMES/FPS).evaluate(f/FPS)
    return (t['x'],t['y'])
LIGHT=((0,.65),(4,.18),(7,.50),(10,.03),(70,.03),(79,.20),(84,1),(95,.84),(107,.96),(132,1))

def layer(name,z,asset=None,region=None,parent=None,keys=None,pivot=None,transform=None,cels=None):
    d={'id':name,'z':z}
    if asset:d['asset']=asset+'.png'
    if cels:d['cels']=[{'t':f/FPS,'asset':v+'.png'} for f,v in cels]
    if parent:d['parent']=parent
    if pivot:d['pivot']=pivot
    if transform is not None:d['transform']=dict(transform)
    if region:
        d.setdefault('transform',{}).update(x=region[0],y=region[1])
    if keys:d['keyframes']=keys
    return d

def arm_keys():
    r=[]
    for f in ARM_FRAMES:
        w,_,rot=arm_pose(f)
        r.append({'t':f/FPS,'ease':'hold','x':w[0]*2,'y':w[1]*2,'rotation':rot})
    return r

def hand_tip_at(f):
    w,e,rot=arm_pose(max(i for i in ARM_FRAMES if i<=f))
    a=math.radians(rot);vx=HAND_TIP[0]-WRIST[0];vy=HAND_TIP[1]-WRIST[1]
    return (w[0]+vx*math.cos(a)-vy*math.sin(a),w[1]+vx*math.sin(a)+vy*math.cos(a))

def scene_doc():
    # Align the moth lower body pin to the actual transformed middle finger.
    tip=hand_tip_at(CONTACT_START)
    moth_keys=[(0,512,665,0,.0),(11,493,655,-15,.85),(17,473,616,-20,1),
        (25,439,582,14,1),(32,430,516,-10,1),(38,tip[0]+22,tip[1]-8,-6,1),
        (44,*tip,0,1),(61,*tip,0,1),(65,tip[0]+14,tip[1]-29,17,1),
        (72,460,370,-15,1),(78,449,332,7,1),(82,*LAMP,0,1),
        (90,435,303,0,0),(FRAMES,435,303,0,0)]
    flaps=[]
    for f in range(0,91,2):
        state=('wide','mid','folded','mid')[(f//2)%4]
        if CONTACT_START<=f<=CONTACT_END:state={44:'wide',46:'mid',48:'folded',50:'mid',52:'folded',54:'wide',56:'mid',58:'folded',60:'folded'}[f]
        flaps.append((f,'moth-'+state))
    light=[key(f,opacity=v) for f,v in LIGHT]
    headbase=native(NECK);first=arm_pose(0)
    return {'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS,
             'duration':FRAMES/FPS,'background':'#202d42'},'layers':[
       layer('backdrop',-20,'background'),
       layer('far-rain',-19,'rain-far',keys=[key(0,x=0,y=-90),key(44,x=-9,y=0),key(88,x=-18,y=90),key(132,x=-27,y=180)]),
       layer('lantern-halo',-18,'lamp-halo',keys=light),
       layer('hanging-lantern',-17,'lamp-dark'),
       layer('lit-lantern',-16,'lamp-lit',keys=light),
       layer('reflected-light',-15,'floor-glow',keys=light),
       layer('head-control',-9,pivot=headbase,transform={'x':headbase[0],'y':headbase[1]+5,'rotation':5},
          keys=[key(0,x=headbase[0],y=headbase[1]+5,rotation=5),
                key(10,x=headbase[0],y=headbase[1]+6,rotation=7),
                key(19,x=headbase[0]+4,y=headbase[1]-5,rotation=4.5),
                key(28,x=headbase[0]+6,y=headbase[1]-8,rotation=6.1),
                key(44,x=headbase[0]+9,y=headbase[1]+2,rotation=3.2),
                key(60,x=headbase[0]+9,y=headbase[1]+4,rotation=1),
                key(73,x=headbase[0]+4,y=headbase[1]-8,rotation=-5.6),
                key(86,x=headbase[0],y=headbase[1]-4,rotation=-2.8),
                key(99,x=headbase[0]+2,y=headbase[1]+2,rotation=1.7),
                key(110,x=headbase[0]+4,y=headbase[1]+5,rotation=2.6),
                key(132,x=headbase[0]+1,y=headbase[1]+1,rotation=1.2)]),
       layer('back-hair',-8,'hair-back',CROPS['hair-back'],parent='head-control'),
       layer('scarf-tail',2,region=CROPS['scarf'],cels=[(f,f'scarf-{f:03}') for f in SECONDARY_FRAMES]),
       layer('coat',0,'coat'),
       layer('coat-warm',1,'coat-warm',keys=light),
       layer('neck',2,'neck'),
       layer('face-base',3,'face-base',CROPS['head'],parent='head-control'),
       layer('face-warm',4,'face-warm',CROPS['head'],parent='head-control',keys=light),
       layer('face-ink',5,region=CROPS['face-ink'],parent='head-control',
             cels=[(f,'face-'+v) for f,v in EXPRESSIONS]),
       layer('fringe',6,'fringe',CROPS['fringe'],parent='head-control'),
       layer('warm-hair-edge',7,'hair-warm',CROPS['hair-back'],parent='head-control',keys=light),
       layer('side-lock',7,region=CROPS['lock'],parent='head-control',cels=[(f,f'lock-{f:03}') for f in SECONDARY_FRAMES]),
       layer('earring-control',8,parent='head-control',pivot=native((116,334)),
             transform={'x':232,'y':668},
             keys=[key(0,rotation=0),key(18,rotation=-11),key(26,rotation=8),
                   key(44,rotation=-5),key(58,rotation=3),key(74,rotation=-10),
                   key(84,rotation=6),key(100,rotation=-3),key(FRAMES,rotation=0)]),
       layer('earring',9,'earring',CROPS['earring'],parent='earring-control'),
       layer('collar',10,'collar'),
       layer('sleeve',11,region=CROPS['sleeve'],cels=[(f,f'sleeve-{f:03}') for f in ARM_FRAMES]),
       layer('hand-control',12,pivot=native(WRIST),
             transform={'x':first[0][0]*2,'y':first[0][1]*2,'rotation':first[2]},keys=arm_keys()),
       layer('hand',13,region=CROPS['hand'],parent='hand-control',
             cels=[(0,'hand-half'),(18,'hand-unfurl'),(24,'hand-open'),(64,'hand-unfurl'),(70,'hand-half')]),
       layer('moth-control',14,pivot=native(MOTH_PIN),
             transform={'x':1004,'y':332,'opacity':0},
             keys=[key(f,x=x*2,y=y*2,rotation=r,opacity=o) for f,x,y,r,o in moth_keys]),
       layer('moth-aura',15,'moth-halo',parent='moth-control'),
       layer('moth',16,region=CROPS['moth'],parent='moth-control',cels=flaps),
       layer('near-rain',17,'rain-near',keys=[key(0,x=0,y=-75,opacity=.40),key(132,x=-31,y=180,opacity=.40)]),
    ],'camera':{'keyframes':[key(0,scale=1,x=0,y=0),key(25,scale=1.014,x=-4,y=4),
                     key(61,scale=1.037,x=-12,y=16),key(84,scale=1.039,x=-10,y=22),
                     key(FRAMES,scale=1.075,x=6,y=37)]}}

def checks(s):
    report={'native_frames':s.frames,'crop_asset_pixels':s.total_pixels,'arm_cels':len(ARM_FRAMES),
            'facial_expression_cels':len(EXPRS),'secondary_cels_each':len(SECONDARY_FRAMES),'eye_and_mouth_beats':len(EXPRESSIONS),'contact_frames':[],'bone_length_error':0}
    for f in range(FRAMES):
        exposure=max(i for i in ARM_FRAMES if i<=f);w,e,rot=arm_pose(exposure)
        report['bone_length_error']=max(report['bone_length_error'],
                 abs(math.dist(SHOULDER,e)-UPPER),abs(math.dist(e,w)-LOWER))
        m=s.world_matrices(f/FPS)[0]
        wrist=point(m['hand-control'],*native(WRIST))
        if math.dist(wrist,native(w))>1e-6:raise ValueError('wrist registration mismatch')
        if CONTACT_START<=f<=CONTACT_END:
            fingertip=point(m['hand-control'],*native(HAND_TIP))
            moth=point(m['moth-control'],*native(MOTH_PIN))
            if math.dist(fingertip,moth)>1e-6:raise ValueError('moth lost fingertip contact')
            report['contact_frames'].append({'frame':f,'pin':fingertip,'error':math.dist(fingertip,moth)})
    # Native projected source pin alpha at actual contact frames.
    report['projected_contact_alpha']=[]
    for f in range(CONTACT_START,CONTACT_END+1):
        m=s.world_matrices(f/FPS)[0];camera=s.camera.evaluate(f/FPS)
        camera['x']+=540;camera['y']+=960;cam=matrix(camera,(540,960))
        x,y=point(multiply(cam,m['hand-control']),*native(HAND_TIP))
        a=s.frame(f,layer_ids={'hand'},transparent=True).getchannel('A')
        b=s.frame(f,layer_ids={'moth'},transparent=True).getchannel('A')
        # Coordinates denote authored interior lower body / fingertip:
        # exact same projected pin, anti-alias coverage may differ.
        v=(a.getpixel((round(x),round(y))),b.getpixel((round(x),round(y))))
        if min(v)<110:raise ValueError(f'projected contact pin transparent: {v}')
        report['projected_contact_alpha'].append({'frame':f,'alpha':v})
    report['cuff_and_wrist_alpha']=[]
    sleeve_layer=s.ids['sleeve']
    hand_layer=s.ids['hand']
    # All cuff exposure pins and shoulder pivots sampled from native source
    # PNGs (no mathematical registration claim without actual ink).
    for f in ARM_FRAMES:
        w,e,_=arm_pose(f);v=unit(e,w)
        def source_pixel(layer,region,world,f):
            idx=max(i for i,t in enumerate(layer['times']) if t<=f/FPS)
            im=layer['cels'][idx][1]
            x,y=native(world)
            return im.getpixel((round(x-region[0]),round(y-region[1])))[3]
        cuff=source_pixel(sleeve_layer,CROPS['sleeve'],add(w,v,-7),f)
        shoulder=source_pixel(sleeve_layer,CROPS['sleeve'],SHOULDER,f)
        wrist=source_pixel(hand_layer,CROPS['hand'],WRIST,f)
        if min(cuff,shoulder,wrist)<210:raise ValueError('missing source attachment ink')
        report['cuff_and_wrist_alpha'].append({'frame':f,'alpha':(cuff,shoulder,wrist)})
    report['sample_sha256']={str(f):sha(s.frame(f).tobytes()) for f in (0,10,20,44,61,84,92,131)}
    if len(set(report['sample_sha256'].values()))!=8:raise ValueError('distinct beats missing')
    return report

def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.rainlight-') as td:
        out=Path(td)/'rainlight';out.mkdir();a=Art(ss)
        save(out,'background',background(a));save(out,'coat',coat(a));save(out,'neck',neck(a))
        with Image.open(out/'coat.png') as z:save(out,'coat-warm',body_warm(z.convert('RGBA')))
        face=face_base(a)
        save(out,'face-base',face,CROPS['head'])
        save(out,'face-warm',clipped_warm(face),CROPS['head'])
        back,front=back_hair(a),fringe(a)
        save(out,'hair-back',back,CROPS['hair-back'])
        save(out,'fringe',front,CROPS['fringe'])
        save(out,'hair-warm',hair_warm(back,front,face),CROPS['hair-back'])
        save(out,'earring',earring(a),CROPS['earring'])
        save(out,'collar',collar(a))
        for e in EXPRS:save(out,'face-'+e,expression(a,e),CROPS['face-ink'])
        for f in SECONDARY_FRAMES:
            save(out,f'lock-{f:03}',loose_lock(a,endpoint(LOCK_KEYS,f)),CROPS['lock'])
            save(out,f'scarf-{f:03}',scarf(a,endpoint(SCARF_KEYS,f)),CROPS['scarf'])
        for f in ARM_FRAMES:
            w,e,_=arm_pose(f);save(out,f'sleeve-{f:03}',sleeve(a,w,e),CROPS['sleeve'])
        for v in ('open','unfurl','half'):save(out,'hand-'+v,hand(a,v),CROPS['hand'])
        for v in ('wide','mid','folded'):save(out,'moth-'+v,moth(a,v),CROPS['moth'])
        save(out,'moth-halo',halo(MOTH_ORIGIN,45,45,'#ffe7a6',102))
        save(out,'lamp-dark',lantern(a,False));save(out,'lamp-lit',lantern(a,True))
        save(out,'lamp-halo',halo(LAMP,235,255,'#ffc487',138))
        save(out,'floor-glow',halo((429,665),110,135,'#f1b97b',75))
        save(out,'rain-far',rain(a));save(out,'rain-near',rain(a,True))
        write(out/'scene.json',scene_doc())
        write(out/'project.json',{'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},
                   'shots':[{'id':'rainlight','scene':'scene.json','start':0,'end':FRAMES}]})
        s=Scene(out/'scene.json');report=checks(s)
        write(out/'rainlight-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'

def sheet(video,out,all_frames=False):
    out=_target(out,folder=True)
    frames=range(FRAMES) if all_frames else SAMPLE
    frames=list(frames)
    width,height,cols=(135,240,8) if all_frames else (216,384,5)
    cell_h=height+22;grid=Image.new('RGB',(width*cols,cell_h*math.ceil(len(frames)/cols)),'#1d2836')
    draw=ImageDraw.Draw(grid);count=SIZE[0]*SIZE[1]*3;full=hashlib.sha256();hashes=[]
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
                        '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    n=0
    try:
        while True:
            data=p.stdout.read(count)
            if not data:break
            if len(data)!=count or n>=FRAMES:raise ValueError('incorrect decoded sequence')
            full.update(data);hashes.append(sha(data))
            if n in frames:
                i=frames.index(n);x=i%cols*width;y=i//cols*cell_h
                grid.paste(Image.frombytes('RGB',SIZE,data).resize((width,height),Image.Resampling.LANCZOS),(x,y))
                draw.text((x+7,y+height+3),f'Frame {n:03}',fill='white')
            n+=1
        p.stdout.close()
        if p.wait(timeout=30) or n!=FRAMES:raise ValueError('native video incomplete')
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.rainlight-sheet-') as td:
        path=Path(td)/'sheet.png';grid.save(path);_rename_noreplace(path,out)
    return {'decoded_frames':n,'distinct_frames':len(set(hashes)),
            'rgb24_sha256':full.hexdigest(),'sheet_sha256':sha(out.read_bytes())}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('build');b.add_argument('out');b.add_argument('--ss',type=int,default=2)
    s=sub.add_parser('sheet');s.add_argument('video');s.add_argument('out');s.add_argument('--all',action='store_true')
    a=p.parse_args(argv)
    if a.cmd=='build':print(build(a.out,a.ss))
    else:print(json.dumps(sheet(a.video,a.out,a.all),indent=2))
if __name__=='__main__':main()
