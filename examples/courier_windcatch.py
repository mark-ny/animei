"""An original native courier action study: see, brace, catch and recover.

The loose dispatch enters from the right, travels ballistically to the hand,
then moves with the authored recoil. The whole action is visible in one shot.
All art and motion is original local code; no external assets.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageChops
from anime_engine.acting import compile_file, compile_acting
from anime_engine.core import Scene, Track, IDENTITY, matrix, multiply, local_file, read_json
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples.courier_tucked_retrieval_demo import PIVOTS, SOLE, HAND, ROOT, curve
from examples.courier_gatehouse import LIMITS, FLOOR, canvas, key, layer, scarf_tail, write, save, sha
from examples.courier_balanced_place_demo import visible_ink
from examples.lockbox_insert_demo import Drawing, circle
from examples.registration_portrait_demo import curve as C
from examples.courier_watchtower import glow

SIZE=(1080,1920)
FPS=24
FRAMES=96
CATCH=24
# Each declared point is a real authored grip on the dispatch ring; the
# body sits 87 pixels to its right in the unrotated local drawing.
PIN=(39,63)
CATCH_ANGLE_OFFSET=8
STEPS=(('right',7,19,625),('left',66,81,370))
SAMPLES=(0,7,13,19,21,23,24,25,27,31,36,44,51,63,69,77,83,95)
INK='#22313b'


def stage(out,ss):
    d=Drawing(ss=ss);im=d.canvas()
    d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#243748','#dfb77e'))
    # Sun and atmospheric cloud bands diminish toward the horizon.
    im=d.ink.finish(im)
    im.alpha_composite(glow((801,625),(560,490),'#ffd38e',165))
    s=d.canvas();d.oval(s,(750,563,855,668),'#ffe7b0')
    im.alpha_composite(d.ink.finish(s).filter(ImageFilter.GaussianBlur(1.2)))
    # Wispy clouds painted as tapered organic ribbons with subtle
    # internal highlights, not repeated trapezoid silhouettes.
    high=d.canvas()
    for path,color in [
        (C((-90,401),(95,351,203,377,320,357),(469,331,592,363,731,341),(865,321,1005,349,1160,337),
            (1016,385,900,371,769,389),(620,411,473,390,326,405),(166,421,19,415,-90,432)),(161,160,158,115)),
        (C((-130,554),(41,515,161,530,266,514),(380,496,469,517,571,510),(631,502,686,499,760,509),
            (657,548,532,543,425,557),(302,574,200,555,83,580),(-31,592,-93,583,-130,588)),(231,190,148,120)),
        (C((643,731),(720,688,810,714,894,700),(982,685,1039,702,1140,690),
            (1059,725,966,735,884,730),(806,748,708,740,643,748)),(240,210,171,106))]:
        d.shape(high,path,color)
    im.alpha_composite(d.ink.finish(high).filter(ImageFilter.GaussianBlur(9)))
    # Silhouettes are multi-scale hand-laid ridges with fractured
    # escarpments and distinct light/shadow planes. Deterministic detail
    # added at every 7 px along the authored profile gives weathered edges.
    bg=d.canvas()
    mountain_banks=[
        ([(0,1100),(82,1010),(132,1028),(202,956),(255,916),(286,844),(318,871),(350,933),(398,975),(449,944),(491,903),(546,1007),(589,1050),(638,1018),(682,976),(727,894),(754,875),(789,923),(829,911),(873,849),(910,862),(955,929),(1000,976),(1080,951)],'#b4a391','#cbb18e','#a7978e',.42),
        ([(0,1220),(79,1128),(123,1167),(173,1105),(220,1019),(258,983),(283,1007),(314,1067),(342,1086),(388,1138),(432,1202),(491,1195),(540,1146),(579,1125),(625,1162),(661,1187),(720,1129),(768,1047),(806,1018),(830,1041),(865,1112),(902,1094),(941,1044),(987,1018),(1030,1084),(1080,1068)],'#78888a','#a3998c','#697d82',.59),
        ([(0,1395),(51,1328),(111,1256),(143,1281),(191,1243),(235,1163),(274,1139),(317,1209),(359,1251),(400,1265),(445,1308),(498,1262),(537,1249),(567,1225),(616,1292),(666,1352),(708,1331),(764,1270),(814,1203),(849,1234),(891,1285),(935,1245),(977,1183),(1005,1158),(1041,1179),(1080,1237)],'#455f6a','#718278','#36525f',.88)]
    for profile,c0,c1,shade,factor in mountain_banks:
        jagged=[]
        for (ax,ay),(bx,by) in zip(profile,profile[1:]):
            steps=max(1,math.ceil((bx-ax)/7))
            for j in range(steps):
                p=j/steps;x=ax+(bx-ax)*p;y=ay+(by-ay)*p
                env=math.sin(math.pi*p)
                jagged.append((x,y+factor*env*(6*math.sin(x*.121)+3.5*math.sin(x*.271)+7*math.sin(x*.044))))
        jagged.append(profile[-1])
        d.grad(bg,jagged+[(1080,1580),(0,1580)],(c0,c1))
        # Shade outward from local high points, blend into each neighboring
        # valley. No additional peak is placed above the real silhouette.
        for j in range(1,len(profile)-1):
            px,py=profile[j]
            if py>=profile[j-1][1] or py>=profile[j+1][1]:continue
            vx,vy=profile[j+1]
            # Broad shaded slopes broken into slender inherited gullies.
            d.shape(bg,[(px,py+8),(vx,vy+7),(vx+24,vy+85),(vx+88,1512),
                        (px+48,1486),(px+20,py+110)],shade)
            for k in (1,2,3):
                sx=px+(vx-px)*k/4;sy=py+(vy-py)*k/4
                d.line(bg,[(sx,sy+14),(sx+11,sy+51),(sx+9,sy+70),(sx+38,sy+150)],c0,1.3+factor)
        # Sparse light fracture lines over the sunward rock planes.
        for j in range(2,len(profile)-2,2):
            px,py=profile[j]
            d.line(bg,[(px-5,py+28),(px-24,py+68),(px-19,py+92),(px-45,py+143)],c1,2.0)
    # Left tower and timber screening gives the scene scale and parallax.
    d.grad(bg,[(0,0),(140,0),(164,1465),(0,1580)],('#263a47','#45545b'),'x')
    d.shape(bg,[(0,307),(146,285),(148,323),(0,349)],'#61736e',INK,4)
    d.shape(bg,[(0,720),(152,698),(153,733),(0,763)],'#66766e',INK,4)
    d.shape(bg,[(0,1150),(159,1126),(160,1162),(0,1191)],'#5a706f',INK,4)
    d.grad(bg,[(18,355),(95,335),(105,681),(23,697)],('#192a37','#324b56'),'x')
    d.line(bg,[(28,360),(33,690)],'#9d9d87',3)
    for y in (120,212,470,566,846,959,1260,1390):
        d.line(bg,[(0,y+15),(144,y)],'#273d49',3)
        d.line(bg,[(0,y+20),(144,y+5)],'#617270',1.2)
    d.line(bg,[(131,0),(152,1470)],'#86948a',2.4)
    # Overlook railing and right post, behind all actor/object layers.
    d.metal(bg,[(150,1392),(1080,1364),(1080,1424),(150,1450)],('#b0a18a','#485b60'),w=4)
    for x in (185,465,745,1028):
        d.metal(bg,[(x,1443),(x+40,1441),(x+47,1595),(x+2,1600)],('#89968a','#364d57'),w=3,axis='x')
        d.line(bg,[(x+9,1455),(x+14,1583)],'#bcb9a0',2)
        d.oval(bg,(x+12,1464,x+25,1477),'#c0ab83',INK,1.5)
    d.grad(bg,[(0,1578),(1080,1548),(1080,1920),(0,1920)],('#777d70','#324956'))
    d.line(bg,[(0,FLOOR),(1080,FLOOR)],'#b0a38d',4)
    d.line(bg,[(0,FLOOR+5),(1080,FLOOR+5)],'#3c4e54',5)
    for x in (130,450,780,1040):
        d.line(bg,[(x,1590),((x-540)*1.6+540,1920)],'#384b50',4)
    for y in (1785,1900):d.line(bg,[(0,y+20),(1080,y-22)],'#45585a',5)
    im.alpha_composite(d.ink.finish(bg));im.save(out/'overlook.png')
    # Sparse airborne streaks kept in an independent cel, with no face
    # obstruction until behind the actor. Their movement suggests wind.
    wind=d.canvas()
    for x,y,length in [(800,360,98),(570,450,76),(1000,510,125),(210,886,58),(925,1208,64),(350,1292,85)]:
        d.line(wind,[(x,y),(x+length,y-14)],(240,212,166,80),2.5)
    save(d,wind,out/'wind.png')


def dispatch(out,ss):
    """Small bronze-and-canvas tube with a separate visible ring grip."""
    d=Drawing(ss=ss);im=d.canvas()
    # Native transparent local cell occupies 206x123 near the canvas origin.
    # Ring is under the fingers during the carry. Nearby geometry is
    # intentionally open so the pin is a real rim rather than a void.
    d.metal(im,circle(37,63,32),('#e2bc82','#785f49'),w=2.7)
    hole=Image.new('RGBA',im.size,(0,0,0,0));d.oval(hole,(20,46,49,78),'white')
    # Preserve a solid inset handle bar through the center of the ring.
    from PIL import ImageChops
    im.putalpha(ImageChops.subtract(im.getchannel('A'),hole.getchannel('A')))
    d.metal(im,[(31,31),(45,32),(46,96),(31,94)],('#b9a080','#6e594a'),w=2.2,axis='x')
    body=C((65,36),(94,33,151,30,172,33),(190,35,199,49,199,64),
           (200,81,187,94,171,96),(131,98,87,101,67,91),
           (56,82,55,46,65,36))
    d.metal(im,body,('#c1ac85','#6d6760'),w=3)
    d.metal(im,[(75,34),(91,33),(91,98),(75,95)],('#a38a66','#574e49'),w=2,axis='x')
    d.metal(im,[(169,33),(184,37),(184,92),(169,97)],('#d1b382','#7b6650'),w=3,axis='x')
    d.oval(im,(176,40,200,89),'#927a58',INK,2)
    d.oval(im,(184,48,197,81),'#4b5250',INK,1)
    d.line(im,[(96,46),(161,43)],'#e5cda1',2.5)
    d.line(im,[(96,89),(160,88)],'#53473f',2)
    d.shape(im,[(123,51),(143,61),(123,76),(104,63)],'#427078',INK,2)
    d.line(im,[(110,62),(123,57),(137,63)],'#b7cdc0',1.4)
    d.oval(im,(60,59,67,66),'#ecd5a7',INK,1)
    local=d.ink.finish(im).crop((0,0,206,123));local.save(out/'dispatch.png')


def curl_hand(out,ss):
    # Independent in-between drawing between outstretched fingers and
    # tight pinch; longer middle finger curves first then the forefinger.
    d=Drawing(ss=ss);im=d.canvas()
    contour=C((630,1085),(619,1094,621,1111,614,1127),
        (603,1139,611,1145,620,1138),(628,1132,633,1127,638,1128),
        (635,1142,634,1157,641,1164),(648,1169,654,1156,655,1148),
        (655,1141,655,1137,657,1135),(658,1150,658,1168,666,1170),
        (675,1169,676,1158,675,1151),(674,1144,673,1138,674,1134),
        (680,1148,685,1158,692,1153),(700,1148,693,1137,689,1130),
        (698,1137,705,1140,708,1132),(709,1123,700,1112,693,1108),
        (685,1094,676,1088,661,1084),(648,1080,638,1082,630,1085))
    d.metal(im,contour,('#b17a65','#e7b291'),edge='#76534f',w=2.6,axis='x')
    alpha=im.getchannel('A');shade=d.canvas()
    d.shape(shade,C((631,1099),(638,1107,641,1120,640,1131),
        (640,1142,641,1153,645,1164),(637,1157,635,1147,630,1135),
        (624,1120,620,1109,631,1099)),'#b77d6a')
    d.line(shade,C((637,1096),(645,1090,656,1092,668,1099)),'#f3c9a6',2)
    for path in (C((638,1128),(644,1137,647,1143,645,1153)),
                 C((657,1135),(662,1141,664,1150,667,1158)),
                 C((674,1134),(680,1140,686,1146,687,1149)),
                 C((689,1130),(695,1133,700,1134,703,1131))):
        d.line(shade,path,'#97665a',1.5)
    for x,y in [(645,1158),(668,1163),(691,1148),(703,1133)]:
        d.oval(shade,(x-3,y-4,x+3,y+1),'#edc0a4','#b88374',.7)
    im.alpha_composite(shade);im.putalpha(alpha)
    save(d,im,out/'hand-curl.png')


def relief_face(out,ss):
    from examples import courier_identity_reink as identity
    from examples import courier_dialogue_portrait as portrait
    # A separately inked expression on the established attentive head,
    # with narrowed relaxed eyes, softer brows and a faint asymmetric smile.
    # Coordinates live in the source portrait geometry; native art is
    # rasterized directly using the published wide registration.
    d=identity._drawing(ss)
    def draw():
        im=d.canvas()
        im.alpha_composite(portrait.eyes('attentive','half'))
        im.alpha_composite(portrait.brows('attentive','neutral'))
        # The mouth center is the source's attentive angle, not the front.
        d.line(im,C((614,797),(635,803,657,801,676,790)),'#86545a',3.2)
        d.line(im,C((633,810),(644,812,654,808,663,803)),'#e4b18d',1.8)
        return d.ink.finish(im)
    f=identity._with_ink(d,draw)
    with Image.open(out/'head-inspect.png') as h:
        outside=ImageChops.multiply(f.getchannel('A'),ImageChops.invert(h.getchannel('A'))).getextrema()[1]
    if outside>8:raise ValueError('relieved face leaves registered head')
    f.save(out/'face-relief.png')


def recipe(model):
    def r(n,rows,limits=(-100,100),speed=260):
        return curve(n,'rotation',list(limits),speed,rows)
    # Weight transfer is not an arbitrary screen translation: right step
    # lands before catch, both real boots stay planted through absorption.
    curves=[
      curve('pelvis','x',[392,465],220,[(0,420),(4,420),(7,408),(13,427),(19,452),(24,451),(31,429),(38,416),(48,427),(60,438),(66,450),(81,465),(96,461)]),
      curve('pelvis','y',[1117,1204],240,[(0,1123),(7,1135),(13,1142),(19,1148),(24,1143),(29,1174),(36,1204),(44,1180),(56,1147),(66,1141),(81,1140),(96,1137)]),
      r('torso',[(0,0),(6,4),(13,-1),(19,-2),(24,-1),(31,-5),(36,-7),(44,-3),(56,0),(66,2),(81,0),(96,0)],(-10,6),150),
      r('head',[(0,3),(5,-5),(10,-8),(16,-3),(22,-2),(26,3),(31,9),(38,10),(45,3),(56,1),(63,5),(70,-5),(83,0),(96,0)],(-12,13),180),
      r('right-upper',[(0,0),(5,0),(10,-15),(16,-35),(20,-44),(24,-46),(28,-39),(34,-23),(40,-18),(45,-23),(54,-27),(66,-27),(81,-28),(96,-28)]),
      r('right-lower',[(0,3),(5,3),(10,7),(16,11),(20,17),(24,17),(28,20),(34,33),(40,43),(45,51),(54,64),(66,64),(81,66),(96,65)]),
      r('right-hand',[(0,0),(5,0),(10,4),(16,5),(20,7),(24,8),(28,8),(34,1),(40,-9),(45,-35),(54,-50),(66,-52),(81,-52),(96,-50)]),
      r('left-upper',[(0,0),(7,7),(13,12),(19,11),(24,8),(31,13),(38,8),(45,1),(56,-3),(66,5),(81,1),(96,0)],(-15,20),160),
      r('left-lower',[(0,0),(7,-7),(13,-9),(19,-6),(24,-6),(31,-18),(38,-25),(45,-18),(56,-10),(66,-4),(81,-2),(96,0)],(-35,10),170),
      r('left-hand',[(0,0),(13,4),(24,3),(31,-4),(38,-7),(56,0),(81,0),(96,0)],(-12,12),110),
      curve('ground-shadow','x',[398,470],240,[(0,420),(7,410),(19,450),(24,451),(36,419),(48,429),(66,450),(81,465),(96,461)]),
      curve('ground-shadow','scale',[.9,1.27],2,[(0,1),(13,1.13),(24,1.15),(36,1.24),(56,1.08),(81,1.0),(96,1.0)])
    ]
    gait={'feet':{s:{'thigh':s+'-thigh','shin':s+'-shin','foot':s+'-foot','sole':list(SOLE[s]),'point':list(SOLE[s]),'bend':bend,'joint_limits':LIMITS}
                  for s,bend in (('left',-1),('right',1))},
          'steps':[{'foot':s,'start_frame':a,'end_frame':b,'point':[x,FLOOR],'lift':36 if s=='right' else 31,'pitch':-3 if s=='right' else 3} for s,a,b,x in STEPS]}
    bank=copy.deepcopy(model['pose_states'])
    bank['inspect-blink']={**bank['inspect'],'face-art':'face-inspect-blink.png'}
    bank['bend-blink']={**bank['bend'],'face-art':'face-bend-blink.png'}
    bank['relief']={**bank['inspect'],'face-art':'face-relief.png'}
    # Anticipatory eye change leads the hand, effort face on absorption,
    # relieved return with blink *after* recovery. No crossfade.
    poses=((0,'upright'),(5,'anticipate'),(12,'inspect'),(20,'anticipate'),(25,'bend'),(30,'bend-blink'),(33,'bend'),(43,'inspect'),(55,'inspect'),(62,'relief'),(71,'inspect-blink'),(73,'relief'),(83,'relief'))
    hands=((0,'rest'),(10,'open'),(22,'curl'),(24,'pinch'))
    events={}
    for f,s in poses:events.setdefault(f,{})['sets']={'body':s}
    for f,s in hands:events.setdefault(f,{})['cels']={'hand-art':{'state':s}}
    return {'version':1,'inbetweens':curves,'grounded_gait':gait,
            'performance':{'states':{'hand-art':{s:'hand-'+s+'.png' for s in ('rest','open','curl','pinch')}},'cel_sets':{'body':bank},
                           'cues':[{'frame':f,**e} for f,e in sorted(events.items())]}}


def prepare(base,model):
    scene=copy.deepcopy(base);scene['canvas']=canvas(FRAMES)
    scene.pop('camera',None);scene.pop('audio',None)
    scene['layers']=[l for l in scene['layers'] if l['id'] not in {'stage-far','step-front','capsule-art','capsule-control'}]
    ids={l['id']:l for l in scene['layers']}
    for n,p in PIVOTS.items():
        if math.dist(ids[n]['pivot'],p)>1e-7:raise ValueError('registered pivot mismatch')
        ids[n].pop('keyframes',None)
    ids['ground-shadow'].update(pivot=[420,1664],transform={'x':420,'y':1664})
    for n,v in (('right-sleeve-neutral-visibility',1),('right-sleeve-bend-visibility',0)):
        ids[n]['transform']['opacity']=v
        ids[n]['keyframes']=[{'t':0,'opacity':v,'ease':'hold'},{'t':15/FPS,'opacity':1-v,'ease':'hold'}]
    scene['layers'] += [
        layer('overlook','overlook.png',-30),
        layer('wind','wind.png',-20,keyframes=[
            {'t':0,'x':70,'opacity':0,'ease':'linear'},{'t':5/FPS,'opacity':.7,'ease':'linear'},
            {'t':24/FPS,'x':-210,'opacity':.75,'ease':'linear'},{'t':35/FPS,'x':-340,'opacity':0,'ease':'linear'},
            {'t':36/FPS,'x':70,'opacity':0,'ease':'linear'},{'t':42/FPS,'opacity':.7,'ease':'linear'},
            {'t':61/FPS,'x':-210,'opacity':.65,'ease':'linear'},{'t':75/FPS,'x':-340,'opacity':0,'ease':'linear'},
            {'t':FRAMES/FPS,'opacity':0,'ease':'linear'}]),
        {'id':'dispatch-control','pivot':list(PIN),'transform':{'x':PIN[0],'y':PIN[1]}},
        layer('dispatch','dispatch.png',11,parent='dispatch-control'),
        {'id':'scarf-tail','parent':'torso','z':0,'cels':[{'t':f/FPS,'asset':f'scarf-tail-{i}.png'} for f,i in ((0,0),(5,1),(10,2),(15,1),(20,3),(24,0),(28,2),(32,1),(39,2),(45,3),(52,0),(62,1),(70,2),(76,1),(84,3),(92,0))]}
    ]
    scene['camera']={'keyframes':[key(0,scale=1.01,x=0,y=0),key(19,scale=1.02,x=-3,y=-2),key(36,scale=1.04,x=0,y=-3),key(FRAMES,scale=1.025,x=-1,y=-1)]}
    return scene,recipe(model)


def hand_tracks(compiled):
    nodes={l['id']:l for l in compiled['layers']}
    tracks={n:Track(l.get('transform'),l.get('keyframes'),FRAMES/FPS) for n,l in nodes.items()}
    out=[]
    for f in range(FRAMES+1):
        def world(n):
            if n is None:return IDENTITY
            l=nodes[n]
            return multiply(world(l.get('parent')),matrix(tracks[n].evaluate(f/FPS),l.get('pivot',[0,0])))
        h=world('right-hand');x,y=point(h,*HAND);angle=math.degrees(math.atan2(h[1],h[0]))+CATCH_ANGLE_OFFSET
        out.append((x,y,angle))
    return out


def dispatch_track(hand):
    """Independent projectile track until catch, rigid grip after catch.

    Uniform horizontal speed and constant downward acceleration in pixel/frame
    units. Catch exactly at the actual hand pin and orientation. The hand
    absorbs momentum; it need not maintain the free object's velocity.
    """
    x0,y0,a0=hand[CATCH]
    rows=[]
    for f in range(FRAMES+1):
        if f<CATCH:
            t=f-CATCH
            x,y,a=x0-17*t,y0+13*t+.35*t*t,a0-2.4*t
        else:x,y,a=hand[f]
        rows.append({'t':f/FPS,'x':x,'y':y,'rotation':a,'ease':'linear'})
    return rows


def validate(scene,folder):
    feet=[];depth=[];swing=[];joints=[];triangles=0;grips=[];angles=[];flight=[]
    boots={s:visible_ink(folder/(s+'-boot.png')) for s in SOLE}
    release=[]
    for f in range(FRAMES+1):
        w,_=scene.world_matrices(f/FPS)
        for l in scene.layers:
            if 'mesh' in l:
                m=l['mesh'];m.check_pose(m.deform(f/FPS,l['id'],w,scene.bind,IDENTITY));triangles+=len(m.triangles)
        for s in SOLE:
            sole=point(w[s+'-foot'],*SOLE[s]);expected=SOLE[s]
            for side,a,b,x in STEPS:
                if side!=s:continue
                if a<f<b:expected=None;swing.append(FLOOR-sole[1]);break
                if f>=b:expected=(x,FLOOR)
            if expected is not None:feet.append(math.dist(sole,expected))
            bm=w[s+'-boot'];depth.append(max(bm[1]*x+bm[3]*y+bm[5] for x,y in boots[s])-FLOOR)
            for a,b in ((s+'-thigh',s+'-shin'),(s+'-shin',s+'-foot'),(s+'-upper',s+'-lower'),(s+'-lower',s+'-hand')):
                joints.append(math.dist(point(w[a],*PIVOTS[b]),point(w[b],*PIVOTS[b])))
        pin=point(w['dispatch-control'],*PIN);h=point(w['right-hand'],*HAND)
        if f<=CATCH:flight.append(pin)
        if f>=CATCH:
            grips.append(math.dist(pin,h));ha,pa=(math.degrees(math.atan2(w[n][1],w[n][0])) for n in ('right-hand','dispatch-control'))
            angles.append(abs(math.remainder(pa-ha-CATCH_ANGLE_OFFSET,360)))
        elif f<=CATCH-2:release.append(math.dist(pin,h))
    if max(feet+joints+grips+angles)>1e-6 or min(swing)<0 or max(depth)>1.01:
        raise ValueError(f'pose constraint failed: planted {max(feet)} joint {max(joints)} grip {max(grips)} angle {max(angles)} lift {min(swing)} depth {max(depth)}')
    xstep=max(abs(b[0]-a[0]+17) for a,b in zip(flight,flight[1:]))
    yacc=max(abs(c[1]-2*b[1]+a[1]-.7) for a,b,c in zip(flight,flight[1:],flight[2:]))
    if max(xstep,yacc)>1e-6:raise ValueError('ballistic track discontinuity')
    # The declared local pin must be solid visible ink on BOTH drawings.
    with Image.open(folder/'dispatch.png') as im:p_alpha=im.getpixel(PIN)[3]
    with Image.open(folder/'hand-pinch.png') as im:h_alpha=im.getpixel(HAND)[3]
    if min(p_alpha,h_alpha)<128:raise ValueError('contact pin is not actual visible ink')
    if min(release)<20:raise ValueError('early grip before catch')
    # The final image is tested, including the viewport transform and
    # ordered alpha patches. The independent rendered hand and prop masks
    # must both visibly cover the actual registered grip from catch onward.
    alpha_checks=[]
    for f in (13,19,21,23,24,25,26,27,31,36,44,55,69,83,95):
        w,_=scene.world_matrices(f/FPS)
        cam_values=scene.camera.evaluate(f/FPS)
        cam_values['x']+=SIZE[0]/2;cam_values['y']+=SIZE[1]/2
        cam=matrix(cam_values,(SIZE[0]/2,SIZE[1]/2))
        p=point(cam,*point(w['dispatch-control'],*PIN))
        hand=scene.frame(f,layer_ids=['hand-art'],transparent=True).getchannel('A')
        prop=scene.frame(f,layer_ids=['dispatch'],transparent=True).getchannel('A')
        coord=tuple(round(q) for q in p)
        a=hand.getpixel(coord) if 0<=coord[0]<SIZE[0] and 0<=coord[1]<SIZE[1] else 0
        b=prop.getpixel(coord) if 0<=coord[0]<SIZE[0] and 0<=coord[1]<SIZE[1] else 0
        overlap=ImageChops.multiply(hand,prop).histogram()
        pixels=sum(overlap[128:])
        if f>=CATCH and min(a,b)<128:raise ValueError(f'rendered grip ink absent at frame {f}')
        if f<=19 and pixels:raise ValueError(f'premature rendered hand/prop overlap at frame {f}')
        alpha_checks.append({'frame':f,'hand_alpha':a,'prop_alpha':b,'overlap_opaque_pixels':pixels})
    return {'mesh_triangle_checks':triangles,'planted_checks':len(feet),'max_planted_error_px':max(feet),
            'max_boot_ink_depth_px':max(depth),'max_lift_px':max(swing),'max_joint_error_px':max(joints),
            'catch_frame':CATCH,'held_grip_checks':len(grips),'max_grip_error_px':max(grips),
            'max_grip_angle_error_deg':max(angles),'source_ink_alpha':[p_alpha,h_alpha],
            'flight_x_error_px_per_frame':xstep,'flight_y_acceleration_error_px_per_frame2':yacc,
            'min_separation_before_catch_minus_one_px':min(release),'rendered_contact_alpha':alpha_checks}


def build_from_source(source,target,ss=2):
    source=Path(source).resolve(strict=True);target=_target(target,folder=True)
    base=read_json(source);model=read_json(local_file(source.parent,'courier-refined-model-sheet.json'))
    if tuple(model['canvas'])!=SIZE or tuple(model['grip_bind'])!=HAND or any(math.dist(model['pivots'][n],p)>1e-7 for n,p in PIVOTS.items()):
        raise ValueError('expected original registered neutral courier model')
    if base.get('audio') or base.get('ik') or any('cels' in l for l in base['layers']):
        raise ValueError('expected neutral uncompiled source')
    scene,rec=prepare(base,model)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.windcatch-') as td:
        out=Path(td)/'project';out.mkdir()
        names={l['asset'] for l in base['layers'] if 'asset'in l and l['id'] not in ('stage-far','step-front','capsule-art')}
        names.update(a for bank in model['pose_states'].values() for a in bank.values())
        names.update(('face-bend-blink.png','face-inspect-blink.png','hand-open.png','hand-rest.png','hand-pinch.png'))
        for name in sorted(names):
            if Path(name).name!=name or Path(name).suffix.lower()!='.png':raise ValueError('expected local PNG art')
            shutil.copyfile(local_file(source.parent,name),out/name)
        stage(out,ss);dispatch(out,ss);scarf_tail(out,ss);curl_hand(out,ss);relief_face(out,ss)
        # Crop the four cel tails against a shared rectangle, preserving
        # the exact registration in the independent torso child layer.
        ns=[out/f'scarf-tail-{i}.png' for i in range(4)];boxes=[]
        for p in ns:
            with Image.open(p) as im:boxes.append(im.getbbox())
        box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
        for p in ns:
            with Image.open(p) as im:patch=im.crop(box)
            patch.save(p)
        next(l for l in scene['layers'] if l['id']=='scarf-tail')['transform']={'x':box[0],'y':box[1]}
        # First compile resolves the independent body/feet. Its authored
        # FK trajectory then defines the prop's held segment with no cycle.
        hand=hand_tracks(compile_acting(scene,rec))
        next(l for l in scene['layers'] if l['id']=='dispatch-control')['keyframes']=dispatch_track(hand)
        write(out/'base.json',scene);write(out/'acting.json',rec)
        compile_file(out/'base.json',out/'acting.json',out/'scene.json')
        write(out/'project.json',{'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},
                                  'shots':[{'id':'windcatch','scene':'scene.json','start':0,'end':FRAMES}]})
        s=Scene(out/'scene.json');p=Project(out/'project.json')
        if (p.size,p.fps,p.frames)!=(SIZE,FPS,FRAMES):raise ValueError('native clock differs')
        report=validate(s,out)
        report.update({'size':list(SIZE),'fps':FPS,'frames':FRAMES,'asset_pixels':s.total_pixels,
                       'native_samples':[{'frame':f,'sha256':sha(p.frame(f).tobytes())} for f in (0,13,19,23,24,31,36,55,77,95)]})
        write(out/'windcatch-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'


def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.windcatch-source-') as td:
        tmp=Path(td)
        for module,args in [('examples.courier_pickup_demo',[tmp/'pickup']),
            ('examples.courier_refinement_demo',[tmp/'pickup/courier-scene.json',tmp/'refined']),
            ('examples.courier_identity_reink',[tmp/'refined/courier-refined-scene.json',tmp/'identity'])]:
            p=subprocess.run([sys.executable,'-m',module,*map(str,args)],cwd=Path(__file__).resolve().parents[1],stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=600)
            if p.returncode:raise RuntimeError(module+' failed: '+p.stderr[-1600:])
        return build_from_source(tmp/'identity/courier-refined-scene.json',target,ss=ss)


def sheet(video,out):
    out=_target(out,folder=True);cols=5;rows=math.ceil(len(SAMPLES)/cols)
    im=Image.new('RGB',(216*cols,408*rows),'#19242d');dr=ImageDraw.Draw(im);n=0;hashes={};count=SIZE[0]*SIZE[1]*3
    proc=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'],
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        while True:
            data=proc.stdout.read(count)
            if not data:break
            if len(data)!=count or n>=FRAMES:raise ValueError('native frame mismatch')
            if n in SAMPLES:
                k=SAMPLES.index(n);x=k%cols*216;y=k//cols*408
                im.paste(Image.frombytes('RGB',SIZE,data).resize((216,384),Image.Resampling.LANCZOS),(x,y))
                dr.text((x+8,y+389),f'Frame {n:03}',fill='white');hashes[str(n)]=sha(data)
            n+=1
        proc.stdout.close()
        if proc.wait(timeout=30) or n!=FRAMES:raise ValueError('native decode failed')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.windcatch-sheet-') as td:
        p=Path(td)/'sheet.png';im.save(p);_rename_noreplace(p,out)
    return {'decoded_frames':n,'sample_rgb24_sha256':hashes,'sheet_sha256':sha(out.read_bytes())}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    b=s.add_parser('build');b.add_argument('out')
    e=s.add_parser('from-rig');e.add_argument('source');e.add_argument('out')
    q=s.add_parser('sheet');q.add_argument('video');q.add_argument('out')
    a=p.parse_args(argv)
    if a.action=='build':print(build(a.out))
    elif a.action=='from-rig':print(build_from_source(a.source,a.out))
    else:print(json.dumps(sheet(a.video,a.out),indent=2))


if __name__=='__main__':main()
