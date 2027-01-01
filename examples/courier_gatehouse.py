"""Original full-body gatehouse acting: reach, brace, pull, release and step.

The previous published courier's registered anatomy is reused without
scaling individual limbs. The architecture, lever, lighting, scarf tails and
insert instrument are original native drawings. All scene data stays editable.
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

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from anime_engine.acting import compile_file
from anime_engine.core import Scene, IDENTITY, read_json, local_file
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples.courier_tucked_retrieval_demo import PIVOTS, SOLE, HAND, ROOT, curve
from examples.lockbox_insert_demo import Drawing, circle, arc
from examples.registration_portrait_demo import curve as C
from examples.courier_watchtower import glow
from examples.courier_balanced_place_demo import visible_ink

SIZE=(1080,1920)
FPS=24
FRAMES=144
CUTS=(48,72)
GRIP=(750,1110)
AXLE=(850,1250)
ANGLE=-25
CONTACT=(24,58)
STEPS=(("right",93,106,680),("left",112,125,475))
FLOOR=1666
INK='#26323d'
LIMITS={"upper":[-95,95],"lower":[-105,105],"hand":[-110,110]}
LEVER_KEYS=((0,0),(31,0),(39,-4),(47,-21),(52,ANGLE),(58,ANGLE),(FRAMES,ANGLE))
GATE_KEYS=((0,0),(52,0),(57,-8),(69,-410),(87,-1175),(94,-1320),(FRAMES,-1320))
SAMPLES=(0,11,20,24,31,39,47,48,54,62,71,72,84,93,99,106,112,119,125,136,143)


def sha(data):return hashlib.sha256(data).hexdigest()
def key(frame,**kw):return {'t':frame/FPS,'ease':'smooth',**kw}
def write(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n')
def save(d,im,p):d.ink.finish(im).save(p)
def layer(n,asset,z,**kw):return {'id':n,'asset':asset,'z':z,**kw}
def canvas(frames):return {'width':1080,'height':1920,'fps':FPS,'duration':frames/FPS,'background':'#203744'}


def gatehouse(out,ss):
    """Paint one tangible cool interior and warm exterior in separate planes."""
    d=Drawing(ss=ss);im=d.canvas()
    d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#172c3a','#50615f'))
    # Distant limestone terrace at sunrise through the arch. Aperture is
    # occluded by the stonework and moving gate, not separately animated.
    portal=[(700,1666),(700,620),(740,450),(845,365),(955,380),(1038,525),(1058,1666)]
    exterior=d.canvas()
    d.grad(exterior,[(682,350),(1080,350),(1080,1666),(682,1666)],('#f1c687','#9eb5a2'))
    for yy,col,dx in [(720,'#c39c76',0),(920,'#9c967e',26),(1110,'#758b7e',-18)]:
        d.shape(exterior,[(678,yy),(721,yy-48),(762,yy-37),(794,yy-110),(830,yy-59),
                         (867,yy-131),(900,yy-60),(930,yy-75),(966,yy-8),(1014,yy-62),
                         (1080,yy-46),(1080,1670),(678,1670)],col)
        d.line(exterior,[(714+dx,yy-31),(794+dx,yy-97),(830+dx,yy-51)],'#d1b589',2)
    d.grad(exterior,[(701,1310),(1050,1260),(1058,1666),(700,1666)],('#8e9a84','#c3b18a'))
    for x in (738,812,884,958,1037):
        d.line(exterior,[(x,1400),((x-870)*1.8+870,1666)],'#758c80',2.3)
    for y in (1470,1532,1620):
        d.line(exterior,[(690,y),(1060,y-13)],'#6d8378',3)
    aperture=d.canvas();d.shape(aperture,portal,'white')
    exterior.putalpha(ImageChops.multiply(exterior.getchannel('A'),aperture.getchannel('A')))
    im.alpha_composite(exterior)
    # Cool left wall, layered narrow windows and stone ribs with asymmetric
    # perspective, atmospheric recess and tactile broken join lines.
    for x0,x1 in [(95,220),(430,550)]:
        recess=C((x0,1170),(x0-3,830,x0-8,475,x0+7,328),
                 (x0+17,252,(x0+x1)/2-10,208,(x0+x1)/2,196),
                 (x1-14,243,x1-2,311,x1,346),(x1,634,x1+2,977,x1,1170))
        d.metal(im,recess,('#233b48','#314b56'),edge='#182b37',w=7)
        d.line(im,C((x0-6,1174),(x0-9,803,x0-9,480,x0+1,332),
                    (x0+11,250,(x0+x1)/2-20,203,(x0+x1)/2,191)),'#6c7776',4)
        d.grad(im,[(x0+19,379),(x1-13,358),(x1-10,1153),(x0+17,1158)],('#7b9398','#425a61'))
        for j in range(3):d.line(im,[(x0+19,515+183*j),(x1-12,505+183*j)],'#263e4b',5)
        d.line(im,[(x0+22,382),(x0+21,1158)],'#a3a59a',2)
    for x in (21,273,586):
        d.grad(im,[(x,0),(x+71,0),(x+64,1510),(x-14,1645)],('#3d555f','#243a46'),axis='x')
        d.line(im,[(x+6,10),(x-3,1510)],'#718080',3)
        d.line(im,[(x+68,0),(x+60,1510)],'#1c323f',8)
    for y in (385,690,995,1300,1500):
        for a,b in [(0,92),(224,267),(346,426),(555,582),(654,692)]:
            d.line(im,[(a,y+15),(b,y)],'#263f4b',5)
            d.line(im,[(a,y+20),(b,y+5)],'#617875',2)
    # Interior floor and lit threshold, level at the declared foot plane.
    d.grad(im,[(0,1530),(682,1570),(1060,1558),(1080,1920),(0,1920)],('#596968','#263c47'))
    # Visible exterior from threshold to floor y=1666 remains unclipped.
    d.grad(im,[(700,1550),(1060,1550),(1060,1666),(700,1666)],('#84927d','#b8ac83'))
    d.line(im,[(0,1666),(1080,1666)],'#b2a58e',5)
    d.line(im,[(0,1673),(1080,1673)],'#33454c',9)
    for y in (1745,1885):
        d.line(im,[(0,y+26),(1080,y-19)],'#1c323d',8)
        d.line(im,[(0,y+34),(1080,y-11)],'#687773',3)
    for x in (90,360,690,980):
        d.line(im,[(x,1668),(int((x-540)*2.3+540),1920)],'#293d47',5)
    save(d,im,out/'gatehouse.png')
    # The sliding gate is an independent editable drawing. Background
    # remains static; stone lintel covers the swept top of the gate.
    im=d.canvas()
    d.metal(im,[(695,285),(1060,285),(1060,1666),(695,1666)],('#384e51','#172e3b'),w=6,axis='x')
    for x in (716,780,844,908,972,1036):
        d.grad(im,[(x,300),(x+18,300),(x+18,1650),(x,1650)],('#6a7570','#233943'),'x')
        d.line(im,[(x+2,304),(x+2,1643)],'#8a8d7e',2)
    for y in (650,995,1380,1628):
        d.metal(im,[(697,y-12),(1058,y-12),(1058,y+15),(697,y+15)],('#7a7565','#32474a'),w=3)
        for x in (714,844,1040):
            d.oval(im,(x-4,y-4,x+4,y+4),'#bd9f70',INK,1.5)
    d.metal(im,circle(873,955,79),('#ba9d70','#625846'),w=4)
    d.metal(im,circle(873,955,62),('#405d63','#253945'),w=3)
    d.shape(im,[(873,907),(918,955),(873,1003),(828,955)],'#926d48','#d2b37b',2)
    d.line(im,[(873,907),(918,955)],'#e5c796',2)
    save(d,im,out/'portcullis.png')
    # Foreground arch masks the gate's vertical path; chalky bevels and
    # pinstripe mortar show mass and recess without clutter.
    im=d.canvas()
    d.grad(im,[(681,0),(1080,0),(1080,665),(1037,530),(955,380),(845,365),(740,450),(700,620),(681,675)],('#394d53','#283c46'))
    d.shape(im,[(648,0),(692,0),(711,571),(714,1666),(657,1666)],'#354a50','#233740',5)
    d.metal(im,[(1037,533),(1080,606),(1080,1666),(1037,1666)],('#6d776e','#43585a'),w=5,axis='x')
    d.line(im,C((696,1663),(696,1227,689,824,703,628),(721,487,767,398,847,363),
                (935,360,1011,435,1041,534),(1052,794,1052,1368,1051,1666)),'#73817a',10)
    d.line(im,C((676,1658),(671,1195,672,818,686,622),(708,474,752,387,845,347),
                (943,346,1024,431,1057,530)),'#253b44',6)
    for y in (725,970,1215,1465):
        d.line(im,[(657,y+5),(705,y-5)],'#223b45',5)
        d.line(im,[(658,y+9),(705,y-1)],'#667872',2)
    save(d,im,out/'arch.png')
    # Narrow shaft of warm daylight on the paving and foreground wall.
    im=d.canvas()
    d.shape(im,[(700,1550),(1040,1550),(1080,1920),(121,1920)],(255,201,118,46))
    d.shape(im,[(725,1550),(1010,1550),(900,1920),(285,1920)],(255,212,145,42))
    light=d.ink.finish(im).filter(ImageFilter.GaussianBlur(24))
    light.alpha_composite(glow((979,1080),(780,1070),'#f1bb73',66))
    light.save(out/'threshold-light.png')


def lever_art(out,ss):
    """Native amber lever and static support, with solid registered grip."""
    d=Drawing(ss=ss);im=d.canvas()
    # Stand is on the inner jamb, in front of the moving gate.
    d.metal(im,[(789,1108),(898,1081),(941,1130),(932,1450),(798,1485),(761,1434)],('#606e66','#344951'),w=4)
    d.metal(im,[(804,1122),(890,1103),(919,1140),(913,1435),(807,1460),(785,1427)],('#a49370','#3b555b'),w=3,axis='x')
    for r,col in [(80,'#d9b982'),(67,'#4e6260'),(50,'#253b45')]:
        d.oval(im,(AXLE[0]-r,AXLE[1]-r,AXLE[0]+r,AXLE[1]+r),col,INK,3)
    d.line(im,arc(*AXLE,73,185,320),'#ead6ab',3)
    for i in range(0,360,60):
        a=math.radians(i);x=AXLE[0]+63*math.cos(a);y=AXLE[1]+63*math.sin(a)
        d.oval(im,(x-4,y-4,x+4,y+4),'#998762',INK,1.5)
    # Small latch light, in the same position before or after activation.
    d.metal(im,circle(850,1350,34),('#b19d70','#645e50'),w=3)
    d.metal(im,circle(850,1350,25),('#526c6a','#314448'),w=3)
    save(d,im,out/'lever-stand.png')
    im=d.canvas()
    dx,dy=GRIP[0]-AXLE[0],GRIP[1]-AXLE[1];v=math.hypot(dx,dy);nx,ny=-dy/v,dx/v
    poly=[(AXLE[0]+nx*22,AXLE[1]+ny*22),(GRIP[0]+nx*12,GRIP[1]+ny*12),
          (GRIP[0]-nx*12,GRIP[1]-ny*12),(AXLE[0]-nx*22,AXLE[1]-ny*22)]
    d.metal(im,poly,('#dbc18e','#736247'),w=4,axis='x')
    d.line(im,[(AXLE[0]+nx*13,AXLE[1]+ny*13),(GRIP[0]+nx*6,GRIP[1]+ny*6)],'#ead4a4',3)
    for r,col in [(47,'#a88e66'),(37,'#b5b39a'),(23,'#635d4d')]:
        d.oval(im,(AXLE[0]-r,AXLE[1]-r,AXLE[0]+r,AXLE[1]+r),col,INK,3)
    # A bulbous leather handle with a solid central contact pin.
    x,y=GRIP
    knob=C((x-29,y+1),(x-35,y-15,x-18,y-34,x+1,y-30),
           (x+23,y-32,x+37,y-14,x+31,y+5),(x+29,y+22,x+5,y+32,x-10,y+22),
           (x-23,y+17,x-30,y+8,x-29,y+1))
    d.metal(im,knob,('#9d7961','#4a3c3d'),w=3,axis='x')
    d.line(im,C((x-23,y-5),(x-19,y-19,x-5,y-26,x+11,y-21)),'#d7b18a',3)
    d.line(im,C((x-25,y+7),(x-8,y+21,x+9,y+23,x+25,y+9)),'#463c3e',2.5)
    save(d,im,out/'lever.png')
    im=d.canvas()
    d.metal(im,circle(850,1350,25),('#ffdda0','#b47e41'),w=2)
    d.oval(im,(839,1334,848,1343),'#fff1be')
    save(d,im,out/'latch-light.png')


def scarf_tail(out,ss):
    """Four independently drawn soft scarf tails; common base under collar."""
    d=Drawing(ss=ss)
    poses=[(-8,9),(-28,-9),(-15,24),(-3,9)]
    for i,(dx,dy) in enumerate(poses):
        im=d.canvas()
        # The loose end lies behind left shoulder, shares the torso control,
        # and flicks with weight transfer rather than rotating like a lever.
        p=C((377,681),(354,702,315,716,276,735),
            (234+dx,747+dy,195+dx,769+dy,151+dx,814+dy),
            (171+dx,815+dy,208+dx,824+dy,235+dx,828+dy),
            (256+dx,795+dy,298,776,324,753),
            (353,732,378,714,397,707),(395,690,384,677,377,681))
        d.metal(im,p,('#b0986b','#6d6660'),w=2.8)
        d.shape(im,C((375,698),(330,734,286,746,251+dx,775+dy),
                     (218+dx,797+dy,184+dx,805+dy,162+dx,817+dy),
                     (181+dx,819+dy,209+dx,825+dy,235+dx,828+dy),
                     (265+dx,789+dy,297,776,324,753),(350,738,366,722,375,698)),'#7f725d')
        d.line(im,C((377,685),(335,717,294,729,267+dx,748+dy),
                   (223+dx,764+dy,192+dx,781+dy,161+dx,811+dy)),'#dac59a',2.6)
        for j in range(5):
            x=165+dx+15*j;y=817+dy+2*j
            d.line(im,[(x,y),(x-8,y+10)],'#c1a87e',1.8)
        save(d,im,out/f'scarf-tail-{i}.png')


def knots(layer_name,channel,bounds,speed,values):return curve(layer_name,channel,bounds,speed,values)

def recipe():
    """Body weight drives action; pin constraints independently solve contact."""
    def r(name,rows,limits=(-100,100),speed=180):return knots(name,'rotation',list(limits),speed,rows)
    curves=[
        knots("pelvis","x",[365,620],260,[(0,420),(8,420.8),(17,428),(24,442.4),(31,450.4),(39,437.6),(47,415.2),(52,405.6),(58,406.4),(67,408),(75,418.4),(85,435),(93,460),(106,525),(112,557),(125,580),(136,579),(144,579)]),
        knots("pelvis","y",[1110,1210],220,[(0,1122),(8,1122),(17,1141),(24,1147),(31,1159),(39,1168),(47,1168),(52,1168),(58,1168),(67,1168),(75,1159),(85,1143),(93,1158),(106,1149),(112,1160),(125,1133),(136,1127),(144,1127)]),
        r("torso",[(0,0),(8,-.9),(17,1.35),(24,4.5),(31,7.2),(39,4.05),(47,-1.8),(52,-4.95),(58,-4.5),(67,-2.7),(75,0),(85,3),(93,5),(106,4),(112,2),(125,4),(136,0),(144,0)],(-16,20),100),
        r("head",[(0,2),(8,5),(17,0),(24,-3),(31,-6),(39,-2),(47,3),(52,6),(58,5),(67,1),(75,-8),(85,-8),(93,-3),(106,-5),(112,-4),(125,-5),(136,-2),(144,-2)],(-12,12),150),
        r("right-upper",[(0,0),(9,0),(17,-18),(24,-5),(31,0),(39,0),(47,0),(52,0),(58,0),(67,5),(75,4),(85,4),(93,3),(106,4),(112,4),(125,4),(136,3),(144,3)]),
        r("right-lower",[(0,4),(9,4),(17,24),(24,36),(31,35),(39,28),(47,20),(52,16),(58,16),(67,48),(75,67),(85,76),(93,76),(106,78),(112,76),(125,76),(136,72),(144,72)]),
        r("right-hand",[(0,0),(9,0),(17,-8),(24,-14),(31,-9),(39,-9),(47,-10),(52,-8),(58,-8),(67,-26),(75,-35),(85,-38),(93,-38),(106,-38),(112,-38),(125,-38),(136,-34),(144,-34)]),
        r("left-upper",[(0,0),(8,1),(17,-2),(24,8),(31,12),(39,6),(47,-9),(52,-12),(58,-10),(67,-8),(75,-3),(85,3),(93,-5),(106,7),(112,-5),(125,6),(136,0),(144,0)],(-20,20),100),
        r("left-lower",[(0,0),(8,-3),(17,-5),(24,-7),(31,-10),(39,-8),(47,-14),(52,-18),(58,-17),(67,-10),(75,-6),(85,-1),(93,-4),(106,-2),(112,-5),(125,-2),(136,0),(144,0)],(-25,10),100),
        r("left-hand",[(0,0),(17,4),(31,6),(47,-4),(52,-7),(58,-5),(75,0),(85,1),(93,2),(106,-2),(125,0),(144,0)],(-12,14),60),
        knots("ground-shadow","x",[390,620],260,[(0,420),(24,438),(31,446),(52,418),(58,418),(75,423),(93,460),(106,525),(112,551),(125,578),(144,578)]),
        knots("ground-shadow","scale",[.8,1.35],2,[(0,1),(31,1.04),(52,1.17),(58,1.17),(75,1),(93,1.08),(106,1.05),(112,1.12),(125,1.0),(144,1)])
    ]
    # Feet stay planted during the pull, then two short staggered side
    # approach steps; legs use actual published articulated skin weights.
    gait={"feet":{s:{"thigh":s+"-thigh","shin":s+"-shin","foot":s+"-foot",
          "sole":list(SOLE[s]),"point":list(SOLE[s]),"bend":bend,"joint_limits":LIMITS}
          for s,bend in (("left",-1),("right",1))},"steps":[
          {"foot":s,"start_frame":a,"end_frame":b,"point":[x,FLOOR],"lift":34 if s=="right" else 28,"pitch":-3 if s=="right" else 3}
          for s,a,b,x in STEPS]}
    grip={"upper":"right-upper","lower":"right-lower","hand":"right-hand",
          "follow":{"layer":"lever-control","point":list(GRIP)},"hand_point":list(HAND),
          "orientation_offset":0,"bend":1,"start_frame":16,"end_frame":68,
          "fade_in_frames":8,"fade_out_frames":10,"joint_limits":LIMITS}
    return {"version":1,"inbetweens":curves,"grounded_gait":gait,"fk_grips":[grip]}


def prepare_scene(base,model):
    """Discard only old prop/stage tracks and attach the new location."""
    base=copy.deepcopy(base);base['canvas']=canvas(FRAMES)
    base.pop('audio',None);base.pop('camera',None)
    base['layers']=[l for l in base['layers'] if l['id'] not in {'stage-far','step-front','capsule-art','capsule-control'}]
    ids={l['id']:l for l in base['layers']}
    for n,p in PIVOTS.items():
        if math.dist(ids[n]['pivot'],p)>1e-7:raise ValueError('source pivot differs: '+n)
        ids[n].pop('keyframes',None)
    ids['ground-shadow'].update(pivot=[420,1664],transform={'x':420,'y':1664})
    # Local fixed instrument stands behind actual actor and in front of gate;
    # moving handle sits under actual contact hand layer, never over fingers.
    light=[key(0,opacity=0),key(52,opacity=0),key(60,opacity=.17),key(72,opacity=.65),key(87,opacity=1),key(FRAMES,opacity=1)]
    latch=[key(0,opacity=0),key(51,opacity=0),key(54,opacity=1),key(FRAMES,opacity=1)]
    base['layers'] += [
        layer('gatehouse','gatehouse.png',-30),
        layer('portcullis','portcullis.png',-29,keyframes=[key(f,y=y) for f,y in GATE_KEYS]),
        layer('arch','arch.png',-28),
        layer('threshold-light','threshold-light.png',15,keyframes=light),
        layer('lever-stand','lever-stand.png',-9),
        layer('latch-light','latch-light.png',-8,keyframes=latch),
        {'id':'lever-control','pivot':list(AXLE),'transform':{'x':AXLE[0],'y':AXLE[1]},
         'keyframes':[key(f,rotation=a) for f,a in LEVER_KEYS]},
        layer('lever','lever.png',9,parent='lever-control'),
        {'id':'scarf-tail','parent':'torso','z':0,'cels':[{'t':f/FPS,'asset':f'scarf-tail-{i}.png'} for f,i in ((0,0),(12,3),(23,0),(37,1),(49,2),(61,1),(74,3),(89,1),(102,2),(115,1),(128,2),(138,3))]},
    ]
    # Moving sleeve compressed cel uses same alpha/mesh geometry under its
    # independent visibility controls. Both stay exclusive for the shot.
    for n,start in (('right-sleeve-neutral-visibility',1),('right-sleeve-bend-visibility',0)):
        ids[n]['transform']['opacity']=start
        ids[n]['keyframes']=[{'t':0,'opacity':start,'ease':'hold'},{'t':18/FPS,'opacity':1-start,'ease':'hold'},
                             {'t':75/FPS,'opacity':start,'ease':'hold'}]
    bank=copy.deepcopy(model['pose_states'])
    bank['bend-blink']={**bank['bend'],'face-art':'face-bend-blink.png'}
    bank['inspect-blink']={**bank['inspect'],'face-art':'face-inspect-blink.png'}
    body=((0,'upright'),(9,'anticipate'),(18,'inspect'),(24,'bend'),(32,'inspect'),(34,'inspect-blink'),(36,'inspect'),(39,'inspect'),
          (44,'bend'),(54,'bend-blink'),(57,'bend'),(68,'inspect'),(75,'anticipate'),
          (85,'upright'),(101,'anticipate'),(119,'inspect'),(129,'inspect-blink'),(132,'anticipate'))
    hands={s:'hand-'+s+'.png' for s in ('rest','open','pinch')}
    hand_state=((0,'rest'),(15,'open'),(24,'pinch'),(59,'open'),(79,'rest'))
    events={}
    for f,s in body:events.setdefault(f,{})['sets']={'body':s}
    for f,s in hand_state:events.setdefault(f,{})['cels']={'hand-art':{'state':s}}
    rec=recipe();rec['performance']={'states':{'hand-art':hands},'cel_sets':{'body':bank},
                    'cues':[{'frame':f,**e} for f,e in sorted(events.items())]}
    base['camera']={'keyframes':[key(0,scale=1.025,x=0,y=0),key(31,scale=1.045,x=-8,y=-2),
                                key(58,scale=1.035,x=-4,y=0),key(85,scale=1.015,x=-2,y=0),
                                key(FRAMES,scale=1.005,x=-2,y=0)]}
    return base,rec


def gear_assets(out,ss):
    """Draw an actual large cog and brass lock follower, not a crop."""
    d=Drawing(ss=ss);im=d.canvas()
    d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#192b37','#405553'))
    case=[(92,340),(890,290),(1008,417),(1003,1490),(896,1588),(100,1620),(64,1520)]
    d.metal(im,case,('#ae9674','#584f4a'),w=9,axis='x')
    inner=[(141,388),(860,333),(953,437),(950,1469),(875,1540),(144,1574),(112,1505)]
    d.metal(im,inner,('#516a6c','#213843'),w=6)
    for y in (410,1490):
        for x in (155,900):
            d.metal(im,circle(x,y,18),('#b5a17d','#625e4e'),w=2)
            d.line(im,[(x-6,y+5),(x+6,y-5)],'#39484a',2)
    # Visible rack guides capture vertical steel strip.
    d.metal(im,[(735,425),(927,406),(933,1480),(741,1497)],('#728278','#31454b'),w=6)
    d.shape(im,[(784,436),(880,425),(884,1470),(788,1481)],'#203643',INK,4)
    d.line(im,[(752,452),(755,1465)],'#aec0ac',3)
    d.line(im,[(915,435),(919,1469)],'#899689',3)
    # Circular counterweight/dial engraved on actual housing.
    for r,col in [(320,'#415a5d'),(286,'#77887b'),(267,'#203740')]:
        d.oval(im,(450-r,950-r,450+r,950+r),col,INK,5)
    d.line(im,arc(450,950,313,189,333),'#c6c5a5',4)
    # Wear scratches, two braces and supporting bolts.
    for x,y in ((192,540),(208,1358),(682,493),(659,1425)):
        d.shape(im,[(x-24,y-12),(x+20,y-26),(x+40,y+28),(x-9,y+42)],'#a99a7d',INK,3)
        d.oval(im,(x-5,y-5,x+10,y+10),'#5c6866',INK,2)
    save(d,im,out/'gear-case.png')
    im=d.canvas()
    # 24 separate toothed shoulders, carved spokes and warm bevel edges.
    cx,cy=450,950;pts=[]
    for k in range(24):
        for off,r in ((0,253),(.18,280),(.72,280),(.91,253)):
            a=math.tau*(k+off)/24;pts.append((cx+r*math.cos(a),cy+r*math.sin(a)))
    d.metal(im,pts,('#e0c58d','#776142'),w=5,axis='x')
    d.metal(im,circle(cx,cy,237),('#586e69','#31464a'),w=5)
    # Each relief spoke is an actual separately drawn plane, not a fog ring.
    for k in range(6):
        a=math.tau*k/6
        def p(r,t):return(cx+r*math.cos(a+t),cy+r*math.sin(a+t))
        outline=[p(92,-.24),p(218,-.12),p(226,.08),p(92,.26)]
        d.metal(im,outline,('#d2b17a','#7d6a4c'),w=3,axis='x')
        d.line(im,[p(103,-.21),p(211,-.10)],'#e8cf9b',3)
    d.metal(im,circle(cx,cy,94),('#cbb382','#685d4c'),w=4)
    d.metal(im,circle(cx,cy,61),('#718781','#394e52'),w=3)
    d.shape(im,[(cx,cy-35),(cx+31,cy-17),(cx+31,cy+17),(cx,cy+35),(cx-31,cy+17),(cx-31,cy-17)],'#aa9978',INK,3)
    d.line(im,arc(cx,cy,87,198,323),'#f2d8a6',3)
    save(d,im,out/'cog.png')
    im=d.canvas()
    # Actual toothed rack slides behind fixed guide; top-clipping cap below.
    for y in range(80,1760,70):
        d.metal(im,[(736,y),(806,y),(807,y+39),(720,y+39),(704,y+25),(704,y+10)],('#bda779','#6f6e5b'),w=3)
    d.metal(im,[(762,45),(882,45),(882,1800),(762,1800)],('#9f9171','#545f5c'),w=4,axis='x')
    d.line(im,[(775,55),(775,1790)],'#d3c5a0',4)
    for y in range(110,1770,92):
        d.line(im,[(794,y),(850,y)],'#657674',3)
    save(d,im,out/'rack.png')
    im=d.canvas()
    for y in (405,1483):
        d.metal(im,[(718,y-35),(936,y-47),(958,y+53),(710,y+68)],('#a6a894','#3b565c'),w=5)
        d.line(im,[(730,y-25),(930,y-35)],'#cbc9ae',4)
    # Crop the rack beyond the mechanism opening using solid housing edges.
    d.shape(im,[(690,0),(980,0),(958,355),(718,370),(690,405)],'#2a424c',INK,5)
    d.shape(im,[(710,1543),(958,1536),(986,1920),(670,1920)],'#273d47',INK,5)
    save(d,im,out/'rack-caps.png')


def gear_scene():
    # Matches release of gate at f52: mechanism is already loading at f48,
    # accelerates after lock release, and hands off while still rising.
    angles=((0,0),(4,-3),(9,-14),(15,-39),(24,-76))
    return {'version':1,'canvas':canvas(24),'layers':[
        layer('gear-case','gear-case.png',0),
        layer('rack','rack.png',1,keyframes=[key(f,y=426+267*math.radians(a)) for f,a in angles]),
        layer('cog','cog.png',2,pivot=[450,950],transform={'x':450,'y':950},
              keyframes=[key(f,rotation=a) for f,a in angles]),
        layer('rack-caps','rack-caps.png',3),
    ],'camera':{'keyframes':[key(0,scale=1.15,x=-9,y=0),key(24,scale=1.20,x=-10,y=2)]}}



def check_gear(scene):
    # Rack displacement must equal pitch-circle travel through every frame,
    # not merely share endpoints. Check the evaluated transforms.
    errors=[]
    for f in range(scene.frames+1):
        world,_=scene.world_matrices(f/FPS)
        m=world['cog'];a=math.atan2(m[1],m[0])
        y=point(world['rack'],0,0)[1]
        errors.append(abs(y-(426+267*a)))
    if max(errors)>1e-6:raise ValueError('rack slips relative to cog pitch')
    return {'pitch_radius_px':267,'samples':len(errors),'max_pitch_travel_error_px':max(errors)}


def crop_registration(scene,folder):
    """Drop only transparent margins of newly authored affine sprites.

    Every scarf drawing shares one union rectangle. Translating the child
    transform by its source origin restores the original native coordinates;
    mesh artists' source pixels and joint controls are never cropped.
    """
    groups={
        'portcullis':['portcullis.png'],'arch':['arch.png'],
        'lever-stand':['lever-stand.png'],'latch-light':['latch-light.png'],
        'lever':['lever.png'],'scarf-tail':[f'scarf-tail-{i}.png' for i in range(4)],
    }
    origins={}
    ids={l['id']:l for l in scene['layers']}
    for ident,names in groups.items():
        bounds=[]
        for name in names:
            with Image.open(folder/name) as im:bounds.append(im.getchannel('A').getbbox())
        if any(b is None for b in bounds):raise ValueError('empty registered sprite')
        box=(min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds))
        x,y=box[:2];origins[ident]=[x,y]
        for name in names:
            with Image.open(folder/name) as im:patch=im.crop(box)
            patch.save(folder/name)
        layer=ids[ident]
        layer['transform']={**layer.get('transform',{}),'x':x,'y':y}
        if ident=='portcullis':
            for k in layer['keyframes']:k['y']+=y
    return origins

def inspect_motion(scene,src,origins):
    """Check actual native rig/ink registration, mechanical and sole contact."""
    def alpha(path,pt):
        with Image.open(path) as im:return im.getpixel(tuple(map(round,pt)))[3]
    pins={'hand':alpha(src/'hand-pinch.png',HAND),'lever':alpha(src/'lever.png',tuple(a-b for a,b in zip(GRIP,origins['lever'])))}
    for s in SOLE:pins[s+'-sole']=alpha(src/(s+'-boot.png'),SOLE[s])
    if min(pins.values())<128:raise ValueError('visible source registration missing')
    ink={s:visible_ink(src/(s+'-boot.png')) for s in SOLE}
    hand_ink={s:visible_ink(src/('hand-'+s+'.png')) for s in ('open','rest')};release_clearance=[]
    planted=[];grips=[];joint=[];depth=[];swing=[];orient=[];gate_y=[];lever=[];pelvis=[];triangles=0
    for f in range(FRAMES+1):
        w=scene.world_matrices(f/FPS)[0]
        for l in scene.layers:
            if 'mesh' in l:
                m=l['mesh'];dest=m.deform(f/FPS,l['id'],w,scene.bind,IDENTITY)
                m.check_pose(dest);triangles+=len(m.triangles)
        for s in SOLE:
            sole=point(w[s+'-foot'],*SOLE[s]);expected=tuple(SOLE[s])
            for side,a,b,x in STEPS:
                if s!=side:continue
                if a<f<b:expected=None;swing.append(FLOOR-sole[1]);break
                if f>=b:expected=(x,FLOOR)
            if expected is not None:planted.append(math.dist(sole,expected))
            bm=w[s+'-boot'];depth.append(max(bm[1]*x+bm[3]*y+bm[5] for x,y in ink[s])-FLOOR)
            for a,b in ((s+'-thigh',s+'-shin'),(s+'-shin',s+'-foot'),(s+'-upper',s+'-lower'),(s+'-lower',s+'-hand')):
                joint.append(math.dist(point(w[a],*PIVOTS[b]),point(w[b],*PIVOTS[b])))
        if CONTACT[0]<=f<=CONTACT[1]:
            h,l=w['right-hand'],w['lever-control']
            grips.append(math.dist(point(h,*HAND),point(l,*GRIP)))
            orient.append(abs(math.remainder(math.degrees(math.atan2(h[1],h[0])-math.atan2(l[1],l[0])),360)))
        # Do not allow the relaxed hand to pass back over the knob when
        # stepping toward the exit. This checks the actual visible hand
        # contour rather than trusting a distant grip marker.
        if f>=CUTS[1]:
            h=w['right-hand'];knob=point(w['lever-control'],*GRIP)
            release_clearance.append(min(math.dist(point(h,*xy),knob) for xy in hand_ink['open' if f<79 else 'rest']))
        gate_y.append(point(w['portcullis'],0,0)[1]-origins['portcullis'][1])
        lever.append(math.degrees(math.atan2(w['lever-control'][1],w['lever-control'][0])))
        pelvis.append(point(w['pelvis'],*ROOT))
    if max(planted+grips+joint)>1e-6 or max(orient)>1e-6 or min(swing)<0 or max(depth)>1.01:
        raise ValueError('contact/boot clearance failed')
    if min(release_clearance)<40:raise ValueError('released hand re-enters handle silhouette')
    if any(y!=0 for y in gate_y[:53]) or gate_y[-1]!=-1320 or abs(lever[52]-ANGLE)>1e-6:
        raise ValueError('mechanical causality failed')
    return {'pin_alpha':pins,'planted_checks':len(planted),'max_planted_error_px':max(planted),
            'max_boot_ink_depth_px':max(depth),'max_lift_px':max(swing),'max_joint_gap_px':max(joint),
            'mesh_triangle_checks':triangles,'released_hand_ink_checks':len(release_clearance),'min_released_hand_ink_to_knob_px':min(release_clearance),'grip_checks':len(grips),'max_grip_error_px':max(grips),'max_grip_angle_error_deg':max(orient),
            'gate_release_frame':52,'gate_final_y':gate_y[-1],'lever_angle_deg':lever[52],
            'pelvis_range_x_px':[min(x for x,y in pelvis),max(x for x,y in pelvis)],
            'pelvis_range_y_px':[min(y for x,y in pelvis),max(y for x,y in pelvis)],
            'note':'Original limited stylized action; geometry is not anatomy or dynamics.'}


def build_from_source(source,target,ss=2,*,samples=True):
    """Build from the published original neutral rig and its source bank."""
    source=Path(source).resolve(strict=True);target=_target(target,folder=True)
    base=read_json(source);model=read_json(local_file(source.parent,'courier-refined-model-sheet.json'))
    if tuple(model['canvas'])!=SIZE or any(math.dist(model['pivots'][n],p)>1e-7 for n,p in PIVOTS.items()):
        raise ValueError('expected the original native registered courier model')
    expected={pose:{'torso-art':f'torso-{pose}.png','head-art':f'head-{pose}.png','face-art':f'face-{pose}.png'} for pose in ('upright','anticipate','bend','inspect')}
    if model['pose_states']!=expected or tuple(model['grip_bind'])!=HAND:
        raise ValueError('expected the original four-pose courier bank')
    if (base['canvas']['width'],base['canvas']['height'])!=SIZE or base.get('ik') or base.get('audio') or any('cels'in l for l in base['layers']):
        raise ValueError('use the neutral original registered rig, not a compiled action')
    scene,rec=prepare_scene(base,model)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.gatehouse-') as td:
        out=Path(td)/'project';out.mkdir();wide=out/'wide';wide.mkdir();gears=out/'gears';gears.mkdir()
        # Copy only the known original artwork bank and the declared body art.
        names={l['asset'] for l in base['layers'] if 'asset'in l and l['id'] not in ('stage-far','step-front','capsule-art')}
        names.update(a for bank in model['pose_states'].values() for a in bank.values())
        names.update(('face-bend-blink.png','face-inspect-blink.png','hand-open.png','hand-rest.png','hand-pinch.png'))
        for name in sorted(names):
            if Path(name).name!=name or Path(name).suffix.lower()!='.png':raise ValueError('expected local named PNG art')
            shutil.copyfile(local_file(source.parent,name),wide/name)
        gatehouse(wide,ss);lever_art(wide,ss);scarf_tail(wide,ss);gear_assets(gears,ss)
        origins=crop_registration(scene,wide)
        write(wide/'base.json',scene);write(wide/'acting.json',rec);compile_file(wide/'base.json',wide/'acting.json',wide/'scene.json')
        write(gears/'scene.json',gear_scene())
        doc={'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},'shots':[{'id':'brace-and-pull','scene':'wide/scene.json','start':0,'end':48},
               {'id':'mechanism','scene':'gears/scene.json','start':0,'end':24},{'id':'threshold','scene':'wide/scene.json','start':72,'end':FRAMES}]}
        write(out/'project.json',doc)
        p=Project(out/'project.json');s=Scene(wide/'scene.json')
        if (p.size,p.fps,p.frames,p.summary()['cuts'])!=(SIZE,FPS,FRAMES,list(CUTS)):raise ValueError('project timeline differs')
        report=inspect_motion(s,wide,origins);report['mechanism']=check_gear(Scene(gears/'scene.json'));report['cropped_asset_origins']=origins;report['decoded_wide_asset_pixels']=s.total_pixels
        if samples:
            selected=(0,20,24,39,47,48,62,71,72,84,99,119,143)
            report['samples']=[{'frame':f,'sha256':sha(p.frame(f).tobytes())} for f in selected]
            if len({x['sha256'] for x in report['samples']})!=len(selected):raise ValueError('duplicate motion samples')
        report.update({'frames':FRAMES,'fps':FPS,'size':list(SIZE),'cuts':list(CUTS)})
        write(out/'gatehouse-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'


def build(target,ss=2):
    """Reproduce without private media, prior JSON or previously saved frames."""
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-gate-art-') as td:
        tmp=Path(td)
        # Isolate each native generator so its large supersample images are
        # released before the next drawing stage.
        for module,args in [('examples.courier_pickup_demo',[tmp/'pickup']),
            ('examples.courier_refinement_demo',[tmp/'pickup/courier-scene.json',tmp/'refined']),
            ('examples.courier_identity_reink',[tmp/'refined/courier-refined-scene.json',tmp/'identity'])]:
            argv=[sys.executable,'-m',module,*map(str,args)]
            p=subprocess.run(argv,cwd=Path(__file__).resolve().parents[1],stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=600)
            if p.returncode:raise RuntimeError(module+' failed: '+p.stderr[-1600:])
        return build_from_source(tmp/'identity/courier-refined-scene.json',target,ss=ss)


def sheet(video,out):
    """Decode the entire 144-frame MP4; sample actual action beats."""
    out=_target(out,folder=True);columns=5;rows=math.ceil(len(SAMPLES)/columns)
    grid=Image.new('RGB',(216*columns,408*rows),'#19242d');d=ImageDraw.Draw(grid)
    proc=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'],
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    n=0;hashes={};count=SIZE[0]*SIZE[1]*3
    try:
        while True:
            data=proc.stdout.read(count)
            if not data:break
            if len(data)!=count or n>=FRAMES:raise ValueError('unexpected native frame')
            if n in SAMPLES:
                k=SAMPLES.index(n);x=(k%columns)*216;y=(k//columns)*408
                tile=Image.frombytes('RGB',SIZE,data).resize((216,384),Image.Resampling.LANCZOS)
                grid.paste(tile,(x,y));d.text((x+8,y+389),f'Frame {n:03}',fill='white');hashes[str(n)]=sha(data)
            n+=1
        proc.stdout.close()
        if proc.wait(timeout=30) or n!=FRAMES:raise ValueError('native decode failed')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.gatehouse-sheet-') as td:
        p=Path(td)/'sheet.png';grid.save(p);_rename_noreplace(p,out)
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
