"""Original courier close-up: independently inked portrait angles and phoneme banks.

All paths are authored at native coordinates, not a scaled raster. Separate
head, eye, brow, mouth, sleeve/hand, capsule and stage art is editable.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,math,tempfile
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw,ImageFilter
from anime_engine.core import Scene
from anime_engine.mesh_strip import strip_mesh,_verify
from anime_engine.project_bundle import _target,_rename_noreplace
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing

W,H,FPS=1080,1920,24
PIVOTS={'torso':(540,1520),'head':(540,950),'right-upper':(710,1080),
 'right-lower':(830,1270),'right-hand':(700,1430),'left-upper':(350,1080),
 'left-lower':(250,1280),'left-hand':(370,1450),'capsule-control':(585,1426)}
GRIP=(625,1350)
CROPS={'eyes':(340,540,735,710),'brows':(340,490,735,605),'mouth':(455,755,700,875)}
POSES=('attentive','front');EYES=('open','down','half','closed','side','up')
BROWS=('neutral','concern','raised','resolve');MOUTHS='ABCDEFGHX'
INK='#24303a';LINE='#433b3c';SK='#d6a17d';LIT='#edbd92';SHADOW='#b47a64';GOLD='#e1b876'
D=Drawing()
def shape(im,p,col,edge=None,w=1):D.shape(im,p,col,edge,w)
def line(im,p,col,w=1):D.line(im,p,col,w)
def oval(im,b,col,edge=None,w=1):D.oval(im,b,col,edge,w)
def grad(im,p,colors,axis='y',edge=None,w=1):
    D.grad(im,p,colors,axis)
    if edge:line(im,p+[p[0]],edge,w)
def taper(im,p,col,a=4,b=1):
    for i,(v,u) in enumerate(zip(p,p[1:])):
        t=i/max(1,len(p)-2);line(im,[v,u],col,a+(b-a)*t)
def mask(im,paint,polygon):
    m=D.canvas();shape(m,polygon,'white')
    paint.putalpha(ImageChops.multiply(paint.getchannel('A'),m.getchannel('A')))
    im.alpha_composite(paint)

def stage():
    im=D.canvas()
    grad(im,[(0,0),(W,0),(W,H),(0,H)],('#172738','#344953'))
    # Slanted masonry and high arch at left: a quiet street beyond the courier;
    # geometry and value hierarchy keep the eye on the face, not a fake halo.
    arch=C((40,1390),(40,1120,40,700,40,435),(40,222,181,114,349,114),
      (511,114,615,253,615,435),(615,740,615,1120,615,1390))
    grad(im,arch,('#435c69','#172e40'),'y','#324651',12)
    inner=C((94,1390),(94,1030,94,731,94,446),(94,272,204,173,349,173),
      (486,173,561,291,561,443),(561,700,561,1110,561,1390))
    grad(im,inner,('#7f8d8d','#475c68'),'y','#263c49',8)
    # Quiet distant skyline and lamps, not photographic detail.
    shape(im,[(94,737),(163,690),(227,740),(309,647),(374,703),(452,626),(561,744),(561,1390),(94,1390)],'#425766')
    shape(im,[(94,860),(178,751),(236,810),(319,739),(379,829),(467,743),(561,806),(561,1390),(94,1390)],'#2c4454')
    for x,y,r in [(235,455,2),(475,367,2),(130,508,3),(328,292,1.5),(516,463,1.5)]:
        oval(im,(x-r,y-r,x+r,y+r),'#cbbaa0')
    # Fine, restrained stone courses on right. Real geometric corner occlusion.
    for y in (245,465,710,970,1220,1480,1740):
        line(im,[(680,y),(1080,y+21)],'#263e4b',6)
        line(im,[(680,y+8),(1080,y+29)],'#52626a',2)
    for i,y in enumerate((245,465,710,970,1220,1480)):
        x=850 if i%2 else 972;line(im,[(x,y+11),(x-4,y+214)],'#2c424e',4)
    return im

def foreground():
    im=D.canvas()
    # Far edge of foreground doorway: rich shadow only at the extreme right.
    grad(im,[(985,0),(W,0),(W,H),(1028,H),(992,850)],('#263747','#132536'),'x')
    line(im,[(990,0),(998,790),(1030,H)],'#586b6a',3)
    return im

def torso():
    im=D.canvas()
    neck=C((474,854),(483,910,477,965,451,1004),(498,1054,578,1057,632,1006),
      (603,966,603,901,616,851),(573,827,518,827,474,854))
    grad(im,neck,('#a26b59','#e0ae84'),'x',INK,6)
    shape(im,C((488,898),(516,919,552,930,598,904),(590,952,604,982,620,1004),
       (568,1029,516,1026,478,995),(486,964,490,929,488,898)),SHADOW)
    coat=C((453,1008),(412,1010,373,1028,337,1052),(286,1084,269,1157,280,1228),
      (288,1384,260,1591,218,1928),(410,1940,666,1940,873,1928),
      (818,1731,793,1528,805,1360),(828,1223,830,1146,770,1091),
      (733,1043,677,1021,628,1008),(576,1030,505,1034,453,1008))
    grad(im,coat,('#2b5564','#527f82'),'x',INK,7)
    shape(im,[(453,1012),(540,1075),(628,1011),(677,1920),(398,1920)],'#273742',INK,5)
    shape(im,C((337,1057),(383,1028,418,1016,454,1011),(420,1118,406,1251,399,1371),
       (397,1602,388,1768,398,1920),(333,1920,275,1920,218,1920),
       (255,1643,290,1400,280,1228),(270,1155,287,1091,337,1057)),'#396d77')
    shape(im,C((629,1012),(677,1024,737,1050,773,1094),(807,1134,810,1193,790,1252),
       (756,1415,796,1693,851,1920),(788,1920,734,1920,677,1920),
       (647,1654,636,1328,629,1012)),'#2c5363')
    # Shoulder yoke lies under the upper arm and carries the waxed jacket seam.
    shape(im,C((337,1054),(379,1025,420,1017,453,1008),(466,1031,479,1055,488,1075),
       (456,1117,407,1152,368,1170),(341,1132,323,1093,337,1054)),'#699295')
    shape(im,C((629,1008),(676,1025,732,1047,771,1090),(788,1116,787,1142,779,1170),
       (735,1158,672,1125,612,1078),(624,1056,628,1030,629,1008)),'#5b8589')
    taper(im,C((340,1058),(378,1035,418,1018,449,1015)),'#b0c0af',5,1.1)
    taper(im,C((637,1021),(684,1036,735,1062,765,1090)),'#9eb5ab',4,1)
    # Ochre scarf: same recognizable identity; overlapping wrap and loose tail.
    scarf=C((452,975),(469,957,486,970,514,983),(546,998,586,983,616,971),
      (640,966,664,995,650,1026),(642,1064,611,1092,572,1097),
      (528,1101,483,1087,453,1069),(423,1051,424,1003,452,975))
    grad(im,scarf,('#977044','#d8a957'),'x',INK,5)
    shape(im,C((435,1017),(486,997,510,1020,549,1034),(580,1046,619,1023,651,997),
      (649,1022,640,1039,631,1054),(580,1086,517,1059,475,1047),(455,1043,442,1033,435,1017)),'#ae7d43')
    taper(im,C((449,995),(487,986,522,1021,559,1021),(585,1021,623,995,640,985)),'#f0d08d',5,1.2)
    tail=C((548,1082),(566,1140,590,1181,611,1241),(580,1269,558,1280,533,1275),
      (530,1224,516,1157,520,1102),(526,1092,538,1086,548,1082))
    grad(im,tail,('#b18346','#d6ac67'),'x',INK,4)
    taper(im,C((547,1102),(553,1168,583,1224,586,1248)),'#f0cd89',3,1)
    # Leather cross-body strap. Edge stitches follow the actual curved band.
    strap=C((370,1075),(420,1156,488,1273,561,1395),(637,1521,705,1658,760,1840),
      (746,1853,728,1853,716,1842),(654,1677,586,1532,511,1408),
      (439,1289,379,1184,344,1095),(347,1086,357,1077,370,1075))
    grad(im,strap,('#745445','#ae855b'),'x',INK,4)
    taper(im,C((361,1091),(405,1179,477,1300,547,1424),(621,1547,687,1687,739,1838)),'#dcb589',4,1.2)
    # Authentic fabric details: offset chest pocket, stitched tape and snap.
    shape(im,C((314,1292),(340,1278,379,1282,410,1292),(420,1340,410,1380,403,1413),
      (374,1421,343,1417,313,1407),(303,1370,306,1322,314,1292)),'#345d68',INK,4)
    shape(im,[(314,1290),(413,1294),(411,1328),(309,1320)],'#659092',INK,3)
    oval(im,(354,1303,374,1322),'#c0a06e','#544e45',2)
    for x,y in [(331,1399),(349,1403),(369,1405),(388,1404)]:
        line(im,[(x,y),(x+9,y+1)],'#8ea8a3',2)
    for y in (1320,1460,1605,1750,1870):oval(im,(531,y-8,551,y+8),'#c5a476','#4c5153',2)
    for p in [C((298,1470),(329,1505,350,1513,383,1516)),C((264,1750),(319,1695,354,1748,385,1764)),C((734,1472),(761,1513,779,1545,782,1580))]:
        taper(im,p,'#274a58',4,1)
    return im

def head_geometry(pose):
    if pose=='attentive':
        # Three-quarter, asymmetric cheek and visible nearer ear. Angular adult
        # jaw, realistic cranial width, short swept fringe matching courier.
        skin=C((412,365),(456,310,543,303,598,337),(652,372,675,434,681,503),
         (687,552,682,588,688,623),(701,654,735,696,744,714),
         (752,730,733,738,711,739),(705,756,711,768,706,784),
         (699,827,679,861,650,882),(614,908,575,925,540,921),
         (494,916,441,879,410,838),(377,789,364,738,358,675),
         (347,609,352,511,362,451),(371,405,388,382,412,365))
        hair=C((361,615),(335,559,318,482,330,412),(331,307,390,222,480,201),
         (523,179,580,186,628,207),(688,230,724,281,719,343),
         (727,387,708,444,688,478),(671,464,646,442,610,417),
         (578,406,556,394,539,378),(520,415,478,448,437,472),
         (414,505,404,531,394,552),(382,578,378,603,361,615))
        ear=[(345,620,407,728)]
    else:
        skin=C((389,382),(438,322,498,310,540,314),(589,310,653,333,691,382),
         (720,436,730,508,726,576),(724,654,712,730,684,795),
         (650,865,596,913,540,924),(484,916,430,870,396,802),
         (364,737,351,660,350,580),(344,507,355,434,389,382))
        hair=C((349,609),(319,557,309,472,322,404),(329,304,387,224,476,201),
         (526,181,582,187,634,207),(694,228,734,281,739,345),
         (752,391,742,457,722,489),(714,465,684,445,648,420),
         (618,416,572,393,541,375),(512,421,468,454,424,466),
         (401,507,382,539,372,574),(366,591,359,602,349,609))
        ear=[(326,607,376,716),(702,609,752,718)]
    return skin,hair,ear

def head(pose):
    im=D.canvas();skin,hair,ears=head_geometry(pose)
    # Head-side neck overlaps torso scarf at the common pivot.
    neck=C((477,845),(492,873,490,920,474,963),(516,994,571,995,617,962),
      (598,920,598,873,617,848),(566,831,522,831,477,845))
    grad(im,neck,('#a97260','#dda881'),'x',INK,5)
    shape(im,C((490,878),(525,907,563,916,601,887),(594,918,600,943,609,959),
       (570,981,521,973,481,952),(489,928,491,904,490,878)),'#a66f5c')
    # Hair back and near sideburn continuity.
    shape(im,C((353,435),(329,516,341,656,366,748),(388,821,425,866,477,882),
       (457,836,439,791,426,742),(400,629,389,503,353,435)),'#263c47',INK,5)
    for x0,y0,x1,y1 in ears:
        ear=C((x0+10,y0+7),(x0-11,y0-8,x0-13,y0+33,x0+3,y0+65),
         (x0+15,y1,x1-6,y1+6,x1,y1-21),(x1+13,y0+35,x1-3,y0+7,x0+10,y0+7))
        grad(im,ear,('#b57a67','#dea585'),'x',INK,4)
        taper(im,C((x0+10,y0+24),(x0+1,y0+44,x0+17,y0+64,x0+28,y0+73)),'#9a665c',3,1)
        line(im,C((x0+16,y0+39),(x0+28,y0+30,x0+36,y0+48,x0+29,y0+53)),'#e5b08a',2)
    grad(im,skin,('#c68c6e','#eeb88e'),'x',INK,5.5)
    paint=D.canvas()
    if pose=='attentive':
        # Deliberate clean facial planes: side temple/zygomatic shadow follows
        # bone rather than painting an all-around artificial face halo.
        shape(paint,C((393,412),(373,470,374,553,388,607),(406,646,420,654,441,678),
          (439,722,453,773,481,815),(498,848,522,884,568,916),
          (502,914,444,877,409,838),(377,790,363,738,358,675),
          (347,607,353,510,362,451),(372,433,381,420,393,412)),'#c18a70')
        shape(paint,C((401,683),(436,666,472,664,513,683),(475,694,447,728,448,771),
          (427,754,410,723,401,683)),'#c68c70')
        shape(paint,C((680,604),(688,641,724,700,739,715),(748,728,733,733,711,739),
          (702,749,700,767,697,776),(678,767,660,757,650,735),
          (664,702,672,654,680,604)),'#d5a17a')
        taper(paint,C((684,624),(687,658,718,699,738,716),(740,727,728,736,714,735)),'#985f53',3.6,1.1)
        taper(paint,C((711,733),(702,727,690,732,688,739)),'#825650',2.8,.7)
        taper(paint,C((704,790),(697,831,674,867,642,884),(618,900,590,918,565,918)),'#f2cc9d',3.5,.9)
        cheek=C((435,687),(460,678,493,683,514,697));taper(paint,cheek,'#e6b28b',3,.7)
        freckles=[(447,703),(465,707),(482,705),(496,710),(656,703)]
    else:
        shape(paint,C((390,405),(366,470,366,558,384,620),(391,662,412,685,438,708),
          (425,767,448,827,481,873),(502,899,520,914,540,923),
          (484,915,430,869,396,802),(364,737,351,660,350,580),
          (344,507,355,434,390,405)),'#bf876e')
        shape(paint,C((691,405),(713,485,711,563,696,624),(686,666,674,687,653,710),
          (664,757,643,814,614,855),(589,887,565,911,540,923),
          (596,912,651,866,684,795),(712,731,725,654,726,576),
          (736,508,720,435,691,405)),'#d39a76')
        # Clean localized nose line, with a small triangular plane and no blur.
        shape(paint,C((548,617),(549,657,555,690,569,718),(574,734,564,744,547,742),
          (535,741,529,732,532,723),(539,695,544,652,548,617)),'#d59b77')
        taper(paint,C((547,646),(544,679,533,710,532,724),(530,731,536,738,545,739)),'#9a6557',3.6,.8)
        taper(paint,C((550,740),(557,744,567,739,570,733)),'#825650',2.6,.7)
        taper(paint,C((551,728),(556,730,560,730,564,727)),'#f3c99b',2.2,.5)
        taper(paint,C((403,692),(425,680,451,684,476,695)),'#dfab83',2.8,.7)
        taper(paint,C((612,695),(637,683,663,685,679,692)),'#e5b78e',2.8,.7)
        freckles=[(423,708),(442,712),(458,707),(622,704),(638,710),(654,706)]
    for x,y in freckles:oval(paint,(x-1.6,y-1.4,x+1.6,y+1.4),'#a86f5d')
    # sparse mature stubble, concentrated under the lower jaw rather than
    # dense texture. Every mark is explicitly drawn and restrained.
    cx=581 if pose=='attentive' else 540
    for x,y in [(cx-43,879),(cx-29,884),(cx-14,887),(cx,885),(cx+14,884),(cx+29,878)]:
        taper(paint,[(x,y),(x+1,y+3)],'#a67865',1.7,.6)
    mask(im,paint,skin)
    # Short swept hair shape, nonuniform tapered lock contours.
    grad(im,hair,('#1a2c38','#40555d'),'x',INK,6)
    shape(im,C((340,405),(350,324,403,259,474,229),(443,258,421,296,406,337),
      (382,364,356,390,340,405)),'#456571')
    shape(im,C((465,226),(528,196,598,210,654,238),(681,252,705,278,715,306),
      (678,279,644,263,610,254),(565,239,521,229,465,226)),'#597779')
    for p,col,a,b in [
     (C((348,433),(366,344,412,279,482,231)),'#8da5a2',4.2,.7),
     (C((367,410),(396,337,441,287,502,247)),'#64878a',3,.7),
     (C((407,377),(439,313,479,280,528,257)),'#405f6a',4,1),
     (C((514,219),(580,217,646,245,683,281)),'#9baaa0',4.7,.7),
     (C((553,238),(611,248,669,280,702,322)),'#6c8a8b',3.3,.8),
     (C((607,271),(658,303,687,344,700,383)),'#52747c',3.5,.8),
     (C((369,527),(364,566,366,596,378,621)),'#67868a',3.4,.8)]:
        taper(im,p,col,a,b)
    # Hand-inked separated lock tips, not a generic helmet.
    for p,col in [
      (C((397,341),(418,286,453,250,503,222),(475,263,455,308,453,357),(436,357,416,350,397,341)),'#2a4552'),
      (C((563,235),(622,252,660,281,683,323),(656,303,626,293,592,286),(578,272,568,251,563,235)),'#344d59')]:
        shape(im,p,col)
    taper(im,C((395,370),(415,324,451,280,491,252)),'#5e7d83',2.4,.7)
    # Near sideburn and signature muted brass stud.
    shape(im,C((359,516),(381,512,399,524,402,552),(395,585,396,611,397,638),
      (379,625,372,608,369,584),(360,552,358,534,359,516)),'#263d49')
    ex,ey=(365,699) if pose=='attentive' else (343,689)
    oval(im,(ex-5,ey-5,ex+5,ey+5),'#d2ad70','#725c4a',2)
    return im

def sockets(pose):
    return [(401,604,542,641),(623,615,680,647)] if pose=='attentive' else [(394,603,516,640),(564,603,686,640)]

def eyes(pose,kind):
    im=D.canvas()
    for idx,(x0,y0,x1,y1) in enumerate(sockets(pose)):
        w=x1-x0;h=y1-y0;cy=(y0+y1)/2
        if kind=='closed':
            taper(im,C((x0,cy),(x0+w*.26,cy+11,x0+w*.67,cy+13,x1,cy-2)),INK,5.1,1.5)
            taper(im,C((x0+9,cy+13),(x0+w*.28,cy+20,x0+w*.63,cy+19,x1-4,cy+8)),'#ad7565',2.6,.8)
            continue
        top=y0+6 if kind=='down' else y0+14 if kind=='half' else y0-5 if kind=='up' else y0
        lower=y1+1 if kind=='up' else y1+5 if kind=='down' else y1
        eye=C((x0,cy),(x0+w*.27,top,x0+w*.72,top-2,x1,cy-2),
          (x0+w*.74,lower,x0+w*.25,lower+1,x0,cy))
        shape(im,eye,'#f0dfc9')
        pupil=D.canvas()
        gaze={'open':.57,'down':.65 if pose=='attentive' else .53,'side':.73,'half':.56,'up':.56}[kind]
        cx=x0+w*gaze;pc=cy+(7 if kind=='down' else -7 if kind=='up' else 2)
        rx=min(w*.15,19);ry=17 if idx==0 or pose=='front' else 14
        oval(pupil,(cx-rx,pc-ry,cx+rx,pc+ry),'#426e70','#293e45',2)
        oval(pupil,(cx-rx*.54,pc-ry*.72,cx+rx*.54,pc+ry*.72),'#1d3039')
        for n in range(8):
            t=.2+math.pi*.75*n/7
            line(pupil,[(cx+rx*.67*math.cos(t),pc+ry*.67*math.sin(t)),(cx+rx*.91*math.cos(t),pc+ry*.91*math.sin(t))],'#83a998',.9)
        oval(pupil,(cx-rx*.69,pc-ry*.72,cx-rx*.18,pc-ry*.23),'#fff2d7')
        oval(pupil,(cx+rx*.22,pc+ry*.29,cx+rx*.46,pc+ry*.48),'#b5c7af')
        mask(im,pupil,eye)
        taper(im,C((x0,cy),(x0+w*.27,top,x0+w*.72,top-2,x1,cy-2)),INK,5.8,2.1)
        taper(im,C((x0+2,cy+2),(x0+w*.26,lower,x0+w*.74,lower,x1-2,cy)), '#8f635b',2.4,.8)
        # Adult lower-lid crease, restrained shadow, and angular upper fold.
        taper(im,C((x0+7,cy+16),(x0+w*.29,cy+21,x0+w*.68,cy+21,x1-7,cy+12)),'#aa7767',2.3,.5)
        taper(im,C((x0+9,top+3),(x0+w*.32,top-11,x0+w*.67,top-12,x1-9,top+2)),'#925f54',2.4,.6)
    return im

def brows(pose,kind):
    im=D.canvas()
    for i,(x0,y0,x1,y1) in enumerate(sockets(pose)):
        w=x1-x0;by=y0-40
        # Asymmetric inner compression/lift for worry; resolve lowers inner ends.
        inner_left=i==1
        lift= -14 if kind=='raised' else 0
        inner=(-9 if kind=='concern' else 9 if kind=='resolve' else 0)
        yleft=by+lift+(inner if inner_left else 0)
        yright=by+lift+(inner if not inner_left else 0)
        top=C((x0,yleft),(x0+w*.26,by-13+lift,x0+w*.63,by-12+lift,x1,yright))
        bottom=C((x1,yright),(x0+w*.66,by-1+lift,x0+w*.26,by+1+lift,x0,yleft+5))
        shape(im,top+bottom,'#3d393b')
        taper(im,C((x0+8,yleft),(x0+w*.24,by-8+lift,x0+w*.62,by-7+lift,x1-3,yright)),'#675049',2.2,.55)
        for q in (.18,.34,.52):
            x=x0+w*q;y=by-5+lift;line(im,[(x,y+2),(x+4,y-2)],'#55413e',1.05)
    return im

def mouth(pose,kind):
    im=D.canvas();cx,cy=(644,798) if pose=='attentive' else (540,798)
    # Pose-specific mouth asymmetry, including the visible far corner. Small
    # realistic phoneme shapes on an adult face; distinct closed/rest and
    # teeth/lip/tongue articulation, all inner fills clipped.
    stretch=.85 if pose=='attentive' else 1.0
    def p(seq):return [(cx+x*stretch,cy+y) for x,y in seq]
    def cp(start,*rows):return C(p([start])[0],*(tuple((cx+v*stretch if k%2==0 else cy+v) for k,v in enumerate(r)) for r in rows))
    lip='#925a55';dark='#482d35';teeth='#f3dfc7';tongue='#c58075'
    if kind in ('A','X'):
        t=cp((-40,0),(-25,-2,-12,1,0,0),(12,1,23,-1,37,-1)) if kind=='A' else cp((-39,-3),(-24,5,-11,7,0,6),(12,5,24,2,38,-5))
        taper(im,t,'#774b4b',3.6,1.15)
        taper(im,cp((-18,12),(-5,15,7,15,19,11)),'#e7ae87',2.2,.6)
        return im
    outlines={
     'B':cp((-37,0),(-22,-8,-8,-8,0,-4),(10,-8,26,-6,37,0),(26,12,-25,13,-37,0)),
     'C':cp((-34,-1),(-22,-11,-9,-12,0,-8),(12,-11,26,-8,34,0),(22,27,-22,27,-34,-1)),
     'D':cp((-34,-5),(-23,-17,-9,-13,0,-12),(13,-16,27,-11,34,-3),(27,21,12,34,1,35),(-13,35,-28,20,-34,-5)),
     'E':cp((-24,-6),(-20,-19,12,-20,24,-7),(32,7,21,30,2,30),(-17,31,-32,12,-24,-6)),
     'F':cp((-13,-5),(-9,-13,8,-13,15,-5),(22,6,13,19,1,20),(-11,19,-20,6,-13,-5)),
     'G':cp((-36,-1),(-19,-10,17,-10,36,-1),(22,14,-24,16,-36,-1)),
     'H':cp((-29,-3),(-17,-16,17,-15,29,-3),(25,22,-24,23,-29,-3))}
    q=outlines[kind];shape(im,q,dark,lip,2.3)
    inner=D.canvas()
    if kind!='F':
        if kind=='G': # upper incisors meet the inward lower lip
            shape(inner,cp((-28,-5),(-12,-9,13,-9,29,-5),(21,5,-21,6,-28,-5)),teeth)
            line(inner,cp((-25,7),(-10,3,10,3,25,7)),'#b97a6b',3.1)
        elif kind=='H': # tongue tip touches the gum behind upper teeth
            shape(inner,cp((-22,-6),(-10,-12,12,-12,22,-6),(17,0,-18,0,-22,-6)),teeth)
            shape(inner,cp((-13,13),(-11,5,-4,1,3,1),(9,1,13,6,16,13),(7,18,-6,18,-13,13)),tongue)
            line(inner,p([(3,3),(2,13)]),'#aa6966',1)
        else:
            tw={'B':29,'C':26,'D':27,'E':17}[kind];ty={'B':-3,'C':-6,'D':-11,'E':-12}[kind]
            shape(inner,cp((-tw,ty),(-tw*.55,ty-3,tw*.55,ty-3,tw,ty),(tw*.72,ty+10,-tw*.74,ty+10,-tw,ty)),teeth)
            if kind in ('C','D','E'):
                yy={'C':13,'D':23,'E':21}[kind];tt={'C':18,'D':20,'E':13}[kind]
                shape(inner,cp((-tt,yy),( -tt*.5,yy-8,tt*.55,yy-8,tt,yy),(tt*.72,yy+8,-tt*.72,yy+8,-tt,yy)),tongue)
    mask(im,inner,q)
    # Closed edge and restrained lip accents; the opening never makes a hole
    # into the underlying head. Mouth variants share crop coordinates.
    taper(im,q[:max(2,len(q)//2)],'#774b4c',3.0,.9)
    low={'B':14,'C':23,'D':38,'E':34,'F':25,'G':15,'H':23}[kind]
    taper(im,cp((-16,low),(-6,low+2,7,low+2,15,low-1)),'#eab18c',2.2,.5)
    return im

def sleeve_spec(side):
    # Explicit native cross sections, wider at shoulder, blended elbow,
    # narrow cuff. Exact centered pivot anchors. The curved neutral arm is
    # intentional, so no huge rotation required to hold the recovered object.
    if side=='right':
        centers=[(693,1036,90),(710,1080,89),(746,1135,83),(783,1191,80),(811,1233,77),
         (830,1270,76),(812,1310,72),(775,1355,68),(736,1399,58),(700,1430,52),(679,1455,49)]
    else:
        centers=[(370,1036,90),(350,1080,86),(320,1137,80),(283,1192,77),(263,1240,75),
         (250,1280,74),(269,1321,70),(302,1366,64),(338,1411,57),(370,1450,51),(389,1475,47)]
    rows=[]
    for i,(x,y,r) in enumerate(centers):
        # Each section is horizontal, so the y-ordered strip cannot cross.
        # Gradual weights preserve joint anchors and avoid disconnected seams.
        t=(0,0,0,.13,.35,1,1,1,1,1,1)[i]
        weights={f'{side}-upper':1-t,f'{side}-lower':t}
        weights={k:v for k,v in weights.items() if v}
        # Shoulder and elbow centered vertex assigned exact own controls;
        # wrist moves with lower control at the shared pivot.
        rows.append({'left':[x-r,y],'right':[x+r,y],'weights':weights})
    anchors=[{'id':'shoulder','section':1,'column':2,'control':side+'-upper','point':list(PIVOTS[side+'-upper'])},
      {'id':'elbow','section':5,'column':2,'control':side+'-lower','point':list(PIVOTS[side+'-lower'])},
      {'id':'wrist','section':9,'column':2,'control':side+'-hand','point':list(PIVOTS[side+'-hand'])}]
    return {'version':1,'layer':'sleeve-art' if side=='right' else 'left-sleeve-art','columns':5,
       'sections':rows,'anchors':anchors,
       'test_poses':[{side+'-upper':a,side+'-lower':b} for a in (-8,0,8) for b in (-10,0,10)]}

def sleeve(side):
    im=D.canvas();r=side=='right'
    if r:
        outline=C((635,1043),(675,1040,729,1050,771,1097),
          (796,1145,828,1183,871,1233),(899,1267,897,1295,875,1325),
          (845,1373,784,1416,733,1452),(702,1471,661,1458,657,1427),
          (689,1389,727,1340,758,1293),(779,1268,773,1254,753,1227),
          (714,1179,666,1138,636,1090),(623,1072,626,1055,635,1043))
        cuff=C((713,1380),(741,1383,765,1409,770,1422),(744,1449,724,1460,702,1463),
          (677,1467,659,1450,657,1430),(670,1413,692,1391,713,1380))
        plane=C((650,1048),(691,1056,731,1094,761,1148),(795,1208,824,1259,824,1292),
          (809,1328,768,1373,724,1410),(703,1399,693,1385,688,1373),(725,1332,757,1297,767,1270),
          (751,1211,697,1167,657,1122),(644,1094,636,1067,650,1048))
        folds=[C((811,1224),(831,1241,845,1242,858,1237)),C((813,1272),(837,1287,851,1284,864,1276)),
          C((779,1334),(806,1321,824,1303,827,1289)),C((703,1400),(731,1398,744,1386,757,1372))]
        highlight=C((650,1056),(679,1060,732,1122,756,1171),(781,1210,797,1236,803,1261))
    else:
        outline=C((308,1043),(347,1041,386,1062,412,1092),(386,1150,345,1207,315,1259),
          (303,1282,306,1305,326,1333),(363,1372,413,1415,419,1456),
          (400,1482,365,1481,344,1456),(296,1410,246,1368,210,1318),
          (182,1274,192,1246,215,1208),(251,1150,270,1084,308,1043))
        cuff=C((333,1406),(360,1398,389,1419,405,1439),(430,1470,405,1483,381,1476),
          (360,1474,340,1460,328,1442),(323,1430,326,1417,333,1406))
        plane=C((307,1053),(319,1088,313,1134,279,1193),(253,1232,226,1263,231,1296),
          (247,1334,286,1373,346,1429),(333,1443,326,1444,315,1433),(270,1390,232,1350,210,1318),
          (181,1274,191,1246,215,1208),(249,1151,272,1085,307,1053))
        folds=[C((216,1241),(235,1261,250,1261,263,1250)),C((215,1288),(240,1304,262,1300,276,1285)),
          C((278,1370),(294,1368,308,1373,319,1383))]
        highlight=C((307,1056),(285,1090,263,1144,239,1185),(224,1210,214,1240,214,1260))
    grad(im,outline,('#315a66','#608f8d'),'x')
    # Top is overlapping fabric, not a circular puppet-joint outline.
    edge=[p for p in outline if p[1]>1077]
    if edge:line(im,edge,INK,5)
    shape(im,plane,'#416f79')
    taper(im,highlight,'#a0b9ad',4,1)
    for p in folds:taper(im,p,'#294d59',3.8,.75)
    grad(im,cuff,('#2c4a58','#466b73'),'x',INK,4)
    if r:
        taper(im,C((668,1420),(689,1399,721,1387,741,1390)),'#91a9a3',3.5,.8)
        oval(im,(710,1421,724,1435),'#bba47a','#4d504a',1.8)
    else:
        taper(im,C((337,1430),(350,1414,382,1420,393,1433)),'#91a9a3',3.5,.8)
        oval(im,(366,1444,379,1458),'#bba47a','#4d504a',1.8)
    # Explicit conservative bounds; ensure antialiased source fully covered by mesh.
    spec=sleeve_spec(side)
    boundary=[(row['left'][0]+10,row['left'][1]+(10 if i==0 else -10 if i==len(spec['sections'])-1 else 0))
      for i,row in enumerate(spec['sections'])]
    boundary+= [(row['right'][0]-10,row['right'][1]+(-10 if i==len(spec['sections'])-1 else 10 if i==0 else 0))
      for i,row in reversed(list(enumerate(spec['sections'])))]
    matte=D.canvas();shape(matte,boundary,'white')
    im.putalpha(ImageChops.multiply(im.getchannel('A'),matte.getchannel('A')))
    return im

def hand(kind='pinch'):
    im=D.canvas()
    if kind=='pinch':
        # Raised hand from lower-right: fingers embrace the brass loop, not
        # a single disconnected index hook. Distinct thumb/ring contours.
        outline=C((683,1452),(667,1440,651,1420,633,1402),(618,1386,600,1374,600,1353),
          (597,1340,604,1329,615,1330),(624,1328,634,1341,638,1350),
          (635,1334,643,1324,652,1328),(664,1329,670,1342,673,1355),
          (676,1341,686,1339,693,1347),(702,1352,705,1364,706,1374),
          (721,1369,731,1382,728,1395),(737,1413,729,1444,709,1453),
          (701,1459,692,1458,683,1452))
        shadow=C((680,1445),(657,1427,641,1406,630,1388),(643,1383,655,1383,667,1396),
          (676,1415,691,1428,711,1438),(702,1454,688,1457,680,1445))
        details=[C((638,1350),(641,1364,646,1373,656,1379)),C((672,1355),(674,1370,678,1380,689,1384)),
          C((705,1374),(706,1388,710,1394,715,1398)),C((608,1350),(610,1358,616,1366,625,1369))]
        nail=[(606,1336,622,1351),(644,1334,658,1349),(680,1348,692,1361)]
    elif kind=='open':
        outline=C((680,1453),(663,1433,645,1415,626,1400),(601,1380,582,1357,577,1334),
          (572,1319,584,1311,594,1324),(602,1340,610,1354,621,1361),
          (603,1320,601,1308,610,1302),(623,1298,633,1319,640,1338),
          (634,1303,639,1293,650,1294),(662,1297,669,1324,671,1342),
          (679,1317,688,1314,697,1321),(705,1330,704,1352,705,1370),
          (726,1369,740,1386,730,1408),(731,1432,723,1446,709,1453),
          (699,1458,688,1458,680,1453))
        shadow=C((680,1446),(658,1428,644,1410,635,1391),(660,1389,682,1407,699,1424),
          (712,1430,719,1440,709,1453),(695,1458,687,1454,680,1446))
        details=[C((621,1361),(630,1376,636,1380,644,1384)),C((640,1338),(645,1362,652,1373,660,1378)),
          C((671,1342),(675,1361,680,1374,689,1381))]
        nail=[(580,1319,592,1334),(607,1305,622,1321),(643,1299,656,1316),(683,1323,694,1337)]
    else:
        outline=C((680,1452),(660,1433,639,1415,625,1396),(607,1377,600,1359,614,1345),
          (625,1334,639,1342,650,1353),(658,1346,671,1344,681,1353),
          (692,1348,704,1357,708,1369),(726,1370,735,1387,730,1408),
          (731,1433,724,1448,710,1454),(698,1460,687,1458,680,1452))
        shadow=C((680,1446),(655,1421,638,1407,634,1391),(660,1387,683,1409,704,1426),
          (718,1435,718,1446,707,1453),(695,1458,687,1454,680,1446))
        details=[C((650,1353),(647,1369,653,1379,663,1387)),C((681,1353),(677,1370,684,1384,691,1387))]
        nail=[]
    grad(im,outline,('#bc8267','#efb98e'),'x',INK,4.5)
    shape(im,shadow,'#bf8569')
    for p in details:taper(im,p,'#955e53',3,.7)
    taper(im,C((681,1406),(696,1397,711,1401,721,1410)),'#e7b28c',3.4,.8)
    for x0,y0,x1,y1 in nail:
        oval(im,(x0,y0,x1,y1),'#e8b39a','#ab7969',1.3)
    return im

def left_hand():
    im=D.canvas()
    p=C((348,1443),(367,1436,392,1446,409,1462),(427,1484,440,1516,437,1540),
      (434,1560,420,1567,409,1555),(401,1564,388,1564,381,1553),(371,1560,360,1553,359,1542),
      (347,1547,336,1533,335,1519),(325,1491,331,1456,348,1443))
    grad(im,p,('#ac765f','#dca780'),'x',INK,4)
    shape(im,C((348,1451),(357,1480,355,1508,369,1532),(378,1548,394,1550,403,1551),
      (392,1566,377,1558,367,1548),(349,1549,336,1534,335,1519),(328,1492,332,1467,348,1451)),'#ae785f')
    for p in [C((359,1507),(360,1524,363,1533,370,1540)),C((380,1505),(380,1521,385,1534,391,1544)),
      C((402,1504),(402,1524,407,1534,411,1541))]:taper(im,p,'#936052',2.8,.7)
    return im

def capsule(glow=False):
    # Use the same geometric recipe as the recovered capsule: brass loop,
    # teal body and central diamond. Native path similarity, not raster scale.
    im=D.canvas();ratio=(complex(*GRIP)-complex(*PIVOTS['capsule-control']))/complex(0,-56)
    center=complex(*PIVOTS['capsule-control'])
    def tr(seq):return [(v.real,v.imag) for v in (complex(*p)*ratio+center for p in seq)]
    def st(p,col,w):line(im,tr(p),col,w*abs(ratio))
    def sh(p,col,edge=None,w=1):shape(im,tr(p),col,edge,w*abs(ratio))
    def gr(p,colors,edge,w=1):grad(im,tr(p),colors,'x',edge,w*abs(ratio))
    if glow:
        sh([(0,-19),(18,-2),(0,16),(-18,-2)],'#ffde96')
        sh([(0,-10),(10,-2),(0,8),(-10,-2)],'#fff0be')
        return im
    ring=C((-26,-30),(-31,-46,-25,-59,-12,-61),(2,-69,21,-64,27,-51),(34,-39,25,-30,20,-26))
    st(ring,'#514d49',12);st(ring,'#cb9e64',7.8);st(C((-25,-45),(-19,-59,-9,-62,5,-61)),'#f0d09a',2.7)
    sh([(-10,-63),(11,-63),(13,-51),(-12,-51)],'#be965e','#655248',1.6)
    outline=C((-27,-35),(-37,-27,-36,-9,-36,14),(-36,29,-28,34,-14,34),
       (6,34,23,34,32,28),(37,4,37,-22,26,-34),(12,-42,-12,-42,-27,-35))
    gr(outline,('#d1b18a','#78837a'),INK,3)
    sh([(-22,-29),(22,-28),(22,24),(-22,25)],'#406d70','#38545b',1.9)
    st([(-22,-25),(21,-26)],'#d2b88d',2.3)
    sh([(-27,24),(28,24),(30,32),(-29,33)],'#b39465','#564f4a',2)
    sh([(0,-14),(12,-2),(0,10),(-12,-2)],'#dabc80','#42565a',2)
    st([(-34,-16),(-32,20)],'#e4ca9e',2.5)
    # At this closer physical crop, original tiny brass ridges and etched lines.
    for y in (-21,-14,11,18):st([(-29,y),(-25,y-1)],'#776953',.9)
    return im

def _save(fn,path,crop=None):
    im=D.ink.finish(fn())
    if crop:im=im.crop(crop)
    im.save(path,format='PNG')
    return im

def _write(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n')
def _alpha(path,point):
    with Image.open(path) as im:return im.getpixel(tuple(round(v) for v in point))[3]
def _scene_doc():
    rows=[]
    for ident,p in PIVOTS.items():
        r={'id':ident,'pivot':list(p),'transform':{'x':p[0],'y':p[1]}}
        if ident=='head' or ident.endswith('-upper'):r['parent']='torso'
        elif ident.endswith('-lower'):r['parent']=ident.replace('-lower','-upper')
        elif ident.endswith('-hand'):r['parent']=ident.replace('-hand','-lower')
        elif ident=='capsule-control':r['parent']='right-hand'
        rows.append(r)
    for n in ('depth-far','depth-mid'):rows.append({'id':n})
    arts=[('stage-far','stage-far','depth-far',-20),('torso-art','torso-art','torso',0),
      ('left-sleeve-art','left-sleeve-art',None,1),('left-hand-art','left-hand-art','left-hand',2),
      ('head-art','head-attentive','head',3),('eyes-art','eyes-attentive-down','head',4),
      ('brows-art','brows-attentive-concern','head',5),('mouth-art','mouth-attentive-X','head',6),
      ('sleeve-art','sleeve-art',None,7),('capsule-art','capsule-art','capsule-control',8),
      ('capsule-glow','capsule-glow','capsule-control',9),('hand-art','hand-pinch','right-hand',10),
      ('stage-mid','stage-mid','depth-mid',20)]
    for ident,name,parent,z in arts:
        row={'id':ident,'asset':name+'.png','z':z}
        if parent:row['parent']=parent
        group=ident.split('-')[0]
        if group in CROPS:row['transform']={'x':CROPS[group][0],'y':CROPS[group][1]}
        if ident=='capsule-glow':row['transform']={'opacity':0}
        rows.append(row)
    return {'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':5,'background':'#263a48'},'layers':rows}

def _make(out,ss):
    global D
    old=D;D=Drawing(ss=ss)
    try:
        for n,fn in [('stage-far',stage),('stage-mid',foreground),('torso-art',torso),
          ('sleeve-art',lambda:sleeve('right')),('left-sleeve-art',lambda:sleeve('left')),
          ('left-hand-art',left_hand),('capsule-art',capsule),('capsule-glow',lambda:capsule(True))]:
            _save(fn,out/(n+'.png'))
        for n in ('rest','open','pinch'):_save(lambda n=n:hand(n),out/f'hand-{n}.png')
        for pose in POSES:
            _save(lambda:head(pose),out/f'head-{pose}.png')
            for kind in EYES:_save(lambda:eyes(pose,kind),out/f'eyes-{pose}-{kind}.png',CROPS['eyes'])
            for kind in BROWS:_save(lambda:brows(pose,kind),out/f'brows-{pose}-{kind}.png',CROPS['brows'])
            for kind in MOUTHS:_save(lambda:mouth(pose,kind),out/f'mouth-{pose}-{kind}.png',CROPS['mouth'])
    finally:D=old
    doc=_scene_doc();neutral=out/'courier-dialogue-neutral.json';_write(neutral,doc)
    base=Scene(neutral);maps={}
    for side in ('right','left'):
        n,m,a,p=strip_mesh(base,sleeve_spec(side));maps[n]=(m,a,p)
    for r in doc['layers']:
        if r['id'] in maps:r['mesh']=maps[r['id']][0]
    scene=out/'courier-dialogue-scene.json';_write(scene,doc);s=Scene(scene)
    reports={n:_verify(s,n,a,p) for n,(m,a,p) in maps.items()}
    _write(out/'courier-dialogue-mesh-report.json',reports)
    s.frame(0).save(out/'courier-dialogue-attentive.png')
    front=copy.deepcopy(doc);replacement={'head-art':'head-front.png','eyes-art':'eyes-front-up.png','brows-art':'brows-front-resolve.png','mouth-art':'mouth-front-D.png'}
    for r in front['layers']:
        if r['id'] in replacement:r['asset']=replacement[r['id']]
    f=out/'courier-dialogue-front-scene.json';_write(f,front);Scene(f).frame(0).save(out/'courier-dialogue-front.png')
    pins={'torso-art':[PIVOTS['torso'],PIVOTS['right-upper'],PIVOTS['left-upper']],
      'sleeve-art':[PIVOTS['right-upper'],PIVOTS['right-lower'],PIVOTS['right-hand']],
      'left-sleeve-art':[PIVOTS['left-upper'],PIVOTS['left-lower'],PIVOTS['left-hand']],
      'head-attentive':[PIVOTS['head']],'head-front':[PIVOTS['head']],
      'hand-pinch':[PIVOTS['right-hand'],GRIP],'hand-open':[PIVOTS['right-hand']],
      'hand-rest':[PIVOTS['right-hand']],'left-hand-art':[PIVOTS['left-hand']],
      'capsule-art':[PIVOTS['capsule-control'],GRIP]}
    results=[]
    for n,pts in pins.items():
        for pt in pts:
            a=_alpha(out/(n+'.png'),pt)
            if a<128:raise ValueError(f'{n}: registered point {pt} alpha {a}<128')
            results.append({'asset':n+'.png','point':list(pt),'alpha':a})
    # Validate every cropped cel lies within the actual authored skin or
    # eye shadow art; no disconnected mouth/brow sprites outside the face.
    slots={}
    for pose in POSES:
        with Image.open(out/f'head-{pose}.png') as headim:
            for cat,variants in [('eyes',EYES),('brows',BROWS),('mouth',MOUTHS)]:
                seen=set();crop=CROPS[cat];headalpha=headim.getchannel('A').crop(crop)
                for kind in variants:
                    path=out/f'{cat}-{pose}-{kind}.png'
                    with Image.open(path) as cell:
                        a=cell.getchannel('A');bbox=a.getbbox()
                        if bbox is None or min(bbox[0],bbox[1],a.width-bbox[2],a.height-bbox[3])<1:raise ValueError(f'cropped art touches slot edge: {path.name}')
                        if ImageChops.multiply(a,ImageChops.invert(headalpha)).getextrema()[1]>8:raise ValueError(f'cel outside head silhouette: {path.name}')
                        h=hashlib.sha256(cell.tobytes()).hexdigest()
                        if h in seen:raise ValueError(f'duplicate {cat} artwork: {path.name}')
                        seen.add(h)
                        slots[path.name]={'size':list(cell.size),'alpha_bounds':list(bbox),'rgba_sha256':h}
    contract={'canvas':[W,H],'fps':FPS,'pivots':{k:list(v) for k,v in PIVOTS.items()},
      'crops':{k:list(v) for k,v in CROPS.items()},'grip':list(GRIP),'right_grip':list(GRIP),
      'capsule_grip':list(GRIP),'capsule_center':list(PIVOTS['capsule-control']),
      'pose_states':{p:{'head-art':f'head-{p}.png','eyes-art':f'eyes-{p}-'+('down' if p=='attentive' else 'up')+'.png',
       'brows-art':f'brows-{p}-'+('concern' if p=='attentive' else 'resolve')+'.png','mouth-art':f'mouth-{p}-X.png'} for p in POSES},
      'eyes':{p:{v:f'eyes-{p}-{v}.png' for v in EYES} for p in POSES},'brows':{p:{v:f'brows-{p}-{v}.png' for v in BROWS} for p in POSES},
      'mouths':{p:{v:f'mouth-{p}-{v}.png' for v in MOUTHS} for p in POSES},'hands':{v:f'hand-{v}.png' for v in ('rest','open','pinch')},
      'anchor_checks':results,'cel_checks':slots}
    _write(out/'courier-dialogue-model-sheet.json',contract)
    return scene

def make(folder,ss=2):
    target=_target(Path(folder),folder=True)
    with tempfile.TemporaryDirectory(prefix='.courier-portrait-',dir=target.parent) as work:
        tmp=Path(work)/'fixture';tmp.mkdir()
        _make(tmp,ss)
        _rename_noreplace(tmp,target)
    return target/'courier-dialogue-scene.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--supersample',type=int,choices=(1,2),default=2)
    a=p.parse_args();print(make(a.folder,a.supersample))
