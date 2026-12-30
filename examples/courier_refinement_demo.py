"""Non-destructive original courier sleeve, grasp, boot and inspect-face correction."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import tempfile
from pathlib import Path
from PIL import Image,ImageChops

from anime_engine.core import Scene
from anime_engine.mesh_strip import _verify
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _target,_rename_noreplace
from anime_engine.registered_ora import _file,_read,_snapshot
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing
from examples import courier_pickup_demo as base

W,H=1080,1920
INK='#243541';GOLD='#d6b27a'
PIVOTS=base.PIVOTS;SOLE=base.SOLE;HAND_GRIP=base.HAND_GRIP;PROP_GRIP=base.PROP_GRIP
NORMAL='right-sleeve-neutral-visibility'
BENT='right-sleeve-bend-visibility'
BEND_ART='right-sleeve-bend-art'


def digest(raw):return hashlib.sha256(raw).hexdigest()


def taper(d,im,points,col,start=3,end=.7):
    n=max(1,len(points)-2)
    for i,(a,b) in enumerate(zip(points,points[1:])):
        d.line(im,[a,b],col,start+(end-start)*i/n)


def sleeve_outline():
    # Art remains inside the original 55-vertex strip support, but has
    # broader tailored upper arm, distinct elbow volume and narrower cuff.
    return C((531,728),(551,719,574,724,591,742),(608,765,619,792,633,824),
             (650,858,674,893,680,922),(683,955,682,998,680,1032),
             (679,1063,675,1090,669,1113),(653,1119,632,1119,618,1110),
             (611,1090,612,1066,610,1037),(608,1000,602,964,596,937),
             (591,909,573,867,556,833),(541,802,531,779,520,753),
             (517,743,523,733,531,728))


def revised_sleeve(side='right',compressed=False,ss=2):
    d=Drawing(ss=ss);im=d.canvas()
    m=lambda p:[(840-x,y) for x,y in p] if side=='left' else p
    # No circular cap outline. At the source shoulder, continuous pigment
    # overlaps the coat yoke; ink follows the outside garment edges.
    outline=sleeve_outline();d.grad(im,m(outline),('#325d68','#5b8988') if side=='right' else ('#294d5b','#467479'),'x')
    d.shape(im,m(C((531,730),(549,723,574,730,592,752),(607,777,618,806,630,835),
        (641,870,646,898,646,921),(641,907,630,880,613,850),(594,819,578,784,561,762),(551,749,540,738,531,730))),'#487a80' if side=='right' else '#3a666d')
    alpha=im.getchannel('A')
    paint=d.canvas()
    # Broad sculpted planes are articulated around actual elbow rather than
    # using decorative parallel tube stripes.
    d.shape(paint,m(C((585,751),(611,783,626,822,645,858),(665,891,678,910,678,941),
        (678,977,681,1014,677,1045),(674,1071,670,1098,665,1113),(656,1115,646,1113,641,1106),
        (647,1067,641,1037,642,1001),(642,964,643,939,635,907),
        (626,868,614,844,603,815),(593,794,580,773,585,751))),'#284e5b')
    d.shape(paint,m(C((530,740),(549,736,563,755,576,780),(589,806,608,838,620,865),
        (627,880,630,904,634,916),(625,930,611,928,603,915),
        (593,887,572,856,558,827),(542,794,525,765,530,740))),'#648e8c' if side=='right' else '#4f797d')
    taper(d,paint,m(C((541,748),(561,766,575,797,592,825),(604,848,612,870,617,887))),'#a5bcb0' if side=='right' else '#83a49e',2.3,.5)
    # Actual creases are localized where fabric compresses: the bent variant
    # is artist-selected, not a generated frame or extra rigid arm.
    if compressed:
        d.shape(paint,m(C((592,909),(611,899,630,905,644,921),(651,935,649,950,640,966),
          (628,976,613,967,606,953),(603,938,597,923,592,909))),'#365d66')
        d.shape(paint,m(C((599,920),(611,909,626,913,634,922),(640,934,635,946,626,952),
          (618,943,608,935,599,920))),'#608686')
        for p,c,w in [(C((603,913),(615,904,633,910,643,923)),'#315862',2.7),
                      (C((608,925),(620,918,632,925,637,937)),'#a1b5a7',2.3),
                      (C((609,942),(619,934,633,943,639,954)),'#385f66',2.2),
                      (C((619,968),(628,959,643,964,655,976)),'#749591',2)]:
            taper(d,paint,m(p),c,w,.7)
        d.shape(paint,m(C((646,961),(656,973,659,996,658,1017),(654,1038,648,1057,649,1071),
            (638,1065,634,1046,636,1024),(639,998,633,978,646,961))),'#719a96')
    else:
        for p,c,w in [(C((599,911),(618,899,645,905,669,923)),'#305461',2.6),
                      (C((605,933),(621,923,640,928,657,938)),'#7da19c',2),
                      (C((610,952),(629,945,646,949,659,959)),'#416b70',1.9)]:
            taper(d,paint,m(p),c,w,.6)
        d.shape(paint,m(C((611,952),(624,955,640,974,644,1002),(646,1028,642,1055,642,1070),
            (632,1069,626,1044,625,1024),(621,998,614,974,611,952))),'#739a96')
    # Exterior seam never circles the shoulder pivot. Welted sleeve length
    # seam runs with the fabric and ends before the distinct turned cuff.
    taper(d,paint,m(C((592,746),(607,763,619,792,633,824),(650,858,674,893,680,922),
       (683,955,682,998,680,1032),(679,1063,675,1090,669,1113))),INK,3.5,2)
    taper(d,paint,m(C((527,760),(541,802,556,833,573,867),(591,909,596,937,602,964),
       (608,1000,610,1037,612,1066),(611,1090,618,1110,635,1115))), '#253f4d',2.3,1.2)
    # Waxed sleeve stitch detail, deliberately short broken dashes rather than
    # an inorganic continuous highlight stripe.
    for x,y in [(557,773),(575,806),(590,836),(608,870),(621,902),(633,984),(636,1017),(637,1042)]:
        d.line(paint,m([(x,y),(x+3,y+7)]),'#a1b0a2',1)
    # Turned cuff stays registered around [650,1090], asymmetric tailoring
    # and actual button loop rather than an oversized rectangular block.
    cuff=C((611,1069),(627,1066,654,1071,677,1071),(675,1089,672,1105,669,1113),
        (651,1119,633,1119,618,1110),(614,1096,612,1083,611,1069))
    d.grad(paint,m(cuff),('#496f76','#274954'),'x')
    taper(d,paint,m(C((612,1074),(629,1073,654,1078,676,1076))),'#a3b7a5',2.3,.8)
    d.line(paint,m(C((618,1108),(633,1115,652,1119,669,1112))),INK,2)
    # Closure tab lies on the wrist side, not encircling the wrist.
    tab=[(650,1081),(671,1080),(668,1107),(649,1104)]
    d.shape(paint,m(tab),'#557c80','#34565f',1.7)
    cx,cy=(660,1093) if side=='right' else (180,1093)
    d.oval(paint,(cx-4,cy-4,cx+4,cy+4),GOLD,'#514f45',1.4)
    d.line(paint,[(cx-1,cy-1),(cx+1,cy+1)],'#6a5948',.8)
    # Clip corrective paint against the exact same outer alpha for both
    # versions: skin/morph geometry cannot pop at the pose switch.
    im.alpha_composite(paint);im.putalpha(alpha)
    return d.ink.finish(im)


def refined_hand(kind,side='right',ss=2):
    d=Drawing(ss=ss);im=d.canvas();m=lambda p:[(840-x,y) for x,y in p] if side=='left' else p
    if kind=='pinch':
        # Thumb rests against the bent index pad around the grip marker; the
        # other fingers curl at different angles. No single stick-like hook.
        outline=C((629,1085),(618,1094,621,1109,628,1120),
            (633,1129,634,1140,642,1151),(646,1160,651,1168,658,1166),
            (666,1164,668,1158,666,1152),(675,1156,683,1151,682,1144),
            (691,1146,696,1138,692,1131),(701,1130,700,1119,691,1112),
            (688,1102,676,1091,661,1085),(648,1081,637,1082,629,1085))
    elif kind=='open':
        outline=C((630,1085),(619,1095,621,1111,612,1127),
            (602,1136,605,1143,613,1144),(625,1138,631,1127,634,1128),
            (630,1147,624,1169,632,1173),(639,1175,644,1165,647,1152),
            (647,1148,649,1143,651,1139),(650,1158,650,1178,658,1179),
            (668,1178,668,1166,667,1153),(667,1145,669,1139,671,1135),
            (673,1153,678,1168,686,1163),(695,1159,690,1144,688,1134),
            (692,1145,699,1150,705,1145),(711,1137,704,1123,698,1114),
            (688,1096,677,1087,661,1084),(647,1080,638,1082,630,1085))
    else:
        outline=C((630,1085),(618,1096,623,1113,632,1128),(638,1143,641,1153,650,1157),
            (657,1161,665,1158,669,1150),(675,1156,684,1153,686,1145),
            (694,1148,698,1140,693,1131),(701,1127,700,1118,690,1109),
            (682,1093,673,1085,659,1084),(648,1081,637,1082,630,1085))
    d.metal(im,m(outline),('#b17a65','#e7b291') if side=='right' else ('#a97060','#dca483'),edge='#76534f',w=2.6,axis='x')
    alpha=im.getchannel('A');shade=d.canvas()
    # Deliberately sculpted palm shadows and separated knuckle folds.
    d.shape(shade,m(C((631,1099),(638,1107,641,1120,640,1131),
        (638,1144,648,1157,655,1164),(642,1160,635,1147,630,1135),(624,1120,620,1109,631,1099))),'#b77d6a')
    taper(d,shade,m(C((636,1094),(645,1089,657,1092,668,1099))),'#f3c9a6',2.4,.5)
    if kind=='pinch':
        # Opposing thumb and index are explicitly visible: their two tips
        # flank the brass handle while the declared pin remains solid.
        thumb=C((636,1112),(644,1111,650,1119,652,1127),(654,1136,653,1145,653,1151),
            (657,1152,664,1149,668,1152),(673,1156,669,1162,663,1165),
            (657,1169,648,1164,645,1158),(637,1145,633,1136,631,1128),(631,1121,632,1115,636,1112))
        d.metal(shade,m(thumb),('#dca384','#b57c69'),edge='#956659',w=1.5,axis='x')
        index=C((661,1114),(668,1111,674,1117,676,1125),(677,1132,678,1141,675,1148),
            (671,1153,666,1155,664,1151),(660,1147,663,1139,662,1134),(660,1128,656,1119,661,1114))
        d.metal(shade,m(index),('#e9b397','#c38b76'),edge='#9b6a5e',w=1.4,axis='x')
        taper(d,shade,m(C((680,1120),(685,1126,686,1135,681,1143))),'#976359',1.6,.6)
        taper(d,shade,m(C((687,1115),(693,1120,694,1126,692,1131))),'#9a675b',1.5,.5)
        # Two tiny nacre nail highlights, rather than one round index-dot.
        d.shape(shade,m(C((654,1155),(656,1152,663,1152,666,1155),(666,1159,663,1162,659,1161),(656,1161,654,1158,654,1155))),'#efc4a8','#af7d6e',.8)
        d.shape(shade,m(C((667,1145),(669,1142,673,1143,674,1146),(673,1150,670,1151,667,1149),(666,1148,666,1146,667,1145))),'#edbc9f','#b07e6d',.7)
        taper(d,shade,m(C((640,1130),(646,1136,646,1143,649,1148))),'#99665a',1.1,.35)
    elif kind=='open':
        for p in (C((635,1128),(640,1138,642,1146,646,1152)),C((651,1139),(654,1147,655,1155,658,1161)),
                  C((671,1135),(676,1143,679,1152,680,1157)),C((688,1133),(693,1139,697,1143,701,1144))):
            taper(d,shade,m(p),'#97665a',1.6,.45)
        for x,y in [(634,1166),(658,1170),(685,1157),(702,1140)]:
            b=(x-3,y-5,x+3,y+1);d.oval(shade,b if side=='right' else (840-b[2],b[1],840-b[0],b[3]),'#edc0a4','#b88374',.7)
    else:
        for p in (C((641,1133),(647,1142,652,1147,651,1153)),
                  C((665,1128),(671,1138,673,1146,669,1150)),
                  C((683,1121),(689,1129,692,1136,686,1145))):
            taper(d,shade,m(p),'#996458',1.8,.6)
        for p in ([(646,1149),(650,1153)],[(670,1146),(673,1149)],[(689,1139),(692,1141)]):
            d.line(shade,m(p),'#eed1af',1)
    im.alpha_composite(shade);im.putalpha(alpha)
    return d.ink.finish(im)


def refined_boot(side,ss=2):
    d=Drawing(ss=ss);im=d.canvas();x,y=PIVOTS[f'{side}-foot'];sign=-1 if side=='left' else 1
    def p(points):return [(x+sign*u,y+v) for u,v in points]
    # Compact rounded toe, real raised leather vamp and a discrete heel.
    # Sole lower edge is deliberately within the declared ground y=1666.
    outline=C((-39,-24),(-20,-29,14,-28,33,-21),(39,-7,38,10,48,18),
        (58,23,78,28,86,39),(92,48,91,54,83,58),(70,61.8,47,62.5,30,62.5),
        (13,62.5,-2,62.5,-20,62.5),(-35,62,-45,60,-46,50),(-45,27,-41,1,-39,-24))
    d.grad(im,p(outline),('#314653','#6b5549'),'x')
    alpha=im.getchannel('A');paint=d.canvas()
    # Separate fleshed-out toe/vamp, collar, lacing tongue, toe cap and heel.
    d.shape(paint,p(C((-36,-14),(-17,-21,12,-16,29,-12),(36,2,34,15,47,20),
        (35,24,14,30,-7,25),(-27,26,-37,16,-36,-14))),'#5b514c')
    d.shape(paint,p(C((47,18),(63,23,78,35,83,44),(71,48,48,47,36,41),(30,30,38,22,47,18))),'#795e4a')
    d.shape(paint,p(C((-42,28),(-23,25,-12,31,-7,44),(-17,49,-29,49,-43,47))),'#34434a')
    # Solid sole geometry and subtle bevel. No extra bottom rim stroke.
    sole=C((-44,45),(-16,43,14,50,36,49),(53,48,72,48,89,45),(90,53,85,57,81,58),
        (66,61.8,46,62.5,30,62.5),(13,62.5,-1,62.5,-20,62.5),(-35,62,-45,60,-46,50),(-45,48,-44,47,-44,45))
    d.shape(paint,p(sole),'#25343b')
    d.line(paint,p(C((-43,46),(-14,45,13,50,36,49),(56,48,75,49,89,46))),'#9a9280',1.9)
    # Leather panels and seam stitching.
    taper(d,paint,p(C((-36,-22),(-12,-26,17,-25,31,-17),(37,0,34,15,47,20))),'#20313e',3.2,1.4)
    taper(d,paint,p(C((47,20),(63,24,78,35,84,42))),'#c2a284',2.1,.6)
    taper(d,paint,p(C((40,24),(35,30,33,36,36,44))),'#463f3d',2,.7)
    for i in range(4):
        dy=-8+i*7;d.line(paint,p([(-18,dy),(21,dy+2)]),'#bdab8a',2.1)
        d.oval(paint,(x+sign*-18-1.5,y+dy-1.5,x+sign*-18+1.5,y+dy+1.5),'#716650')
        d.oval(paint,(x+sign*21-1.5,y+dy+.5,x+sign*21+1.5,y+dy+3.5),'#716650')
    for j in range(7):
        q=-33+j*17;d.line(paint,p([(q,54),(q+4,59)]),'#53605c',1.8)
    for j in range(4):
        q=44+j*8;d.line(paint,p([(q,40),(q+2,42)]),'#d0ac82',.8)
    taper(d,paint,p(C((-44,34),(-46,47,-45,53,-39,57))),INK,2.5,1.4)
    im.alpha_composite(paint);im.putalpha(alpha)
    return d.ink.finish(im)


def refined_inspect_face(blink=False,ss=2):
    d=Drawing(ss=ss);d.ink=NativeInk(W,H,.88,(420*.12,680*.12),supersample=ss)
    im=d.canvas();dy=-5
    # Registered inspect pose now looks toward the held central capsule,
    # inward/downward, with lower lids and small satisfied mouth.
    for i,(x0,x1,cy) in enumerate([(378,435,551),(467,492,554)]):
        cy+=dy;w=x1-x0
        upper=cy-7;lower=cy+9
        if blink:
            taper(d,im,C((x0,cy),(x0+w*.28,cy+5,x0+w*.7,cy+4,x1,cy-1)),INK,2.8,1.2)
        else:
            eye=C((x0,cy),(x0+w*.25,upper,x0+w*.75,upper,x1,cy),
                  (x0+w*.75,lower,x0+w*.25,lower,x0,cy))
            d.shape(im,eye,'#f3e5ca',INK,1.6)
            layer=d.canvas();cx=x0+w*(.43 if i==0 else .36);pc=cy+3.7;r=7.5 if i==0 else 4.4
            d.oval(layer,(cx-r,pc-r,cx+r,pc+r),'#487a79','#304b52',1)
            d.oval(layer,(cx-r*.49,pc-r*.7,cx+r*.49,pc+r*.7),'#192f39')
            d.oval(layer,(cx-r*.52,pc-r*.65,cx-r*.05,pc-r*.16),'#fff3d5')
            mask=d.canvas();d.shape(mask,eye,'white')
            layer.putalpha(ImageChops.multiply(layer.getchannel('A'),mask.getchannel('A')))
            im.alpha_composite(layer)
            taper(d,im,C((x0,cy),(x0+w*.25,upper,x0+w*.75,upper,x1,cy)),INK,2.8,1.1)
            taper(d,im,C((x0+w*.20,cy+11),(x0+w*.40,cy+13,x0+w*.65,cy+12,x0+w*.82,cy+10)), '#a16f60',1.2,.3)
        by=cy-18+(2 if i else 0)
        taper(d,im,C((x0+1,by+2),(x0+w*.25,by-3,x0+w*.7,by-2,x1,by+1)),
              '#493e42',4.1,1.4)
    taper(d,im,C((497,538+dy),(498,553+dy,518,566+dy,529,573+dy),
        (528,578+dy,523,582+dy,517,580+dy)),'#9c675c',2.2,.8)
    d.line(im,[(514,577+dy),(520,580+dy)],'#efc39a',1.2)
    taper(d,im,C((466,619+dy),(477,624+dy,495,624+dy,506,613+dy)),'#8a5253',2.5,.8)
    taper(d,im,C((480,625+dy),(488,628+dy,498,624+dy,503,619+dy)),'#e9ad8d',1.3,.45)
    return d.ink.finish(im)


def torso_yoke(source,ss=2):
    """Local original coat paint revision; full source alpha exactly retained."""
    d=Drawing(ss=ss);im=d.canvas()
    for side in ('left','right'):
        m=lambda p:[(840-x,y) for x,y in p] if side=='left' else p
        # Swept shoulder yoke unifies neck/shoulder fabric under sleeve cap.
        d.shape(im,m(C((482,713),(511,711,542,720,562,738),(575,753,575,766,570,776),
                       (549,755,514,738,482,730),(477,723,479,718,482,713))),
                '#436f76' if side=='right' else '#548488')
        taper(d,im,m(C((488,718),(511,721,535,730,555,747))),'#8eaba2',1.9,.6)
        taper(d,im,m(C((513,740),(534,745,546,758,553,776))),'#355d67',1.6,.5)
    overlay=d.ink.finish(im);alpha=source.getchannel('A')
    overlay.putalpha(ImageChops.multiply(overlay.getchannel('A'),alpha))
    result=Image.alpha_composite(source,overlay);result.putalpha(alpha)
    return result


def _alpha(im,pt):return im.getpixel(tuple(round(v) for v in pt))[3]


def _save(im,path):
    with open(path,'xb') as f:im.save(f,format='PNG')


def make(source_scene,folder,ss=2):
    """Create separate registered revision; retain original inputs unchanged."""
    target=_target(folder,folder=True)
    p,doc,size,blobs=_snapshot(source_scene)
    if list(size)!=[W,H]:
        raise ValueError('choose established native original courier source')
    model_path=p.parent/'courier-model-sheet.json';model_raw=_file(model_path,2*1024*1024)
    model=json.loads(model_raw)
    if model['pivots']!=PIVOTS or tuple(model['grip_bind'])!=HAND_GRIP or tuple(model['prop_grip'])!=PROP_GRIP:
        raise ValueError('courier source registration differs')
    expected_states={pose:{'torso-art':f'torso-{pose}.png','head-art':f'head-{pose}.png','face-art':f'face-{pose}.png'} for pose in base.POSES}
    if model['pose_states']!=expected_states or model['blink_variants']!={'bend':'face-bend-blink.png','inspect':'face-inspect-blink.png'} or model['hand_states']!={'rest':'hand-rest.png','open':'hand-open.png','pinch':'hand-pinch.png'}:
        raise ValueError('choose the established original courier pose bank')
    # Only explicit prior source bank drawing paths, plus the declared scene
    # assets. No arbitrary folder scan; each file is safely read.
    for name in sorted({n for bank in model['pose_states'].values() for n in bank.values()}|
                       set(model['blink_variants'].values())|set(model['hand_states'].values())):
        if name not in blobs:blobs[name]=_read(p.parent,name)
    rows={r['id']:r for r in doc['layers']}
    for name,pt in PIVOTS.items():
        if rows[name]['pivot']!=pt:raise ValueError('courier source pivot differs')
    replacements={'right-sleeve-art.png':revised_sleeve('right',False,ss),
                  'left-sleeve-art.png':revised_sleeve('left',False,ss),
                  'left-boot.png':refined_boot('left',ss),'right-boot.png':refined_boot('right',ss),
                  'hand-rest.png':refined_hand('rest','right',ss),'hand-open.png':refined_hand('open','right',ss),
                  'hand-pinch.png':refined_hand('pinch','right',ss),'left-hand-rest.png':refined_hand('rest','left',ss),
                  'face-inspect.png':refined_inspect_face(False,ss),'face-inspect-blink.png':refined_inspect_face(True,ss)}
    compressed=revised_sleeve('right',True,ss)
    if ImageChops.difference(compressed.getchannel('A'),replacements['right-sleeve-art.png'].getchannel('A')).getbbox() is not None:
        raise ValueError('corrective sleeve alpha differs')
    import io
    for pose in base.POSES:
        name=f'torso-{pose}.png'
        with Image.open(io.BytesIO(blobs[name])) as im:source=im.convert('RGBA')
        replacements[name]=torso_yoke(source,ss)
        if ImageChops.difference(source.getchannel('A'),replacements[name].getchannel('A')).getbbox() is not None:
            raise ValueError('coat yoke changed registration geometry')
    # Exact source pins retained; boot ink stops at the physical floor.
    for name,pt in [('hand-pinch.png',HAND_GRIP),('hand-pinch.png',PIVOTS['right-hand']),
                    ('hand-open.png',PIVOTS['right-hand']),('hand-rest.png',PIVOTS['right-hand']),
                    ('left-hand-rest.png',PIVOTS['left-hand']),('left-boot.png',SOLE['left']),('right-boot.png',SOLE['right'])]:
        if _alpha(replacements[name],pt)<128:raise ValueError(f'pin lost {name}: {_alpha(replacements[name],pt)}')
    boot_depth={}
    for side in ('left','right'):
        b=replacements[f'{side}-boot.png'].getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox()
        # Pixel centers y+0.5; all opaque sole ink ends within 0.5px of floor.
        depth=b[3]-.5-1666
        if depth>.5+1e-8:raise ValueError(f'boot below registered floor: {side} {depth}')
        boot_depth[side]=depth
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-refine-') as td:
        stage=Path(td)/'courier';stage.mkdir()
        source_hashes={n:digest(raw) for n,raw in sorted(blobs.items())}
        changed=[]
        for name,raw in blobs.items():
            if name==p.name:continue
            f=stage/name;f.parent.mkdir(parents=True,exist_ok=True)
            if name in replacements:
                _save(replacements[name],f);changed.append(name)
            else:f.write_bytes(raw)
        _save(compressed,stage/'right-sleeve-bend-art.png')
        newdoc=copy.deepcopy(doc)
        # Weighted mesh node remains static; two identity parents animate
        # only visibility so no illegal keyframed weighted transform.
        r=next(r for r in newdoc['layers'] if r['id']=='right-sleeve-art')
        r['parent']=NORMAL
        alt=copy.deepcopy(r);alt.update(id=BEND_ART,asset='right-sleeve-bend-art.png',parent=BENT,z=r['z']+.05)
        newdoc['layers'].extend([{'id':NORMAL,'transform':{'opacity':1}},
                                 {'id':BENT,'transform':{'opacity':0}},alt])
        path=stage/'courier-refined-scene.json';path.write_text(json.dumps(newdoc,indent=2)+'\n')
        s=Scene(path)
        # Actual rasterized bind coverage on both revised sleeves and alt.
        poses=[{'right-upper':a,'right-lower':b} for a,b in [(-32,52),(-15,24),(0,0),(5,75),(5,80),(10,70)]]
        checks={n:_verify(s,n,[],poses if n in ('right-sleeve-art',BEND_ART) else []) for n in ('right-sleeve-art',BEND_ART,'left-sleeve-art')}
        # Verify identity null visibility switching does not change mesh
        # vertex maps at the same actual posed geometry.
        normal,altmesh=s.ids['right-sleeve-art']['mesh'],s.ids[BEND_ART]['mesh']
        for pose in ({},*poses):
            from anime_engine.mesh_strip import _json_pose
            from anime_engine.core import IDENTITY
            w=_json_pose(s,pose)
            if normal.deform(0,'right-sleeve-art',w,s.bind,IDENTITY)!=altmesh.deform(0,BEND_ART,w,s.bind,IDENTITY):
                raise ValueError('corrective mesh geometry mismatch')
        updated=copy.deepcopy(model)
        for pin in updated['pin_checks']:
            if pin['asset']+'.png' in replacements:
                pin['alpha']=_alpha(replacements[pin['asset']+'.png'],pin['point'])
                if pin['alpha']<128:raise ValueError('registered source pin lost')
        updated['corrective_sleeve']={'neutral_layer':'right-sleeve-art','bend_layer':BEND_ART,
              'neutral_visibility':NORMAL,'bend_visibility':BENT,'switch_frame_suggestion':31,
              'exact_matching_alpha':True,'same_mesh_geometry':True}
        updated['boot_floor_depth_px']=boot_depth
        metadata=json.dumps(updated,indent=2)+'\n'
        (stage/'courier-model-sheet.json').write_text(metadata)
        (stage/'courier-refined-model-sheet.json').write_text(metadata)
        unchanged={n:source_hashes[n] for n in blobs if n!=p.name and n not in replacements}
        if any(digest((stage/n).read_bytes())!=v for n,v in unchanged.items()):
            raise ValueError('unrelated source artwork changed')
        report={'source_scene':p.name,'source_sha256':source_hashes,'source_model_sheet_sha256':digest(model_raw),
                'changed_artwork':{n:{'original':source_hashes[n],'revision':digest((stage/n).read_bytes())} for n in sorted(changed)},
                'new_artwork':{'right-sleeve-bend-art.png':digest((stage/'right-sleeve-bend-art.png').read_bytes())},
                'unchanged_artwork':unchanged,'mesh_checks':checks,'boot_floor_depth_px':boot_depth,
                'pin_checks':updated['pin_checks'],'corrective_alpha_exact':True,'corrective_mesh_pose_equivalent':len(poses)+1}
        (stage/'courier-refinement-report.json').write_text(json.dumps(report,indent=2)+'\n')
        s.frame(0).save(stage/'courier-refined-preview.png')
        # Actual render a static inspect bank with compressed sleeve enabled,
        # before actor adds the new route. These are not performance claims.
        review=copy.deepcopy(newdoc)
        for r in review['layers']:
            if r['id'] in updated['pose_states']['inspect']:r['asset']=updated['pose_states']['inspect'][r['id']]
            if r['id']==NORMAL:r['transform']['opacity']=0
            if r['id']==BENT:r['transform']['opacity']=1
            if r['id']=='hand-art':r['asset']='hand-pinch.png'
        review_path=stage/'courier-refined-inspect-scene.json';review_path.write_text(json.dumps(review,indent=2)+'\n')
        Scene(review_path).frame(0).save(stage/'courier-refined-inspect-preview.png')
        if _file(model_path,2*1024*1024)!=model_raw or any(_read(p.parent,n)!=raw for n,raw in blobs.items()):
            raise ValueError('original source changed during correction')
        _rename_noreplace(stage,target)
    return target/'courier-refined-scene.json'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_scene');parser.add_argument('folder')
    args=parser.parse_args();print(make(args.source_scene,args.folder))
