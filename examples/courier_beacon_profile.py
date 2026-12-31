"""A hand-inked, side-on close reaction within the original beacon finale."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.registered_ora import _snapshot
from examples import courier_beacon_gesture as gesture
from examples import courier_placement_reaction_story as story
from examples.courier_reaction_portrait import Art
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920)
FPS=24
FRAMES=54
INSERT_START=16
INSERT_END=40
INSERT_FRAMES=INSERT_END-INSERT_START
PRE=246
CUTS=[44,72,126,162,186,246,262,286]
NECK=(470,1030)
SAMPLES=(0,10,15,16,19,22,25,28,31,34,37,39,40,45,53)
INK='#25343b'
# The side-on key drawings share a fixed neck registration; each face contour
# is separately authored (not a rigid transform of the preceding drawing).
# Neutral, transition and lifted gaze have deliberately different eye, nose,
# mouth, chin and swept-fringe silhouettes.
POSES={
    'look': {
        'skin': C((333,410),(390,350,518,335,609,388),(663,420,687,482,698,548),
                  (704,579,698,600,711,624),(726,651,753,675,773,692),
                  (782,704,768,717,740,718),(732,730,738,748,739,756),
                  (740,771,726,781,724,790),(725,806,711,824,687,839),
                  (654,864,608,890,564,900),(521,898,456,868,407,818),
                  (350,782,313,713,301,642),(287,551,298,458,333,410)),
        'hair': C((305,695),(261,674,236,604,232,528),(218,416,253,310,330,269),
                  (380,234,434,223,473,227),(543,208,622,234,676,294),
                  (696,315,711,349,701,374),(717,401,708,446,695,483),
                  (681,478,662,454,644,435),(611,402,566,385,534,379),
                  (510,416,460,455,419,473),(389,506,378,545,367,597),
                  (351,620,334,640,323,676),(317,691,310,699,305,695)),
        'ear':(353,637),'eye':(545,608,665,637),'brow':(545,574,665,578),
        'nose':(759,704),'cheek':(587,733),'mouth':(705,769),'jaw':(564,900),
        'neck_top':(491,859),'eye_open':27,
    },
    'turn': {
        'skin': C((338,402),(408,337,532,333,620,380),(679,411,703,469,710,523),
                  (716,554,707,577,727,595),(744,615,765,633,783,648),
                  (792,659,779,674,755,676),(748,685,755,708,749,719),
                  (746,735,729,742,733,752),(736,767,725,786,697,802),
                  (666,825,619,848,576,860),(526,859,454,835,409,794),
                  (354,763,313,694,303,622),(288,538,301,450,338,402)),
        'hair': C((306,675),(263,654,237,588,233,511),(220,401,257,298,333,257),
                  (383,222,438,212,479,216),(549,194,634,219,687,279),
                  (708,301,722,334,710,359),(729,390,719,430,705,466),
                  (689,456,675,442,655,424),(620,393,575,373,546,369),
                  (520,408,468,443,426,463),(394,495,383,527,368,573),
                  (350,596,335,620,322,655),(315,670,309,682,306,675)),
        'ear':(363,615),'eye':(558,576,679,608),'brow':(559,546,680,546),
        'nose':(779,662),'cheek':(608,695),'mouth':(723,730),'jaw':(576,860),
        'neck_top':(504,827),'eye_open':36,
    },
    'lift': {
        'skin': C((343,390),(410,327,540,312,633,353),(688,379,719,434,725,489),
                  (728,520,719,546,743,564),(761,578,780,592,799,604),
                  (809,611,800,628,772,632),(762,640,770,662,763,670),
                  (763,686,746,694,750,703),(751,718,742,736,716,753),
                  (684,776,638,800,588,815),(537,819,472,805,418,768),
                  (358,735,318,669,305,598),(291,519,308,434,343,390)),
        'hair': C((307,650),(260,629,239,565,234,489),(220,379,259,280,339,240),
                  (389,204,450,197,487,201),(560,178,642,202,696,261),
                  (719,285,733,318,721,343),(739,374,730,414,719,446),
                  (699,435,683,417,663,402),(627,374,583,353,555,355),
                  (528,395,478,430,435,450),(401,481,390,512,375,550),
                  (358,575,338,596,324,632),(315,646,311,656,307,650)),
        'ear':(372,590),'eye':(574,538,690,573),'brow':(578,504,697,504),
        'nose':(799,617),'cheek':(620,654),'mouth':(736,682),'jaw':(588,815),
        'neck_top':(516,785),'eye_open':37,
    }
}
# Linked artist bank: head/base and separate facial ink may not disagree.
SCHEDULE=((0,'look','steady'),(4,'turn','wide'),(8,'lift','wide'),
          (13,'lift','half'),(15,'lift','blink'),(17,'lift','half'),
          (19,'lift','soft'))
RENDER_FRAMES=(0,3,4,7,8,12,13,15,17,19,23)


def sha(data):return hashlib.sha256(data).hexdigest()


def key(f,**values):return {'t':f/FPS,'ease':'smooth',**values}


def outline(a,im,path,col,edge=INK,width=4):
    a.shape(im,path,col,edge,width)


def body(a):
    """A new side-view coat drawing with turned shoulder, underarm and drape."""
    im=a.canvas()
    # Distant shoulder, then broad near sleeve turned away from camera.
    p=C((401,1021),(460,979,545,965,616,996),(676,1008,737,1049,781,1107),
        (836,1185,850,1324,865,1459),(896,1640,971,1814,1008,1947),
        (824,1953,338,1962,167,1951),(70,1768,77,1571,90,1418),
        (103,1258,159,1113,247,1072),(295,1048,359,1029,401,1021))
    a.grad(im,p,('#1f3a46','#3f666d'),'x',INK,6)
    a.shape(im,C((379,1040),(336,1071,299,1115,284,1190),(262,1320,300,1464,332,1566),
               (344,1694,342,1823,332,1944),(171,1950,91,1951,38,1931),
               (54,1736,48,1578,71,1406),(94,1246,153,1117,248,1071),
               (294,1050,338,1041,379,1040)),'#254450',INK,4)
    a.shape(im,C((162,1185),(130,1284,110,1427,125,1576),(145,1740,165,1848,184,1940),
               (220,1940,254,1940,286,1940),(279,1814,256,1710,246,1576),
               (230,1452,233,1331,253,1260),(270,1199,228,1163,162,1185)),'#456c72')
    a.shape(im,C((655,1040),(725,1083,773,1134,788,1196),(805,1281,799,1421,835,1545),
               (884,1689,934,1797,980,1940),(865,1940,803,1940,740,1940),
               (726,1743,688,1572,674,1435),(653,1294,659,1169,655,1040)),'#2a4b55')
    # Turned lapel, deep jacket placket and long seam.
    outline(a,im,C((534,1000),(577,1013,645,1035,691,1070),(673,1134,653,1192,633,1243),
                    (668,1265,692,1282,709,1293),(660,1378,614,1478,578,1586),
                    (565,1435,550,1300,530,1178),(513,1126,514,1064,534,1000)),
            '#315b65')
    outline(a,im,[(691,1070),(745,1142),(718,1243),(683,1215),(709,1293),
                  (578,1586),(555,1545),(633,1243)],'#19333f',INK,3)
    # Brown cross-body satchel strap and subtle stitch; perspective flares.
    strap=C((315,1051),(331,1042,354,1038,367,1039),
            (418,1130,469,1244,519,1351),(594,1509,668,1699,730,1930),
            (707,1932,675,1935,658,1930),(574,1697,510,1519,445,1380),
            (393,1266,340,1148,315,1051))
    a.grad(im,strap,('#554237','#9c7552'),'x',INK,4)
    a.taper(im,C((342,1060),(400,1205,486,1368,552,1523),
                  (603,1654,649,1804,693,1933)),'#c6a078',3,1)
    # Shoulder panel/seam and coat folds, staggered, not geometric tubes.
    for p,col,w in [
        (C((87,1397),(103,1249,183,1139,277,1098)),'#7ea19e',4.4),
        (C((292,1098),(249,1161,230,1215,232,1294)),'#9db0a6',3),
        (C((241,1337),(268,1438,297,1498,319,1582)),'#152e3b',4),
        (C((135,1543),(152,1663,193,1770,204,1852)),'#172f3b',5),
        (C((281,1734),(269,1804,277,1861,290,1934)),'#80a4a1',2.7),
        (C((693,1126),(740,1176,753,1225,766,1302)),'#a4b1a0',3),
        (C((623,1538),(615,1650,663,1782,686,1886)),'#18343f',4)]:
        a.taper(im,p,col,w,.7)
    for x,y in ((772,1451),(793,1597),(817,1744)):
        a.oval(im,(x-7,y-7,x+7,y+7),'#a2845b',INK,2)
        a.line(im,[(x-2,y-2),(x+2,y+2)],'#dbc092',1.5)
    return a.finish(im)


def scarf(a):
    """Separate re-inked folded collar and scarf, over the registered neck."""
    im=a.canvas()
    p=C((359,1000),(402,983,430,984,467,1005),(510,1028,551,988,582,979),
        (607,980,642,1003,657,1033),(642,1060,620,1086,589,1110),
        (549,1134,518,1139,481,1136),(430,1122,378,1088,359,1050),
        (351,1030,354,1013,359,1000))
    a.grad(im,p,('#92643e','#d1aa65'),'x',INK,4)
    outline(a,im,C((551,1081),(570,1086,584,1100,585,1118),
                    (570,1205,588,1294,611,1361),(584,1379,552,1367,534,1347),
                    (511,1280,496,1211,501,1154),(508,1116,526,1090,551,1081)),
            '#b88d4b')
    a.shape(im,C((515,1127),(529,1186,536,1294,554,1356),(543,1353,536,1349,531,1340),
               (511,1263,501,1200,501,1154),(503,1143,508,1134,515,1127)),'#886039')
    a.taper(im,C((373,1019),(404,1015,443,1045,481,1077),
                  (526,1110,575,1088,620,1047)),'#e6c88a',5,1.5)
    a.taper(im,C((395,1055),(431,1065,453,1097,479,1107)),'#674c36',4,1)
    a.taper(im,C((574,1108),(563,1206,583,1309,598,1348)),'#eed294',3,.7)
    return a.finish(im)


def head(a,pose):
    g=POSES[pose];im=a.canvas();ex,ey=g['ear'];jx,jy=g['jaw'];nx,ny=g['neck_top']
    # Neck connects beneath jaw to the same scarf pin in each drawing.
    p=C((nx-74,ny-50),(nx-31,ny-6,nx+64,ny-12,nx+100,ny-31),
        (nx+65,ny+35,559,945,587,1005),(553,1048,446,1089,383,1017),
        (423,961,430,920,nx-74,ny-50))
    a.grad(im,p,('#80564d','#bd8466'),'x',INK,4)
    a.shape(im,C((nx-58,ny-31),(nx-8,ny+6,nx+42,ny+23,nx+80,ny+1),
               (nx+25,ny+45,505,975,500,1029),(451,1038,416,1026,399,1016),
               (426,959,428,915,nx-58,ny-31)),'#79564f')
    # Back hair against neck beneath the cheek, then ear above face plane.
    outline(a,im,C((281,457),(236,519,249,647,273,735),(298,813,349,872,423,892),
                    (399,849,389,808,384,764),(364,642,340,515,281,457)),'#1b313e',INK,5)
    skin=g['skin'];a.grad(im,skin,('#bd836b','#eab386'),'x',INK,5)
    paint=a.canvas()
    # Hard cel shade from left; light side follows chin/cheek and nose.
    a.shape(paint,C((337,415),(298,452,296,523,326,582),(347,644,386,708,437,753),
                  (462,817,512,867,jx,jy),(513,jy+1,453,jy-24,399,jy-75),
                  (349,802,313,715,301,642),(286,547,301,458,337,415)),'#a87564')
    cx,cy=g['cheek'];px,py=g['nose']
    a.shape(paint,C((cx-58,cy-31),(cx-12,cy-62,cx+48,cy-53,cx+75,cy-29),
                  (cx+50,cy-7,cx+32,cy+15,cx+8,cy+9),(cx-19,cy+2,cx-38,cy-9,cx-58,cy-31)),'#e0a47e')
    a.shape(paint,C((px-80,py-75),(px-42,py-29,px-9,py-21,px+8,py-8),
                  (px+11,py+8,px-24,py+12,px-38,py+4),
                  (px-75,py-8,px-70,py-34,px-80,py-75)),'#c58b70')
    a.taper(paint,C((px-29,py+4),(px-45,py-4,px-56,py+1,px-61,py+9)),'#824f48',3,.7)
    a.taper(paint,C((cx-38,cy-16),(cx-12,cy-27,cx+10,cy-26,cx+24,cy-16)),'#efb992',2.2,.45)
    # Fine freckles and sparse beard ink on the jaw.
    for x,y in ((cx-24,cy-4),(cx-8,cy),(cx+7,cy-2),(cx+22,cy+4)):
        a.oval(paint,(x-1.1,y-1.1,x+1.1,y+1.1),'#a97160')
    for x,y in ((jx-17,jy-30),(jx+2,jy-23),(jx+20,jy-31),(jx+37,jy-37)):
        a.taper(paint,[(x-1,y+2),(x+1,y-2)],'#a8735e',1.6,.5)
    a.clip(im,paint,skin)
    ear=C((ex-9,ey-49),(ex-34,ey-66,ex-43,ey-24,ex-30,ey+13),
        (ex-22,ey+42,ex+17,ey+56,ex+29,ey+29),(ex+43,ey+3,ex+31,ey-38,ex+11,ey-47),
        (ex+2,ey-53,ex-2,ey-52,ex-9,ey-49))
    a.grad(im,ear,('#b27a67','#db9f7b'),'x',INK,3.5)
    a.taper(im,C((ex-17,ey-27),(ex-32,ey-2,ex-6,ey+25,ex+8,ey+37)),'#98675c',3.5,.8)
    a.taper(im,C((ex-7,ey-15),(ex+14,ey-32,ex+26,ey-11,ex+15,ey+10)),'#e8ae86',3,.6)
    a.oval(im,(ex-3,ey+30,ex+9,ey+42),'#d2ad70','#725c4a',2)
    # Swept dark hair has independent ink locks; style matches earlier courier.
    hair=g['hair'];a.grad(im,hair,('#182b38','#405961'),'x',INK,5.5)
    dy={'look':0,'turn':-13,'lift':-30}[pose]
    def D(start,*segments):
        return C((start[0],start[1]+dy),*(tuple(v+dy if i%2 else v for i,v in enumerate(seg)) for seg in segments))
    h=a.canvas()
    a.shape(h,D((257,470),(271,368,350,289,420,269),(384,306,360,355,353,400),
              (315,420,282,441,257,470)),'#34535f')
    a.shape(h,D((395,258),(465,228,568,230,636,265),(682,284,704,311,712,338),
              (666,300,621,284,565,275),(500,255,451,250,395,258)),'#4d6e75')
    a.shape(h,D((351,420),(381,343,418,293,465,267),(422,325,412,387,411,438),
              (380,478,366,527,354,566),(351,520,338,476,351,420)),'#2d4c58')
    for p,col,w in [
        (D((269,463),(294,344,371,286,433,272)),'#769899',3.6),
        (D((291,427),(330,354,388,307,452,284)),'#4f747d',3),
        (D((390,352),(432,302,479,275,519,264)),'#55777e',3.2),
        (D((482,246),(548,235,618,263,664,287)),'#92aaa4',4.4),
        (D((530,262),(602,269,671,297,696,329)),'#68898b',3.3),
        (D((560,308),(611,324,664,359,700,401)),'#405f6a',2.7),
        (D((292,510),(314,540,332,576,352,596)),'#597e83',2.8)]:
        a.taper(h,p,col,w,.65)
    a.clip(im,h,hair)
    # Rightmost illuminated edge remains separately controlled below.
    return a.finish(im)


def face(a,pose,expression):
    g=POSES[pose];im=a.canvas()
    x0,y0,x1,y1=g['eye'];w=x1-x0;cy=(y0+y1)/2
    mx,my=g['mouth'];bx0,by0,bx1,by1=g['brow']
    # Narrow profile eye with a small teal iris and different authored gaze.
    if expression=='blink':
        a.taper(im,C((x0,cy),(x0+w*.34,cy+7,x0+w*.68,cy+7,x1,cy-6)),
                '#483e3d',5.5,1.4)
    else:
        openness={'steady':.79,'wide':1.22,'half':.37,'soft':.82}[expression]*g['eye_open']
        top=cy-openness;low=cy+openness*.43
        shape=C((x0,cy),(x0+w*.30,top,x0+w*.71,top-6,x1,cy-7),
                (x0+w*.73,low-2,x0+w*.34,low+4,x0,cy))
        a.shape(im,shape,'#f2e4cd')
        pupil=a.canvas()
        cx=x0+w*({'steady':.68,'wide':.79,'half':.75,'soft':.77}[expression])
        py=cy-({'look':1,'turn':7,'lift':10}[pose])
        a.oval(pupil,(cx-18,py-23,cx+18,py+23),'#507a74','#2b4148',2.5)
        a.oval(pupil,(cx-9,py-16,cx+9,py+16),'#23363c')
        a.oval(pupil,(cx+2,py-17,cx+9,py-10),'#fff1c6')
        a.oval(pupil,(cx-6,py+3,cx-2,py+8),'#a6c1ae')
        a.clip(im,pupil,shape)
        a.taper(im,C((x0,cy),(x0+w*.30,top,x0+w*.71,top-6,x1,cy-7)),'#26373b',5.7,1.6)
        a.taper(im,C((x0+4,cy+1),(x0+w*.34,low+3,x0+w*.73,low-1,x1-2,cy-6)),'#985f51',2.6,.6)
        a.taper(im,C((x0+14,top+1),(x0+w*.37,top-11,x0+w*.70,top-14,x1-5,top-2)),'#9e6957',2.5,.6)
    lift={'wide':-4,'steady':1,'half':2,'blink':4,'soft':3}[expression]
    brow=C((bx0,by0+lift+6),(bx0+45,by0+lift-16,bx1-28,by1+lift-10,bx1,by1+lift+3),
          (bx1-26,by1+lift-1,bx0+40,by0+lift-3,bx0,by0+lift+10))
    a.shape(im,brow,'#473a37')
    a.taper(im,C((bx0+7,by0+lift+4),(bx0+45,by0+lift-9,bx1-29,by1+lift-6,bx1-5,by1+lift+1)),
            '#74574b',2.4,.5)
    if expression=='wide':
        # Lips part slightly in a silent intake of breath.
        a.shape(im,C((mx-30,my),(mx-14,my-7,mx+1,my-5,mx+12,my-3),
              (mx+6,my+5,mx-10,my+7,mx-30,my)),'#704e48')
        a.taper(im,C((mx-25,my+8),(mx-15,my+13,mx-3,my+11,mx+5,my+7)),'#dca17d',2.4,.65)
    else:
        a.taper(im,C((mx-30,my+(-4 if expression=='soft' else 1)),(mx-16,my-3,mx-1,my+3,mx+12,my-3)),'#7d514d',3.6,.8)
    return a.finish(im)


def rim_light(base,pose):
    """Artist-defined right-edge warm light, clipped by the actual face art."""
    # Broad soft direction from the rising beacon at upper-right; avoid
    # alpha loss at the hair/skin edge and never cover facial ink.
    alpha=base.getchannel('A');g=POSES[pose]
    layer=Image.new('RGBA',SIZE,(0,0,0,0))
    # Compute a small native mask in bbox instead of an arbitrary overlay.
    box=alpha.getbbox();src=base.load();dst=layer.load()
    for y in range(box[1],min(box[3],1050)):
        vert=max(0,1-abs((y-450)/700))
        if not vert:continue
        for x in range(max(box[0],500),box[2]):
            r,gc,b,a=src[x,y]
            if a==0:continue
            weight=max(0,min(1,(x-510)/260))*vert
            if not weight:continue
            edge=(x+7<SIZE[0] and src[x+7,y][3]<128) or (y>=7 and src[x,y-7][3]<128)
            if r>140 and r-gc>32:
                dst[x,y]=(255,220,157,round(a*(.75 if edge else .42)*weight))
            elif b>r and gc>r:
                dst[x,y]=(245,213,145,round(a*(.9 if edge else .24)*weight))
    if not layer.getbbox():raise ValueError('rim mask empty')
    return layer


def shoulder_light(a,coat,collar):
    im=a.canvas()
    for path,col,width in [
        (C((616,1002),(685,1025,741,1082,771,1133)),'#e0c18d',4),
        (C((658,1034),(644,1064,627,1087,598,1106)),'#f9da99',5),
        (C((575,1112),(561,1180,569,1242,583,1290)),'#f4d497',3)]:
        a.taper(im,path,col,width,1.1)
    result=a.finish(im)
    support=ImageChops.lighter(coat.getchannel('A'),collar.getchannel('A'))
    result.putalpha(ImageChops.multiply(result.getchannel('A'),support))
    if not result.getbbox():raise ValueError('coat/scarf light empty')
    return result


def backdrop(source,out):
    """Use the published original location, soften it and direct light right."""
    bg=Image.open(source).convert('RGB').filter(ImageFilter.GaussianBlur(11))
    # Retain the actual arch shapes, add darker shot grading and soft beam.
    bg=Image.blend(bg,Image.new('RGB',SIZE,'#102a38'),.48)
    sm=Image.new('L',(135,240)); pixels=sm.load()
    for y in range(240):
        for x in range(135):
            # Warm oval source with smooth edge. Not an invented glowing logo.
            r=((x-113)/52)**2+((y-43)/94)**2
            pixels[x,y]=round(145*max(0,1-r)**2)
    mask=sm.resize(SIZE,Image.Resampling.BICUBIC)
    warm=Image.new('RGB',SIZE,'#d5bd86')
    halo=Image.composite(warm,bg,mask)
    halo.convert('RGBA').save(out/'profile-background.png')


def author(out,background,ss=2):
    a=Art(ss)
    backdrop(background,out)
    coat=body(a);collar=scarf(a)
    coat.save(out/'profile-coat.png');collar.save(out/'profile-scarf.png')
    shoulder_light(a,coat,collar).save(out/'profile-shoulder-light.png')
    heads={}
    for pose in POSES:
        im=head(a,pose);heads[pose]=im
        if im.getpixel(NECK)[3]<224:raise ValueError('neck registration lost')
        im.save(out/f'profile-head-{pose}.png')
        rim_light(im,pose).save(out/f'profile-rim-{pose}.png')
    bank={}
    for _,pose,expression in SCHEDULE:
        name=f'profile-ink-{pose}-{expression}.png'
        if name in bank:continue
        im=face(a,pose,expression)
        outside=ImageChops.multiply(im.getchannel('A'),ImageChops.invert(heads[pose].getchannel('A'))).getextrema()[1]
        if outside>8:raise ValueError(f'facial ink leaves head silhouette: {pose}/{expression}: {outside}')
        im.save(out/name);bank[name]=outside
    contours=[heads[k].getchannel('A').point([0]*128+[255]*128) for k in POSES]
    changed=[sum(ImageChops.difference(a,b).histogram()[1:]) for a,b in zip(contours,contours[1:])]
    if min(changed)<3000:raise ValueError('distinct authored contours required')
    return {'head_silhouette_changed_pixels':changed,'neck_alpha':{p:im.getpixel(NECK)[3] for p,im in heads.items()},
            'registered_ink_max_outside_alpha':bank}


def scene_doc():
    # Slight separate torso and head motion in addition to the new drawn
    # angles; typography, artificial speed lines and shake are deliberately absent.
    layers=[{'id':'background','asset':'profile-background.png','z':-10},
      {'id':'body','pivot':list(NECK),'transform':{'x':NECK[0],'y':NECK[1]},
       'keyframes':[key(0,y=NECK[1]+8,rotation=1.3),key(8,y=NECK[1],rotation=.4),
                    key(17,y=NECK[1]-3,rotation=0),key(24,y=NECK[1],rotation=.5)]},
      {'id':'coat','parent':'body','asset':'profile-coat.png','z':0},
      {'id':'head','parent':'body','pivot':list(NECK),'transform':{'x':NECK[0],'y':NECK[1]},
       'keyframes':[key(0,rotation=1.2),key(4,rotation=-.8),key(8,rotation=-4.2),
                    key(16,rotation=-5.5),key(24,rotation=-4)]},
      {'id':'head-art','parent':'head','z':1,
       'cels':[{'t':f/FPS,'asset':f'profile-head-{p}.png'} for f,p,_ in SCHEDULE]},
      {'id':'rim','parent':'head','z':2,
       'cels':[{'t':f/FPS,'asset':f'profile-rim-{p}.png'} for f,p,_ in SCHEDULE],
       'keyframes':[key(0,opacity=.12),key(5,opacity=.25),key(10,opacity=.53),
                    key(16,opacity=.88),key(20,opacity=1),key(24,opacity=.8)]},
      {'id':'face-ink','parent':'head','z':3,
       'cels':[{'t':f/FPS,'asset':f'profile-ink-{p}-{e}.png'} for f,p,e in SCHEDULE]},
      {'id':'scarf','parent':'body','asset':'profile-scarf.png','z':4},
      {'id':'shoulder-light','parent':'body','asset':'profile-shoulder-light.png','z':5,
       'keyframes':[key(0,opacity=.08),key(7,opacity=.28),key(14,opacity=.65),key(20,opacity=.86),key(24,opacity=.72)]}]
    # A modest optical push, framed for the profile to look upper-right.
    return {'version':1,'canvas':{'width':SIZE[0],'height':SIZE[1],'fps':FPS,'duration':INSERT_FRAMES/FPS,
                                  'background':'#102a38'},
            'layers':layers,'camera':{'transform':{'scale':1.22,'x':-10,'y':170},
             'keyframes':[key(0,scale=1.22,x=-10,y=170),key(24,scale=1.275,x=-18,y=189)]}}


def revise_project(doc,profile):
    new=copy.deepcopy(doc);shots=new['shots'];wide=shots.pop()
    if wide.get('id')!='observatory-beacon' or wide.get('start')!=0 or wide.get('end')!=FRAMES:
        raise ValueError('expected exact v0.47 final beacon shot')
    shots.extend([
      {**wide,'end':INSERT_START},
      {'id':'beacon-profile','scene':profile,'start':0,'end':INSERT_FRAMES},
      {**wide,'id':'beacon-return','start':INSERT_END}])
    return new


def assemble(source,output,*,render_samples=True):
    source=Path(source).resolve();target=_target(output,folder=True);p=Project(source)
    if (p.frames,p.fps,p.size)!=(300,FPS,SIZE) or p.summary()['cuts']!=[44,72,126,162,186,246] or p.audio or p.audio_clips:
        raise ValueError('expected original exact silent v0.47 story clock')
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.beacon-profile-') as td:
        out=Path(td)/'story';out.mkdir();snapshot={}
        for shot in p.shots:
            path,_,_,blobs=_snapshot(shot.scene_path)
            base=path.parent.relative_to(source.parent)
            for name,data in blobs.items():
                rel=base/name
                if rel in snapshot and snapshot[rel]!=data:raise ValueError('shared source conflict')
                snapshot[rel]=data
        for rel,data in snapshot.items():
            dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        profile=out/'profile';profile.mkdir()
        report=author(profile,out/'close'/'reaction-background.png')
        story.write_json(profile/'profile-scene.json',scene_doc())
        after=Scene(profile/'profile-scene.json')
        doc=revise_project(json.loads(source.read_text()),'profile/profile-scene.json')
        story.write_json(out/'project.json',doc)
        story.write_json(out/'profile-project.json',{**doc,'shots':doc['shots'][-3:]})
        edited=Project(out/'project.json');local=Project(out/'profile-project.json')
        if edited.frames!=300 or edited.summary()['cuts']!=CUTS or local.frames!=FRAMES:
            raise ValueError('wrong cut/clock')
        report['sampled_unchanged_native_frames']=[]
        if render_samples:
            for f in (0,43,44,71,72,125,126,161,162,185,186,245,246,261,286,299):
                if p.frame(f).tobytes()!=edited.frame(f).tobytes():raise ValueError(f'original composed frame changed: {f}')
                report['sampled_unchanged_native_frames'].append(f)
        cels=[]
        for f in RENDER_FRAMES:
            frame=after.frame(f)
            cels.append({'local_frame':f,'rgba_sha256':sha(frame.tobytes()),
              'state':next((v[1:] for v in reversed(SCHEDULE) if v[0]<=f))})
        if len({v['rgba_sha256'] for v in cels})!=len(cels):raise ValueError('motion review frames must change')
        for rel,data in snapshot.items():
            if (source.parent/rel).read_bytes()!=data or (out/rel).read_bytes()!=data:
                raise ValueError('source closure changed')
        report.update({'source_closure_count':len(snapshot),
          'source_closure_sha256':sha(b''.join(str(r).encode()+b'\0'+hashlib.sha256(d).digest() for r,d in sorted(snapshot.items()))),
          'frames':300,'finale_frames':54,'insert_frames':INSERT_FRAMES,'cuts':CUTS,
          'review_frames':cels,'note':'Original manually drawn limited animation; no automatic anatomy or studio-quality claim.'})
        story.write_json(out/'profile-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'


def build(output):
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.beacon-profile-source-') as td:
        return assemble(gesture.build(Path(td)/'original'),target)


def sheet(video,out):
    out=_target(out,folder=True)
    if out.suffix.lower()!='.png':raise ValueError('fresh PNG required')
    grid=Image.new('RGB',(5*216,3*408),'#192229');d=ImageDraw.Draw(grid)
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
        '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    n=0;hashes={}
    try:
        while True:
            data=p.stdout.read(SIZE[0]*SIZE[1]*3)
            if not data:break
            if len(data)!=SIZE[0]*SIZE[1]*3 or n>=FRAMES:raise ValueError('unexpected frame')
            if n in SAMPLES:
                k=SAMPLES.index(n);x=(k%5)*216;y=(k//5)*408
                tile=Image.frombytes('RGB',SIZE,data);tile.thumbnail((216,384),Image.Resampling.LANCZOS)
                grid.paste(tile,(x,y));d.text((x+8,y+387),f'Finale frame {n:02d}',fill='white')
                hashes[str(n)]=sha(data)
            n+=1
        p.stdout.close()
        if p.wait(timeout=30) or n!=FRAMES:raise ValueError('complete native decode failed')
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.beacon-profile-sheet-') as td:
        path=Path(td)/'sheet.png';grid.save(path);_rename_noreplace(path,out)
    return {'decoded_frames':n,'sample_rgb24_sha256':hashes,'sheet_sha256':sha(out.read_bytes())}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('assemble');a.add_argument('project');a.add_argument('out')
    b=sub.add_parser('build');b.add_argument('out')
    s=sub.add_parser('sheet');s.add_argument('video');s.add_argument('out')
    args=parser.parse_args(argv)
    if args.cmd=='assemble':print(assemble(args.project,args.out))
    elif args.cmd=='build':print(build(args.out))
    else:print(json.dumps(sheet(args.video,args.out),indent=2))

if __name__=='__main__':main()
