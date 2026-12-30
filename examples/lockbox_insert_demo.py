"""Original perspective lockbox and registered medium/insert artwork handoff."""
from __future__ import annotations
import argparse, copy, io, json, math, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor, ImageChops
from anime_engine.core import Scene
from anime_engine.native_ink import NativeInk
from anime_engine.registered_ora import export, revise
from examples.registration_portrait_demo import curve as C
from examples import layered_face_portrait as previous

W,H=1080,1920
CENTER=(620,1060); SUPPORT=(125,1330)
MEDIUM_CENTER=(530,1360); MEDIUM_SUPPORT=(365,1450)
INK='#242c3b'; BRASS='#d9b37d'; DARK='#443e42'; COPPER='#c68f72'
class Drawing:
    def __init__(self, medium=False, ss=2, size=(W,H)):
        self.ink=NativeInk(*size,1/3 if medium else 1,(970/3,3020/3) if medium else (0,0),supersample=ss)
    def canvas(self):return self.ink.canvas()
    def shape(self,im,p,col,edge=None,w=1):self.ink.shape(im,p,col,edge,w)
    def line(self,im,p,col,w=1):self.ink.stroke(im,p,col,w)
    def oval(self,im,b,col,edge=None,w=1):self.ink.oval(im,b,col,edge,w)
    def grad(self,im,p,colors,axis='y'):
        xy=self.ink.points(p);xs=[v[0] for v in xy];ys=[v[1] for v in xy]
        x0,y0=max(0,min(xs)),max(0,min(ys));x1,y1=min(im.width,max(xs)+1),min(im.height,max(ys)+1)
        if x0>=x1 or y0>=y1:return
        m=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(m).polygon([(x-x0,y-y0) for x,y in xy],fill=255)
        a,b=map(ImageColor.getrgb,colors);patch=Image.new('RGBA',m.size);dr=ImageDraw.Draw(patch)
        n=patch.height if axis=='y' else patch.width
        for t in range(n):
            rgb=tuple(round(v+(u-v)*t/max(1,n-1)) for v,u in zip(a,b))+(255,)
            dr.line((0,t,patch.width,t) if axis=='y' else (t,0,t,patch.height),fill=rgb)
        patch.putalpha(m);im.alpha_composite(patch,(x0,y0))
    def metal(self,im,p,colors,edge=INK,w=3,axis='y'):
        self.grad(im,p,colors,axis);self.line(im,p+[p[0]],edge,w)
    def save(self,im,dest):self.ink.save(im,dest)

class HandDrawing(Drawing):
    """Re-ink authored hand paths in a similarity registration, not a PNG."""
    # Source grip and wrist are explicitly registered to matched shot pins.
    # Complex ratio maps original (wrist-grip) to the desired native vector.
    source=complex(812-620,1215-1060)
    target=complex(902-620,1009-1060)
    ratio=target/source
    def _map(self,p):
        v=(complex(*p)-complex(*CENTER))*self.ratio+complex(*CENTER)
        return (v.real,v.imag)
    def shape(self,im,p,col,edge=None,w=1):
        super().shape(im,[self._map(v) for v in p],col,edge,w*abs(self.ratio))
    def line(self,im,p,col,w=1):
        super().line(im,[self._map(v) for v in p],col,w*abs(self.ratio))
    def grad(self,im,p,colors,axis='y'):
        super().grad(im,[self._map(v) for v in p],colors,axis)
    def oval(self,im,b,col,edge=None,w=1):
        x0,y0,x1,y1=b;cx,cy=(x0+x1)/2,(y0+y1)/2
        points=[(cx+math.cos(i*2*math.pi/48)*(x1-x0)/2,cy+math.sin(i*2*math.pi/48)*(y1-y0)/2) for i in range(48)]
        self.shape(im,points,col,edge,w)

def circle(x,y,r,n=80):return [(x+math.cos(i*2*math.pi/n)*r,y+math.sin(i*2*math.pi/n)*r) for i in range(n)]
def diamond(x,y,r):return [(x,y-r),(x+r*.7,y),(x,y+r),(x-r*.7,y)]
def arc(x,y,r,a,b):return [(x+math.cos(math.radians(a+(b-a)*i/32))*r,y+math.sin(math.radians(a+(b-a)*i/32))*r) for i in range(33)]

def box_body(d):
    im=d.canvas()
    # Physical case seen above desk from the same camera-facing dial plane;
    # angular back lid and left wall establish actual perspective.
    back=[(120,914),(270,740),(781,689),(912,820),(879,1124),(156,1247)]
    front=[(125,914),(876,842),(879,1231),(817,1362),(130,1459),(91,1356)]
    side=[(91,1356),(125,914),(270,740),(235,1195),(130,1459)]
    d.metal(im,side,('#53483f','#2e3841'),w=4)
    d.metal(im,back,('#93846a','#514c48'),w=4,axis='x')
    d.metal(im,front,('#52636a','#293b49'),w=5)
    # Thick lid cap, edge lip and dark seam wrap around the case.
    top=[(125,914),(270,740),(781,689),(912,820),(876,868),(128,947)]
    d.metal(im,top,('#bb9b70','#77684f'),w=5,axis='x')
    topin=[(173,890),(295,770),(759,723),(855,814),(838,835),(171,924)]
    d.metal(im,topin,('#3a515b','#667472'),w=2)
    d.line(im,[(175,898),(301,780),(756,734),(843,814)],'#dfc39b',2)
    d.line(im,[(136,949),(874,870),(902,834)],'#1e2937',7)
    d.line(im,[(135,958),(877,878),(900,837)],'#b38c62',2)
    # Main inset panel with copper channel and corner braces.
    panel=[(151,982),(852,904),(853,1221),(796,1339),(151,1426),(119,1351)]
    d.metal(im,panel,('#9f8b69','#5d5146'),w=3)
    inner=[(177,1008),(829,937),(830,1212),(775,1318),(175,1398),(149,1345)]
    d.metal(im,inner,('#526c70','#263e4d'),w=3)
    d.line(im,[(181,1019),(818,948),(820,1199)],'#9bb0a4',2)
    d.line(im,[(158,1345),(183,1384),(765,1307)],'#1b2b3b',5)
    # Corner straps continue across edge, corners worn by years of use.
    for p in [[(132,950),(190,945),(178,1052),(144,1058),(132,1101),(112,1081)],
              [(817,876),(874,870),(875,1002),(840,1004),(840,965),(814,966)],
              [(107,1314),(153,1308),(177,1394),(222,1387),(213,1445),(132,1457),(91,1355)],
              [(780,1303),(824,1215),(878,1210),(879,1233),(819,1361),(741,1372),(743,1326)]]:
        d.metal(im,p,('#d5b581','#7b624b'),w=3,axis='x')
    for x,y in [(148,981),(148,1014),(845,911),(853,946),(132,1348),(167,1427),(797,1331),(845,1241)]:
        d.oval(im,(x-8,y-8,x+8,y+8),'#8b7455',INK,2)
        d.line(im,[(x-4,y+3),(x+4,y-3)],'#4c4650',2)
        d.line(im,[(x-6,y-4),(x-2,y-6)],'#e4c79a',1)
    # Original engraved travel-cartouche, beveled geometry and decorative
    # filigree are independent from the dial and remain fixed as it turns.
    for k in range(3):
        xx=296+k*9; yy=1122-k*7
        d.line(im,[(xx-48,yy+25),(xx,yy-29),(xx+47,yy+14),(xx,yy+61),(xx-48,yy+25)],'#7e9590',2)
    d.shape(im,diamond(300,1135,20),'#bfb289','#4f5e5f',2)
    for p in [C((203,1240),(266,1160,311,1257,358,1220),(398,1187,440,1151,481,1174)),
              C((231,1324),(297,1270,357,1307,398,1288),(454,1260,495,1240,525,1248)),
              C((703,1218),(728,1170,754,1187,777,1140))]:
        d.line(im,p,'#78908c',2.1)
    for x,y in [(220,1254),(358,1244),(400,1295),(525,1248),(770,1145)]:
        d.oval(im,(x-4,y-4,x+4,y+4),'#a0aa93')
    # Thin moving-room reflected edge / physical highlights.
    d.line(im,[(195,889),(299,784),(752,741)],'#d4c198',2)
    for x,y,l in [(241,993,38),(458,971,41),(763,934,25),(193,1382,31),(614,1334,48)]:
        d.line(im,[(x,y),(x+l,y-4)],'#b6a585',1)
        d.line(im,[(x+6,y+3),(x+l*.6,y+1)],'#333d47',1)
    return im

def dial_bezel(d):
    im=d.canvas();x,y=CENTER
    # Fixed base ring and engraved radial detents; moving rotor sits over it.
    d.metal(im,circle(x,y+5,87),('#5a5047','#273442'),w=4)
    d.metal(im,circle(x,y,84),('#dbc195','#685340'),w=3,axis='x')
    d.metal(im,circle(x,y,74),('#7c715d','#3f4b4d'),w=2)
    d.oval(im,(x-65,y-65,x+65,y+65),'#26333d','#b5a079',2)
    d.line(im,arc(x,y,79,194,325),'#f7d9a0',3)
    d.line(im,arc(x,y,78,12,142),'#4a413e',3)
    for i in range(16):
        a=math.radians(i*22.5-90);r1=68 if i%4 else 62;r2=74
        d.line(im,[(x+math.cos(a)*r1,y+math.sin(a)*r1),(x+math.cos(a)*r2,y+math.sin(a)*r2)],'#dfc78e' if i%4==0 else '#968d77',2)
    d.shape(im,[(x-7,y-70),(x+7,y-70),(x,y-59)],'#dbb984')
    return im

def rotor(d):
    im=d.canvas();x,y=CENTER
    d.metal(im,circle(x,y,57),('#b59d74','#675b50'),w=3,axis='x')
    d.metal(im,circle(x,y,48),('#344953','#647777'),w=2)
    # Raised knob is asymmetrical; thus a 35° rotation is legible in silhouette.
    key=C((x-17,y+12),(x-26,y-5,x-12,y-28,x+1,y-33),(x+13,y-38,x+29,y-22,x+29,y-7),
          (x+30,y+7,x+16,y+17,x+8,y+30),(x-4,y+39,x-25,y+27,x-17,y+12))
    d.metal(im,key,('#f0cf97','#92734c'),w=3,axis='x')
    d.line(im,C((x-9,y+15),(x-15,y+2,x-8,y-19,x+3,y-25)),'#ffe0ab',3)
    d.oval(im,(x-4,y-4,x+4,y+4),'#6d5a48')
    # Red movement index rotates with the knob.
    d.shape(im,[(x,y-54),(x-5,y-44),(x+5,y-44)],'#f2a278')
    return im

def indicator(d):
    im=d.canvas();x,y=CENTER
    for r,a in [(91,18),(84,35),(78,65)]:d.line(im,arc(x,y,r,-87,-45),(255,205,117,a),10)
    d.line(im,arc(x,y,78,-91,-48),'#fff0bb',4)
    d.oval(im,(x+51,y-62,x+59,y-54),'#fff2be')
    return im

def seam(d):
    im=d.canvas()
    for w,a in [(16,14),(9,44),(5,115)]:d.line(im,[(137,953),(874,874),(900,836)],(255,201,115,a),w)
    d.line(im,[(140,953),(874,874),(899,837)],'#ffdfa0',2)
    for x,y in [(258,940),(406,924),(554,908),(702,892),(847,876)]:d.oval(im,(x-2,y-2,x+2,y+2),'#fff3c8')
    return im

def glow(d):
    im=d.canvas();x,y=CENTER
    for r,a in [(145,12),(112,20),(91,23)]:d.oval(im,(x-r,y-r,x+r,y+r),(255,202,113,a))
    return im

def stage(d):
    im=d.canvas();d.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#14263d','#526167'))
    # Inclined tabletop with warm light taper, tool chest and soft far geometry.
    d.metal(im,[(0,556),(1080,357),(1080,1920),(0,1920)],('#695a51','#302d39'),w=4)
    d.grad(im,[(0,580),(1080,387),(1080,1920),(0,1920)],('#716351','#433c43'),'x')
    for y in [610,843,1076,1309,1542,1775]:
        d.line(im,[(0,y),(1080,y-200)],'#52474a',5)
        d.line(im,[(0,y+5),(1080,y-195)],'#80715d',2)
    for x,y in [(115,760),(900,540),(140,1670),(885,1520),(110,1870)]:
        d.line(im,C((x,y),(x+95,y-24,x+160,y-25,x+218,y-30)),'#65574f',2)
    # Framing book and folded strap as quiet foreground/background details.
    d.metal(im,[(-45,55),(215,5),(355,309),(71,398)],('#465b66','#263849'),w=4)
    d.line(im,[(8,95),(199,55),(302,289)],'#789095',3)
    d.line(im,[(29,111),(190,79),(277,277)],'#4b626c',2)
    d.metal(im,[(802,143),(1080,100),(1094,256),(843,300)],('#62564b','#392f37'),w=4)
    d.line(im,[(830,166),(1080,126)],'#a38d74',3)
    return im

def shadow(d):
    im=d.canvas()
    for box,a in [((75,1065,1010,1555),26),((89,1090,991,1538),36),((105,1121,970,1519),80)]:
        d.oval(im,box,(23,28,39,a))
    return im

def support_hand(d):
    im=d.canvas()
    # Near left supporting fingers under case; side of teal cuff and forearm.
    cuff=C((-60,1640),(-21,1502,40,1402,54,1351),(66,1328,93,1315,111,1326),
          (135,1344,145,1374,138,1409),(94,1503,52,1630,42,1764),(-5,1767,-44,1719,-60,1640))
    d.metal(im,cuff,('#5c9798','#285566'),w=5,axis='x')
    d.line(im,C((-4,1582),(28,1486,62,1428,81,1409)),'#8fafa8',4)
    d.metal(im,[(48,1398),(80,1322),(123,1321),(152,1379),(120,1419)],('#688e8d','#274b5c'),w=4)
    palm=C((78,1372),(74,1344,87,1310,109,1296),(124,1286,136,1292,141,1304),(151,1313,144,1323,139,1337),
           (148,1344,171,1342,185,1334),(204,1322,222,1326,220,1344),(210,1360,184,1383,167,1389),
           (161,1405,146,1423,128,1427),(104,1429,86,1406,78,1372))
    d.metal(im,palm,('#e5ad8e','#a56e61'),w=3,axis='x')
    d.line(im,C((99,1334),(110,1321,126,1312,138,1309)),'#895e58',2)
    d.line(im,C((113,1405),(132,1395,148,1385,155,1374)),'#94675c',2)
    d.line(im,C((90,1351),(87,1376,103,1391,115,1397)),'#efd0ac',2)
    return im

def insert_sleeve(d):
    im=d.canvas()
    # Deliberate off-canvas bleed: at +35deg this forearm still reaches the
    # viewport boundary. It is not a clipped full-frame sprite that rotates
    # into view. Parent and cuff share the exact dial pivot.
    sleeve=C((1720,1600),(1470,1530,1050,1405,829,1246),(804,1221,800,1198,823,1176),
           (849,1150,875,1147,912,1173),(1120,1262,1450,1365,1720,1422),(1744,1480,1740,1550,1720,1600))
    d.metal(im,sleeve,('#6b9c9b','#285465'),w=5,axis='x')
    d.line(im,C((888,1205),(949,1244,1012,1251,1085,1270),(1320,1350,1555,1392,1715,1450)),'#a9b9aa',4)
    d.line(im,C((884,1251),(970,1296,1037,1315,1079,1322),(1300,1418,1550,1505,1715,1560)),'#214957',6)
    return im

def insert_hand(d):
    im=d.canvas()
    # Hand draws thumb and index separately around the raised central dial,
    # with registered cuff and independently authored off-canvas sleeve.
    d.metal(im,[(836,1167),(899,1196),(875,1272),(803,1234),(793,1205)],('#789d97','#315e68'),w=4)
    d.line(im,[(828,1178),(888,1207)],'#bbccba',3)
    d.oval(im,(852,1217,870,1235),'#c1a478','#263b49',2)
    # Palm taper and curled outer digits. The index pad reaches exact center;
    # opposing thumb grips below center, nail and joints independently inked.
    palm=C((813,1191),(786,1175,750,1150,722,1137),(696,1126,673,1113,663,1093),
        (652,1081,650,1067,642,1053),(629,1040,624,1034,615,1036),
        (602,1038,599,1050,606,1060),(616,1071,624,1084,628,1094),
        (610,1090,589,1079,576,1086),(565,1092,566,1106,581,1119),
        (592,1129,612,1137,630,1148),(643,1165,655,1177,673,1188),
        (703,1202,728,1211,755,1228),(781,1246,796,1252,811,1239),
        (826,1227,831,1208,813,1191))
    d.metal(im,palm,('#e3a989','#a47062'),w=4,axis='x')
    # Distinct fingers arranged around pad, not stylized mitten. Shadow areas
    # are local opaque cel planes and avoid soft-alpha black halos.
    d.shape(im,C((626,1100),(637,1119,651,1136,674,1147),(701,1165,722,1174,742,1197),
        (766,1222,781,1237,802,1240),(781,1249,767,1234,749,1226),(704,1201,667,1190,646,1169),
        (632,1152,624,1127,626,1100)),'#b57c68')
    d.line(im,C((667,1098),(682,1114,685,1133,696,1146),(712,1157,726,1165,737,1178)),'#8f5f57',3)
    d.line(im,C((641,1117),(652,1125,661,1135,665,1150)),'#926357',2.4)
    d.line(im,C((630,1094),(642,1105,647,1118,649,1126)),'#8c6058',2.5)
    d.line(im,C((613,1045),(620,1042,625,1048,627,1054)),'#f1c7a5',2.2)
    d.metal(im,C((604,1047),(604,1040,612,1038,619,1041),(628,1047,628,1053,625,1059),(616,1062,608,1057,604,1047)),('#edbb9e','#c18d7d'),edge='#aa7565',w=1.5)
    d.line(im,C((581,1094),(591,1090,605,1098,612,1104)),'#edbb98',2.4)
    d.line(im,C((688,1140),(709,1148,735,1167,751,1185)),'#f0c29c',3)
    d.line(im,C((760,1192),(785,1203,800,1220,803,1230)),'#f3c9a5',2)
    return im

def medium_key_hand(d):
    im=d.canvas()
    # Original thumb opposing hooked index around knob. Exact native wrist and
    # grip tip remain those of the established medium rig, not a resized PNG.
    palm=C((801,1471),(793,1487,797,1502,809,1510),
        (815,1518,812,1533,820,1547),(824,1561,831,1571,840,1570),
        (850,1570,853,1559,847,1550),(842,1543,839,1536,839,1528),
        (846,1534,857,1540,863,1536),(872,1541,881,1534,879,1525),
        (890,1525,893,1514,883,1505),(883,1491,870,1479,851,1471),
        (832,1458,813,1464,801,1471))
    d.metal(im,palm,('#b87e68','#e9b28f'),w=2.5,axis='x')
    d.shape(im,C((810,1505),(818,1522,817,1541,828,1553),(835,1564,839,1569,840,1570),
        (826,1567,823,1555,819,1545),(811,1531,816,1517,810,1505)),'#a96f61')
    d.line(im,C((808,1494),(819,1487,833,1492,842,1500)),'#f0c3a1',2)
    d.line(im,C((838,1528),(846,1534,855,1538,863,1536)),'#936257',2)
    d.line(im,C((855,1511),(867,1517,872,1524,879,1525)),'#986558',1.7)
    d.line(im,C((827,1545),(830,1551,837,1554,842,1552)),'#8e6057',1.4)
    d.oval(im,(835,1559,845,1567),'#efbc9d','#a87365',1.2)
    return im

def _row(id,asset,z,parent=None,opacity=None):
    r={'id':id,'asset':asset,'z':z}
    if parent:r['parent']=parent
    if opacity is not None:r['transform']={'opacity':opacity}
    return r
def _control(id,point,parent=None):
    r={'id':id,'pivot':list(point),'transform':{'x':point[0],'y':point[1]}}
    if parent:r['parent']=parent
    return r

def _write(out,ss=2):
    for medium in (False,True):
        d=Drawing(medium,ss);tag='medium' if medium else 'insert'
        for n,fn in [('lockbox-body',box_body),('dial-bezel',dial_bezel),('dial-rotor',rotor),
                     ('lock-indicator',indicator),('lock-seam',seam),('lock-glow',glow)]:
            d.save(fn(d),out/f'{n}-{tag}.png')
    d=Drawing(False,ss)
    for n,fn in [('insert-stage',stage),('box-shadow',shadow),('support-hand',support_hand),('hand-key',medium_key_hand)]:
        d.save(fn(d),out/(n+'.png'))
    hand=HandDrawing(False,ss);hand.save(insert_hand(hand),out/'insert-hand-key.png')
    bleed=HandDrawing(False,ss,size=(1800,2200))
    bleed.save(insert_sleeve(bleed),out/'insert-sleeve.png')

def _alpha(path,p):
    with Image.open(path) as im:return im.convert('RGBA').getpixel(tuple(p))[3]

def insert_document(canvas):
    return {'version':1,'canvas':canvas,'layers':[
        _row('insert-stage','insert-stage.png',-20),_row('box-shadow','box-shadow.png',-10),
        _row('box-body','lockbox-body-insert.png',0),_row('dial-bezel','dial-bezel-insert.png',1),
        _control('dial-control',CENTER),_row('dial-art','dial-rotor-insert.png',2,'dial-control'),
        _row('lock-glow','lock-glow-insert.png',3,opacity=0),_row('lock-seam','lock-seam-insert.png',3.1,opacity=0),
        _row('lock-indicator','lock-indicator-insert.png',3.2,opacity=0),
        _row('support-hand-art','support-hand.png',4),_control('insert-hand',CENTER),
        _row('insert-sleeve-art','insert-sleeve.png',4.8,'insert-hand'),
        _row('insert-hand-art','insert-hand-key.png',5,'insert-hand')]}

def build(folder,ss=2):
    out=Path(folder);prev=out/'dialogue-layered-scene.json'
    if not prev.is_file():raise ValueError('generate layered portrait first')
    _write(out,ss)
    for input_name,output_name in [('dialogue-layered-scene.json','lockbox-medium-scene.json'),('dialogue-layered-front.json','lockbox-front-scene.json')]:
        doc=json.loads((out/input_name).read_text())
        for r in doc['layers']:
            if r['id']=='map-art':r['asset']='lockbox-body-medium.png'
            if r['id']=='map-glow':r['asset']='lock-glow-medium.png';r['transform']['opacity']=0
            if r['id']=='map-mark-light':r['asset']='lock-indicator-medium.png';r.pop('alpha_matte',None);r['transform']['opacity']=0
        doc['layers']+= [_control('dial-control',MEDIUM_CENTER,'map-control'),
           _row('dial-bezel','dial-bezel-medium.png',6.1,'map-control'),
           _row('dial-art','dial-rotor-medium.png',6.15,'dial-control'),
           _row('lock-indicator','lock-indicator-medium.png',6.3,'map-control',0),
           _row('lock-seam','lock-seam-medium.png',6.25,'map-control',0)]
        p=out/output_name;p.write_text(json.dumps(doc,indent=2)+'\n')
    canvas=copy.deepcopy(doc['canvas'])
    scene=insert_document(canvas)
    p=out/'lockbox-insert-scene.json';p.write_text(json.dumps(scene,indent=2)+'\n')
    contract=json.loads((out/'layered-model-sheet.json').read_text())
    contract['prop']={'name':'antique lockbox','medium_center':MEDIUM_CENTER,'close_center':CENTER,
       'medium_support':MEDIUM_SUPPORT,'close_support':SUPPORT,'scale':3,'translation':[-970,-3020],
       'medium_landmarks':{'dial-center':[530,1360],'bezel-top':[530,1332],'bezel-right':[558,1360],'support':[365,1450]},
       'insert_landmarks':{'dial-center':[620,1060],'bezel-top':[620,976],'bezel-right':[704,1060],'support':[125,1330]},
       'max_turn':35,'dial_control':'dial-control','light_layers':['lock-indicator','lock-seam'],
       'hand_contact':'insert-hand','insert_sleeve_bleed':[1800,2200],'insert_wrist':[902,1009],'medium_wrist':[825,1470],'medium_tip':[842,1564]}
    for tag,ctr,sup in [('medium',MEDIUM_CENTER,MEDIUM_SUPPORT),('insert',CENTER,SUPPORT)]:
        for fn,pnt in [('lockbox-body',sup),('dial-rotor',ctr),('dial-bezel',ctr)]:
            if _alpha(out/f'{fn}-{tag}.png',pnt)<128:raise ValueError(f'{tag} {fn} lost anchor')
    for pt in (CENTER,(902,1009)):
        if _alpha(out/'insert-hand-key.png',pt)<128:raise ValueError('insert grip or cuff wrist lost anchor')
    if _alpha(out/'support-hand.png',SUPPORT)<128:raise ValueError('support hand lost anchor')
    for pt in [(825,1470),(842,1564)]:
        if _alpha(out/'hand-key.png',pt)<128:raise ValueError('medium key hand lost native anchor')
    (out/'lockbox-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    for name in ('lockbox-medium-scene','lockbox-front-scene','lockbox-insert-scene'):
        Scene(out/(name+'.json')).frame(0).save(out/(name+'-preview.png'))
    return p

def make(folder):
    previous.make(folder);return build(folder)

def _edit_layer(im,name,medium):
    # Simulated local artist adjustment: age metal edges and add a new small
    # star engraving to lid. Explicit same coordinate relation in both shots;
    # preserve every source alpha byte so no attachment/occlusion can move.
    alpha=im.getchannel('A');d=Drawing(medium,1);overlay=d.canvas()
    if name in ('box-body','map-art'):
        # Motif sits inside lid and is visible independently of moving hand.
        x,y=560,822
        for r,c in [(47,'#b49b76'),(38,'#657373')]:
            pts=[(x+math.cos(i*math.pi/4)*r,y+math.sin(i*math.pi/4)*r*.58) for i in range(8)]
            d.line(overlay,pts+[pts[0]],c,2)
        d.shape(overlay,[(x,y-24),(x+7,y-5),(x+31,y),(x+7,y+5),
                         (x,y+24),(x-7,y+5),(x-31,y),(x-7,y-5)],'#d8bb86','#6c7064',1.5)
        for x,y in [(243,989),(380,976),(689,943),(805,929),(179,1377),(490,1345)]:
            for k in range(3):
                d.line(overlay,[(x+k*3,y+k),(x+9+k*3,y-2+k)],'#c2aa7f',1)
    elif name=='dial-bezel':
        for a in [-144,-122,-98,-78,-51,-28,14,71,130]:
            x,y=CENTER;t=math.radians(a);r=80
            px,py=x+math.cos(t)*r,y+math.sin(t)*r
            d.oval(overlay,(px-1.8,py-1.8,px+1.8,py+1.8),'#f4d5a3')
    elif name=='dial-art':
        x,y=CENTER
        d.line(overlay,arc(x,y,52,200,292),'#dcbf8b',1.6)
        for dx,dy in [(-11,-13),(-8,-18),(14,14),(19,9)]:
            d.line(overlay,[(x+dx,y+dy),(x+dx+3,y+dy-5)],'#e1c096',1)
    result=Image.alpha_composite(im,overlay)
    result.putalpha(alpha)
    if ImageChops.difference(alpha,result.getchannel('A')).getbbox() is not None:raise ValueError('edited alpha changed')
    return result

def _edit_ora(source,target,medium):
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as new:
        names={n.get('src'):n.get('name','').split('__drawing-')[0] for n in ET.fromstring(old.read('stack.xml')).find('stack')}
        for item in old.infolist():
            data=old.read(item);name=names.get(item.filename)
            if name in ('box-body','map-art','dial-art','dial-bezel'):
                with Image.open(io.BytesIO(data)) as im:im=_edit_layer(im.convert('RGBA'),name,medium)
                buf=io.BytesIO();im.save(buf,format='PNG');data=buf.getvalue()
            new.writestr(item.filename,data)

def review(folder,target):
    root=Path(target);root.mkdir(parents=True,exist_ok=False);records={}
    for tag,name,body in [('medium','lockbox-medium-scene','map-art'),('insert','lockbox-insert-scene','box-body')]:
        path=Path(folder)/(name+'.json');out=root/tag;out.mkdir()
        export(path,[body,'dial-bezel','dial-art'],out/'handoff')
        _edit_ora(out/'handoff/artwork.ora',out/'edited.ora',tag=='medium')
        rec=revise(path,out/'handoff/registration.json',out/'edited.ora',out/'revision')
        Scene(path).frame(0).save(out/'before.png')
        Scene(out/'revision'/path.name).frame(0).save(out/'after.png')
        records[tag]=rec
    (root/'review-report.json').write_text(json.dumps(records,indent=2)+'\n')
    return records

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-layered',action='store_true');p.add_argument('--review-folder')
    a=p.parse_args();print(build(a.folder) if a.existing_layered else make(a.folder))
    if a.review_folder:print(json.dumps(review(a.folder,a.review_folder),indent=2))
