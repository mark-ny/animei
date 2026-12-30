"""Original native 1080x1920 explorer with a handheld articulated compass.

Every stroke is rasterized directly from original path coordinates on the
native portrait canvas. No source PNG is enlarged. The same fictional explorer
identity and prior weighted sleeve geometry are retained; prop held in the
right hand has separately rotating needle and optional glow.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageFont
from anime_engine.native_ink import NativeInk
from anime_engine.mesh_strip import author
from anime_engine.core import Scene
from examples.registration_portrait_demo import curve
import examples.articulated_explorer_demo as portrait
import examples.pose_atlas_demo as body
import examples.deformable_explorer_demo as deformable

W,H,FPS=1080,1920,24
DESIGN=NativeInk(W,H,2.4,(-228,120),supersample=2)
STAGE=NativeInk(W,H,1,(0,0),supersample=2)
CENTER=[914,1255]
GRIP=DESIGN.point([450,477])
INK='#242038';SKIN='#d59a74';SHADE='#b97455';GOLD='#f3c978'


def rectangle(ink,im,box,fill,outline=None,width=1):
    d=ImageDraw.Draw(im);pts=ink.points([box[:2],box[2:]])
    d.rectangle((*pts[0],*pts[1]),fill=fill,outline=outline,width=max(1,round(width*ink.scale*ink.ss)))


def cool_warm(im,ink,details=None):
    # Direct native color overlay while preserving original silhouette alpha.
    alpha=im.getchannel('A');wash=ink.canvas();d=ImageDraw.Draw(wash)
    w,h=wash.size
    for x in range(w):
        t=x/(w-1);color=(round(68+145*t),round(123-25*t),round(153-78*t),round(12+24*t))
        d.line((x,0,x,h),fill=color)
    im.alpha_composite(wash)
    if details is not None:im.alpha_composite(details)
    im.putalpha(alpha);return im


def fine_head():
    im=portrait.head_base();d=DESIGN.canvas()
    for pts,col,width in [(((244,129),(258,100,283,89,310,89)),'#8ba5ba',.8),
      (((248,137),(267,112,289,101,314,96)),'#698ba7',.9),
      (((269,125),(281,110,297,103,316,101)),'#748ba3',.55),
      (((332,85),(356,82,382,94,391,113)),'#afb3b2',.8),
      (((342,92),(365,92,384,103,397,122)),'#667f9c',.9),
      (((349,96),(370,100,388,111,395,126)),'#536d92',.6),
      (((384,137),(398,157,401,185,395,206)),'#b48a71',1),
      (((236,162),(233,198,241,232,259,245)),'#64849c',.7),
      (((394,193),(403,224,405,247,400,254)),'#b48a71',.7)]:
        DESIGN.stroke(d,curve(pts[0],tuple(v for pt in pts[1:] for v in pt)),col,width)
    DESIGN.stroke(d,curve((377,195),(369,215,356,230,341,237)),'#f0b47f',.9)
    DESIGN.oval(d,(348,184,365,192),(249,174,117,58));DESIGN.oval(d,(267,182,281,189),(126,154,170,40))
    # Tiny additional face plane and ear-jewelry specular highlights.
    DESIGN.stroke(d,curve((321,187),(321,191,326,192,329,189)),'#edb18a',.65)
    DESIGN.stroke(d,curve((401,188),(405,187,408,191,407,194)),'#fff0ba',.8)
    return cool_warm(im,DESIGN,d)


def fine_eyes(kind):
    im=portrait.eyes(kind);d=DESIGN.canvas()
    if kind not in ('half','closed'):
        dx={'neutral':0,'look-left':-5,'look-right':5}[kind]
        for x in (263,339):
            cx=x+18+dx;cy=167
            for k in range(11):
                a=math.pi*.1+k*math.pi*.8/10
                DESIGN.stroke(d,[(cx+4.5*math.cos(a),cy+4.5*math.sin(a)),(cx+6*math.cos(a),cy+6*math.sin(a))],'#91c3c0',.35)
            DESIGN.oval(d,(cx+3,cy+2,cx+4.6,cy+3.5),'#d6f4ee')
            DESIGN.stroke(d,[(x+1,165),(x-1,162)],INK,.65)
    return cool_warm(im,DESIGN,d)


def fine_torso():
    im=body.torso();d=DESIGN.canvas()
    for y in range(319,452,7):
        x=268+(y-319)*.62;DESIGN.stroke(d,[(x,y),(x+2.5,y+3)],'#efca96',.6)
    DESIGN.stroke(d,curve((238,283),(251,287,263,300,269,314)),'#b2d0cb',1.1)
    DESIGN.stroke(d,curve((397,279),(404,315,388,351,381,378)),'#c3a180',1.2)
    for x,y in [(260,410),(363,408)]:
        DESIGN.stroke(d,[(x,y),(x+19,y+1)],'#b7c9bd',.7)
        for j in range(5):DESIGN.stroke(d,[(x+2+j*3,y+24),(x+3+j*3,y+24)],'#88aaa8',.65)
    return cool_warm(im,DESIGN,d)


def fine_sleeve():
    im=deformable.sleeve();d=DESIGN.canvas()
    DESIGN.stroke(d,curve((394,276),(410,297,420,327,425,340),(432,368,434,402,436,425)),'#d2b38e',.8)
    DESIGN.stroke(d,curve((383,288),(397,314,404,339,415,358),(420,380,420,401,422,427)),'#7ba6a8',.7)
    for y in (440,444,448):DESIGN.stroke(d,[(421,y),(447,y)],'#a18b72',.6)
    return cool_warm(im,DESIGN,d)


def grip(tight=False):
    im=DESIGN.canvas();d=DESIGN.canvas()
    # Individually inked curled grip. Thumb and fingertips hook around the
    # compass left bezel. Outline shares the established wrist anchor.
    # The shared compass contact [450,477] is interior to the palm drawing.
    pts=curve((423,449),(419,458,416,470,421,480),(425,488,434,494,441,491),
        (446,490,448,486,451,484),(455,488,461,483,461,479),
        (468,478,469,472,465,469),(470,464,465,460,460,459),
        (460,454,453,450,448,449),(440,445,430,445,423,449))
    DESIGN.shape(im,pts,SKIN,INK,1.8)
    DESIGN.shape(d,curve((424,464),(430,470,437,479,444,482),(451,485,458,480,462,472),
                        (454,469,448,469,442,473),(436,469,430,465,424,464)),(157,88,75,70))
    for p,col in [(((441,481),(447,480,451,477,454,473)),SHADE),(((451,479),(457,475,461,472,462,469)),SHADE),
                  (((455,468),(459,464,461,463,463,464)),SHADE),(((425,461),(435,458,443,461,447,465)),'#efbc92')]:
        DESIGN.stroke(d,curve(p[0],tuple(v for q in p[1:] for v in q)),col,.85)
    for box in ((448,479,451,482),(458,472,461,475),(461,464,464,467)):
        DESIGN.oval(d,box,'#efc0a0' if not tight else '#d9a184')
    if tight:DESIGN.stroke(d,[(444,468),(449,471),(451,475)],'#a56854',1)
    return cool_warm(im,DESIGN,d)


def far_background():
    im=STAGE.canvas();d=ImageDraw.Draw(im);w,h=im.size
    for y in range(h):
        t=y/(h-1);a=(17,34,57);b=(12,24,38)
        d.line((0,y,w,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    # Tall arch, moon and layered mountain silhouettes; original vertical
    # observatory composition at native coordinates.
    arch=curve((65,1170),(65,860,65,540,65,400),(65,204,185,104,315,104),(451,104,562,205,562,400),
               (562,650,562,950,562,1170))
    STAGE.shape(im,arch,'#203850')
    STAGE.oval(im,(145,205,275,335),'#d4e4dc');STAGE.oval(im,(184,185,282,303),'#203850')
    for x,y,r in [(96,380,2),(200,160,1.5),(430,214,2),(494,385,1.4),(350,311,2.7),(131,579,2),(276,479,2.5),(477,607,1.7),(88,780,1.8)]:STAGE.oval(im,(x-r,y-r,x+r,y+r),'#bdd4df')
    STAGE.shape(im,[(65,900),(154,802),(220,864),(303,738),(385,829),(454,785),(562,924),(562,1170),(65,1170)],'#354f6c')
    STAGE.shape(im,[(65,976),(174,899),(278,955),(372,848),(461,921),(562,900),(562,1170),(65,1170)],'#293e58')
    STAGE.shape(im,[(65,1050),(188,997),(308,1030),(444,954),(562,1026),(562,1170),(65,1170)],'#1b3249')
    return im


def mid_background():
    im=STAGE.canvas()
    arch=curve((44,1190),(44,860,44,540,44,400),(44,189,181,83,315,83),(464,83,583,189,583,400),(583,650,583,950,583,1190))
    STAGE.stroke(im,arch,'#111f32',28);STAGE.stroke(im,arch,'#455b72',14);STAGE.stroke(im,arch,'#8c938d',2.5)
    STAGE.stroke(im,[(315,104),(315,1170)],'#30475e',10);STAGE.stroke(im,[(65,644),(562,644)],'#344b60',7)
    rectangle(STAGE,im,(30,1166,598,1196),'#455366','#132334',4);STAGE.stroke(im,[(35,1167),(590,1167)],'#84929b',2.5)
    # Right bookcase with layered silhouettes, panel trim and brass telescope.
    rectangle(STAGE,im,(786,190,1078,1365),'#1a3045','#101f32',8)
    rectangle(STAGE,im,(800,210,1063,1350),'#293e51','#4c6070',3)
    for y in (465,722,984,1340):
        rectangle(STAGE,im,(793,y,1071,y+19),'#142638','#5c6874',3);STAGE.stroke(im,[(799,y),(1066,y)],'#89918b',1.8)
    for x,w,h,c in [(822,29,142,'#43536a'),(857,34,170,'#66536a'),(899,25,114,'#3e6065'),(932,43,187,'#655b54'),(982,29,116,'#43546a')]:
        rectangle(STAGE,im,(x,465-h,x+w,462),c,'#172839',2);STAGE.stroke(im,[(x+5,465-h+17),(x+w-5,465-h+17)],'#a09173',1.5)
    for x,h in ((830,112),(891,88),(947,134)):
        rectangle(STAGE,im,(x,721-h,x+25,719),'#57737c','#16293d',2);rectangle(STAGE,im,(x+6,721-h-13,x+19,721-h),'#a49477')
    STAGE.oval(im,(1003,613,1051,702),'#385265','#18283a',2)
    for x,y in ((825,927),(891,932),(958,928),(1013,922)):
        rectangle(STAGE,im,(x,y-21,x+43,y+19),'#67666b','#182638',2);STAGE.oval(im,(x+1,y-20,x+12,y+18),'#9c8b72','#263447',1)
    # Soft painted illumination and floating atmosphere, no external texture.
    beam=STAGE.canvas();STAGE.shape(beam,[(168,269),(240,278),(832,1450),(419,1450)],(102,163,194,15));im.alpha_composite(beam.filter(ImageFilter.GaussianBlur(18*STAGE.ss)))
    for x,y,r in [(635,382,2),(686,625,1.8),(720,250,2.5),(690,1003,1.6),(150,1100,1.3),(950,1080,2),(744,815,1.6)]:STAGE.oval(im,(x-r,y-r,x+r,y+r),(199,212,204,110))
    return im


def desk_front():
    im=STAGE.canvas()
    STAGE.shape(im,[(0,1470),(135,1424),(962,1424),(1080,1470),(1080,1920),(0,1920)],'#473c32','#172432',4)
    STAGE.shape(im,[(10,1465),(141,1429),(957,1429),(1068,1465),(1068,1503),(10,1503)],'#735c49')
    for y in (1445,1462,1485):STAGE.stroke(im,[(35,y),(1046,y)],'#a18460',1.6)
    rectangle(STAGE,im,(0,1504,1080,1532),'#8b6b4c','#292934',3);STAGE.stroke(im,[(0,1504),(1080,1504)],'#d2af79',3)
    rectangle(STAGE,im,(0,1533,1080,1920),'#393635')
    # Carved inset cabinet panels; substantial foreground texture instead of
    # an empty geometric rectangle. Quiet contrast keeps focus on the actor.
    for x in (40,550):
        rectangle(STAGE,im,(x,1575,x+486,1885),'#443c37','#272a31',5)
        rectangle(STAGE,im,(x+22,1597,x+464,1863),'#393635','#685a47',2)
        STAGE.stroke(im,[(x+25,1603),(x+458,1603)],'#85725a',1.5)
        STAGE.oval(im,(x+225,1716,x+261,1752),'#6a5844','#9d845d',1.6)
    light=STAGE.canvas();STAGE.oval(light,(610,1407,1080,1660),(222,147,81,42));im.alpha_composite(light.filter(ImageFilter.GaussianBlur(50*STAGE.ss)))
    return im


def compass_ring():
    im=STAGE.canvas();cx,cy=CENTER
    for r,c,edge,width in [(76,'#4a3734','#172435',3),(71,'#9b744a','#352c35',1.8),(66,'#d4a568','#75533e',1.6),
                          (61,'#f0c583','#8a6448',1.3),(56,'#2c4654','#5b4b40',1.5),(51,'#456e75','#a98d5f',1.3),
                          (45,'#4f7d83','#284953',1.2)]:STAGE.oval(im,(cx-r,cy-r,cx+r,cy+r),c,edge,width)
    for k in range(32):
        a=2*math.pi*k/32;r1=47 if k%8==0 else 51;r2=55
        STAGE.stroke(im,[(cx+r1*math.cos(a),cy+r1*math.sin(a)),(cx+r2*math.cos(a),cy+r2*math.sin(a))],'#f0d098',1.5 if k%8==0 else .8)
    for k in range(6):
        a=2*math.pi*k/6+.4;x=cx+69*math.cos(a);y=cy+69*math.sin(a)
        STAGE.oval(im,(x-2.4,y-2.4,x+2.4,y+2.4),'#72513b','#e4b47b',.8)
    d=ImageDraw.Draw(im);font=ImageFont.load_default(size=12*STAGE.ss)
    for text,(x,y) in [('N',(cx,cy-35)),('E',(cx+35,cy)),('S',(cx,cy+35)),('W',(cx-35,cy))]:d.text((round(x*STAGE.ss),round(y*STAGE.ss)),text,font=font,fill='#f4dca1',anchor='mm')
    STAGE.oval(im,(cx-26,cy-26,cx+26,cy+26),None,'#7ca0a0',.8)
    STAGE.stroke(im,curve((cx-64,cy-12),(cx-55,cy-46,cx-29,cy-66,cx+1,cy-66)),'#fff0bb',2)
    STAGE.stroke(im,curve((cx-45,cy-23),(cx-30,cy-48,cx-10,cy-52,cx+13,cy-44)),'#c6dfd4',1.1)
    return im


def compass_needle():
    im=STAGE.canvas();cx,cy=CENTER
    STAGE.shape(im,[(cx,cy-33),(cx+7,cy-5),(cx+10,cy),(cx+6,cy+6),(cx,cy+29),(cx-6,cy+6),(cx-10,cy),(cx-7,cy-5)],'#dfb773','#253b46',1.5)
    STAGE.shape(im,[(cx,cy-33),(cx,cy),(cx-7,cy-5)],'#fff1bd','#8b6a4a',.6)
    STAGE.shape(im,[(cx,cy),(cx+6,cy+6),(cx,cy+29),(cx-6,cy+6)],'#294b59','#253b46',.8)
    STAGE.oval(im,(cx-6,cy-6,cx+6,cy+6),'#f0c47b','#5a4a3a',1.3);STAGE.oval(im,(cx-2,cy-3,cx+3,cy+2),'#fff0be')
    return im


def compass_glow():
    im=STAGE.canvas();cx,cy=CENTER
    for radius,alpha,blur in [(90,110,19),(73,75,10),(55,50,7)]:
        local=STAGE.canvas();STAGE.oval(local,(cx-radius,cy-radius,cx+radius,cy+radius),None,(249,188,95,alpha),8);im.alpha_composite(local.filter(ImageFilter.GaussianBlur(blur*STAGE.ss)))
    return im


def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    # Independent native path render of existing original design recipes.
    # Context is restored even if a recipe fails; no source PNGs are read.
    with DESIGN.bind(portrait,body,deformable):
        for name,fn in [('legs',body.legs),('torso-art',fine_torso),('left-arm-art',body.left_arm),('head-art',fine_head),('sleeve-art',fine_sleeve),('hand-grip',lambda:grip(False)),('hand-grip-tight',lambda:grip(True))]:DESIGN.save(fn(),out/f'{name}.png')
        for name in ('neutral','half','closed','look-right','look-left'):DESIGN.save(fine_eyes(name),out/f'eyes-{name}.png')
        for name in ('neutral','raised','curious'):DESIGN.save(portrait.brows(name),out/f'brows-{name}.png')
        for name in 'ABCDEFGHX':DESIGN.save(portrait.mouth(name),out/f'mouth-{name}.png')
    for name,fn in [('stage-far',far_background),('stage-mid',mid_background),('foreground-desk',desk_front),
                    ('compass-ring',compass_ring),('compass-needle',compass_needle),('compass-glow',compass_glow)]:STAGE.save(fn(),out/f'{name}.png')
    controls=[('torso',[320,465],None),('head',[320,245],'torso'),('right-upper',[390,282],'torso'),
              ('right-lower',[429,365],'right-upper'),('right-hand',[435,450],'right-lower')]
    rows=[]
    for name,pivot,parent in controls:
        x,y=DESIGN.point(pivot);row={'id':name,'pivot':[x,y],'transform':{'x':x,'y':y}}
        if parent:row['parent']=parent
        rows.append(row)
    for name,parent in [('compass-control','right-hand'),('needle-control','compass-control')]:
        rows.append({'id':name,'parent':parent,'pivot':CENTER,'transform':{'x':CENTER[0],'y':CENTER[1]}})
    for name in ('depth-far','depth-mid','depth-foreground'):rows.append({'id':name})
    art=[('stage-far','stage-far','depth-far',-20),('stage-mid','stage-mid','depth-mid',-19),('legs','legs',None,1),
         ('torso-art','torso-art','torso',2),('left-arm-art','left-arm-art','torso',3),('head-art','head-art','head',4),
         ('eyes-art','eyes-neutral','head',5),('brows-art','brows-neutral','head',6),('mouth-art','mouth-X','head',7),
         ('sleeve-art','sleeve-art',None,8),('compass-glow','compass-glow','compass-control',8.6),
         ('compass-ring','compass-ring','compass-control',9),('compass-needle','compass-needle','needle-control',9.5),
         ('hand-art','hand-grip','right-hand',10),('foreground-desk','foreground-desk','depth-foreground',20)]
    for name,asset,parent,z in art:
        row={'id':name,'asset':asset+'.png','z':z}
        if parent:row['parent']=parent
        if name=='compass-glow':row['transform']={'opacity':.15}
        rows.append(row)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':5,'background':'#142334'},'layers':rows}
    base=out/'native-neutral.json';base.write_text(json.dumps(doc,indent=2)+'\n')
    spec=DESIGN.map_strip(deformable.strip_spec());specfile=out/'mesh-strip.json';specfile.write_text(json.dumps(spec,indent=2)+'\n')
    result=author(base,specfile,out/'explorer-scene.json');(out/'mesh-report.json').write_text(json.dumps(result,indent=2)+'\n')
    # Actual shared grip alpha must be nontransparent on both native assets.
    from PIL import Image
    pixel=tuple(round(x) for x in GRIP);values={}
    for name in ('hand-grip','hand-grip-tight','compass-ring'):
        with Image.open(out/(name+'.png')) as im:values[name]=im.getpixel(pixel)[3]
    if min(values.values())<16:raise ValueError('native grip does not cover shared landmark')
    contract={'canvas':[W,H],'fps':FPS,'canonical_scale':DESIGN.scale,'canonical_offset':list(DESIGN.offset),
              'compass_pivot':CENTER,'grip':GRIP,'grip_alpha':values,'native_direct_path_supersampling':DESIGN.ss}
    (out/'grip-registration.json').write_text(json.dumps(contract,indent=2)+'\n')
    return out/'explorer-scene.json'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    print(make(parser.parse_args().folder))
