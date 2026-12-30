"""Original explorer in a layered twilight observatory with a motivated relic prop.

All artwork is drawn locally; same stable explorer identity and deformable arm
controls. Stage layers are separate for artist-directed camera/depth motion.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import shutil
from PIL import Image,ImageDraw,ImageFilter
from examples.registration_portrait_demo import W,H,S,INK,canvas,shape,stroke,curve,oval,save
from examples.articulated_explorer_demo import head_base,eyes,hand
from examples.pose_atlas_demo import torso,left_arm,legs
from examples.deformable_explorer_demo import make as make_sleeve,sleeve
from anime_engine.staging import stage_scene

AMBER='#eab86f';BRASS='#9b7249';DARK='#1c2c42';TEAL='#34586b'


def rectangle(im,box,fill,outline=None,width=1):
    ImageDraw.Draw(im).rectangle(tuple(round(v*S) for v in box),fill=fill,outline=outline,width=max(1,round(width*S)))


def far_background():
    im=canvas();d=ImageDraw.Draw(im)
    for y in range(H*S):
        t=y/(H*S-1);a=(24,45,65);b=(14,23,38)
        d.line((0,y,W*S,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    # Recessed night sky in an arch; distinct distant mountain ridges and luna.
    aperture=curve((47,381),(47,285,47,186,47,142),(48,61,102,20,164,20),
        (226,20,279,61,279,142),(279,215,279,312,279,381))
    shape(im,aperture,'#162c4c')
    oval(im,(93,63,142,112),'#d6e4dc');oval(im,(108,55,147,94),'#162c4c')
    for x,y,r in [(71,124,.8),(87,53,.8),(157,58,1),(216,76,1),(249,137,.7),(127,174,.7),
                  (188,125,1.4),(231,41,.7),(103,218,1.1),(259,192,.6),(177,204,.8),(57,190,.7)]:
        oval(im,(x-r,y-r,x+r,y+r),'#acc5d6')
    shape(im,[(47,305),(88,252),(116,279),(145,226),(183,267),(212,242),(279,304),(279,381),(47,381)],'#35556f')
    shape(im,[(47,337),(97,294),(141,328),(193,270),(244,318),(279,303),(279,381),(47,381)],'#263e59')
    shape(im,[(47,363),(87,343),(144,357),(204,327),(279,354),(279,381),(47,381)],'#1d344e')
    return im


def mid_background():
    im=canvas()
    # Heavy carved arch and concentric trim separate the distant sky from room.
    outer=curve((29,397),(29,290,29,173,29,141),(29,51,94,5,164,5),
        (237,5,297,51,297,141),(297,240,297,337,297,397))
    stroke(im,outer,'#0d1a2c',16);stroke(im,outer,'#41556b',9);stroke(im,outer,'#75808a',1.5)
    inner=curve((42,381),(42,285,42,186,42,142),(43,61,102,15,164,15),
        (226,15,284,61,284,142),(284,215,284,312,284,381))
    stroke(im,inner,'#21364e',4);stroke(im,[(164,21),(164,381)],'#2b4057',5)
    stroke(im,[(47,220),(279,220)],'#2b4057',4);stroke(im,[(50,217),(277,217)],'#557083',1)
    rectangle(im,(22,378,305,395),'#344656','#182537',2);stroke(im,[(25,378),(302,378)],'#687d8a',2)
    # Right wall workshop shelves with individual silhouettes and old brass hardware.
    rectangle(im,(461,46,620,430),'#182b3f','#0e1c2e',4)
    rectangle(im,(469,52,612,425),'#24384c','#40566b',2)
    for y in (133,228,323,421):
        rectangle(im,(465,y,616,y+9),'#101e2f','#526275',1.5);stroke(im,[(467,y),(612,y)],'#6b7780',1)
    for x,w,h,c in [(479,12,59,'#42536a'),(494,15,67,'#65536a'),(512,11,51,'#3c5e64'),(526,19,72,'#665b54'),(547,12,45,'#33455d')]:
        rectangle(im,(x,133-h,x+w,132),c,'#111f33',1);stroke(im,[(x+3,133-h+9),(x+w-3,133-h+9)],'#a69675',.8)
    # Flask, small globe, and scroll clusters; deliberately understated depth.
    oval(im,(571,92,604,126),'#4b626d','#14283c',2);oval(im,(576,97,599,120),None,'#89928b',1);stroke(im,[(586,90),(586,128)],'#637c84',1)
    for x,y,h in [(480,197,34),(498,192,39),(515,202,29)]:
        rectangle(im,(x,y,x+10,228),'#638087','#14273c',1);rectangle(im,(x+2,y-6,x+8,y),'#a09379','#14273c',1)
    shape(im,[(555,225),(546,192),(566,173),(586,192),(592,225)],'#3a5368','#172a41',1.5);oval(im,(559,185,580,204),'#778d8c','#243b53',1)
    for x,y in [(482,303),(507,306),(535,301),(557,307)]:
        rectangle(im,(x,y-14,x+23,y+14),'#5a6066','#19293b',1);oval(im,(x+1,y-13,x+7,y+13),'#8a7c67','#19293b',1)
    # Pale shafts of cool light and drifting dust; individually composited,
    # not a generated effect. Translucent geometry does not obscure character.
    beam=canvas();shape(beam,[(91,92),(126,90),(425,451),(276,451)],(92,151,186,13));shape(beam,[(171,126),(209,124),(523,461),(402,461)],(121,177,207,10))
    im.alpha_composite(beam.filter(ImageFilter.GaussianBlur(5*S)))
    for x,y,r in [(322,112,.8),(347,192,1.1),(385,86,.9),(423,248,1.2),(309,332,.7),(566,265,1),(414,142,1),(80,286,.8)]:oval(im,(x-r,y-r,x+r,y+r),(192,211,204,115))
    return im


def desk_back():
    im=canvas()
    # Perspective desk plane with subtle inlaid brass and surface grain.
    shape(im,[(0,455),(80,428),(575,428),(640,452),(640,484),(0,484)],'#51483e','#172535',2)
    shape(im,[(6,454),(83,432),(568,432),(635,454),(635,470),(6,470)],'#6a5546')
    for pts in [((18,454),(632,454)),((53,444),(602,444)),((15,465),(630,465)),((100,435),(551,435))]:stroke(im,list(pts),'#7b6650',1)
    stroke(im,[(62,452),(584,452)],'#b29369',1)
    # Relic rests on a softly lit leather work mat.
    shape(im,[(448,433),(576,433),(611,450),(459,450)],'#29363c','#201e24',1.5)
    stroke(im,[(453,435),(575,435),(604,447),(461,447),(453,435)],'#a47f57',1)
    return im


def foreground_desk():
    im=canvas()
    # Low desk lip hides the lower-body rig, creating a deliberately framed
    # medium shot instead of a full-body puppet on a blank canvas.
    shape(im,[(0,475),(640,475),(640,800),(0,800)],'#302a2b','#131e2e',3)
    rectangle(im,(0,477,640,490),'#785d49','#28232b',2)
    stroke(im,[(0,477),(640,477)],'#be9c6a',2)
    rectangle(im,(0,492,640,800),'#3c3332')
    for x in (28,207,433,612):stroke(im,[(x,496),(x+4,800)],'#2b2930',2)
    for y in (510,527,555,602,665,727,779):stroke(im,curve((0,y),(180,y+4,420,y-3,640,y+2)),'#493b36',1.2)
    # Golden pool of reflected relic light on the lip, fading down the wood.
    light=canvas();oval(light,(410,454,614,550),(227,150,77,56));im.alpha_composite(light.filter(ImageFilter.GaussianBlur(20*S)))
    return im


def relic():
    im=canvas()
    # Plinth with brass legs; oval shadow, layered concentric metal housing,
    # glass inner face with etched compass rose and tiny engraved divisions.
    oval(im,(471,417,573,437),(16,20,29,200));shape(im,[(496,396),(539,396),(551,429),(486,429)],'#3b3438','#171e2d',2)
    shape(im,[(495,405),(540,405),(545,425),(489,425)],'#7f644e','#2b2c34',1.5)
    stroke(im,[(491,424),(545,424)],'#e2b67b',1.4)
    oval(im,(484,329,556,401),'#4d3b36','#172435',2.4)
    oval(im,(488,331,552,397),'#ac7947','#392f33',2)
    oval(im,(492,335,548,393),'#d5a261','#71533d',1.3)
    oval(im,(496,339,544,389),'#263c4c','#382f36',1.5)
    oval(im,(499,342,541,386),'#3e6370','#b38d59',1.1)
    oval(im,(503,346,537,382),'#4e7880','#294751',.7)
    for k in range(24):
        a=2*math.pi*k/24;rr1=21 if k%6 else 19;rr2=24
        stroke(im,[(520+rr1*math.cos(a),364+rr1*math.sin(a)),(520+rr2*math.cos(a),364+rr2*math.sin(a))],'#f0c586',.8)
    star=[(520,345),(524,360),(539,364),(524,368),(520,383),(516,368),(501,364),(516,360)]
    shape(im,star,'#e6b778','#2f4d51',1);oval(im,(516,360,524,368),'#fff0bf','#9d774c',1)
    # Glass reflection and brass specular arcs emphasize curvature.
    stroke(im,curve((500,349),(507,340,521,338,529,343)),'#d5e5d6',1.4)
    stroke(im,curve((488,353),(491,339,505,330,518,331)),'#fff1bd',1.5)
    stroke(im,curve((541,385),(551,377,553,367,550,356)),'#7c563e',1.7)
    oval(im,(517,325,523,331),'#eab86f','#6b503b',1)
    return im


def glow():
    im=canvas()
    for box,color,r in [((470,314,570,416),(231,149,65,100),17),((497,342,543,388),(255,202,106,136),9),((512,356,528,372),(255,241,170,180),4)]:
        local=canvas();oval(local,box,color);im.alpha_composite(local.filter(ImageFilter.GaussianBlur(r*S)))
    # Separate layer extends beyond the rim; animation adjusts only opacity.
    return im


def lit(im,details=None):
    # Cool ambient-to-warm practical grading while preserving precise alpha
    # silhouettes (essential for the validated sleeve mesh and hand anchors).
    original=im.getchannel('A');wash=canvas();d=ImageDraw.Draw(wash)
    for x in range(W*S):
        t=x/(W*S-1);color=(round(75+125*t),round(120-22*t),round(150-70*t),round(11+17*t))
        d.line((x,0,x,H*S),fill=color)
    im.alpha_composite(wash)
    if details is not None:im.alpha_composite(details)
    im.putalpha(original);return im


def detailed_head():
    im=head_base();d=canvas()
    # Individually tapered curves along hair masses, cool window rim and warm
    # practical highlights. Face contour/registered landmarks unchanged.
    for pts,col,w in [(((244,129),(258,100,283,89,310,89)),'#8ba5ba',.9),
      (((248,137),(267,112,289,101,314,96)),'#698ba7',1),
      (((269,125),(281,110,297,103,316,101)),'#748ba3',.7),
      (((332,85),(356,82,382,94,391,113)),'#afb3b2',.9),
      (((342,92),(365,92,384,103,397,122)),'#667f9c',1),
      (((384,137),(398,157,401,185,395,206)),'#b48a71',1.3),
      (((236,162),(233,198,241,232,259,245)),'#64849c',.9),
      (((394,193),(403,224,405,247,400,254)),'#b48a71',.9)]:
        stroke(d,curve(pts[0],tuple(v for pt in pts[1:] for v in pt)),col,w)
    stroke(d,curve((376,195),(369,215,356,230,341,237)),'#f0b47f',1.2)
    oval(d,(348,184,365,192),(249,174,117,52));oval(d,(267,182,281,189),(126,154,170,42))
    return lit(im,d)


def detailed_torso():
    d=canvas();im=torso()
    for y in range(319,452,8):
        x=268+(y-319)*.62;stroke(d,[(x,y),(x+2.5,y+3)],'#efca96',.8)
    stroke(d,curve((238,283),(251,287,263,300,269,314)),'#b2d0cb',1.4)
    stroke(d,curve((397,279),(404,315,388,351,381,378)),'#c3a180',1.5)
    for x,y in [(260,410),(363,408)]:
        stroke(d,[(x,y),(x+19,y+1)],'#b7c9bd',.8)
        for j in range(5):stroke(d,[(x+2+j*3,y+24),(x+3+j*3,y+24)],'#88aaa8',.8)
    return lit(im,d)


def detailed_sleeve():
    im=sleeve();d=canvas()
    stroke(d,curve((394,276),(410,297,420,327,425,340),(432,368,434,402,436,425)),'#d2b38e',1.0)
    stroke(d,curve((383,288),(397,314,404,339,415,358),(420,380,420,401,422,427)),'#7ba6a8',.9)
    for y in (440,444,448):stroke(d,[(421,y),(447,y)],'#a18b72',.7)
    return lit(im,d)


def detailed_eyes(kind):
    im=eyes(kind);d=canvas()
    if kind not in ('closed','half'):
        dx={'neutral':0,'look-left':-5,'look-right':5}[kind]
        for x in (263,339):
            cx=x+18+dx;cy=167
            for k in range(7):
                a=math.pi*.1+k*math.pi*.8/6
                stroke(d,[(cx+4.5*math.cos(a),cy+4.5*math.sin(a)),(cx+6*math.cos(a),cy+6*math.sin(a))],'#91c3c0',.45)
            oval(d,(cx+3,cy+2,cx+4.5,cy+3.5),'#d6f4ee');stroke(d,[(x+1,165),(x-1,162)],INK,.9)
    return lit(im,d)


def detailed_hand(kind):
    im=hand(kind);d=canvas()
    if kind=='open':
        for x,y in [(426,500),(439,505),(456,499),(469,481)]:oval(d,(x-1.7,y-2.5,x+1.7,y+.7),'#e7b28c')
        stroke(d,curve((427,467),(435,467,445,461,453,468)),'#eeb884',1)
    else:stroke(d,curve((426,458),(435,453,444,455,448,461)),'#efbb88',1)
    return lit(im,d)


def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    # Retain prior unmodified generation under source/; write each newly lit
    # asset once in the stage's own directory, never overwrite artist input.
    source=out/'source';make_sleeve(source)
    source_scene=json.loads((source/'explorer-scene.json').read_text())
    enhanced={'head-art.png':detailed_head,'torso-art.png':detailed_torso,'sleeve-art.png':detailed_sleeve,
              'left-arm-art.png':lambda:lit(left_arm()),'legs.png':lambda:lit(legs())}
    enhanced.update({f'eyes-{n}.png':lambda n=n:detailed_eyes(n) for n in ('neutral','half','closed','look-left','look-right')})
    enhanced.update({f'hand-{n}.png':lambda n=n:detailed_hand(n) for n in ('relaxed','half','open')})
    for path in source.glob('*.png'):
        if path.name in enhanced:save(enhanced[path.name](),out/path.name)
        else:shutil.copyfile(path,out/path.name)
    for name,draw in [('backdrop-far',far_background),('backdrop-mid',mid_background),('desk-back',desk_back),
                      ('prop',relic),('prop-glow',glow),('foreground-desk',foreground_desk)]:save(draw(),out/f'{name}.png')
    neutral=out/'character-rig.json';neutral.write_text(json.dumps(source_scene,indent=2)+'\n')
    spec={'version':1,'remove':['background'],'groups':[{'id':n} for n in ('depth-far','depth-mid','depth-desk','depth-foreground')],
          'layers':[{'id':'backdrop-far','asset':'backdrop-far.png','group':'depth-far','z':-20},
                    {'id':'backdrop-mid','asset':'backdrop-mid.png','group':'depth-mid','z':-19},
                    {'id':'desk-back','asset':'desk-back.png','group':'depth-desk','z':-3},
                    {'id':'prop-glow','asset':'prop-glow.png','group':'depth-desk','z':7.6,'transform':{'opacity':.50}},
                    {'id':'prop','asset':'prop.png','group':'depth-desk','z':7.8},
                    {'id':'foreground-desk','asset':'foreground-desk.png','group':'depth-foreground','z':20}],
          'camera':{'transform':{'scale':1.22,'x':-10,'y':75}}}
    stage=out/'stage.json';stage.write_text(json.dumps(spec,indent=2)+'\n')
    result=stage_scene(neutral,stage,out/'explorer-scene.json');(out/'stage-report.json').write_text(json.dumps(result,indent=2)+'\n')
    return out/'explorer-scene.json'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    print(make(parser.parse_args().folder))
