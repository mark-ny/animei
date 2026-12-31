"""Original silent three-shot acting study: a courier wakes a watchtower lamp.

The editable drawings, deliberate eye-line, finger contact and authored light
cue make the action readable without captions, prompt services or prior assets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import courier_beacon_profile as profile
from examples.courier_reaction_portrait import Art
from examples.lockbox_insert_demo import Drawing, circle, arc
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920)
FPS=24
LENGTHS=(24,36,36)
CUTS=(24,60)
FRAMES=sum(LENGTHS)
# Register actual foreground fingertip and moving button to the same point.
CONTACT=(552,937)
LAMP=(328,734)
PRESSED=14
INK='#182932'
SAMPLES=(0,9,18,23,24,28,33,38,41,45,50,54,59,60,66,72,80,88,95)
PRESS_SCHEDULE=((0,'reach'),(9,'touch'),(14,'press'),(18,'press'),(24,'touch'),(28,'reach'))

def sha(data): return hashlib.sha256(data).hexdigest()
def key(frame,**kwargs):return {'t':frame/FPS,'ease':'smooth',**kwargs}
def write(path,doc):path.write_text(json.dumps(doc,indent=2)+'\n')
def canvas(frames):return {'width':1080,'height':1920,'fps':FPS,'duration':frames/FPS,'background':'#122733'}
def row(id,asset,z,**kw):return {'id':id,'asset':asset,'z':z,**kw}
def ramp(mask,color):
    im=Image.new('RGBA',SIZE,color);im.putalpha(mask);return im

def glow(center,radii,color,peak=170):
    # A smoothly fading, subpixel-authored emission mask instead of rings.
    w,h=135,240;cx,cy=(center[0]/8,center[1]/8);rx,ry=(radii[0]/8,radii[1]/8)
    mask=Image.new('L',(w,h));p=mask.load()
    for y in range(h):
        for x in range(w):
            d=((x-cx)/rx)**2+((y-cy)/ry)**2
            p[x,y]=round(peak*max(0,1-d)**2)
    return ramp(mask.resize(SIZE,Image.Resampling.BICUBIC),color)


def portrait_room(ss):
    """Original composed stone watchtower; distant sky behind deep arches."""
    d=Drawing(ss=ss);im=d.canvas()
    d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#142333','#435d64'))
    opening=C((652,1484),(637,1190,633,697,642,437),(650,300,706,159,815,111),
              (914,158,969,308,982,442),(988,685,991,1182,992,1484))
    d.grad(im,opening,('#5a778a','#a9b8b5'))
    m=d.canvas()
    # distant angular ridgeline, layered atmospheric perspective
    for yy,dx,col in [(355,35,'#a0b4ba'),(476,-40,'#94acb5'),(598,70,'#8ca3ae')]:
        d.shape(m,C((620+dx,yy),(713+dx,yy-38,802+dx,yy-25,1020+dx,yy-32),
                  (927+dx,yy+17,823+dx,yy+7,620+dx,yy)),col)
    d.shape(m,[(618,953),(653,886),(680,864),(700,758),(723,805),(739,804),(746,828),
               (765,784),(787,698),(809,651),(833,717),(852,730),(879,799),(893,807),
               (911,835),(932,791),(953,812),(991,758),(1000,832),(1034,935),(1034,1500),(618,1500)],'#617d88')
    d.shape(m,[(618,1100),(652,1015),(681,1007),(712,930),(728,961),(748,969),
               (773,915),(787,912),(803,861),(830,921),(850,944),(874,1000),(906,937),
               (934,958),(954,923),(980,966),(1034,1038),(1034,1510),(618,1510)],'#456770')
    d.shape(m,[(618,1240),(647,1181),(663,1119),(687,1075),(710,1111),(752,1123),
               (782,1059),(805,1042),(826,990),(842,1025),(873,1057),(893,1086),
               (918,1102),(954,1071),(986,1116),(1034,1112),(1034,1510),(618,1510)],'#2d505a')
    # Fine receding snow/stone cuts and mist give the mountain edge a scale.
    for points,c,w in [([(790,715),(809,676),(828,735),(810,721),(805,741)],'#8ea3ab',2.8),
                       ([(686,799),(700,773),(714,805),(705,802)],'#829ba5',2.4),
                       (C((622,1070),(706,1054,776,1074,840,1061),(901,1044,969,1059,1034,1044)),'#718c96',4),
                       (C((632,1180),(719,1164,783,1181,862,1168),(940,1155,976,1160,1028,1149)),'#526f77',3)]:
        d.line(m,points,c,w)
    mask=d.canvas();d.shape(mask,opening,'white')
    m.putalpha(ImageChops.multiply(m.getchannel('A'),mask.getchannel('A')));im.alpha_composite(m)
    # carved arch returns locate character in a tangible space
    for path,c,w in [(C((606,1506),(594,1169,590,663,608,425),(617,277,686,114,815,48),(945,107,1005,283,1016,426),(1026,743,1028,1203,1025,1512)),'#22363f',58),
                     (C((630,1485),(618,1130,618,657,630,433),(641,299,702,156,815,100),(931,152,982,302,991,437),(998,766,1006,1166,1003,1490)),'#65787a',8),
                     (C((600,1509),(585,1180,585,668,602,421),(621,265,683,111,815,47)),'#729194',3)]:d.line(im,path,c,w)
    d.shape(im,[(0,1437),(638,1470),(1028,1452),(1080,1521),(1080,1920),(0,1920)],'#263841')
    d.line(im,[(0,1450),(638,1495),(1037,1471),(1080,1518)],'#667979',9)
    # imperfect mortar lines in shadow; are depth cues, not overpowering patterns
    for y in (215,505,810,1115,1435,1730):
        d.line(im,[(0,y),(258,y+30),(571,y+17)],'#263e4b',5)
        d.line(im,[(0,y+5),(258,y+34),(571,y+21)],'#50636c',2)
    for x,y in [(250,245),(135,540),(410,825),(191,1141)]:d.line(im,[(x,y),(x-10,y+270)],'#283f4a',5)
    # Upper-left foreground silhouette frames the lit side of the face.
    d.shape(im,[(0,0),(155,0),(123,399),(140,838),(91,1510),(120,1920),(0,1920)],'#1a2b35')
    result=d.ink.finish(im).filter(ImageFilter.GaussianBlur(5))
    return result


def intention_face(art):
    """Separately inked, concentrated first-shot eye, brow and mouth."""
    g=profile.POSES['look'];im=art.canvas();x0,y0,x1,y1=g['eye'];w=x1-x0;cy=(y0+y1)/2
    bx0,by0,bx1,by1=g['brow'];mx,my=g['mouth']
    eye=C((x0,cy),(x0+w*.32,cy-24,x0+w*.68,cy-14,x1,cy-7),
          (x0+w*.74,cy+13,x0+w*.32,cy+14,x0,cy))
    art.shape(im,eye,'#f4e5cc');iris=art.canvas();cx=x0+w*.78;py=cy+2
    art.oval(iris,(cx-18,py-22,cx+18,py+22),'#507a74','#2b4148',2.5)
    art.oval(iris,(cx-9,py-15,cx+9,py+15),'#20353d')
    art.oval(iris,(cx+3,py-13,cx+9,py-7),'#fff2c7');art.clip(im,iris,eye)
    art.taper(im,C((x0,cy),(x0+w*.32,cy-24,x0+w*.68,cy-14,x1,cy-7)),'#27363a',6.2,1.8)
    art.taper(im,C((x0+6,cy+1),(x0+w*.34,cy+15,x0+w*.75,cy+12,x1-2,cy-6)),'#966355',2.7,.7)
    art.taper(im,C((x0+16,cy-12),(x0+w*.40,cy-29,x0+w*.75,cy-21,x1-8,cy-11)),'#9d695a',2.8,.6)
    brow=C((bx0,by0-2),(bx0+39,by0-13,bx1-24,by1+1,bx1,by1+13),
           (bx1-20,by1+15,bx0+40,by0-2,bx0,by0+7))
    art.shape(im,brow,'#443735');art.taper(im,C((bx0+10,by0),(bx0+45,by0-9,bx1-30,by1+1,bx1-4,by1+10)),'#73554a',2,.5)
    art.taper(im,C((mx-31,my+2),(mx-18,my-3,mx-2,my-1,mx+11,my+2)),'#77514c',3.5,.8)
    art.taper(im,C((mx-22,my+8),(mx-11,my+10,mx,my+8,mx+8,my+6)),'#d5a17f',2,.5)
    return art.finish(im)


def portrait_assets(out,ss):
    art=Art(ss)
    room=portrait_room(ss);room.save(out/'room.png')
    glow((877,518),(660,1020),'#d8ae75',120).save(out/'room-warm.png')
    coat=profile.body(art);collar=profile.scarf(art)
    coat.save(out/'coat.png');collar.save(out/'collar.png')
    profile.shoulder_light(art,coat,collar).save(out/'shoulder-light.png')
    ink_pairs=(('look','intent'),('look','steady'),('look','half'),('look','blink'),('turn','wide'),('lift','wide'),('lift','half'),('lift','blink'),('lift','soft'))
    support={};counts={}
    for pose in sorted({p for p,e in ink_pairs}):
        head=profile.head(art,pose);head.save(out/f'head-{pose}.png');support[pose]=head.getchannel('A')
        profile.rim_light(head,pose).save(out/f'rim-{pose}.png')
    for pose,expr in ink_pairs:
        ink=intention_face(art) if expr=='intent' else profile.face(art,pose,expr);ink.save(out/f'ink-{pose}-{expr}.png')
        counts[f'{pose}-{expr}']=ImageChops.multiply(ink.getchannel('A'),ImageChops.invert(support[pose])).getextrema()[1]
    if max(counts.values())>8:raise ValueError('face cels exceed registered head')
    return {'face_max_outside':counts,'neck_alpha':{p:v.getpixel(profile.NECK) for p,v in support.items()}}


def portrait_scene(reaction):
    duration=LENGTHS[2] if reaction else LENGTHS[0]
    sched=(((0,'look','steady'),(3,'turn','wide'),(7,'lift','wide'),(14,'lift','half'),(16,'lift','blink'),(19,'lift','half'),(22,'lift','soft')) if reaction else
           ((0,'look','intent'),(9,'look','half'),(11,'look','blink'),(13,'look','half'),(15,'look','intent')))
    light=([key(0,opacity=.72),key(6,opacity=1),key(15,opacity=.86),key(24,opacity=.99),key(duration,opacity=.89)] if reaction else [key(0,opacity=.06),key(duration,opacity=.10)])
    neck=list(profile.NECK)
    # The first shot ends with an intention: head/inhalation lean; the return
    # has anticipation -> lifted eyes -> blink -> stillness, plus rim light.
    head=([key(0,rotation=1.4),key(3,rotation=-.7),key(7,rotation=-3.3),key(15,rotation=-4.5),key(26,rotation=-2.7),key(duration,rotation=-2.5)] if reaction else [key(0,rotation=2.6),key(8,rotation=3.2),key(16,rotation=1.6),key(duration,rotation=-.4)])
    body=([key(0,y=neck[1]+6,rotation=.9),key(7,y=neck[1]-3,rotation=-.4),key(16,y=neck[1]-1,rotation=.2),key(duration,y=neck[1]+2,rotation=.4)] if reaction else [key(0,y=neck[1],rotation=1.2),key(9,y=neck[1]+4,rotation=1.4),key(duration,y=neck[1]-3,rotation=.2)])
    camera=([key(0,scale=1.28,x=-13,y=158),key(duration,scale=1.30,x=-16,y=169)] if reaction else [key(0,scale=1.40,x=-24,y=192),key(duration,scale=1.43,x=-27,y=205)])
    return {'version':1,'canvas':canvas(duration),'layers':[
        row('room','room.png',-20),row('room-light','room-warm.png',-19,keyframes=light),
        {'id':'body','pivot':neck,'transform':{'x':neck[0],'y':neck[1]},'keyframes':body},
        row('coat','coat.png',0,parent='body'),
        {'id':'head','parent':'body','pivot':neck,'transform':{'x':neck[0],'y':neck[1]},'keyframes':head},
        {'id':'head-art','parent':'head','z':1,'cels':[{'t':f/FPS,'asset':f'head-{p}.png'} for f,p,e in sched]},
        {'id':'rim','parent':'head','z':2,'cels':[{'t':f/FPS,'asset':f'rim-{p}.png'} for f,p,e in sched],'keyframes':light},
        {'id':'face-ink','parent':'head','z':3,'cels':[{'t':f/FPS,'asset':f'ink-{p}-{e}.png'} for f,p,e in sched]},
        row('collar','collar.png',4,parent='body'),row('shoulder-light','shoulder-light.png',5,parent='body',keyframes=light)],
        'camera':{'keyframes':camera}}


def metal_panel(ss):
    d=Drawing(ss=ss);im=d.canvas()
    # Cold parapet and recessed electrical-mechanical beacon socket.
    d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#192c3b','#4d5c5d'))
    d.metal(im,[(0,585),(1080,385),(1080,1920),(0,1920)],('#424e56','#222f3b'),w=4,axis='x')
    for yy in (630,1220,1730):
        d.line(im,[(0,yy),(1080,yy-198)],'#253843',7)
        d.line(im,[(0,yy+8),(1080,yy-190)],'#71817b',2)
    # Plate with chamfered corners and a visible side edge.
    outer=[(128,610),(771,475),(907,570),(953,1194),(858,1321),(171,1470),(89,1376)]
    side=[(89,1376),(171,1470),(858,1321),(953,1194),(953,1226),(866,1355),(174,1503),(92,1408)]
    d.metal(im,side,('#36434a','#152633'),w=4)
    d.metal(im,outer,('#c7af81','#655a50'),w=6,axis='x')
    inner=[(156,638),(770,510),(877,588),(914,1184),(836,1295),(189,1434),(121,1361)]
    d.metal(im,inner,('#526967','#293e48'),w=4,axis='y')
    d.line(im,[(153,650),(774,521),(867,591)],'#d7c6a3',3)
    d.line(im,[(123,1361),(192,1424),(831,1285)],'#32434a',6)
    # Antique engraved routes: a single winding channel connects switch/light.
    track=C((337,784),(323,843,354,903,419,964),(441,986,480,1013,525,1004),
            (624,1021,684,1069,723,1134),(755,1189,751,1238,711,1271))
    d.line(im,track,'#223b43',13);d.line(im,track,'#77908b',6);d.line(im,track,'#3c5e60',2)
    for y,x in [(690,230),(680,830),(1321,229),(1215,842),(560,771),(1400,210)]:
        d.oval(im,(x-9,y-9,x+9,y+9),'#a39171',INK,2)
        d.line(im,[(x-4,y+3),(x+4,y-3)],'#3e4546',2)
        d.line(im,[(x-5,y-4),(x-2,y-6)],'#dcc493',1.2)
    for r,col in [(154,'#687e79'),(127,'#83938b')]:
        d.line(im,arc(*CONTACT,r,192,355),col,2)
    # Angular etched direction marks repeat into the glowing pilot.
    for x,y in ((416,1142),(461,1155),(506,1168),(551,1181)):
        d.line(im,[(x-9,y+5),(x,y-7),(x+9,y+5)],'#87958a',2)
    for x,y,L in [(213,677,50),(775,648,26),(189,1254,37),(801,1204,23),(628,1304,45)]:
        d.line(im,[(x,y),(x+L,y-L*.16)],'#bdaf90',1)
        d.line(im,[(x+3,y+4),(x+L*.6,y+1)],'#33464d',1)
    # Brass press collar and dark reflected glass socket, fixed to plate.
    for x,y,r in [(*CONTACT,114),(*LAMP,89)]:
        d.metal(im,circle(x,y+8,r),('#454743','#27343a'),w=4)
        d.metal(im,circle(x,y,r),('#e5c58e','#706046'),w=4,axis='x')
        d.metal(im,circle(x,y,r-13),('#4f625f','#293d42'),w=3)
        d.line(im,arc(x,y,r-7,191,327),'#f0d6aa',3)
        d.line(im,arc(x,y,r-6,12,145),'#51514b',3)
        for deg in range(0,360,45):
            theta=math.radians(deg);r1=r-24;r2=r-16
            d.line(im,[(x+math.cos(theta)*r1,y+math.sin(theta)*r1),(x+math.cos(theta)*r2,y+math.sin(theta)*r2)],'#c9b28b',2)
    x,y=LAMP;d.metal(im,circle(x,y,67),('#567a7d','#233942'),w=3,axis='y')
    d.line(im,arc(x,y,56,192,310),'#8caaa5',3)
    d.oval(im,(x-20,y-31,x-1,y-22),'#819792')
    # Hand-placed edge highlights plus deterministic small patina marks;
    # restrained material detail is confined to the inset face/outer bevel.
    rng=random.Random(841)
    for x,y in [(176,696),(205,700),(739,649),(779,720),(218,1304),(749,1244)]:
        for i in range(15):
            dx=rng.uniform(-14,14);dy=rng.uniform(-13,13);length=rng.uniform(1.5,5)
            d.line(im,[(x+dx,y+dy),(x+dx+length,y+dy-1)],'#87958b' if i%3==0 else '#3e5559',.9)
    return d.ink.finish(im)


def button(ss):
    d=Drawing(ss=ss);im=d.canvas();x,y=CONTACT
    d.metal(im,circle(x,y+9,86),('#826e55','#364647'),w=4,axis='y')
    d.metal(im,circle(x,y,83),('#ba9465','#5d5144'),w=4,axis='x')
    d.metal(im,circle(x,y,69),('#ad7360','#624748'),w=3,axis='y')
    d.line(im,arc(x,y,60,188,323),'#deb393',4)
    d.line(im,arc(x,y,62,20,140),'#513c3e',3)
    # small pressed-in original diamond pattern, not text or borrowed logo
    d.shape(im,[(x,y-30),(x+24,y),(x,y+30),(x-24,y)],'#c19577','#674f4b',2)
    d.line(im,[(x-24,y),(x,y-30),(x+24,y)],'#e6b897',2)
    return d.ink.finish(im)


def pilot(ss):
    d=Drawing(ss=ss);im=d.canvas();x,y=LAMP
    d.metal(im,circle(x,y,67),('#ffdeb0','#bc8449'),w=3,axis='y')
    d.metal(im,circle(x,y,53),('#fff1c8','#d09a59'),w=2,axis='x')
    d.shape(im,[(x,y-31),(x+25,y),(x,y+31),(x-25,y)],'#fff7dc','#dfb06e',2)
    d.line(im,arc(x,y,58,185,319),'#fff0bf',4)
    # render the same route engraving with light, not a floating icon
    track=C((337,784),(323,843,354,903,419,964),(441,986,480,1013,525,1004),
            (624,1021,684,1069,723,1134),(755,1189,751,1238,711,1271))
    d.line(im,track,(255,198,103,120),9);d.line(im,track,'#ffdf9c',3)
    return d.ink.finish(im)


class Hand(Drawing):
    """Local authored hand paths, rotated into a consistent oblique camera."""
    def __init__(self,ss,size=SIZE):super().__init__(ss=ss,size=size)
    @staticmethod
    def point(p):
        x,y=p;cx,cy=CONTACT
        return (cx+1.55*(.72*x-.69*y),cy+1.55*(.69*x+.72*y))
    def shape(self,im,p,c,e=None,w=1):super().shape(im,[self.point(v) for v in p],c,e,w*1.55)
    def line(self,im,p,c,w=1):super().line(im,[self.point(v) for v in p],c,w*1.55)
    def grad(self,im,p,colors,axis='y'):super().grad(im,[self.point(v) for v in p],colors,axis)
    def oval(self,im,b,c,e=None,w=1):
        x0,y0,x1,y1=b;cx=(x0+x1)/2;cy=(y0+y1)/2
        pts=[(cx+math.cos(t*math.tau/48)*(x1-x0)/2,cy+math.sin(t*math.tau/48)*(y1-y0)/2) for t in range(48)]
        self.shape(im,pts,c,e,w)


def sleeve(ss):
    d=Hand(ss,size=(1680,2200));im=d.canvas()
    p=C((225,-55),(302,-89,409,-105,540,-106),(717,-104,894,-116,1045,-122),
        (1116,-43,1117,79,1044,132),(916,125,701,106,540,110),
        (404,112,304,100,225,70),(205,39,205,-29,225,-55))
    d.metal(im,p,('#3b6266','#163744'),w=3.4,axis='x')
    # seam, compressed fabric near wrist, and offscreen organic drape
    for path,col,w in [(C((244,-44),(309,-69,371,-65,446,-60),(624,-56,794,-85,1025,-87)),'#7ea09a',2.6),
                      (C((257,53),(318,63,385,70,449,65),(643,60,864,91,1050,89)),'#203944',4),
                      (C((314,-67),(351,-27,347,21,310,54)),'#2a454f',3),
                      (C((324,-51),(351,-15,340,12,332,31)),'#648687',2),
                      (C((421,-68),(463,-34,479,-3,462,43)),'#294751',4)]:d.line(im,path,col,w)
    cuff=[(204,-48),(262,-66),(292,-47),(289,73),(258,83),(204,61)]
    d.metal(im,cuff,('#76948e','#345962'),w=3.4,axis='x')
    d.line(im,[(213,-42),(262,-57),(280,-46)],'#9fb6a5',2.4)
    d.line(im,[(209,57),(255,75),(278,66)],'#263c45',2.8)
    d.oval(im,(254,42,268,56),'#bba47b','#34434a',1.7)
    d.line(im,[(258,46),(264,51)],'#796c58',1.2)
    return d.ink.finish(im)


def hand_art(ss,pose):
    """Three independent index contours; fourth finger, thumb and wrist agree."""
    d=Hand(ss);im=d.canvas()
    # Draw actual contact face instead of globally shrinking the hand. The
    # index flattens as pressure is exerted; first joint bulges slightly.
    tip={
      'reach':C((0,0),(-4,-11,5,-24,19,-25),(48,-27,81,-25,116,-19)),
      'touch':C((0,0),(-4,-13,5,-23,19,-23),(48,-23,80,-24,116,-16)),
      'press':C((0,0),(-1,-17,9,-24,19,-24),(48,-21,77,-16,116,-11)),
    }[pose]
    low={
      'reach':C((105,14),(81,13,47,10,23,12),(8,13,1,10,0,0)),
      'touch':C((105,15),(80,16,49,14,23,13),(8,15,1,11,0,0)),
      'press':C((105,20),(78,26,48,17,23,13),(9,16,1,12,0,0)),
    }[pose]
    # Thumb lifted from the palm edge, rolled dorsal plane, curled three
    # fingers below the index. The common wrist stays underneath the cuff.
    path=tip+C((116,tip[-1][1]),(126,-21,136,-28,133,-36),
      (125,-46,113,-54,104,-67),(96,-78,99,-86,108,-90),
      (120,-97,134,-87,146,-74),(158,-61,168,-54,183,-47),
      (202,-46,222,-51,243,-47),(262,-26,265,34,243,60),
      (223,66,196,72,179,74),(164,88,146,89,134,78),
      (129,74,124,67,122,62),(109,73,94,69,86,58),
      (80,52,78,42,78,36),(69,43,58,40,51,31),
      (44,23,50,19,63,20),(76,25,89,20,105,low[0][1]))[1:]+low[1:]
    d.metal(im,path,('#e5b08c','#9d6d61'),w=3.5,axis='x')
    # Dorsal underside, web pad, thumb muscle and knuckle stalks.
    d.shape(im,C((63,20),(84,26,100,24,119,20),(138,29,157,40,184,48),
                 (208,56,225,52,246,45),(240,59,213,67,179,74),(163,85,147,84,136,77),
                 (129,71,124,66,122,62),(112,71,95,68,87,58),(80,48,80,40,78,36),
                 (68,42,59,38,55,31),(49,23,54,22,63,20)),'#b47d68')
    d.shape(im,C((145,-64),(162,-51,174,-45,190,-38),(206,-28,213,-18,216,-8),
                 (191,-12,171,-18,158,-34),(150,-47,148,-54,145,-64)),'#cb9277')
    # Individual finger joint planes, no extra fingers or fused mitten.
    d.line(im,C((78,36),(80,28,84,25,90,24)),'#80584f',2.2)
    d.line(im,C((122,62),(117,50,123,42,132,37)),'#855c51',2.5)
    d.line(im,C((157,74),(149,67,149,59,155,55)),'#835c52',1.8)
    d.line(im,C((138,-36),(147,-33,157,-26,161,-17)),'#885b53',2)
    d.line(im,C((101,-15),(113,-12,121,-5,124,6)),'#b77d69',2.2)
    d.line(im,C((76,-15),(81,-9,84,-2,83,5)),'#95665a',1.8)
    d.line(im,C((63,-17),(69,-10,70,-4,69,2)),'#9c6a5e',1.5)
    d.metal(im,C((9,-17),(14,-22,26,-21,35,-16),(40,-11,39,-5,35,-2),
                 (25,2,15,1,9,-6),(6,-11,7,-14,9,-17)),('#f0c7a3','#ca907d'),edge='#9c6a60',w=1.5,axis='x')
    d.metal(im,C((104,-78),(103,-84,112,-88,119,-83),(125,-77,129,-72,125,-66),
                 (117,-65,109,-71,104,-78)),('#efc19d','#cc9a84'),edge='#9e7062',w=1.4)
    d.line(im,C((13,-15),(17,-18,24,-18,28,-15)),'#f5d6b1',1.4)
    d.line(im,C((145,4),(169,-7,188,-5,205,2),(218,8,229,18,233,30)),'#f3c3a0',2.7)
    d.line(im,C((148,14),(167,8,182,12,192,19)),'#d49a7e',2.1)
    return d.ink.finish(im)


def hand_light(hand):
    # Emission from upper-left pilot light; reflect onto the actual hand only.
    im=glow((410,660),(770,800),'#ffd8a2',165)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),hand.getchannel('A')))
    return im


def control_assets(out,ss):
    metal_panel(ss).save(out/'panel.png');button(ss).save(out/'button.png');pilot(ss).save(out/'pilot.png')
    glow(LAMP,(480,480),'#e9b975',115).save(out/'pilot-light.png');sleeve(ss).save(out/'sleeve.png')
    contours=[];report={}
    for pose in ('reach','touch','press'):
        hand=hand_art(ss,pose);hand.save(out/f'hand-{pose}.png');hand_light(hand).save(out/f'hand-light-{pose}.png')
        support=hand.getchannel('A');contours.append(support.point([0]*128+[255]*128))
        # Contact pin lies just inside the anti-aliased pad and common wrist
        # lies under the same sleeve cuff at native source registration.
        p=tuple(round(v) for v in Hand.point((5,0)));w=tuple(round(v) for v in Hand.point((233,0)))
        report[pose]={'pad_alpha':support.getpixel(p),'wrist_alpha':support.getpixel(w)}
    changed=[sum(ImageChops.difference(a,b).histogram()[1:]) for a,b in zip(contours,contours[1:])]
    if min(changed)<300 or any(min(v.values())<230 for v in report.values()):raise ValueError('unregistered or duplicate hand contour')
    return {'registered_hand_pins':report,'changed_contour_pixels':changed}


def control_scene():
    # One authored visible press: approach -> exact contact -> bottom out ->
    # settle -> release. During frames 10–23 the pad and switch move together.
    movement=[key(0,x=CONTACT[0]+220,y=CONTACT[1]+210),key(4,x=CONTACT[0]+165,y=CONTACT[1]+145),
              key(9,x=CONTACT[0],y=CONTACT[1]),key(14,x=CONTACT[0],y=CONTACT[1]+PRESSED),
              key(18,x=CONTACT[0],y=CONTACT[1]+PRESSED),key(24,x=CONTACT[0],y=CONTACT[1]),
              key(28,x=CONTACT[0]+56,y=CONTACT[1]+64),key(36,x=CONTACT[0]+160,y=CONTACT[1]+175)]
    pressed=[key(0,y=CONTACT[1]),key(9,y=CONTACT[1]),key(14,y=CONTACT[1]+PRESSED),
             key(18,y=CONTACT[1]+PRESSED),key(24,y=CONTACT[1]),key(36,y=CONTACT[1])]
    emission=[key(0,opacity=0),key(13,opacity=0),key(15,opacity=.8),key(18,opacity=1),key(22,opacity=.88),key(36,opacity=1)]
    return {'version':1,'canvas':canvas(LENGTHS[1]),'layers':[
        row('control-panel','panel.png',0),row('pilot','pilot.png',1,keyframes=emission),
        row('pilot-halo','pilot-light.png',2,keyframes=emission),
        {'id':'switch','pivot':list(CONTACT),'transform':{'x':CONTACT[0],'y':CONTACT[1]},'keyframes':pressed},
        row('button','button.png',3,parent='switch'),
        {'id':'hand-control','pivot':list(CONTACT),'transform':{'x':CONTACT[0],'y':CONTACT[1]},'keyframes':movement},
        row('sleeve','sleeve.png',4,parent='hand-control'),
        {'id':'active-hand','parent':'hand-control','z':5,'cels':[{'t':f/FPS,'asset':f'hand-{p}.png'} for f,p in PRESS_SCHEDULE]},
        {'id':'hand-reflection','parent':'hand-control','z':6,'cels':[{'t':f/FPS,'asset':f'hand-light-{p}.png'} for f,p in PRESS_SCHEDULE],'keyframes':emission}],
        'camera':{'keyframes':[key(0,scale=1.19,x=-10,y=-102),key(14,scale=1.22,x=-15,y=-107),key(36,scale=1.225,x=-15,y=-107)]}}


def check_contact(scene):
    def point(matrix,x,y):
        a,b,c,d,e,f=matrix
        return (a*x+c*y+e,b*x+d*y+f)
    results=[]
    for f in range(9,25):
        m=scene.world_matrices(f/FPS)[0]
        a=point(m['switch'],*CONTACT);b=point(m['hand-control'],*CONTACT)
        error=math.hypot(a[0]-b[0],a[1]-b[1]);results.append(error)
    if max(results)>1e-6:raise ValueError('switch contact slips')
    return {'contact_frames':len(results),'max_native_pin_error':max(results)}


def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.watchtower-') as td:
        out=Path(td)/'watchtower';out.mkdir();portrait=out/'portrait';portrait.mkdir();control=out/'control';control.mkdir()
        report={'portrait':portrait_assets(portrait,ss),'control':control_assets(control,ss)}
        write(portrait/'look.json',portrait_scene(False));write(control/'press.json',control_scene());write(portrait/'relief.json',portrait_scene(True))
        doc={'version':1,'canvas':{'width':SIZE[0],'height':SIZE[1],'fps':FPS},'shots':[
            {'id':name,'scene':path,'start':0,'end':length} for name,path,length in zip(('intention','activation','recognition'),('portrait/look.json','control/press.json','portrait/relief.json'),LENGTHS)]}
        write(out/'project.json',doc)
        p=Project(out/'project.json');c=Scene(control/'press.json')
        if (p.size,p.fps,p.frames,p.summary()['cuts'])!=(SIZE,FPS,FRAMES,list(CUTS)):raise ValueError('wrong timeline')
        report['control'].update(check_contact(c))
        samples=[]
        for f in (0,11,23,24,33,38,43,48,59,60,67,76,82,95):
            frame=p.frame(f);samples.append({'frame':f,'native_rgba_sha256':sha(frame.tobytes())})
        if len({r['native_rgba_sha256'] for r in samples})!=len(samples):raise ValueError('missing composed motion')
        report.update({'frames':FRAMES,'fps':FPS,'size':SIZE,'cuts':CUTS,'samples':samples,'note':'Original stylized silent scene; no professional-studio or human-speech claim.'})
        write(out/'watchtower-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'


def sheet(video,out):
    """Decode every frame and sample representative action beats for review."""
    out=_target(out,folder=True)
    if out.suffix.lower()!='.png':raise ValueError('fresh PNG required')
    columns=5;rows=math.ceil(len(SAMPLES)/columns);grid=Image.new('RGB',(216*columns,408*rows),'#19242d');d=ImageDraw.Draw(grid)
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    n=0;hashes={};count=SIZE[0]*SIZE[1]*3
    try:
        while True:
            data=p.stdout.read(count)
            if not data:break
            if len(data)!=count or n>=FRAMES:raise ValueError('unexpected frame')
            if n in SAMPLES:
                k=SAMPLES.index(n);x=(k%columns)*216;y=(k//columns)*408
                tile=Image.frombytes('RGB',SIZE,data).resize((216,384),Image.Resampling.LANCZOS)
                grid.paste(tile,(x,y));d.text((x+7,y+387),f'Frame {n:02}',fill='white');hashes[str(n)]=sha(data)
            n+=1
        p.stdout.close()
        if p.wait(timeout=30) or n!=FRAMES:raise ValueError('complete native decode failed')
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.watchtower-sheet-') as td:
        path=Path(td)/'sheet.png';grid.save(path);_rename_noreplace(path,out)
    return {'decoded_frames':n,'sample_rgb24_sha256':hashes,'sheet_sha256':sha(out.read_bytes())}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('build');b.add_argument('out')
    s=sub.add_parser('sheet');s.add_argument('video');s.add_argument('out')
    args=parser.parse_args(argv)
    if args.cmd=='build':print(build(args.out))
    else:print(json.dumps(sheet(args.video,args.out),indent=2))

if __name__=='__main__':main()
