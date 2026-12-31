"""Native capsule detail insert and illuminated stone-route payoff.

Original courier's brass/teal recovered capsule is similarity-registered
from its authored vector paths, not enlarged pixels. Separate editable
signal, reflected light and distant beacon layers make the material
response and route reveal explicit.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,math,random,tempfile
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw,ImageFilter
from anime_engine.core import Scene
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _target,_rename_noreplace
from examples import courier_dialogue_portrait as prior
from examples import courier_turn_portrait as turn
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing

W,H=1080,1920
SCALE=3;OFFSET=(-1215,-3358)
MEDIUM={'center':(585,1426),'grip':(625,1350),'wrist':(700,1430),
        'panel':(614.8571428571429,1441.7142857142858)}
def mapping(p):return (p[0]*SCALE+OFFSET[0],p[1]*SCALE+OFFSET[1])
PINS={k:mapping(v) for k,v in MEDIUM.items()}
CENTER=PINS['center'];GRIP=PINS['grip'];WRIST=PINS['wrist']
WALL_CENTER=(540,830);BEACON=(540,1125)
INK='#26333b'
D=Drawing()

def shape(im,p,c,edge=None,w=1):D.shape(im,p,c,edge,w)
def line(im,p,c,w=1):D.line(im,p,c,w)
def oval(im,b,c,edge=None,w=1):D.oval(im,b,c,edge,w)
def grad(im,p,co,axis='y',edge=None,w=1):
    D.grad(im,p,co,axis)
    if edge:line(im,p+[p[0]],edge,w)
def taper(im,p,c,a=4,b=1):
    for i,(v,u) in enumerate(zip(p,p[1:])):
        t=i/max(1,len(p)-2);line(im,[v,u],c,a+(b-a)*t)
def clip_paint(im,paint,alpha=None):
    paint.putalpha(ImageChops.multiply(paint.getchannel('A'),alpha or im.getchannel('A')))
    im.alpha_composite(paint)
def diamond(x,y,rx,ry):return [(x,y-ry),(x+rx,y),(x,y+ry),(x-rx,y)]
def arc(x,y,rx,ry,a,b,n=72):
    return [(x+rx*math.cos(math.radians(a+(b-a)*k/n)),y+ry*math.sin(math.radians(a+(b-a)*k/n))) for k in range(n+1)]

def insert_far():
    im=D.canvas()
    grad(im,[(0,0),(W,0),(W,H),(0,H)],('#142c3c','#52626a'),'y')
    # Off-axis distant arch and stone silhouettes frame the prop. These
    # detailed native paths depict the same dark route rather than generic
    # motion texture; shallow depth is illustrated by softer contrast.
    arch=C((0,1760),(0,1140,0,720,0,396),(92,236,225,135,394,135),
      (582,135,735,282,755,471),(778,841,754,1370,754,1760))
    grad(im,arch,('#415561','#304651'),'y','#243b49',16)
    inner=C((68,1760),(68,1290,68,760,68,430),(127,291,252,216,399,216),
      (547,216,666,334,680,475),(692,889,681,1390,681,1760))
    grad(im,inner,('#687d7e','#233c4f'),'y','#3b5059',8)
    shape(im,[(68,1002),(166,879),(252,919),(350,772),(440,889),(560,784),(680,921),(681,1760),(68,1760)],'#415b63')
    shape(im,[(68,1147),(176,1010),(301,1115),(431,934),(543,1064),(681,985),(681,1760),(68,1760)],'#2a4655')
    for y in (310,575,850,1125,1400,1675):
        line(im,[(780,y),(W,y+65)],'#293f4b',8)
        line(im,[(780,y+9),(W,y+74)],'#617075',2)
    for x,y in [(835,320),(1022,583),(911,867),(1004,1135),(827,1410)]:
        line(im,[(x,y),(x-10,y+265)],'#2d4650',6)
    # Painted depth: soften the distant architecture only, not prop/hand.
    return im.filter(ImageFilter.GaussianBlur(7*D.ink.ss))

def insert_vignette():
    im=D.canvas()
    # Foreground extreme left stone in darkness, silhouette leads into
    # macro subject. No artificial radial checkerboard.
    grad(im,[(0,0),(105,0),(86,700),(132,1290),(96,1920),(0,1920)],('#162b38','#283e49'),'x')
    taper(im,[(104,0),(86,700),(132,1290),(96,1920)],'#788383',6,.6)
    return im

def _medium_draw(fn,ss):
    """Re-ink original medium paths into the exact native insert map."""
    old=prior.D
    mapped=Drawing(ss=ss)
    mapped.ink=NativeInk(W,H,SCALE,OFFSET,supersample=ss)
    prior.D=mapped
    try:return fn(mapped)
    finally:prior.D=old

def capsule_art(ss):
    def draw(mapped):
        im=prior.capsule()
        # Add close-up material marks using exactly the physical path
        # registration. The contour and base pigment alpha never change.
        paint=mapped.canvas()
        ratio=(complex(*prior.GRIP)-complex(*prior.PIVOTS['capsule-control']))/complex(0,-56)
        center=complex(*prior.PIVOTS['capsule-control'])
        def tr(p):return [(v.real,v.imag) for v in (complex(*xy)*ratio+center for xy in p)]
        def st(p,c,w):mapped.line(paint,tr(p),c,w*abs(ratio))
        def sh(p,c,e=None,w=1):mapped.shape(paint,tr(p),c,e,w*abs(ratio))
        # Fine milled brass bevel and lightly weathered metal lips.
        st([(-26,-34),(25,-34),(31,-29)],'#f0d3a3',.9)
        st([(-25,-30),(25,-30)],'#816d59',.55)
        st([(-28,27),(25,27),(28,30)],'#ecce95',.8)
        st([(-27,31),(27,31)],'#6c6052',.65)
        for p in [C((-24,-33),(-30,-19,-29,-4,-29,18)),
                  C((26,-31),(31,-12,31,9,27,25))]:
            st(p,'#e6c394',.9)
        for x in (-26,26):
            for y in (-26,24):
                pts=arc(x,y,1.7,1.7,0,360,18)
                sh(pts,'#887456','#524c42',.4)
                st([(x-1,y+.6),(x+1,y-.6)],'#d9bd8c',.4)
        # Teal enamel panel: raised frame, etched concentric diamond and
        # short directional marks; actual diamond signal remains separate.
        st([(-20,-25),(20,-24),(20,20),(-20,21),(-20,-25)],'#749e93',.65)
        st([(-18,-22),(18,-21),(18,18),(-18,19),(-18,-22)],'#2b5960',.55)
        for rx,ry,c in [(17,17,'#81a89a'),(15,15,'#385d63')]:
            q=diamond(0,-2,rx,ry);st(q+[q[0]],c,.52)
        for x,y in [(-13,-17),(13,-16),(-13,14),(13,13)]:
            st([(x-2,y),(x+2,y)],'#b9bf9c',.48)
            st([(x,y-2),(x,y+2)],'#b9bf9c',.48)
        # Local wear marks in metal and enamel, deterministic authored
        # coordinates and restrained values rather than random glitter.
        for p,c in [([(-33,-9),(-31,2)],'#efe0b8'),([(-32,8),(-31,14)],'#a49b82'),
                    ([(30,-16),(31,-9)],'#5d6256'),([(-14,-20),(-10,-19)],'#92b0a0'),
                    ([(12,16),(16,15)],'#648b83')]:st(p,c,.55)
        clip_paint(im,paint)
        return mapped.ink.finish(im)
    return _medium_draw(draw,ss)

def capsule_glow(ss):
    def draw(mapped):return mapped.ink.finish(prior.capsule(True))
    return _medium_draw(draw,ss)

def hand_art(ss,light=False):
    def draw(mapped):
        source=prior.hand('pinch');paint=mapped.canvas()
        # Same solid original pin/outline, richer close-specific finger
        # creases, nail planes and opposed grip details. No extra finger.
        if light:
            mapped.shape(paint,C((600,1340),(612,1330,626,1336,638,1350),
              (640,1361,644,1371,651,1376),(635,1377,622,1369,614,1362),
              (605,1357,602,1348,600,1340)),(255,196,105,100))
            mapped.line(paint,C((606,1338),(617,1334,626,1341,633,1353)),(255,218,154,190),1.9)
            mapped.line(paint,C((639,1334),(650,1327,662,1335,666,1347)),(255,209,148,140),1.5)
            paint.putalpha(ImageChops.multiply(paint.getchannel('A'),source.getchannel('A')))
            return mapped.ink.finish(paint)
        # Fold planes follow actual knuckle pads, small nail edge and
        # lower palm pad. Preserve exact registration/grip alpha.
        mapped.shape(paint,C((608,1344),(612,1356,621,1367,635,1371),
          (628,1381,619,1386,613,1374),(608,1363,604,1352,608,1344)),'#ba8168')
        mapped.shape(paint,C((641,1341),(648,1352,650,1368,662,1378),
          (656,1383,651,1389,644,1382),(639,1369,637,1351,641,1341)),'#c58b6d')
        mapped.shape(paint,C((681,1352),(687,1360,689,1375,699,1382),
          (696,1389,690,1394,685,1386),(680,1377,677,1360,681,1352)),'#c98f71')
        for x,y in [(614,1342),(651,1341),(685,1354)]:
            mapped.line(paint,C((x-5,y-3),(x-1,y-5,x+4,y-4,x+7,y)), '#f4c7a6',.55)
            mapped.line(paint,C((x-5,y+4),(x-2,y+7,x+3,y+7,x+6,y+4)), '#aa7767',.52)
        for p in [C((621,1366),(627,1369,633,1369,638,1367)),
                  C((651,1379),(656,1381,660,1380,664,1377)),
                  C((688,1386),(693,1387,697,1387,700,1383)),
                  C((671,1413),(676,1421,683,1430,693,1436)),
                  C((682,1405),(690,1400,699,1402,707,1405))]:
            mapped.line(paint,p,'#996454',.7)
        mapped.line(paint,C((683,1448),(695,1451,707,1447,715,1440)),'#e2aa80',.85)
        clip_paint(source,paint)
        return mapped.ink.finish(source)
    return _medium_draw(draw,ss)

def sleeve_bleed(ss):
    # The sleeve approaches the wrist from the mapped elbow at [1275,452].
    # Oversized native source extends off the right/top edge even when
    # controlled by the held wrist; no visible in-frame cut edge.
    d=Drawing(ss=ss,size=(1800,2200));im=d.canvas()
    outline=C((778,982),(801,1026,857,1044,919,1021),(1007,989,1048,916,1118,797),
      (1234,625,1398,420,1590,219),(1689,124,1770,74,1800,68),
      (1822,-4,1826,-42,1770,-51),(1631,-57,1537,12,1427,92),
      (1208,278,1045,454,905,650),(833,750,773,842,758,901),
      (752,933,761,956,778,982))
    d.metal(im,outline,('#2a5360','#588481'),edge=INK,w=7,axis='x')
    plane=C((841,941),(886,807,1048,596,1261,354),(1414,187,1570,82,1728,5),
      (1680,110,1500,305,1337,514),(1143,750,1026,955,932,998),
      (896,1013,864,990,841,941))
    d.shape(im,plane,'#3d6c74')
    d.line(im,C((782,906),(832,792,977,589,1104,446),(1264,274,1401,157,1526,75)),'#8ca8a0',6)
    for p in [C((809,866),(853,876,894,869,927,844)),C((925,720),(971,736,1014,712,1041,678)),
      C((1053,596),(1100,613,1135,590,1174,552)),C((1140,491),(1191,510,1230,477,1269,436))]:
        d.line(im,p,'#294e59',4.5)
    cuff=C((778,884),(810,849,872,842,934,868),(979,888,1009,920,999,954),
      (978,997,924,1038,880,1041),(837,1044,788,1023,769,983),(752,949,758,909,778,884))
    d.metal(im,cuff,('#294653','#53747a'),edge=INK,w=6,axis='x')
    d.line(im,C((772,920),(822,886,885,883,941,910)),'#9ab0a4',4)
    d.line(im,C((795,986),(836,1015,878,1018,921,1004)),'#263947',5)
    d.oval(im,(903,947,927,971),'#bda887','#4f534c',3)
    d.line(im,[(912,958),(919,958)],'#796e58',2)
    return d.ink.finish(im)

def insert_light(ss):
    return hand_art(ss,light=True)

def wall_base():
    im=D.canvas()
    grad(im,[(0,0),(W,0),(W,H),(0,H)],('#122938','#465e64'),'y')
    # Real distant volume visible beyond the arch, with two shadowed
    # ridge strata and narrow descending paved route. Background remains
    # dark when unlit; the response reveals its amber beacon.
    shape(im,[(0,1130),(203,1001),(330,1060),(456,964),(563,1015),(697,943),(860,1101),(W,1008),(W,H),(0,H)],'#405a62')
    shape(im,[(0,1278),(192,1162),(348,1203),(500,1087),(609,1154),(737,1043),(924,1190),(W,1111),(W,H),(0,H)],'#274552')
    path=C((535,1190),(580,1193,644,1306,672,1404),(724,1602,920,1776,1050,1920),
      (790,1920,496,1920,233,1920),(330,1737,400,1536,453,1389),(503,1260,515,1212,535,1190))
    grad(im,path,('#827765','#40535a'),'y', '#455b60',3)
    for i,y in enumerate((1350,1455,1594,1749,1890)):
        w=35+(y-1300)*.23;line(im,[(550-w,y),(570+w,y+8)],'#536566',3)
    # Tiny metal beacon post in the distance, physically fixed to path.
    shape(im,[(528,1115),(552,1115),(547,1175),(533,1175)],'#243c47','#172e3c',2)
    oval(im,(521,1098,559,1136),'#514e47','#273f48',3)
    return im

def _aperture():
    return C((310,H),(310,1580,310,1368,310,1200),(310,1038,401,942,540,942),
        (680,942,770,1038,770,1200),(770,1410,770,1610,770,H))

def _wall_mask():
    m=D.canvas();shape(m,[(0,0),(W,0),(W,H),(0,H)],'white')
    # The aperture is an actual transparent cutout, not a flat dark blob.
    shape(m,_aperture(),(0,0,0,0));return m.getchannel('A')

def wall_arch():
    im=D.canvas()
    # Tall basalt gate, carved concentric brick arch and asymmetric masonry,
    # clear central signal badge above the real doorway aperture.
    grad(im,[(0,0),(W,0),(W,H),(0,H)],('#2c4451','#536165'),'x')
    # Deliberately varied stone blocks, weathered mortar and thin top rim.
    rng=random.Random(7719)
    for row,y in enumerate(range(-50,1950,154)):
        x=-120+(row%2)*100
        while x<W:
            width=rng.randrange(170,255);xx=x+width
            block=[(x+4,y+5),(xx-4,y+rng.randrange(3,9)),(xx-9,y+146),(x+5,y+148)]
            val=rng.randrange(-7,8);color=tuple(max(0,min(255,v+val)) for v in (61,78,85))
            shape(im,block,color)
            line(im,[block[0],block[1]],'#798587',2)
            line(im,[block[1],block[2]],'#273e47',4)
            line(im,[block[2],block[3]],'#263d46',4)
            # Sparse chips and weathered hairline mineral fractures.
            px=x+width*.4;py=y+40+rng.randrange(0,45)
            taper(im,[(px,py),(px+13,py+7),(px+8,py+20),(px+21,py+31)],'#455b61',1.7,.6)
            x=xx
    # Thick arch masonry rings around the visible route.
    outer=arc(540,1200,355,360,180,360)
    inner=arc(540,1200,230,258,180,360)
    ring=outer+list(reversed(inner))
    grad(im,ring,('#7e8884','#44565e'),'y',INK,7)
    for k in range(13):
        a=180+k*180/13;b=180+(k+1)*180/13
        poly=arc(540,1200,355,360,a+1.0,b-1.0,12)+list(reversed(arc(540,1200,230,258,a+1,b-1,12)))
        shade=(74+k%3*6,89+k%3*5,91+k%3*4)
        shape(im,poly,shade,INK,3.5)
        line(im,arc(540,1200,349,354,a+1.5,b-1.5,12),'#9da69a',2)
        theta=math.radians((a+b)/2);r=302
        cx=540+r*math.cos(theta);cy=1200+(r+5)*math.sin(theta)
        line(im,[(cx-6,cy),(cx+6,cy+2)],'#526167',2)
    # Pilasters and layered bevels continue down to the path.
    for side in (0,1):
        x0,x1=(147,310) if side==0 else (770,933)
        panel=[(x0,1200),(x1,1200),(x1,H),(x0,H)]
        grad(im,panel,('#53676a','#344f5b'),'x',INK,7)
        line(im,[(x0+12,1205),(x0+12,H)],'#93a09b',3)
        line(im,[(x1-14,1205),(x1-14,H)],'#253f4b',5)
        for y in (1280,1450,1620,1790):
            shape(im,[(x0-9,y),(x1+9,y),(x1+9,y+22),(x0-9,y+22)],'#536369',INK,3)
    # Carved route emblem plaque set above the opening, in the keystone.
    x,y=WALL_CENTER
    plaque=C((x-144,y-108),(x-112,y-132,x-56,y-146,x,y-147),
      (x+56,y-146,x+112,y-132,x+144,y-108),(x+159,y-67,x+162,y+51,x+141,y+91),
      (x+105,y+135,x+50,y+153,x,y+157),(x-60,y+153,x-109,y+132,x-141,y+91),
      (x-161,y+48,x-159,y-67,x-144,y-108))
    grad(im,plaque,('#745f4b','#a29472'),'x',INK,7)
    innerd=diamond(x,y,116,126);grad(im,innerd,('#365b61','#294e58'),'y', '#253c44',6)
    q=diamond(x,y,95,105);line(im,q+[q[0]],'#9d9d80',3)
    q=diamond(x,y,76,87);line(im,q+[q[0]],'#254653',3)
    core=diamond(x,y,57,65);grad(im,core,('#8f8f73','#696f65'),'x','#4d5350',4)
    # Inset carved routes lead down toward arch shoulders.
    for s in (-1,1):
        path=C((x+s*117,y),(x+s*173,y+11,x+s*194,y+35,x+s*206,y+96),
          (x+s*223,y+152,x+s*254,y+187,x+s*289,y+219))
        line(im,path,'#243e48',13);line(im,path,'#77867e',4)
        for k in range(3):
            px=x+s*(174+35*k);py=y+48+50*k
            q=diamond(px,py,8,12);shape(im,q,'#5b7571','#293f46',2)
    # Central rivets, masonry wear near the inset.
    for px,py in [(x-114,y-89),(x+114,y-89),(x-113,y+89),(x+113,y+89)]:
        oval(im,(px-10,py-10,px+10,py+10),'#8b795f','#464b4b',2)
        line(im,[(px-5,py+3),(px+5,py-3)],'#d1b98a',2)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),_wall_mask()))
    return im

def wall_reflection():
    im=D.canvas();x,y=WALL_CENTER
    # Local warm painted reflections follow the arch face/near block
    # edges, not a giant screen-wide glow or an opaque light card.
    # Soft halo is clipped to the actual solid stone matte.
    for r,a in [(225,16),(174,26),(135,38),(100,55)]:
        oval(im,(x-r,y-r,x+r,y+r),(255,190,93,a))
    im=im.filter(ImageFilter.GaussianBlur(31*D.ink.ss))
    # Actual illuminated beveled stone edge and carved path rim.
    for k in range(10):
        a=194+k*15;b=a+9
        line(im,arc(540,1200,308,310,a,b,12),(247,181,93,140),4.5)
    for s in (-1,1):
        taper(im,C((x+s*143,y-103),(x+s*155,y-60,x+s*153,y+45,x+s*138,y+91)),(255,203,116,125),4,1.2)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),_wall_mask()))
    return im

def wall_signal():
    im=D.canvas();x,y=WALL_CENTER
    q=diamond(x,y,58,66);shape(im,q,'#edbc76','#f5cb82',4)
    q=diamond(x,y,43,49);shape(im,q,'#ffe3a0')
    q=diamond(x,y,21,25);shape(im,q,'#fff1c3')
    q=diamond(x,y,95,105);line(im,q+[q[0]],'#e5ba78',3.2)
    return im

def wall_rays():
    im=D.canvas();x,y=WALL_CENTER
    # Light runs along the existing engraved channels. No flying
    # decorative particles: the shape has a clear material cause.
    for s in (-1,1):
        p=C((x+s*117,y),(x+s*173,y+11,x+s*194,y+35,x+s*206,y+96),
          (x+s*223,y+152,x+s*254,y+187,x+s*289,y+219))
        line(im,p,'#dfad67',6);line(im,p,'#ffe0a0',2)
        for k in range(3):
            px=x+s*(174+35*k);py=y+48+50*k
            shape(im,diamond(px,py,8,12),'#eec588','#bf9c6a',1.4)
    return im

def route_beacon():
    im=D.canvas();x,y=BEACON
    # Distant localized beacon reveals playable path, visible within
    # aperture even as close foreground arch stays in front.
    for r,a in [(67,10),(45,25),(25,55)]:
        oval(im,(x-r,y-r,x+r,y+r),(255,190,87,a))
    im=im.filter(ImageFilter.GaussianBlur(11*D.ink.ss))
    # Warm light pool is painted into the actual winding stone path under
    # the distant lantern. It fades along the path, showing physical payoff.
    glow=D.canvas()
    path=C((530,1187),(561,1187,601,1251,638,1340),
      (669,1436,698,1530,753,1650),(640,1667,534,1658,427,1642),
      (453,1540,479,1438,503,1337),(517,1275,524,1220,530,1187))
    shape(glow,path,(244,171,79,74))
    glow=glow.filter(ImageFilter.GaussianBlur(25*D.ink.ss));im.alpha_composite(glow)
    # The reflective directional paving marks grow larger in perspective;
    # these are surface details, not floating captions or effects.
    for yy,w,a in [(1254,20,180),(1360,34,150),(1480,48,120),(1620,65,88)]:
        q=[(550-w,yy+5),(550,yy-4),(550+w,yy+5)]
        line(im,q,(246,198,117,a),3.4)
    oval(im,(x-13,y-18,x+13,y+7),'#ffd18a','#d9a968',2)
    oval(im,(x-6,y-12,x+6,y+1),'#fff0bb')
    return im

def wall_foreground():
    im=D.canvas()
    # Near architectural jamb silhouettes, irregular chipped edge
    # motivated depth. Keep central arch/route completely visible.
    left=C((0,0),(42,0,73,3,107,0),(92,356,100,672,82,1008),
      (74,1355,101,1619,117,H),(82,H,42,H,0,H),(0,1280,0,640,0,0))
    right=C((W,0),(1044,0,1018,1,987,0),(1001,352,997,706,1004,1048),
      (992,1380,974,1661,979,H),(1010,H,1050,H,W,H),(W,1280,W,640,W,0))
    grad(im,left,('#172b37','#314854'),'x');grad(im,right,('#314854','#172b37'),'x')
    taper(im,C((106,0),(93,354,101,673,82,1008),(74,1355,101,1619,117,H)),'#62767a',5,.8)
    taper(im,C((987,0),(1001,352,997,706,1004,1048),(992,1380,974,1661,979,H)),'#62767a',5,.8)
    return im

def _write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def _hash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _inv(p):return {f.name:_hash(f) for f in sorted(p.iterdir()) if f.is_file()}
def _save(im,path):D.ink.finish(im).save(path,format='PNG')
def control(n,p=None,parent=None):
    r={'id':n}
    if p:r.update({'pivot':list(p),'transform':{'x':p[0],'y':p[1]}})
    if parent:r['parent']=parent
    return r
def art(n,z,parent=None,opacity=None):
    r={'id':n,'asset':n+'.png','z':z}
    if parent:r['parent']=parent
    if opacity is not None:r['transform']={'opacity':opacity}
    return r
def scene(rows):
    return {'version':1,'canvas':{'width':W,'height':H,'fps':24,'duration':2,'background':'#203645'},'layers':rows}
def _preview(out,doc,name,lit,glows):
    d=copy.deepcopy(doc)
    for r in d['layers']:
        if r['id'] in glows:r['transform']={'opacity':1 if lit else 0}
    path=out/(f'{name}-'+('lit' if lit else 'unlit'))
    # Use explicit local JSON/PNG paths, not arbitrary path extensions.
    manifest=Path(str(path)+'-scene.json');_write(manifest,d)
    im=Scene(manifest).frame(0);im.save(Path(str(path)+'.png'));return im

def _make(out,ss):
    global D
    # Reproduce prior published courier source (including previous turn
    # banks) from exact original path recipes, preserving every file.
    turn._make(out,ss);before=_inv(out)
    old=D;D=Drawing(ss=ss)
    try:
        for n,fn in [('insert-far',insert_far),('insert-vignette',insert_vignette),('wall-base',wall_base),
          ('wall-arch',wall_arch),('wall-reflected-light',wall_reflection),('wall-signal',wall_signal),
          ('wall-rays',wall_rays),('route-beacon',route_beacon),('wall-foreground',wall_foreground)]:
            _save(fn(),out/(n+'.png'))
        # Distinct output asset names avoid any prior source overwrite.
        capsule_art(ss).save(out/'insert-capsule-art.png')
        capsule_glow(ss).save(out/'insert-capsule-glow.png')
        hand_art(ss).save(out/'insert-hand-art.png')
        insert_light(ss).save(out/'insert-light.png')
        sleeve_bleed(ss).save(out/'insert-sleeve-art.png')
    finally:D=old
    ir=[control('depth-far'),control('depth-mid'),control('right-hand',WRIST),
      control('capsule-control',CENTER,'right-hand'),art('insert-far',-20,'depth-far'),
      art('sleeve-art',2,'right-hand'),art('capsule-art',3,'capsule-control'),
      art('capsule-glow',4,'capsule-control',0),art('hand-art',5,'right-hand'),
      art('insert-light',6,'right-hand',0),art('insert-vignette',20,'depth-mid')]
    for r in ir:
        if r['id'] in ('sleeve-art','capsule-art','capsule-glow','hand-art'):r['asset']='insert-'+r['asset']
    insert=scene(ir);ip=out/'signal-insert-scene.json';_write(ip,insert);Scene(ip)
    wr=[control('depth-far'),control('depth-mid'),control('depth-foreground'),
      art('wall-base',-20,'depth-far'),art('route-beacon',-15,'depth-far',0),
      art('wall-arch',0,'depth-mid'),art('wall-reflected-light',1,'depth-mid',0),
      art('wall-signal',2,'depth-mid',0),art('wall-rays',3,'depth-mid',0),
      art('wall-foreground',20,'depth-foreground')]
    wall=scene(wr);wp=out/'signal-wall-scene.json';_write(wp,wall);Scene(wp)
    points=[]
    for name,key in [('insert-capsule-art','center'),('insert-capsule-art','grip'),('insert-capsule-art','panel'),
                     ('insert-hand-art','grip'),('insert-hand-art','wrist'),('insert-sleeve-art','wrist')]:
        pt=PINS[key]
        with Image.open(out/(name+'.png')) as im:a=im.getpixel(tuple(round(v) for v in pt))[3]
        if a<128:raise ValueError(f'{name} misses {key} {pt}:alpha={a}')
        points.append({'asset':name+'.png','landmark':key,'point':list(pt),'alpha':a})
    for name,pt in [('wall-signal',WALL_CENTER),('route-beacon',(540,1120))]:
        with Image.open(out/(name+'.png')) as im:a=im.getpixel(tuple(round(v) for v in pt))[3]
        if a<128:raise ValueError(f'{name} signal marker lacks visible coverage')
        points.append({'asset':name+'.png','point':list(pt),'alpha':a})
    # Actual native lit/unlit renders and pixel-difference diagnostic.
    pairs={}
    for name,doc,glows in [('signal-insert',insert,['capsule-glow','insert-light']),
                           ('signal-wall',wall,['wall-signal','wall-reflected-light','wall-rays','route-beacon'])]:
        a=_preview(out,doc,name,False,glows).convert('RGB');b=_preview(out,doc,name,True,glows).convert('RGB')
        diff=ImageChops.difference(a,b);box=diff.getbbox()
        if box is None:raise ValueError('signal activation must visibly change actual render')
        pairs[name]={'changed_pixels':sum(1 for v in diff.crop(box).getdata() if any(v)),'changed_bounds':list(box)}
    sheet=Image.new('RGB',(4*360,680),'#192a39');dr=ImageDraw.Draw(sheet)
    for ix,n in enumerate(('signal-insert-unlit','signal-insert-lit','signal-wall-unlit','signal-wall-lit')):
        with Image.open(out/(n+'.png')) as im:sheet.paste(im.convert('RGB').resize((360,640)),(360*ix,40))
        dr.text((360*ix+10,14),n,fill='white')
    sheet.save(out/'signal-actual-review.png')
    after=_inv(out)
    if any(after.get(n)!=v for n,v in before.items()):raise ValueError('prior courier source changed')
    contract={'canvas':[W,H],'fps':24,'affine':{'scale':SCALE,'translate':list(OFFSET)},
      'medium_landmarks':{k:list(v) for k,v in MEDIUM.items()},'insert_landmarks':{k:list(v) for k,v in PINS.items()},
      'wall_center':list(WALL_CENTER),'route_beacon':list(BEACON),
      'anchor_checks':points,'lit_unlit':pairs,'preserved_prior_files':before,
      'insert_scene':ip.name,'wall_scene':wp.name,'insert_glows':['capsule-glow','insert-light'],
      'wall_glows':['wall-signal','wall-reflected-light','wall-rays','route-beacon']}
    _write(out/'signal-model-sheet.json',contract)
    return ip

def make(folder,ss=2):
    target=_target(folder,folder=True)
    with tempfile.TemporaryDirectory(prefix='.courier-signal-',dir=target.parent) as work:
        stage=Path(work)/'fixture';stage.mkdir()
        _make(stage,ss);_rename_noreplace(stage,target)
    return target/'signal-insert-scene.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder')
    p.add_argument('--supersample',type=int,choices=(1,2),default=2)
    a=p.parse_args();print(make(a.folder,a.supersample))
