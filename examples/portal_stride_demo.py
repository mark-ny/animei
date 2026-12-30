"""Independently drawn intermediate portal turn and registered articulated boot poses."""
from __future__ import annotations
import argparse,copy,json
from pathlib import Path
from PIL import Image
from anime_engine.core import Scene
from anime_engine.mesh_strip import _verify
from examples import portal_profile_demo as base

I=base.I;C=base.C;shape=base.shape;stroke=base.stroke;oval=base.oval;gradient=base.gradient
INK=base.INK;GOLD=base.GOLD;RIM=base.RIM
PIVOTS=base.PIVOTS;GROUND=base.GROUND
HEEL={'left':[239,1666],'right':[374,1666]}
TOE={'left':[346,1666],'right':[481,1666]}

def turn_head():
    im=I.canvas()
    # Newly inked intermediate rear-three-quarter head: the near cheek becomes
    # a narrower plane and the mantle of hair swings over the rear ear. Neck
    # attachment remains the artist's fixed [350,660] control.
    hair=C((102,315),(72,282,68,222,80,175),(91,130,122,101,164,103),
      (209,97,239,125,242,164),(251,207,236,239,238,265),(242,303,234,321,252,345),
      (223,357,199,356,180,343),(153,355,123,354,102,336),(106,328,108,321,102,315))
    face=C((149,176),(169,155,196,157,216,180),(232,197,235,212,236,226),
      (240,235,248,241,254,245),(258,250,253,255,248,257),(244,261,249,267,245,274),
      (241,284,235,292,225,299),(214,309,199,313,186,307),(168,301,155,288,148,275),
      (135,250,134,229,138,208),(140,193,145,183,149,176))
    fringe=C((83,194),(85,146,121,108,165,106),(209,103,237,128,244,164),
      (249,184,242,199,236,212),(230,191,215,179,201,175),(184,189,173,196,168,213),
      (159,233,153,259,154,278),(150,295,135,308,119,309),(101,283,92,240,83,194))
    gradient(im,hair,('#20334e','#344b63'));stroke(im,hair,INK,1.8)
    shape(im,C((83,211),(81,252,95,297,113,321),(132,343,150,348,174,342),(151,312,141,284,140,257),(133,227,108,206,83,211)),'#2e445d')
    stroke(im,C((90,220),(94,265,111,308,138,329)),'#6b8b9e',1.15)
    stroke(im,C((101,265),(111,296,123,319,146,335)),'#46637c',.7)
    ear=C((134,224),(123,217,116,229,120,243),(124,255,131,261,140,253),(145,243,142,232,134,224))
    gradient(im,ear,('#ad735d','#e9b28c'));stroke(im,ear,INK,1.1)
    gradient(im,face,('#b77b65','#efba91'));stroke(im,face,INK,1.5)
    shape(im,C((149,194),(139,217,140,247,151,270),(161,290,176,302,186,307),(167,306,151,295,146,282),(136,259,133,227,149,194)),'#c18b70')
    stroke(im,C((237,229),(241,238,249,244,253,248),(251,252,247,254,244,253)),'#9b6659',.9)
    stroke(im,C((245,277),(237,291,221,302,204,307)),RIM,.95)
    gradient(im,fringe,('#1f314a','#42566c'));stroke(im,fringe,INK,1.9)
    shape(im,C((87,184),(95,145,130,118,165,113),(140,130,121,153,112,172),(100,184,94,191,87,194)),'#4b6a81')
    shape(im,C((174,110),(205,110,235,134,241,161),(218,142,194,133,179,129)),'#587188')
    for p,col,w in [(C((92,180),(112,143,137,127,164,117)),'#a3b7bc',1),
       (C((176,116),(206,121,229,141,238,159)),'#c8b697',.85),
       (C((214,165),(231,178,236,193,235,203)),'#798fa0',.7)]:stroke(im,p,col,w)
    stroke(im,[(221,164),(234,178)],GOLD,2.1);stroke(im,[(218,170),(231,184)],'#ffe3a6',1.45)
    oval(im,(122,246,133,263),None,'#d2a666',2.0);stroke(im,C((125,247),(135,248,136,259,128,263)),RIM,.85)
    # A slight separate trailing lock makes the turn state genuinely distinct.
    shape(im,C((108,302),(108,321,119,334,131,341),(113,343,102,337,100,328),(97,320,100,309,108,302)),'#263b53',INK,.75)
    return im

def turn_eyes(kind):
    im=I.canvas()
    if kind=='closed':
        stroke(im,C((203,221),(214,225,226,225,237,221)),INK,1.3);return im
    top=217 if kind=='half' else 212
    eye=C((203,221),(212,top,226,top,237,221),(227,228,213,228,203,221))
    shape(im,eye,'#f1e6cf',INK,.85)
    cx=229 if kind=='look-right' else 224
    oval(im,(cx-4.8,217,cx+4.8,225),'#3d7b83','#294857',.55)
    oval(im,(cx-2.5,218,cx+2.5,224),'#1c3548');oval(im,(cx-2.3,218,cx-.3,220),'#fff4de')
    stroke(im,C((203,221),(212,top,226,top,237,221)),INK,1.25)
    return im

def turn_brows():
    im=I.canvas();stroke(im,C((204,207),(215,202,228,203,237,210)),'#4b3946',1.7);return im

def turn_mouth():
    im=I.canvas();stroke(im,C((229,277),(235,279,240,278,244,273)),'#8c5360',1.1);return im

def turn_torso():
    im=I.canvas()
    neck=C((156,304),(160,318,159,331,151,344),(169,359,190,358,201,345),(191,329,189,315,193,305),(181,300,170,301,156,304))
    gradient(im,neck,('#ad715d','#ebb38c'));stroke(im,neck,INK,1.2)
    outline=C((130,349),(146,339,163,337,179,340),(198,347,210,362,217,382),(226,418,210,457,205,496),
       (203,520,211,539,216,557),(180,569,138,568,113,554),(119,530,118,505,115,480),
       (108,446,104,405,110,380),(115,364,122,354,130,349))
    gradient(im,outline,('#205165','#5d9d9d'));stroke(im,outline,INK,1.9)
    shape(im,C((115,378),(126,361,143,350,158,345),(154,382,149,412,151,444),(151,492,147,533,144,560),
       (132,559,117,556,113,552),(120,520,119,499,115,478),(109,438,108,401,115,378)),'#3e7f88')
    # A partial pack emerges behind the shoulder at intermediate turn; the
    # cross-body strap wraps around the side rather than popping off.
    pack=C((123,380),(111,377,102,390,101,409),(98,435,102,465,111,480),
       (123,489,139,487,148,478),(153,454,150,411,144,394),(138,384,131,380,123,380))
    gradient(im,pack,('#2b4556','#556d73'));stroke(im,pack,'#223443',1.5)
    stroke(im,C((112,394),(119,386,134,389,142,398)),'#9ba9a5',1)
    shape(im,[(109,435),(142,438),(141,458),(108,454)],'#405a65',INK,.8)
    stroke(im,[(110,438),(142,442)],'#9eac9d',.7)
    shape(im,[(169,346),(184,359),(201,350),(198,554),(164,554)],'#293d4b',INK,1)
    shape(im,[(153,349),(164,345),(182,359),(161,401),(154,383),(146,402)],'#6ca09d',INK,1.3)
    shape(im,[(201,352),(217,381),(209,407),(199,385),(191,409),(182,359)],'#558b8f',INK,1.15)
    stroke(im,C((154,357),(162,389,168,431,183,477),(193,517,199,533,200,549)),'#b89a72',3)
    stroke(im,C((155,357),(163,389,170,431,184,477),(194,517,200,533,201,549)),'#e0bb89',.75)
    for y in (413,458,505):oval(im,(184,y-2.4,189,y+2.4),GOLD,'#64574a',.5)
    shape(im,[(115,538),(212,538),(216,554),(114,554)],'#27394a',INK,1.2)
    shape(im,[(174,538),(191,538),(191,554),(174,554)],GOLD,INK,.8);shape(im,[(179,542),(187,542),(187,550),(179,550)],'#38474e')
    for p in (C((120,419),(128,435,134,450,135,467)),C((201,437),(209,452,209,471,201,488))):stroke(im,p,'#4d8791',.9)
    return im

def articulated_boot(side,state):
    if state=='flat':return base.boot(side)
    im=I.canvas();x,y=PIVOTS[side+'-foot'];sole=GROUND-y
    # Hand-drawn sole profiles keep the anatomical ankle pivot registered.
    # Heel and toe end shapes are explicitly different, not rotated images.
    if state=='heel':
        outline=C((x-19,y-12),(x-8,y-13,x+7,y-13,x+19,y-13),
          (x+23,y-5,x+24,y+1,x+28,y+3),(x+36,y+2,x+43,y+1,x+43,y+6),
          (x+45,y+10,x+35,y+12,x+25,y+13),(x+10,y+sole-2,x-7,y+sole,x-19,y+sole),
          (x-23,y+sole-2,x-22,y+6,x-19,y-12))
        edge=[(x-19,y+sole-4),(x-5,y+sole-4),(x+15,y+sole-7),(x+42,y+8),(x+43,y+12),(x+15,y+sole-3),(x-5,y+sole),(x-19,y+sole)]
    elif state=='toe':
        outline=C((x-19,y-12),(x-8,y-14,x+7,y-13,x+19,y-13),
          (x+24,y-4,x+25,y+2,x+29,y+6),(x+39,y+8,x+43,y+10,x+43,y+13),
          (x+44,y+sole,x+31,y+sole,x+22,y+sole),(x+7,y+sole-3,x-10,y+sole-8,x-20,y+sole-10),
          (x-23,y+2,x-20,y-5,x-19,y-12))
        edge=[(x-19,y+sole-14),(x-5,y+sole-10),(x+15,y+sole-5),(x+42,y+sole-4),(x+42,y+sole),(x+15,y+sole),(x-5,y+sole-5),(x-19,y+sole-10)]
    elif state=='swing':
        outline=C((x-19,y-12),(x-8,y-13,x+7,y-13,x+19,y-13),
          (x+24,y-4,x+24,y+1,x+29,y+4),(x+38,y+5,x+43,y+7,x+42,y+10),
          (x+42,y+sole-5,x+26,y+sole-5,x+14,y+sole-5),(x+2,y+sole-4,x-13,y+sole-7,x-20,y+sole-8),
          (x-23,y+3,x-20,y-4,x-19,y-12))
        edge=[(x-19,y+sole-12),(x-4,y+sole-9),(x+16,y+sole-9),(x+41,y+sole-9),(x+41,y+sole-5),(x+16,y+sole-5),(x-4,y+sole-5),(x-19,y+sole-8)]
    else:raise ValueError('unknown boot state')
    gradient(im,outline,('#17283e','#30485d'));stroke(im,outline,INK,1.5)
    shape(im,edge,'#465f6b',INK,.8);stroke(im,edge[:4],'#81959b',.9)
    for yy in (-3,2,7):stroke(im,[(x-10,y+yy),(x+12,y+yy)],'#8c9d97',.8)
    # Artist ink of flex line near forefoot at heel/toe transition.
    if state in ('heel','toe'):stroke(im,C((x+16,y+4),(x+21,y+7,x+23,y+9,x+25,y+12)),'#576f80',.8)
    return im

def refined_trouser(side):
    """Same weighted mesh envelope, straighter narrow cloth near support knee."""
    im=I.canvas();x0,y0=PIVOTS[side+'-thigh'];x1,y1=PIVOTS[side+'-shin'];x2,y2=PIVOTS[side+'-foot']
    outline=C((x0-25,y0-17),(x0-32,y0+34,x1-26,y1-45,x1-23,y1),
       (x1-24,y1+44,x2-18,y2-29,x2-19,y2+7),
       (x2-7,y2+11,x2+9,y2+11,x2+20,y2+7),
       (x2+22,y2-38,x1+25,y1+41,x1+25,y1),
       (x1+26,y1-41,x0+29,y0+12,x0+23,y0-17),
       (x0+9,y0-22,x0-8,y0-22,x0-25,y0-17))
    gradient(im,outline,('#27374e','#496075') if side=='right' else ('#202f43','#384e60'));stroke(im,outline,INK,1.7)
    shape(im,C((x0-19,y0-2),(x0-13,y0+50,x1-14,y1-20,x1-12,y1+6),(x1-11,y1+44,x2-14,y2-25,x2-13,y2+6),
      (x2-7,y2+8,x2-3,y2+2,x2-2,y2-11),(x2-3,y2-63,x1-1,y1+29,x1-3,y1-1),(x1-4,y1-43,x0-1,y0+38,x0-9,y0-7)),'#42576d' if side=='right' else '#354b5e')
    stroke(im,C((x0+18,y0-3),(x0+22,y0+55,x1+19,y1-30,x1+18,y1+6),(x1+19,y1+42,x2+15,y2-25,x2+15,y2+2)),'#7b8e99' if side=='right' else '#536d7d',.85)
    # Fewer broad horizontal bands; localized fold direction and taper.
    stroke(im,C((x1-21,y1-11),(x1-6,y1-5,x1+7,y1-5,x1+19,y1-8)),'#657b8c',1.05)
    stroke(im,C((x1-14,y1+6),(x1-2,y1+12,x1+10,y1+10,x1+18,y1+6)),'#546d82',.8)
    stroke(im,C((x2-15,y2-14),(x2-5,y2-9,x2+9,y2-8,x2+16,y2-13)),'#627788',.8)
    shape(im,[(x0-18,y0+30),(x0+9,y0+32),(x0+8,y0+66),(x0-18,y0+62)],'#354b61',INK,.9)
    stroke(im,[(x0-16,y0+35),(x0+9,y0+37)],'#788c96',.7)
    return im

def refine(folder):
    out=Path(folder);source=out/'portal-profile-scene.json'
    if not source.is_file():raise ValueError('generate base portal first')
    entries=[('head-turn',turn_head),('torso-turn',turn_torso),('brows-turn',turn_brows),('mouth-turn',turn_mouth)]
    for n in ('neutral','look-right','half','closed'):entries.append(('eyes-turn-'+n,lambda n=n:turn_eyes(n)))
    for side in ('left','right'):
        entries.append((side+'-trouser-stride',lambda side=side:refined_trouser(side)))
        for state in ('flat','heel','toe','swing'):entries.append((side+'-boot-'+state,lambda side=side,state=state:articulated_boot(side,state)))
    for n,fn in entries:I.save(fn(),out/(n+'.png'))
    doc=json.loads(source.read_text())
    for row in doc['layers']:
        for side in ('left','right'):
            if row['id']==side+'-trouser-art':row['asset']=side+'-trouser-stride.png'
            if row['id']==side+'-boot-art':row['asset']=side+'-boot-flat.png'
    refined=out/'portal-refined-scene.json';refined.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(refined);checks={}
    for side in ('left','right'):
        # Recheck actual changed artwork against original mesh and same joint
        # anchors; sample known safe ranges from the source specification.
        mesh=s.ids[side+'-trouser-art']['mesh'];spec=base.leg_spec(side)
        anchors=[]
        for a in spec['anchors']:anchors.append({**a,'vertex':a['section']*spec['columns']+a['column']})
        checks[side]=_verify(s,side+'-trouser-art',anchors,spec['test_poses'])
    (out/'refined-mesh-report.json').write_text(json.dumps(checks,indent=2)+'\n')
    s.frame(0).save(out/'refined-profile-preview.png')
    turn=copy.deepcopy(doc);bank={'torso-art':'torso-turn.png','head-art':'head-turn.png',
      'eyes-art':'eyes-turn-look-right.png','brows-art':'brows-turn.png','mouth-art':'mouth-turn.png'}
    for row in turn['layers']:
        if row['id'] in bank:row['asset']=bank[row['id']]
        if row['id']=='door-left':row['transform']={'x':-176}
        if row['id']=='door-right':row['transform']={'x':176}
        if row['id']=='portal-reveal':row['transform']['opacity']=.75
        if row['id']=='left-boot-art':row['asset']='left-boot-heel.png'
        if row['id']=='right-boot-art':row['asset']='right-boot-toe.png'
    f=out/'portal-turn-scene.json';f.write_text(json.dumps(turn,indent=2)+'\n');Scene(f).frame(0).save(out/'turn-preview.png')
    contract=json.loads((out/'portal-model-sheet.json').read_text());contract['pose_states']['mid']=bank
    boot_states={}
    for side in ('left','right'):
        ankle=I.point(PIVOTS[side+'-foot']);state_rows={}
        for state,anchor in [('flat',base.SOLES[side]),('heel',HEEL[side]),('toe',TOE[side]),('swing',None)]:
            asset=f'{side}-boot-{state}.png';im=Image.open(out/asset)
            if im.getpixel(tuple(round(x) for x in ankle))[3]<128:raise ValueError('boot loses ankle attachment')
            value={'asset':asset,'ankle':ankle,'contact':anchor}
            if anchor is not None:
                value['contact_alpha']=im.getpixel(tuple(round(x) for x in anchor))[3]
                if value['contact_alpha']<128:raise ValueError(f'boot loses declared {state} contact {side}')
            state_rows[state]=value
        boot_states[side]=state_rows
    contract['boot_states']=boot_states;contract['heel']=HEEL;contract['toe']=TOE
    (out/'portal-refined-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    return refined

def make(folder):
    base.make(folder);return refine(folder)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-base',action='store_true');a=p.parse_args()
    print(refine(a.folder) if a.existing_base else make(a.folder))
