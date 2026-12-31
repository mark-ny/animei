"""Original native silent courier reaction after leaving the capsule on its plinth."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageChops, ImageFilter
from anime_engine.core import Scene
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.registered_pose_batch import export as export_pose_batch
from examples import courier_dialogue_portrait as prior, courier_turn_portrait as turn
from examples import courier_identity_reink as identity, courier_observatory_stage as stage_art
from examples.lockbox_insert_demo import Drawing
from examples.registration_portrait_demo import curve as C

W,H=1080,1920
SIZE=(W,H)
PIVOT=prior.PIVOTS['head']
TORSO=prior.PIVOTS['torso']
FPS=24
FRAMES=96
CROPS={'eyes':(335,550,750,735),'brows':(335,485,750,645),'mouth':(450,755,715,900)}
INK='#27323e'
ANGLES=('front','near','quarter','lower')
# Explicit authored expression bank; head and facial geometry change as a
# linked bank rather than mixing eye/brow/mouth drawings across angles.
STATES={
    'front-check':('front','check','concern','pressed'),
    'near-check':('near','check','concern','pressed'),
    'quarter-check':('quarter','check','concern','pressed'),
    'lower-check':('lower','check','concern','pressed'),
    'lower-half':('lower','half','concern','pressed'),
    'lower-blink':('lower','closed','soft','exhale'),
    'lower-soft-half':('lower','half-soft','soft','relief'),
    'lower-relief':('lower','soft','soft','relief'),
    'quarter-rise':('quarter','rise','lift','relief'),
    'near-rise':('near','rise','lift','relief'),
    'front-relief':('front','settle','soft','relief'),
    'front-half':('front','half-settle','soft','relief'),
    'front-blink':('front','closed','soft','relief'),
}
SCHEDULE=((0,'front-check'),(12,'near-check'),(18,'quarter-check'),(23,'lower-check'),(37,'lower-half'),
          (39,'lower-blink'),(41,'lower-soft-half'),(44,'lower-relief'),
          (57,'quarter-rise'),(61,'near-rise'),(74,'front-relief'),(87,'front-half'),(89,'front-blink'),
          (92,'front-relief'))
REVIEW=(0,12,18,23,37,39,41,44,57,61,74,89,95)


def sha(b):return hashlib.sha256(b).hexdigest()
def fsha(p):return sha(Path(p).read_bytes())


class Art:
    def __init__(self,ss):self.d=Drawing(ss=ss)
    def canvas(self):return self.d.canvas()
    def shape(self,im,p,c,e=None,w=1):self.d.shape(im,p,c,e,w)
    def line(self,im,p,c,w=1):self.d.line(im,p,c,w)
    def oval(self,im,b,c,e=None,w=1):self.d.oval(im,b,c,e,w)
    def grad(self,im,p,c,axis='x',edge=None,w=1):
        self.d.grad(im,p,c,axis)
        if edge:self.line(im,p+[p[0]],edge,w)
    def taper(self,im,p,c,a=4,b=1):
        for i,(v,u) in enumerate(zip(p,p[1:])):
            self.line(im,[v,u],c,a+(b-a)*i/max(1,len(p)-2))
    def clip(self,im,paint,path):
        mask=self.canvas();self.shape(mask,path,'white')
        paint.putalpha(ImageChops.multiply(paint.getchannel('A'),mask.getchannel('A')))
        im.alpha_composite(paint)
    def finish(self,im):return self.d.ink.finish(im)


def lower_geometry():
    """New lowered 3/4 drawing: same swept hair, stud and common neck."""
    skin=C((405,392),(449,334,520,325,585,348),(642,370,675,431,688,501),
      (695,549,693,595,700,641),(706,668,714,695,728,720),
      (736,734,721,747,708,747),(706,768,703,792,691,814),
      (674,852,645,882,610,901),(589,914,570,921,550,918),
      (509,913,461,884,422,845),(387,808,370,756,359,695),
      (348,629,351,532,365,473),(377,428,387,407,405,392))
    hair=C((358,633),(330,578,316,499,328,423),(333,310,390,228,478,204),
      (527,183,582,189,630,211),(692,234,731,287,728,351),
      (739,396,720,451,701,494),(681,474,648,451,614,435),
      (586,424,556,413,539,393),(513,432,476,468,433,488),
      (410,521,398,556,388,575),(379,599,375,621,358,633))
    return {'skin':skin,'hair':hair,'ear':(342,634,401,741),'stud':(360,711),
            'nose':(726,736),'jaw':(550,918),'mouth':(614,810),
            'eyes':((401,622,538,658),(610,630,681,663))}


def lower_head(a):
    g=lower_geometry();im=a.canvas()
    # Common exact original neck and scarf register [540,950].
    neck=C((477,845),(492,873,490,920,474,963),(516,994,571,995,617,962),
      (598,920,598,873,617,848),(566,831,522,831,477,845))
    a.grad(im,neck,('#a97260','#dda881'),'x',INK,5)
    a.shape(im,C((490,878),(525,907,563,916,601,887),(594,918,600,943,609,959),
       (570,981,521,973,481,952),(489,928,491,904,490,878)),'#a66f5c')
    a.shape(im,C((350,445),(330,530,341,664,367,756),(392,824,428,866,476,881),
       (454,833,438,792,425,744),(397,626,385,509,350,445)),'#263c47',INK,5)
    x0,y0,x1,y1=g['ear']
    ear=C((x0+10,y0+7),(x0-11,y0-8,x0-13,y0+33,x0+3,y0+65),
        (x0+15,y1,x1-6,y1+6,x1,y1-21),(x1+13,y0+35,x1-3,y0+7,x0+10,y0+7))
    a.grad(im,ear,('#b57a67','#dea585'),'x',INK,4)
    a.taper(im,C((x0+10,y0+24),(x0+1,y0+44,x0+17,y0+64,x0+28,y0+73)),'#98675d',3,1)
    a.line(im,C((x0+16,y0+39),(x0+28,y0+30,x0+36,y0+48,x0+29,y0+53)),'#e5b08a',2)
    skin=g['skin'];a.grad(im,skin,('#c68c6e','#eeb88e'),'x',INK,5)
    paint=a.canvas()
    # Independently authored foreshortened temple, cheek/jaw and
    # lower-turned nose planes. Subtle cool reflected ambience at temple.
    a.shape(paint,C((393,431),(373,486,374,569,390,625),(405,663,419,683,438,701),
       (439,755,463,803,493,844),(518,872,536,900,550,917),
       (509,912,461,883,422,845),(387,808,370,756,359,695),
       (348,629,351,532,365,473),(375,454,384,438,393,431)),'#be8a76')
    a.shape(paint,C((691,502),(700,560,696,607,700,643),(707,673,716,700,728,721),
       (734,734,719,743,708,746),(706,768,703,792,691,814),
       (676,849,650,878,626,891),(644,857,659,828,664,791),
       (672,750,671,706,679,666),(686,609,690,550,691,502)),'#d59c79')
    a.shape(paint,C((686,626),(691,657,704,696,724,727),(730,737,718,743,708,746),
       (694,749,679,742,673,734),(667,719,676,684,686,626)),'#d4a27e')
    a.taper(paint,C((688,645),(693,676,707,713,728,727),(732,737,718,743,708,742)),'#986655',3.3,.8)
    a.taper(paint,C((708,741),(697,735,687,741,684,747)),'#805650',2.6,.7)
    a.taper(paint,C((695,812),(687,847,654,880,618,898),(596,911,574,916,558,916)),'#f1c89a',2.8,.7)
    a.taper(paint,C((430,705),(454,693,485,697,505,709)),'#e5ad86',2.6,.65)
    a.taper(paint,C((641,708),(659,702,675,705,685,712)),'#e9b78a',2.2,.6)
    for x,y in [(445,716),(459,720),(473,716),(490,719),(649,717),(663,718)]:
        a.oval(paint,(x-1.5,y-1.3,x+1.5,y+1.3),'#a97160')
    for x,y in [(526,882),(540,889),(554,891),(568,889),(581,885),(596,881)]:
        a.taper(paint,[(x,y),(x+1,y+3)],'#a67865',1.6,.55)
    a.clip(im,paint,skin)
    hair=g['hair'];a.grad(im,hair,('#1a2c38','#40555d'),'x',INK,6)
    a.shape(im,C((340,417),(350,330,404,264,477,231),(443,264,420,305,406,347),
       (382,374,356,405,340,417)),'#456571')
    a.shape(im,C((466,229),(529,200,598,214,655,242),(681,257,704,284,717,310),
       (677,282,645,268,610,258),(565,244,521,233,466,229)),'#597779')
    for path,col,w in [
      (C((348,444),(367,354,413,283,480,233)),'#8da5a2',4),
      (C((367,421),(396,347,442,290,502,251)),'#64878a',3),
      (C((408,388),(439,323,479,284,528,261)),'#405f6a',3.6),
      (C((514,222),(580,221,646,250,683,287)),'#9baaa0',4.4),
      (C((553,243),(611,255,669,285,703,329)),'#6c8a8b',3),
      (C((607,278),(658,309,688,351,704,390)),'#52747c',3.3)]:
        a.taper(im,path,col,w,.7)
    a.shape(im,C((398,352),(418,294,454,255,504,225),(475,270,455,316,453,368),
       (436,368,416,361,398,352)),'#2a4552')
    a.shape(im,C((359,532),(381,530,400,539,401,569),(395,602,395,625,397,651),
       (381,638,373,621,370,596),(360,568,358,550,359,532)),'#263d49')
    ex,ey=g['stud'];a.oval(im,(ex-5,ey-5,ex+5,ey+5),'#d2ad70','#725c4a',2)
    return im


def sockets(angle):
    if angle=='front':return prior.sockets('front')
    if angle=='near':return turn.geometry('turn-2')['eyes']
    if angle=='quarter':return turn.geometry('turn-1')['eyes']
    return lower_geometry()['eyes']


def mouth_center(angle):
    return {'front':(540,798),'near':(570,798),'quarter':(615,798),'lower':(614,810)}[angle]


def head_art(a,angle):
    if angle=='lower':return lower_head(a)
    with patch.object(prior,'D',a.d),patch.object(turn,'D',a.d):
        return prior.head('front') if angle=='front' else turn.head('turn-2' if angle=='near' else 'turn-1')


def eyes(a,angle,kind):
    """New artist eye path bank: actual downward and lifted catchlights."""
    im=a.canvas()
    for i,(x0,y0,x1,y1) in enumerate(sockets(angle)):
        w=x1-x0;cy=(y0+y1)/2
        asym=2 if i==1 and angle!='front' else 0
        if kind=='closed':
            a.taper(im,C((x0,cy+1),(x0+w*.27,cy+10+asym,x0+w*.67,cy+12,x1,cy-1)),'#493d40',5,1.3)
            a.taper(im,C((x0+7,cy+12),(x0+w*.28,cy+20,x0+w*.65,cy+18,x1-4,cy+8)),'#b17d6a',2.2,.6)
            continue
        top={'check':y0+6,'half':y0+15,'half-soft':y0+14,'half-settle':y0+14,'soft':y0+7,'rise':y0-3,'settle':y0+1}[kind]
        low={'check':y1+4,'half':y1+2,'half-soft':y1+2,'half-settle':y1+2,'soft':y1+2,'rise':y1,'settle':y1}[kind]
        # Restrained adult tapered almond with asymmetric outer corner.
        outline=C((x0,cy),(x0+w*.24,top+2,x0+w*.69,top-1,x1,cy-2+asym),
             (x0+w*.72,low-1,x0+w*.29,low+1,x0,cy))
        a.shape(im,outline,'#ebdccb')
        pupil=a.canvas()
        ratio={'check':.72,'half':.68,'half-soft':.65,'half-settle':.57,'soft':.65,'rise':.64,'settle':.57}[kind]
        if i==1 and angle=='lower':ratio-=.05
        cx=x0+w*ratio;pc=cy+{'check':8,'half':6,'half-soft':5,'half-settle':-2,'soft':4,'rise':-6,'settle':-2}[kind]
        rx=min(18,w*.16);ry=17 if i==0 or angle=='front' else 14
        a.oval(pupil,(cx-rx,pc-ry,cx+rx,pc+ry),'#4a7470','#293e4a',2)
        a.oval(pupil,(cx-rx*.58,pc-ry*.78,cx+rx*.58,pc+ry*.78),'#20333d')
        # Separate subtle iris fibers and offscreen soft aperture reflection.
        for n in range(7):
            t=.4+math.pi*.66*n/6
            a.line(pupil,[(cx+rx*.65*math.cos(t),pc+ry*.68*math.sin(t)),
                          (cx+rx*.92*math.cos(t),pc+ry*.94*math.sin(t))],'#90a99a',.8)
        a.oval(pupil,(cx-rx*.64,pc-ry*.64,cx-rx*.20,pc-ry*.24),'#f7f0d9')
        a.oval(pupil,(cx+rx*.24,pc+ry*.25,cx+rx*.40,pc+ry*.45),'#b6c5ae')
        a.clip(im,pupil,outline)
        a.taper(im,C((x0,cy),(x0+w*.24,top+2,x0+w*.69,top-1,x1,cy-2+asym)),'#29343a',5.3,1.7)
        a.taper(im,C((x0+2,cy+1),(x0+w*.25,low,x0+w*.73,low-1,x1-2,cy-1)),'#996a60',2.2,.65)
        a.taper(im,C((x0+8,cy+13),(x0+w*.30,cy+19,x0+w*.65,cy+17,x1-7,cy+10)),'#b17b6a',1.9,.45)
        a.taper(im,C((x0+10,top+3),(x0+w*.31,top-9,x0+w*.68,top-11,x1-9,top+1)),'#96665c',2.3,.55)
    return im


def brows(a,angle,kind):
    im=a.canvas()
    for i,(x0,y0,x1,y1) in enumerate(sockets(angle)):
        w=x1-x0;by=y0-40
        # Near/far brows relax separately, not identical keyframe translation.
        lift={'concern':-4,'soft':2,'lift':-9}[kind]+(2 if i==1 and kind=='soft' else 0)
        inner={'concern':-8,'soft':1,'lift':-3}[kind]
        yl=by+lift+(inner if i==1 else 0);yr=by+lift+(inner if i==0 else 0)
        top=C((x0+3,yl),(x0+w*.25,by+lift-12,x0+w*.65,by+lift-11,x1-2,yr))
        bottom=C((x1-2,yr),(x0+w*.66,by+lift-1,x0+w*.27,by+lift+2,x0+3,yl+5))
        a.shape(im,top+bottom,'#403b3d')
        a.taper(im,C((x0+9,yl),(x0+w*.23,by+lift-8,x0+w*.63,by+lift-7,x1-5,yr)),'#68524a',2.2,.5)
        for f in (.18,.37,.54):
            x=x0+w*f;a.line(im,[(x,by+lift-2),(x+4,by+lift-6)],'#594941',1)
    return im


def mouth(a,angle,kind):
    im=a.canvas();cx,cy=mouth_center(angle)
    q=.9 if angle=='lower' else .96
    def C0(start,*rows):
        return C((cx+start[0]*q,cy+start[1]),*(tuple(cx+v*q if i%2==0 else cy+v for i,v in enumerate(r)) for r in rows))
    # A deliberate restrained change: pressed asymmetric line to soft
    # exhale and slightly lifted lip corners. This is silent, not speech.
    if kind=='pressed':
        line=C0((-35,0),(-21,-3,-10,1,1,0),(14,-1,25,0,35,-3))
        a.taper(im,line,'#825651',3.6,.95)
        a.taper(im,C0((-17,11),(-6,12,6,13,17,10)),'#e1ac88',2,.5)
    elif kind=='exhale':
        outline=C0((-27,-1),(-12,-5,12,-4,27,-1),(15,7,-14,9,-27,-1))
        a.shape(im,outline,'#84565b','#9e6b60',1.45)
        a.taper(im,C0((-16,10),(-6,12,7,12,17,9)),'#e4b18a',2,.55)
    else:
        line=C0((-37,-5),(-22,4,-8,6,1,5),(15,3,25,-3,37,-8))
        a.taper(im,line,'#875652',3.5,.9)
        a.taper(im,C0((-17,15),(-6,17,7,16,19,11)),'#edba91',2.1,.55)
        a.taper(im,C0((35,-7),(39,-9,42,-11,43,-13)),'#aa785f',1.7,.4)
    return im


def stage_background(a,out,ss):
    root=out/'stage-source';root.mkdir()
    stage_art.far_art(root,ss);report=stage_art.arch_art(root,ss)
    wide=Image.open(root/'stage-atmosphere.png').convert('RGBA')
    arch=Image.open(root/'arch-lit'/'merged.png').convert('RGBA');wide.alpha_composite(arch)
    # Same explicit original medium→wide relationship from identity
    # correction. Only distant environment is reframed/softened.
    s=identity.SCALE;ox,oy=identity.OFFSET
    close=wide.transform(SIZE,Image.Transform.AFFINE,(s,0,ox,0,s,oy),Image.Resampling.BICUBIC)
    close=close.filter(ImageFilter.GaussianBlur(6))
    close.save(out/'reaction-background.png')
    return report


def relaxed_body(a,out):
    with patch.object(prior,'D',a.d):
        body=prior.torso()
    # Neutral original coat upper sleeve silhouettes. Arm ends remain
    # below the close frame, no held capsule or invented hand pose.
    sleeves=a.canvas()
    left=C((342,1045),(302,1046,264,1096,244,1161),(213,1278,176,1447,151,1626),
      (126,1760,110,1872,101,1920),(220,1930,298,1920,356,1920),
      (402,1710,404,1462,390,1254),(382,1132,375,1070,342,1045))
    right=C((739,1045),(784,1054,822,1098,843,1167),(879,1295,904,1460,929,1632),
      (950,1761,966,1872,974,1920),(852,1930,794,1920,734,1920),
      (700,1707,692,1472,705,1257),(715,1130,713,1070,739,1045))
    for path,col in ((left,('#2b4e5c','#527a7f')),(right,('#315763','#527c7c'))):
        a.grad(sleeves,path,col,'x',INK,5)
    a.shape(sleeves,C((307,1088),(267,1209,242,1358,230,1510),(209,1664,192,1828,177,1920),
        (209,1920,239,1920,267,1920),(292,1760,321,1550,331,1379),(335,1260,329,1156,307,1088)),'#3b6772')
    a.shape(sleeves,C((773,1102),(810,1209,833,1358,857,1512),(883,1682,910,1828,920,1920),
        (892,1920,866,1920,840,1920),(815,1762,786,1550,773,1370),(766,1248,762,1160,773,1102)),'#416b74')
    for p in (C((281,1190),(260,1303,243,1422,235,1538)),
              C((797,1180),(820,1303,834,1420,850,1530))):
        a.taper(sleeves,p,'#819f9d',4,1)
    a.finish(sleeves).save(out/'sleeves-relaxed.png')
    a.finish(body).save(out/'torso-art.png')


def render_bank(out,ss):
    a=Art(ss);heads={};files={}
    for angle in ANGLES:
        im=a.finish(head_art(a,angle))
        if im.getchannel('A').getpixel(PIVOT)<250:raise ValueError('head neck registration lost')
        name=f'head-{angle}.png';im.save(out/name);heads[angle]=im
    for name,(angle,e,b,m) in STATES.items():
        row={'head-art':f'head-{angle}.png'}
        headalpha=heads[angle].getchannel('A')
        for category,fn,kind in (('eyes',eyes,e),('brows',brows,b),('mouth',mouth,m)):
            im=a.finish(fn(a,angle,kind));box=CROPS[category];crop=im.crop(box)
            alpha=crop.getchannel('A')
            if not alpha.getbbox() or min(alpha.getbbox()[0],alpha.getbbox()[1],alpha.width-alpha.getbbox()[2],alpha.height-alpha.getbbox()[3])<1:
                raise ValueError(name+' '+category+' touches crop boundary')
            # No floating face ink even on the new lowered angle.
            outside=ImageChops.multiply(alpha,ImageChops.invert(headalpha.crop(box))).getextrema()[1]
            if outside>8:raise ValueError(name+' '+category+' outside head alpha: '+str(outside))
            asset=f'{category}-{name}.png';crop.save(out/asset);row[category+'-art']=asset
        files[name]=row
    stage_report=stage_background(a,out,ss);relaxed_body(a,out)
    return files,heads,stage_report


def observe_pupils(out):
    result={}
    for state,(angle,kind,_,_) in STATES.items():
        im=Image.open(out/f'eyes-{state}.png').convert('RGBA');pins=[]
        for x0,y0,x1,y1 in sockets(angle):
            x0,y0,x1,y1=map(round,(x0,y0,x1,y1))
            left=x0-CROPS['eyes'][0];top=y0-CROPS['eyes'][1]
            crop=im.crop((left,top,left+x1-x0,top+y1-y0));w,h=crop.size;raw=crop.tobytes()
            hits=[i//4 for i in range(0,len(raw),4) if raw[i:i+3]==bytes((32,51,61)) and raw[i+3]>=128]
            pins.append({'pupil_pixels':len(hits),'normalized_pupil':[sum(j%w for j in hits)/len(hits)/w,
                          sum(j//w for j in hits)/len(hits)/h] if hits else None})
        if kind=='closed':
            if any(v['pupil_pixels'] for v in pins):raise ValueError('closed eyelid retains pupil')
        elif any(v['pupil_pixels']<20 for v in pins):raise ValueError('open eye pupil lost')
        result[state]=pins
    for a,b in (('front-check','front-relief'),('near-check','near-rise'),('lower-check','lower-relief')):
        for before,after in zip(result[a],result[b]):
            x,y=before['normalized_pupil'];X,Y=after['normalized_pupil']
            if x-X<.035 or y-Y<.035:raise ValueError('actual pupil does not lift/relax during reaction')
    return result


def scene_doc(bank):
    rows=[{'id':'background','asset':'reaction-background.png','z':-20},
          {'id':'torso','pivot':list(TORSO),'transform':{'x':TORSO[0],'y':TORSO[1]},
           'keyframes':[{'t':0,'y':TORSO[1]},{'t':23/24,'y':TORSO[1]+4,'ease':'smooth'},
                        {'t':44/24,'y':TORSO[1]+7,'ease':'smooth'},{'t':74/24,'y':TORSO[1]+1,'ease':'smooth'},{'t':4,'y':TORSO[1],'ease':'smooth'}]},
          {'id':'head','parent':'torso','pivot':list(PIVOT),'transform':{'x':PIVOT[0],'y':PIVOT[1]},
           'keyframes':[{'t':0,'rotation':0},{'t':12/24,'rotation':1.8,'ease':'smooth'},
                        {'t':23/24,'rotation':3.2,'ease':'smooth'},{'t':39/24,'rotation':4.2,'ease':'smooth'},
                        {'t':44/24,'rotation':3.4,'ease':'smooth'},{'t':61/24,'rotation':.8,'ease':'smooth'},
                        {'t':74/24,'rotation':-.8,'ease':'smooth'},{'t':4,'rotation':-.6,'ease':'smooth'}]},
          {'id':'sleeves','asset':'sleeves-relaxed.png','parent':'torso','z':0},
          {'id':'torso-art','asset':'torso-art.png','parent':'torso','z':1}]
    for ident,z in (('head-art',2),('eyes-art',3),('brows-art',4),('mouth-art',5)):
        row={'id':ident,'parent':'head','z':z,'cels':[{'t':f/24,'asset':bank[state][ident]} for f,state in SCHEDULE]}
        category=ident.split('-')[0]
        if category in CROPS:row['transform']={'x':CROPS[category][0],'y':CROPS[category][1]}
        rows.append(row)
    return {'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':FRAMES/FPS,'background':'#263b47'},
            'layers':rows,'camera':{'transform':{'scale':1.35,'x':0,'y':280},
             'keyframes':[{'t':0,'scale':1.35,'x':0,'y':280},{'t':44/24,'scale':1.38,'x':0,'y':300,'ease':'smooth'},
                          {'t':4,'scale':1.4,'x':-5,'y':311,'ease':'smooth'}]}}


def handoff(out,bank):
    # Actual existing guarded multi-pose ORA, three explicit original key
    # poses with full-canvas registered head/face artwork; scene timeline
    # continues using compact registered crops for resource efficiency.
    src=out/'artist-pose-source';src.mkdir()
    poses=[]
    for state in ('front-check','lower-relief','front-relief'):
        d=src/state;d.mkdir()
        rows=[]
        for ident,z in (('head-art',0),('eyes-art',1),('brows-art',2),('mouth-art',3)):
            im=Image.open(out/bank[state][ident]).convert('RGBA')
            cat=ident.split('-')[0]
            if cat in CROPS:
                full=Image.new('RGBA',SIZE);full.alpha_composite(im,(CROPS[cat][0],CROPS[cat][1]));im=full
            file=ident+'.png';im.save(d/file);rows.append({'id':ident,'asset':file,'z':z})
        (d/'scene.json').write_bytes(_canonical({'version':1,'canvas':{'width':W,'height':H,'fps':24,'duration':1},'layers':rows}))
        poses.append({'id':state,'scene':f'{state}/scene.json','frame':0,
                      'layers':['head-art','eyes-art','brows-art','mouth-art'],
                      'pins':[{'id':'neck','layer':'head-art','point':list(PIVOT)}]})
    (src/'poses.json').write_bytes(_canonical({'version':1,'poses':poses}))
    report=export_pose_batch(src/'poses.json',out/'artist-pose-handoff')
    return report


def build(output,ss=2,with_handoff=True):
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-reaction-') as td:
        out=Path(td)/'reaction';out.mkdir()
        bank,heads,stage=render_bank(out,ss)
        doc=scene_doc(bank)
        (out/'reaction-scene.json').write_bytes(_canonical(doc))
        (out/'project.json').write_bytes(_canonical({'version':1,'canvas':{'width':W,'height':H,'fps':24},
               'shots':[{'id':'reaction','scene':'reaction-scene.json','start':0,'end':FRAMES}]}))
        from anime_engine.timeline import Project
        Project(out/'project.json')
        scene=Scene(out/'reaction-scene.json')
        # True source pin and pose-specific face geometry diagnostics.
        contours=[heads[a].getchannel('A').point([0]*128+[255]*128) for a in ANGLES]
        distinct=[sum(ImageChops.difference(a,b).histogram()[1:]) for a,b in zip(contours,contours[1:])]
        if min(distinct)<2000:raise ValueError('head angle redraws lack distinct silhouette')
        sheet=Image.new('RGB',(len(REVIEW)*210,2*360),'#263541');d=ImageDraw.Draw(sheet)
        records=[]
        for i,f in enumerate(REVIEW):
            im=scene.frame(f);small=im.copy();small.thumbnail((202,350),Image.Resampling.LANCZOS)
            sheet.paste(small.convert('RGB'),(i*210,0))
            # Crop actual native face from the same camera-rendered frame.
            crop=im.crop((190,145,900,1170));crop.thumbnail((205,330),Image.Resampling.LANCZOS)
            sheet.paste(crop.convert('RGB'),(i*210,360))
            state=next(s for t,s in reversed(SCHEDULE) if t<=f)
            d.text((i*210+5,345),f'{f} {state}',fill='white')
            records.append({'frame':f,'state':state,'native_rgba_sha256':sha(im.tobytes())})
        sheet.save(out/'reaction-review.png')
        model={'canvas':list(SIZE),'fps':FPS,'frames':FRAMES,'head_pivot':list(PIVOT),
               'wide_mapping':{'scale':identity.SCALE,'offset':list(identity.OFFSET)},
               'original_source_identity':'published original courier, not user character','angles':list(ANGLES),
               'face_crops':{k:list(v) for k,v in CROPS.items()},'states':bank,
               'schedule':[[f,s] for f,s in SCHEDULE],
               'head_pins':{k:im.getchannel('A').getpixel(PIVOT) for k,im in heads.items()},
               'head_silhouette_changed_pixels':distinct,
               'lower_artist_landmarks':{k:list(lower_geometry()[k]) for k in ('stud','nose','jaw','mouth')},
               'eyeline_note':'capsule is offscreen down-right; holds, blink and resolved gaze are authored, not simulated eye tracking',
               'pupil_observations':observe_pupils(out),'review_frames':records,'scene_asset_pixels':scene.total_pixels,'stage_alpha_exact':stage['baseline_alpha_sha256']==stage['merged_alpha_sha256'],
               'review_sha256':fsha(out/'reaction-review.png'),'scene_sha256':fsha(out/'reaction-scene.json')}
        if with_handoff:
            r=handoff(out,bank)
            model['editable_batch_sha256']=fsha(out/'artist-pose-handoff'/'batch.json')
            model['editable_batch_pose_count']=len(r['poses'])
        (out/'reaction-model.json').write_bytes(_canonical(model))
        _rename_noreplace(out,target)
    return model


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--supersampling',type=int,default=2)
    a=p.parse_args();print(json.dumps(build(a.out,a.supersampling),indent=2))


if __name__=='__main__':main()
