"""Original native continuous action: examine, lift, sight and lower a signalglass.

A layered close portrait is combined with newly drawn, two-bone sleeve
exposures rather than a rigid moving cutout. The hand and optical prop stay
registered through the actual sighting contact. No external art or audio.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from anime_engine.core import Scene, Track, matrix, multiply
from anime_engine.native_ink import NativeInk
from anime_engine.rig import point
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import courier_beacon_profile as profile
from examples.courier_reaction_portrait import Art
from examples.courier_watchtower import portrait_room, glow
from examples.lockbox_insert_demo import Drawing
from examples.registration_portrait_demo import curve as C

SIZE = (1080, 1920)
FPS = 24
FRAMES = 96
SHOULDER = (333., 1130.)
UPPER, FOREARM = 345., 450.
SLEEVE_ORIGIN = (155, 735)
SLEEVE_SIZE = (920, 880)
LOCAL_SIZE = (486, 370)
WRIST = (205, 320)
EYE = (648, 624)
EYEPIECE = (58, 145)
GRIP = (217, 180)
SIGHT = (EYE[0] + WRIST[0] - EYEPIECE[0],
         EYE[1] + WRIST[1] - EYEPIECE[1])
SIGHT_FIRST, SIGHT_LAST = 32, 49
INK = '#243139'
# Position keys, not individually adjusted arm lengths. Actual held artwork
# is redrawn using the solved shoulder, elbow and wrist at each exposure.
# Author the eyepiece in screen/world space so the instrument travels
# outside the cheeks/nose before approaching the eye laterally. Derive the
# wrist from that actual rotated local contact, never vice versa.
OPTIC_KEYS = [
    (0, 791, 1212, 65), (8, 787, 1229, 65), (12, 774, 1238, 63),
    (16, 830, 1130, 53), (20, 854, 934, 35),
    (24, 851, 751, 14), (26, 832, 650, 2),
    (28, 800, 624, 0), (29, 780, 624, 0), (30, 738, 624, 0),
    (31, 689, 624, 0), (32, *EYE, 0), (49, *EYE, 0),
    (50, 688, 624, 0), (51, 735, 624, 0), (52, 786, 624, 0),
    (54, 831, 650, 3), (58, 855, 815, 20), (62, 850, 990, 37),
    (68, 808, 1170, 55), (76, 784, 1215, 65),
    (86, 791, 1205, 65), (96, 792, 1207, 65)]
EXPOSURES = (0, 4, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26,
             28, 29, 30, 31, 32, 50, 51, 52, 54, 56, 58, 60, 62,
             64, 66, 68, 70, 72, 74, 76, 80, 84, 88, 92)
# Three sighting beats: deliberate narrowed eye; complete blink; new raised
# head contour following the object down. Not a facial raster dissolve.
FACE = ((0, 'look', 'down'), (8, 'look', 'half'), (10, 'look', 'blink'),
        (12, 'look', 'steady'), (24, 'look', 'focus'), (34, 'look', 'focus'),
        (50, 'look', 'steady'), (60, 'look', 'wide'), (72, 'turn', 'wide'),
        (78, 'lift', 'half'), (80, 'lift', 'blink'), (82, 'lift', 'soft'))
SAMPLES = (0, 8, 12, 16, 20, 24, 28, 30, 32, 36, 44, 48, 50, 54,
           60, 64, 70, 76, 82, 88, 95)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def key(f, ease='smooth', **values):
    return {'t': f / FPS, 'ease': ease, **values}


def row(ident, asset, z, **kw):
    return {'id': ident, 'asset': asset, 'z': z, **kw}


def add(a, b, k=1):
    return (a[0] + k*b[0], a[1] + k*b[1])


def direction(a, b):
    d = math.dist(a, b)
    return ((b[0]-a[0])/d, (b[1]-a[1])/d)


def normal(u):
    return (-u[1], u[0])


def solved_elbow(wrist):
    """Analytic, visible bent-arm construction on the same selected side."""
    d = math.dist(SHOULDER, wrist)
    if not abs(UPPER - FOREARM) < d < UPPER + FOREARM:
        raise ValueError('sleeve target outside anatomical segment reach')
    u = direction(SHOULDER, wrist)
    a = (UPPER**2 - FOREARM**2 + d*d) / (2*d)
    h = math.sqrt(UPPER**2 - a*a)
    return add(add(SHOULDER, u, a), normal(u), h)


def optic_track():
    f,x,y,a=OPTIC_KEYS[0]
    return Track({'x':x,'y':y,'rotation':a},
                 [key(f,x=x,y=y,rotation=a) for f,x,y,a in OPTIC_KEYS], FRAMES/FPS)


def pose_at(f):
    t=optic_track().evaluate(f/FPS)
    theta=math.radians(t['rotation'])
    dx,dy=(EYEPIECE[0]-WRIST[0],EYEPIECE[1]-WRIST[1])
    co,si=math.cos(theta),math.sin(theta)
    w=(t['x']-co*dx+si*dy,t['y']-si*dx-co*dy)
    return w,solved_elbow(w),t['rotation']


def sleeve(w, e, ss):
    """A native artist contour with a curved elbow bend and cloth folds.

    The shape is rerasterized from its solved landmarks for each exposure,
    not affine transformed from the first sleeve image.
    """
    d = Drawing(ss=ss, size=SLEEVE_SIZE)
    d.ink = NativeInk(*SLEEVE_SIZE, offset=(-SLEEVE_ORIGIN[0], -SLEEVE_ORIGIN[1]), supersample=ss)
    im = d.canvas()
    s = SHOULDER
    u, v = direction(s,e), direction(e,w)
    n, m = normal(u), normal(v)
    # Wrapping the outer elbow rather than drawing two overlapping outlined
    # cylinders. Inner corner is a bounded fold inset along both segments.
    base = add(s,u,-56)
    top1 = add(base,n,67)
    broad1 = add(add(s,u,75),n,104)
    outer1 = add(add(e,u,-30),n,75)
    outer2 = add(add(e,v,34),m,71)
    cuff1 = add(w,m,40)
    cuff2 = add(w,m,-40)
    inside2 = add(add(e,v,109),m,-59)
    inside1 = add(add(e,u,-119),n,-60)
    broad2 = add(add(s,u,68),n,-87)
    top2 = add(base,n,-69)

    def bez(p,q,r):
        return (*p,*q,*r)
    contour = C(top1,
        bez(add(top1,u,60),add(broad1,u,-25),broad1),
        bez(add(broad1,u,116),add(outer1,u,-66),outer1),
        bez(add(e,n,78),add(e,m,79),outer2),
        bez(add(outer2,v,93),add(cuff1,v,-112),cuff1),
        bez(add(w,v,10),add(w,v,10),cuff2),
        bez(add(cuff2,v,-111),add(inside2,v,36),inside2),
        bez(add(inside2,v,-42),add(inside1,u,35),inside1),
        bez(add(inside1,u,-69),add(broad2,u,78),broad2),
        bez(add(broad2,u,-44),add(top2,u,26),top2),
        bez(add(base,u,-42),add(base,u,-43),top1))
    d.grad(im,contour,('#355762','#25414d'),'x')
    paint = d.canvas()
    # A broad shoulder light rolls into the exterior elbow plane.
    outer_mid = add(add(s,u,165),n,49)
    elbow_mid = add(e,n,43)
    lit = C(add(add(s,u,-25),n,34),
        bez(add(add(s,u,68),n,92),add(outer_mid,u,-49),outer_mid),
        bez(add(outer_mid,u,105),add(elbow_mid,u,-65),elbow_mid),
        bez(add(e,m,50),add(add(e,v,108),m,51),add(add(e,v,201),m,38)),
        bez(add(add(w,v,-86),m,36),add(w,m,34),add(w,m,22)),
        bez(add(add(w,v,-107),m,7),add(add(e,v,170),m,-2),add(add(e,v,85),m,9)),
        bez(add(e,n,13),add(add(s,u,205),n,12),add(add(s,u,107),n,21)),
        bez(add(add(s,u,34),n,9),add(add(s,u,10),n,12),add(add(s,u,-25),n,34)))
    d.shape(paint,lit,'#4c7076')
    # Interior elbow creases: shape shrinks as the arm straightens.
    for j, width in enumerate((5, 3.3, 2)):
        p = add(add(e,u,-87-j*27),n,-28-j*8)
        q = add(add(e,v,66+j*28),m,-39-j*5)
        mid = add(add(e,u,-44-j*11),v,27+j*10)
        d.line(paint,C(p,bez(add(p,u,26),mid,q)),'#203b46',width)
        if j<2:
            d.line(paint,C(add(p,n,7),bez(add(add(p,u,26),n,7),add(mid,n,7),add(q,m,7))),'#73908c',1.8)
    # A seam follows the actual long axis rather than sliding across the cel.
    seam = C(add(add(s,u,-3),n,46),bez(add(add(s,u,130),n,53),add(add(e,u,-70),n,35),add(e,n,49)),
             bez(add(add(e,v,81),m,55),add(add(w,v,-118),m,28),add(add(w,v,-20),m,32)))
    d.line(paint,seam,'#78968e',2.8)
    d.line(paint,C(add(add(s,u,85),n,-56),bez(add(add(s,u,143),n,-47),add(add(e,u,-80),n,-12),add(add(e,u,-58),n,-7))),'#172f3c',3.2)
    mask=d.canvas();d.shape(mask,contour,'white')
    paint.putalpha(ImageChops.multiply(paint.getchannel('A'),mask.getchannel('A')))
    im.alpha_composite(paint)
    d.line(im,contour+[contour[0]],INK,4.5)
    # Folded cuff band. This is real material at the wrist, not a gap.
    cuff = [add(add(w,v,-72),m,49),add(w,m,40),
            add(add(w,v,3),m,-42),add(add(w,v,-70),m,-51)]
    d.metal(im,cuff,('#42656b','#263f49'),edge=INK,w=4)
    d.line(im,[add(add(w,v,-62),m,42),add(add(w,v,-63),m,-43)],'#8da39b',2)
    d.line(im,[add(add(w,v,-13),m,32),add(add(w,v,-14),m,-33)],'#9d9274',1.5)
    bx,by=add(add(w,v,-44),m,-24)
    d.oval(im,(bx-7,by-7,bx+7,by+7),'#bd9b6b',INK,1.7)
    d.line(im,[(bx-3,by-2),(bx+3,by+2)],'#ead1a2',1.3)
    return d.ink.finish(im)


class CompactOptic(Drawing):
    # The long objective barrel is deliberately shortened in the source
    # vector paths to retain a generous clear right margin during the raise.
    # Map only x > 270; the contact eyepiece and grip coordinates are exact.
    @staticmethod
    def compact(p):
        return (p[0] if p[0]<=270 else 270+(p[0]-270)*.65,p[1])
    def shape(self,im,p,col,edge=None,w=1):
        super().shape(im,[self.compact(x) for x in p],col,edge,w)
    def line(self,im,p,col,w=1):
        super().line(im,[self.compact(x) for x in p],col,w)
    def grad(self,im,p,colors,axis='y'):
        super().grad(im,[self.compact(x) for x in p],colors,axis)
    def oval(self,im,b,col,edge=None,w=1):
        super().oval(im,(*self.compact(b[:2]),*self.compact(b[2:])),col,edge,w)


def signalglass(ss):
    d = CompactOptic(ss=ss,size=LOCAL_SIZE);im=d.canvas()
    # Eyepiece and rubber shade, telescoping brass collar and objective.
    # The local pin (58,145) is solid dark rubber, not a transparent hole.
    body=C((70,102),(100,99,120,96,141,95),
           (181,93,237,91,283,89),(326,87,378,84,409,87),
           (434,88,447,115,447,146),(447,176,432,204,408,206),
           (312,207,206,203,140,195),(109,192,90,188,70,186))
    d.metal(im,body,('#d3b17f','#675948'),w=3.5)
    d.metal(im,[(57,104),(88,109),(88,183),(57,187)],('#4c5556','#222e37'),w=3)
    d.oval(im,(44,106,70,185),'#26363b',INK,3)
    d.oval(im,(47,117,62,173),'#51646a',INK,1.7)
    d.line(im,[(59,113),(59,178)],'#89928a',2)
    # Intricate lens brass, etched split rings and black grip ridges.
    for x0,x1,col in [(96,123,('#bba77b','#615a4b')),(133,151,('#d5bc86','#827052')),
                     (175,262,('#334b54','#1c2d36')),(278,307,('#cbb485','#77624a')),
                     (383,418,('#d1b98a','#806d53'))]:
        d.metal(im,[(x0,98),(x1,95),(x1,200),(x0,197)],col,w=2.3)
    for x in range(182,263,10):
        d.line(im,[(x,108),(x,190)],'#71827b',1.6)
    for x in (103,141,286,392):
        d.line(im,[(x,111),(x,188)],'#e2ce9f',1.7)
    d.line(im,C((153,111),(215,103,304,101,378,104)),'#f4d6a3',3.6)
    d.line(im,C((153,185),(217,191,306,190,382,192)),'#51493f',2)
    d.oval(im,(410,87,451,204),'#756956',INK,3)
    d.oval(im,(419,98,449,193),'#213d49','#222f37',2)
    d.oval(im,(426,111,447,181),'#386375','#435b64',1.8)
    # The subtle lens reflection is a curved glint, not a star graphic.
    d.line(im,C((432,119),(440,131,441,149,435,161)),'#b2c6b3',2.8)
    d.line(im,C((430,129),(434,139,435,151,431,158)),'#71949a',1.5)
    return d.ink.finish(im)


def hand(ss, focus=False):
    """Separate palm and foreground knuckles, independently recut grip cel.

    Hand is original native ink; four fingers wrap the focus barrel and
    the thumb stays below against the body. Wrist and barrel contact remain
    fixed when the forefinger shifts into the focus posture.
    """
    d=Drawing(ss=ss,size=LOCAL_SIZE)
    back=d.canvas()
    # Long palm and curved thenar pad below the barrel.
    outline=C((172,329),(166,302,165,273,173,252),
          (166,229,165,204,175,183),(185,169,199,157,210,158),
          (226,156,237,174,246,190),(268,212,275,234,270,257),
          (265,278,249,295,244,326),(224,339,193,341,172,329))
    d.metal(back,outline,('#b77b63','#e4b08b'),edge='#654843',w=3,axis='x')
    d.shape(back,C((181,294),(182,267,178,247,176,232),(174,210,186,193,196,188),
       (207,196,207,214,201,231),(204,257,217,279,214,325),
       (198,331,188,326,181,294)),'#9f6b58')
    d.line(back,C((225,285),(240,266,249,245,242,228)),'#edc39d',2.4)
    d.line(back,C((187,268),(198,272,213,279,214,295)),'#9b6556',2.2)
    fg=d.canvas()
    # Four curved digital shapes taper to different lengths/root angles.
    # Three rounded knuckles retain the same contact on the focus grip.
    fingers = [
      C((172,229),(157,216,156,194,169,177),(181,159,197,152,209,156),
         (219,161,216,173,205,180),(191,189,181,205,182,219),(179,228,177,232,172,229)),
      C((191,230),(181,211,185,188,201,173),(217,155,236,150,246,158),
         (253,166,245,179,232,184),(214,193,209,214,208,227),(202,235,196,236,191,230)),
      C((215,242),(207,222,213,201,232,188),(247,176,264,174,272,181),
         (281,189,272,201,258,206),(242,213,232,229,232,239),(228,247,220,248,215,242)),
      C((240,256),(233,237,241,222,258,211),(273,200,285,203,290,211),
         (294,220,284,230,273,234),(259,242,256,252,254,260),(249,264,243,263,240,256)),
    ]
    if focus:
        # Index pad reaches forward and rolls onto focus ring; other three
        # finger paths and the grip at (217,180) remain registered.
        fingers[0]=C((172,229),(155,214,158,190,173,171),
          (185,155,193,143,210,139),(225,136,229,146,220,156),
          (211,164,194,180,187,201),(185,218,179,233,172,229))
    for i,path in reversed(list(enumerate(fingers))):
        d.metal(fg,path,('#bf856a','#eac19c'),edge='#774f48',w=2.5,axis='x')
    for path in [
      C((169,202),(173,192,175,187,184,180)),
      C((194,203),(200,192,206,183,216,177)),
      C((222,217),(229,207,237,200,246,196)),
      C((246,238),(254,227,260,220,270,217)),
    ]:d.line(fg,path,'#f2d0a9',2)
    for path in [C((177,211),(181,210,186,213,189,217)),
                 C((203,215),(207,214,211,217,214,222)),
                 C((229,229),(232,228,237,232,239,236))]:
        d.line(fg,path,'#9f6b58',1.4)
    # Thumb hooks below and crosses the bony root without hiding the index.
    thumb=C((236,287),(248,278,265,261,261,250),(255,241,243,248,232,258),
            (223,268,212,269,205,277),(201,285,212,295,223,293),(228,291,232,290,236,287))
    d.metal(fg,thumb,('#c18b70','#e5b698'),edge='#805b4d',w=2.3,axis='x')
    d.line(fg,C((218,282),(228,276,237,264,248,257)),'#eec5a5',1.7)
    return d.ink.finish(back),d.ink.finish(fg)


def focus_face(a, mode):
    # Same published look geometry, independently drawn eye/eyelid and brow;
    # pupil looks down toward hand, then narrows toward the eyepiece.
    g=profile.POSES['look']; im=a.canvas()
    x0,y0,x1,y1=g['eye']; width=x1-x0; cy=(y0+y1)/2
    op=16 if mode=='down' else 9
    top=cy-op; low=cy+op*.6
    contour=C((x0,cy),(x0+width*.29,top,x0+width*.7,top-3,x1,cy-6),
              (x0+width*.73,low,x0+width*.37,low+2,x0,cy))
    a.shape(im,contour,'#f3e6d1')
    pupil=a.canvas();cx=x0+width*(.65 if mode=='down' else .85)
    py=cy+(7 if mode=='down' else -1)
    a.oval(pupil,(cx-17,py-21,cx+17,py+21),'#55786e','#2a4144',2)
    a.oval(pupil,(cx-8,py-14,cx+8,py+14),'#23363c')
    a.oval(pupil,(cx+3,py-10,cx+8,py-4),'#fff1cd')
    a.clip(im,pupil,contour)
    a.taper(im,C((x0,cy),(x0+width*.29,top,x0+width*.7,top-3,x1,cy-6)),'#26343d',5.3,1.5)
    a.taper(im,C((x0+3,cy+1),(x0+width*.37,low+2,x0+width*.73,low,x1-2,cy-6)),'#925e55',2.2,.6)
    bx0,by0,bx1,by1=g['brow']; lift=1 if mode=='down' else 7
    a.shape(im,C((bx0,by0+6),(bx0+37,by0-14,bx1-27,by1+lift,bx1,by1+lift+3),
       (bx1-26,by1+lift+8,bx0+32,by0-5,bx0,by0+11)),'#473a37')
    a.taper(im,C((bx0+10,by0+4),(bx0+40,by0-9,bx1-28,by1+lift,bx1-4,by1+lift+2)),'#76574a',2,.5)
    mx,my=g['mouth']
    a.taper(im,C((mx-30,my+1),(mx-13,my-2,mx+2,my+1,mx+12,my-3)),'#80554b',3,.8)
    return a.finish(im)


def coat(a):
    """New torso drawing with one far sleeve; near arm is separate ink.

    The former profile coat had a hanging near sleeve baked into its image.
    Retaining that artwork below the moving sleeve looked like a third arm.
    This torso is independently re-inked to reserve the shoulder for the
    animated drawing; seams and straps remain in the original palette.
    """
    im=a.canvas()
    p=C((381,1023),(449,982,548,969,620,1001),
        (683,1024,749,1066,778,1128),(824,1260,836,1458,865,1560),
        (893,1703,952,1831,1002,1928),(796,1938,345,1940,185,1935),
        (239,1725,270,1530,273,1395),(270,1275,263,1198,293,1122),
        (315,1073,353,1045,381,1023))
    a.grad(im,p,('#294953','#42696e'),'x',INK,5)
    # Far shoulder and sleeve, continuous broad silhouette outside body.
    far=C((644,1020),(713,1050,772,1112,793,1198),
          (811,1288,815,1400,846,1538),(887,1715,947,1825,990,1934),
          (906,1932,821,1932,756,1932),(738,1749,697,1593,678,1464),
          (655,1313,641,1159,644,1020))
    a.grad(im,far,('#22414b','#345861'),'x',INK,3.5)
    a.shape(im,C((700,1090),(759,1150,769,1220,773,1299),
        (781,1437,805,1553,840,1687),(872,1803,924,1870,948,1932),
        (914,1934,889,1934,861,1933),(805,1751,768,1621,749,1488),
        (730,1354,712,1211,700,1090)),'#466f71')
    # Near torso is a drape, not an outlined hanging third sleeve.
    a.shape(im,C((312,1210),(315,1330,353,1439,365,1554),
        (381,1690,362,1826,337,1935),(285,1935,243,1935,218,1933),
        (261,1732,289,1540,290,1410),(292,1305,287,1255,312,1210)),'#24444e')
    a.shape(im,C((360,1324),(385,1435,443,1539,491,1637),
        (535,1736,535,1835,528,1933),(483,1934,427,1934,396,1933),
        (439,1764,411,1650,389,1533),(368,1460,357,1397,360,1324)),'#325965')
    # Dark facing and lapel follow turned chest.
    lapel=C((547,1002),(588,1013,651,1034,687,1066),
      (666,1144,641,1210,616,1254),(657,1283,680,1299,693,1320),
      (647,1410,604,1481,566,1582),(552,1436,538,1301,526,1190),
      (515,1110,523,1049,547,1002))
    a.grad(im,lapel,('#315a63','#254955'),'x',INK,3)
    a.shape(im,[(687,1066),(740,1140),(718,1240),(671,1215),
                 (693,1320),(566,1582),(551,1539),(616,1254)],
                 '#1d3842',INK,3)
    strap=C((344,1053),(365,1044,386,1040,399,1042),
      (447,1157,489,1275,534,1387),(594,1541,669,1722,729,1934),
      (703,1934,678,1934,660,1933),(574,1706,510,1525,453,1375),
      (410,1250,367,1131,344,1053))
    a.grad(im,strap,('#5b4739','#927452'),'x',INK,3.5)
    a.taper(im,C((368,1063),(420,1211,463,1352,523,1513),
      (581,1655,651,1826,687,1935)),'#c7a178',3.2,.7)
    for points,c,w in [
      (C((309,1330),(317,1475,344,1591,369,1695)),'#19343f',3.2),
      (C((376,1526),(395,1660,398,1799,386,1884)),'#658a87',2.1),
      (C((604,1560),(609,1698,634,1837,660,1908)),'#19343f',3),
      (C((731,1171),(761,1231,770,1302,779,1364)),'#87a6a0',2.7),
      (C((767,1454),(795,1574,818,1664,853,1730)),'#1b3944',3.3)]:
        a.taper(im,points,c,w,.7)
    for x,y in ((764,1497),(789,1608),(816,1730)):
        a.oval(im,(x-7,y-7,x+7,y+7),'#ac8d62',INK,1.9)
        a.line(im,[(x-3,y-2),(x+2,y+2)],'#dfc096',1.3)
    return a.finish(im)


def background(ss):
    # Use the already original watchtower architecture and grade it to a
    # blue hour window. A separate distant warm signal provides story focus.
    im=portrait_room(ss).convert('RGB')
    im=Image.blend(im,Image.new('RGB',SIZE,'#152936'),.32).convert('RGBA')
    im.alpha_composite(glow((862,651),(285,420),'#f1ca8f',76))
    d=Drawing(ss=ss);sky=d.canvas()
    # Distant signal is a tiny, locally authored practical light.
    # The small observation tower actually meets the distant rocky ridge.
    # A warm window, masonry side plane and roof provide recognizable scale.
    d.shape(sky,C((804,830),(825,802,841,770,856,762),
       (875,756,884,778,899,797),(915,816,931,814,962,833),
       (956,864,879,873,841,854),(829,848,814,842,804,830)),'#5b7073')
    d.shape(sky,[(852,765),(863,769),(877,763),(897,798),(861,842),(827,835)],'#52696e')
    d.shape(sky,[(851,776),(851,694),(870,686),(883,696),(888,785),
                  (870,777)],'#435e67')
    d.shape(sky,[(870,686),(883,696),(888,781),(870,777)],'#314c57')
    d.shape(sky,[(846,694),(868,667),(888,693),(882,698),(868,679),(851,699)],'#34515a')
    d.shape(sky,[(858,705),(866,701),(866,715),(858,718)],'#d6b981')
    d.shape(sky,[(872,704),(877,707),(877,719),(872,716)],'#718b89')
    d.oval(sky,(862,671,870,680),'#f3dca5')
    d.line(sky,[(865,677),(865,690)],'#d7c8a1',2)
    im.alpha_composite(d.ink.finish(sky).filter(ImageFilter.GaussianBlur(2.2)))
    return im


def scene_doc():
    keys=[]
    for f in EXPOSURES:
        w,e,rotation=pose_at(f)
        keys.append(key(f,'hold',x=w[0],y=w[1],rotation=rotation))
    wrist=pose_at(0)[0]
    layers=[
        row('room','room.png',-20,pivot=[540,960],transform={'x':540,'y':960,'scale':1.30}),
        row('coat','coat.png',0),
        {'id':'head-base','z':1,'cels':[{'t':f/FPS,'asset':f'head-{p}.png'} for f,p,_ in FACE]},
        {'id':'face','z':2,'cels':[{'t':f/FPS,'asset':f'face-{p}-{x}.png'} for f,p,x in FACE]},
        row('scarf','scarf.png',3),
        {'id':'sleeve','z':4,'transform':{'x':SLEEVE_ORIGIN[0],'y':SLEEVE_ORIGIN[1]},
         'cels':[{'t':f/FPS,'asset':f'sleeve-{f:03}.png'} for f in EXPOSURES]},
        {'id':'grip-control','pivot':list(WRIST),'transform':{'x':wrist[0],'y':wrist[1]},
         'keyframes':keys},
        row('palm','palm.png',5,parent='grip-control'),
        row('glass','glass.png',6,parent='grip-control'),
        {'id':'fingers','parent':'grip-control','z':7,
         'cels':[{'t':f/FPS,'asset':name} for f,name in
                 ((0,'fingers.png'),(34,'fingers-focus.png'),(46,'fingers.png'))]},
    ]
    # Whole frame retains eye, grip, elbow and near sleeve; very small push
    # in toward the gaze, not a camera cut hiding a contact issue.
    return {'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS,'duration':FRAMES/FPS,
             'background':'#142833'},'layers':layers,
            'camera':{'keyframes':[key(0,scale=.94,x=-107,y=65),key(32,scale=.945,x=-110,y=65),
               key(48,scale=.947,x=-110,y=65),key(FRAMES,scale=.95,x=-110,y=65)]}}


def active_asset(layer,f):
    return layer['cels'][max(i for i,t in enumerate(layer['times']) if t<=f/FPS)][1]


def checks(s):
    errors=[]; eye_errors=[]; lengths=[]
    sleeve_alphas=[]; sources=[]; eye_alphas=[]; grip_alphas=[]; margins=[]
    for f in range(FRAMES):
        exposure=max(i for i in EXPOSURES if i<=f)
        w,e,rotation=pose_at(exposure)
        lengths.append(max(abs(math.dist(SHOULDER,e)-UPPER),abs(math.dist(e,w)-FOREARM)))
        mats=s.world_matrices(f/FPS)[0]
        camera=s.camera.evaluate(f/FPS);cx,cy=SIZE[0]/2,SIZE[1]/2
        camera['x']+=cx;camera['y']+=cy
        cam=matrix(camera,(cx,cy))
        glass_screen=multiply(cam,mats['glass'])
        box=s.ids['glass']['asset'].getbbox()
        corners=[point(glass_screen,x,y) for x in (box[0],box[2]) for y in (box[1],box[3])]
        margins.append(min(min(x,y,SIZE[0]-x,SIZE[1]-y) for x,y in corners))
        observed=point(mats['grip-control'],*WRIST)
        errors.append(math.dist(observed,w))
        if SIGHT_FIRST<=f<=SIGHT_LAST:
            eye_errors.append(math.dist(point(mats['glass'],*EYEPIECE),EYE))
            eye_alphas.append(active_asset(s.ids['head-base'],f).getchannel('A').getpixel(EYE))
        # Pixel contact on actual authored foreground grip and objective.
        grip_alphas.append(active_asset(s.ids['fingers'],f).getchannel('A').getpixel(GRIP))
        # Probe a registered point just inside the sleeve cuff plus shoulder.
        v=direction(e,w)
        cuff=add(w,v,-8)
        sleeve_im=active_asset(s.ids['sleeve'],f)
        def alpha(p):
            return sleeve_im.getpixel(tuple(round(p[i]-SLEEVE_ORIGIN[i]) for i in (0,1)))[3]
        sleeve_alphas.append(min(alpha(cuff),alpha(SHOULDER)))
        sources.append(exposure)
    if max(errors)>1e-6 or max(lengths)>1e-6 or max(eye_errors)>1e-6:
        raise ValueError('registered pose/contact mismatch')
    if min(sleeve_alphas+eye_alphas+grip_alphas)<220:
        raise ValueError('actual visible pin lost')
    # Verify eye and grip actually lie in nonzero alpha on each prop cel.
    glass=s.ids['glass']['asset'];palm=s.ids['palm']['asset']
    pins={'eye':glass.getpixel(EYEPIECE)[3],'barrel':glass.getpixel(GRIP)[3],
          'wrist':palm.getpixel(WRIST)[3]}
    if min(pins.values())<220:raise ValueError('prop or palm pin is transparent')
    if min(margins)<12:raise ValueError('optical prop clipped by camera')
    # Verify actual renderer output, not just source coordinates. The
    # independent alpha passes must coincide on native projected pins.
    # The approaching optic must not cut through the mouth/nose/cheek.
    # Check actual native alpha intersections at held optical exposure
    # boundaries. Only deliberate eye-side overlap in the eye corridor is
    # permitted in the last lateral approach / first lateral withdrawal.
    collision=[]
    for f in EXPOSURES:
        head=s.frame(f,layer_ids={'head-base'},transparent=True).getchannel('A')
        prop=s.frame(f,layer_ids={'glass'},transparent=True).getchannel('A')
        both=ImageChops.multiply(head,prop).point([0]*128+[255]*128)
        count=both.histogram()[255]
        box=both.getbbox()
        if f<30 or f>=52:
            if count:raise ValueError(f'eyepiece intersects face before/after eye approach at frame {f}')
        else:
            camera=s.camera.evaluate(f/FPS);cx,cy=SIZE[0]/2,SIZE[1]/2
            camera['x']+=cx;camera['y']+=cy
            cam=matrix(camera,(cx,cy))
            _,lo=point(cam,0,538);_,hi=point(cam,0,680)
            if box and (box[1]<math.floor(lo) or box[3]>math.ceil(hi)):
                raise ValueError(f'eyepiece leaves safe eye corridor at frame {f}')
        collision.append({'frame':f,'opaque_overlap':count,'bbox':box})
    rendered=[]
    for f in (0,16,24,30,32,34,40,48,54,60,76,95):
        mats=s.world_matrices(f/FPS)[0]
        camera=s.camera.evaluate(f/FPS);cx,cy=SIZE[0]/2,SIZE[1]/2
        camera['x']+=cx;camera['y']+=cy
        cam=matrix(camera,(cx,cy))
        def sample(layer,local,reference):
            x,y=point(multiply(cam,mats[reference]),*local)
            return s.frame(f,layer_ids={layer},transparent=True).getpixel((round(x),round(y)))[3]
        grip=(sample('glass',GRIP,'glass'),sample('fingers',GRIP,'glass'))
        wrist=(sample('sleeve',WRIST,'grip-control'),sample('palm',WRIST,'grip-control'))
        eye=(sample('glass',EYEPIECE,'glass'),sample('head-base',EYEPIECE,'glass')) if SIGHT_FIRST<=f<=SIGHT_LAST else None
        if min(grip+wrist+(eye or ()))<210:raise ValueError('composed pin is transparent')
        rendered.append({'frame':f,'grip':grip,'wrist':wrist,'eye':eye})
    return {'frames':FRAMES,'sleeve_exposures':len(set(sources)),
      'upper_and_forearm_max_native_length_error':max(lengths),
      'wrist_max_native_error':max(errors),'sight_frames':len(eye_errors),
      'eye_max_native_error':max(eye_errors),'min_sleeve_alpha':min(sleeve_alphas),
      'min_head_eye_alpha':min(eye_alphas),'min_finger_grip_alpha':min(grip_alphas),
      'native_asset_pins':pins,'asset_pixels':s.total_pixels,
      'min_prop_frame_margin':min(margins),'rendered_pin_checks':rendered,
      'occlusion_checks':collision}


def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.signalglass-') as td:
        out=Path(td)/'signalglass';out.mkdir();art=Art(ss)
        background(ss).save(out/'room.png')
        coat(art).save(out/'coat.png');profile.scarf(art).save(out/'scarf.png')
        heads={}
        for p in sorted({p for _,p,_ in FACE}):
            head=profile.head(art,p);head.save(out/f'head-{p}.png');heads[p]=head.getchannel('A')
        face_outside={}
        for p,x in sorted({(p,x) for _,p,x in FACE}):
            ink=focus_face(art,x) if x in ('down','focus') else profile.face(art,p,x)
            ink.save(out/f'face-{p}-{x}.png')
            face_outside[f'{p}-{x}']=ImageChops.multiply(ink.getchannel('A'),ImageChops.invert(heads[p])).getextrema()[1]
        if max(face_outside.values())>8:raise ValueError('facial ink leaves registered head')
        for f in EXPOSURES:
            w,e,_=pose_at(f);sleeve(w,e,ss).save(out/f'sleeve-{f:03}.png')
        palm,fingers=hand(ss);_,focus=hand(ss,True)
        palm.save(out/'palm.png');fingers.save(out/'fingers.png');focus.save(out/'fingers-focus.png')
        signalglass(ss).save(out/'glass.png')
        write(out/'scene.json',scene_doc())
        write(out/'project.json',{'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},
                   'shots':[{'id':'signalglass','scene':'scene.json','start':0,'end':FRAMES}]})
        s=Scene(out/'scene.json')
        report=checks(s);report['face_outside']=face_outside
        report['samples']=[{'frame':f,'rgba_sha256':sha(s.frame(f).tobytes())}
                           for f in (0,12,24,32,40,48,60,76,82,95)]
        if len({x['rgba_sha256'] for x in report['samples']})!=len(report['samples']):
            raise ValueError('sample motion missing')
        write(out/'signalglass-report.json',report)
        _rename_noreplace(out,target)
    return target/'project.json'


def sheet(video,out,all_frames=False):
    out=_target(out,folder=True)
    if out.suffix.lower()!='.png':raise ValueError('fresh PNG required')
    frames=tuple(range(FRAMES)) if all_frames else SAMPLES
    width,height,cols=(135,240,8) if all_frames else (216,384,5)
    cell_h=height+22
    grid=Image.new('RGB',(width*cols,cell_h*math.ceil(len(frames)/cols)),'#19242d')
    draw=ImageDraw.Draw(grid)
    dec=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
       '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    n=0; hashes=[]; full=hashlib.sha256();count=SIZE[0]*SIZE[1]*3
    try:
        while True:
            data=dec.stdout.read(count)
            if not data:break
            if len(data)!=count or n>=FRAMES:raise ValueError('wrong decoded frame')
            full.update(data);hashes.append(sha(data))
            if n in frames:
                i=frames.index(n);x=i%cols*width;y=i//cols*cell_h
                grid.paste(Image.frombytes('RGB',SIZE,data).resize((width,height),Image.Resampling.LANCZOS),(x,y))
                draw.text((x+6,y+height+3),f'Frame {n:02}',fill='white')
            n+=1
        dec.stdout.close()
        if dec.wait(timeout=30) or n!=FRAMES:raise ValueError('complete native decode failed')
    finally:
        if dec.poll() is None:dec.kill();dec.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.signalglass-sheet-') as td:
        dest=Path(td)/'sheet.png';grid.save(dest);_rename_noreplace(dest,out)
    return {'decoded_frames':n,'distinct_frames':len(set(hashes)),'rgb24_sha256':full.hexdigest(),
            'sheet_sha256':sha(out.read_bytes())}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('build');b.add_argument('out')
    s=sub.add_parser('sheet');s.add_argument('video');s.add_argument('out');s.add_argument('--all',action='store_true')
    args=p.parse_args(argv)
    if args.cmd=='build':print(build(args.out))
    else:print(json.dumps(sheet(args.video,args.out,args.all),indent=2))


if __name__=='__main__':
    main()
