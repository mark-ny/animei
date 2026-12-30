"""Original intermediate turn drawings and registered, directional lantern relight."""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter
from anime_engine.core import Scene
from examples import three_quarter_explorer_demo as base

I=base.I;C=base.C;shape=base.shape;stroke=base.stroke;oval=base.oval;gradient=base.gradient
INK=base.INK;GOLD=base.GOLD;RIM=base.RIM

def intermediate_head():
    im=I.canvas()
    # Independent authored intermediate, not pixel morph or averaged points:
    # crown inclines toward door, nose bridge projects more, cheek narrows;
    # bob's neck attachment and gold identity marks stay registered.
    hair=C((109,491),(64,439,57,334,69,239),(78,153,135,93,218,91),
       (285,86,333,126,352,186),(379,247,354,309,358,382),(361,433,347,480,374,521),
       (339,546,296,549,271,523),(226,541,194,545,150,525),(127,533,103,527,109,491))
    face=C((165,210),(190,186,236,184,274,199),(303,211,323,237,325,270),
       (327,289,329,301,343,315),(355,327,352,336,339,342),(335,349,337,356,335,364),
       (329,371,332,378,324,385),(311,407,287,430,262,439),(234,449,206,439,181,415),
       (157,392,144,365,143,335),(138,298,142,241,165,210))
    fringe=C((78,253),(80,163,137,101,217,101),(284,96,331,136,347,186),
       (357,215,349,243,332,265),(324,238,305,219,280,211),(254,231,232,228,205,219),
       (175,244,148,253,130,277),(127,292,119,315,104,324),(93,298,83,272,78,253))
    gradient(im,hair,('#26364e','#1b253b'));stroke(im,hair,INK,2.3)
    shape(im,C((82,278),(83,372,102,451,142,497),(166,522,187,529,211,522),
       (172,469,163,412,155,355),(149,293,126,264,110,272),(96,270,88,273,82,278)),'#30435d')
    stroke(im,C((89,290),(91,361,109,437,145,482),(164,503,177,513,195,518)),'#7291a1',1.4)
    stroke(im,C((97,333),(107,404,126,450,153,480)),'#536a86',.9)
    ear=C((148,301),(125,289,119,309,126,337),(132,358,145,372,158,359),(164,340,159,320,148,301))
    gradient(im,ear,('#b77763','#ebb68b'));stroke(im,ear,INK,1.5)
    stroke(im,C((138,310),(132,323,138,343,150,345)),'#945852',1.2)
    gradient(im,face,('#b98069','#f1b98c'));stroke(im,face,INK,1.8)
    shape(im,C((166,225),(151,257,148,294,155,325),(164,363,181,400,215,426),
       (231,437,247,440,262,437),(224,439,193,409,180,370),(165,333,164,269,166,225)),'#c28a72')
    shape(im,C((303,261),(316,279,320,306,337,318),(347,328,346,333,339,337),
       (330,340,323,336,315,331),(308,319,308,301,303,261)),'#e9ad81')
    stroke(im,C((315,286),(316,306,331,320,342,327),(339,334,334,335,330,334)),'#996659',1.3)
    stroke(im,C((324,326),(326,330,333,331,337,329)),RIM,1)
    shape(im,C((181,337),(204,334,226,339,236,351),(220,364,192,362,178,353),(177,347,178,342,181,337)),'#cc947b')
    for x,y,r in [(190,348,1),(199,344,1.3),(209,345,1),(218,348,.8),(306,342,.9)]:oval(im,(x-r,y-r,x+r,y+r),'#a16e61')
    stroke(im,C((330,361),(322,386,298,414,266,432)),RIM,1.3)
    gradient(im,fringe,('#25334b','#3a4b66'));stroke(im,fringe,INK,2.5)
    shape(im,C((85,241),(94,175,145,123,213,109),(174,136,143,164,126,199),(107,216,94,235,85,256)),'#496681')
    shape(im,C((222,104),(281,107,323,143,340,182),(308,153,269,138,241,134),(229,124,224,114,222,104)),'#536980')
    for pts,col,w in [
       (((92,227),(116,160,164,129,213,116)),'#91b2bd',1.4),
       (((104,229),(133,174,174,146,203,133)),'#64849d',.9),
       (((228,110),(275,111,322,151,338,179)),'#c3b49a',1.25),
       (((235,121),(274,131,308,155,332,181)),'#8398a9',.8),
       (((301,181),(326,202,331,221,330,240)),'#879aa7',.8),
       (((110,280),(107,318,124,357,138,372)),'#627f97',.8)]:
        stroke(im,C(pts[0],tuple(v for pt in pts[1:] for v in pt)),col,w)
    stroke(im,[(307,185),(325,206)],GOLD,3.2);stroke(im,[(303,194),(321,215)],'#ffe2a4',1.9)
    oval(im,(139,346,158,373),None,'#a97d49',3);stroke(im,C((147,346),(159,348,161,368,149,373)),GOLD,2)
    oval(im,(145,346,149,351),'#fff0bf')
    return im

def intermediate_eyes(kind):
    im=I.canvas()
    # Near lid opens toward the revealed shape, far eyelid gains width as head
    # inclines. Distinct hand-authored eye sockets, not translated PNGs.
    for x0,y0,x1,y1 in [(177,275,245,310),(275,279,313,307)]:
        w=x1-x0;h=y1-y0;mid=(y0+y1)/2
        if kind=='closed':stroke(im,C((x0,mid),(x0+w*.3,mid+8,x0+w*.7,mid+7,x1,mid)),INK,2);continue
        top=y0+4 if kind=='half' else y0-4 if kind=='surprise' else y0
        eye=C((x0,mid),(x0+w*.18,top,x0+w*.66,top-1,x1,mid),(x0+w*.77,y1,x0+w*.25,y1,x0,mid))
        shape(im,eye,'#f2e3cf',INK,1.4)
        cx=x0+w*(.65 if kind in ('look-right','surprise','half') else .52);cy=mid+1.5;rx=w*.18;ry=h*.32
        oval(im,(cx-rx,cy-ry,cx+rx,cy+ry),'#397985','#254453',.9)
        oval(im,(cx-rx*.55,cy-ry*.67,cx+rx*.59,cy+ry*.67),'#1c3546')
        for n in range(10):
            a=.2+math.pi*.75*n/9;stroke(im,[(cx+rx*.66*math.cos(a),cy+ry*.65*math.sin(a)),(cx+rx*.92*math.cos(a),cy+ry*.91*math.sin(a))],'#8dc1b9',.35)
        oval(im,(cx-rx*.61,cy-ry*.69,cx-rx*.15,cy-ry*.25),'#fff4db');oval(im,(cx+rx*.25,cy+ry*.25,cx+rx*.48,cy+ry*.48),'#cde0d0')
        stroke(im,C((x0,mid),(x0+w*.18,top,x0+w*.66,top-1,x1,mid)),INK,2.1)
        stroke(im,[(x0,mid),(x0-3,mid-4)],INK,1.3)
        stroke(im,C((x0+2,mid+1),(x0+w*.24,y1,x0+w*.74,y1,x1-2,mid+1)),'#9c6b60',.65)
        if kind=='half':shape(im,C((x0,mid),(x0+w*.18,top,x0+w*.66,top-1,x1,mid),(x0+w*.68,mid-1,x0+w*.3,mid-1,x0,mid)),base.SKIN)
    return im

def intermediate_brows(kind):
    im=I.canvas();dy=-5 if kind=='raised' else -2 if kind=='curious' else 0
    for p in [C((178,264+dy),(194,250+dy,227,250+dy,244,261+dy)),C((274,269+dy),(285,256+dy,302,258+dy,313,270+dy))]:
        stroke(im,p,'#4b3946',3);stroke(im,p,'#674b4e',.7)
    return im

def intermediate_mouth(kind):
    im=I.canvas()
    if kind=='wonder':
        shape(im,C((282,381),(294,376,307,379,316,383),(311,395,292,397,282,381)),'#704656','#8f5856',1)
        shape(im,[(287,382),(311,383),(306,387),(289,386)],'#f2d8bf')
    else:
        stroke(im,C((282,381),(295,386,307,384,316,379)),'#84505a',1.8)
        stroke(im,C((291,390),(301,391,307,389,311,386)),'#f3bc92',.75)
    return im

def adjusted_hand():
    im=I.canvas()
    # A deliberate thumb roll and shallow finger opening on the same brass
    # pin. The wrist connection remains [385,557.5] and pin [407.5,517.5].
    outline=C((377,551),(376,539,377,521,383,511),(388,501,398,495,406,500),
       (416,504,419,511,414,518),(425,515,428,522,422,529),
       (431,531,430,539,422,543),(414,549,407,546,404,551),
       (397,560,390,565,382,560),(377,558,377,554,377,551))
    gradient(im,outline,('#b67c65','#f4bb8e'));stroke(im,outline,INK,1.8)
    shape(im,C((382,526),(388,519,396,520,403,522),(414,528,410,539,405,544),
      (399,550,390,553,386,551),(382,543,381,535,382,526)),'#c68c6d')
    stroke(im,C((387,511),(396,506,408,508,411,516)),'#f8d1a3',1.1)
    for p in [C((402,518),(408,518,415,520,419,522)),C((403,528),(410,527,417,530,423,532)),C((400,538),(407,541,414,540,420,540))]:
        stroke(im,p,'#945b4f',1.1)
    for x,y in [(411,512),(421,524),(424,534)]:oval(im,(x-1,y-2,x+2,y+2),'#edb895')
    stroke(im,C((380,540),(381,551,387,557,393,557)),RIM,.9)
    return im

def adjusted_sleeve():
    im=I.canvas()
    outline=C((326,545),(349,546,365,573,370,598),(373,622,377,653,382,665),
       (391,659,394,630,391,610),(382,586,373,569,372,553),(371,539,382,530,395,534),
       (409,538,417,550,418,566),(427,609,425,672,404,704),
       (385,728,347,721,331,697),(318,673,307,618,303,590),(302,563,312,547,326,545))
    gradient(im,outline,('#24546a','#6aada9'));stroke(im,outline,INK,2)
    shape(im,C((329,565),(344,586,349,617,354,648),(359,673,365,695,383,696),
       (397,698,411,663,413,632),(407,670,397,703,382,712),(355,718,340,695,331,670),(321,636,317,591,329,565)),'#306d7b')
    stroke(im,C((339,565),(353,601,359,641,366,669),(372,690,385,697,397,681),(407,660,411,614,407,579)),'#a4b5a7',1.5)
    for p,col in [(C((348,659),(358,673,367,675,374,673)),'#456d78'),(C((344,673),(356,688,370,693,380,689)),'#6ea4a6')]:stroke(im,p,col,1.25)
    cuff=C((372,550),(374,538,383,533,395,535),(407,537,416,547,418,559),(409,570,390,575,378,570),(376,562,373,556,372,550))
    gradient(im,cuff,('#26485e','#508991'));stroke(im,cuff,INK,1.7);stroke(im,[(380,553),(412,557)],RIM,1.2)
    return im

def soft_ellipses(points):
    # World-motivated amber light patches; separate light-only raster, not
    # painted into the source silhouette. Actual luminance is tunable in Scene.
    im=I.canvas()
    for box,color,blur in points:
        layer=I.canvas();oval(layer,box,color);im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur*I.scale*I.ss)))
    return im

def face_light(pose):
    dy={'down':0,'mid':-5,'up':-11}[pose]
    im=soft_ellipses([
       ((241,305+dy,377,476+dy),(255,163,77,115),31),
       ((290,336+dy,359,454+dy),(255,207,137,114),18),
       ((223,387+dy,329,463+dy),(255,185,103,72),18),
       ((308,428+dy,371,559+dy),(244,163,75,58),20)])
    # Painted thin edge and reflected facial plane. Matte prevents leakage.
    stroke(im,C((331,356+dy),(326,382+dy,300,411+dy,269,435+dy)),(255,227,179,165),1.4)
    stroke(im,C((332,420+dy),(335,465+dy,342,497+dy,365,520+dy)),(255,192,109,103),1.8)
    return im

def cloth_light():
    im=soft_ellipses([((252,510,407,753),(255,174,88,103),42),((283,535,352,660),(255,211,143,108),24),
       ((211,705,366,902),(255,166,92,49),36)])
    stroke(im,C((267,519),(288,528,317,542,333,557)),(255,222,165,140),1.8)
    stroke(im,C((281,626),(302,658,322,685,330,713)),(255,194,113,65),1.4)
    return im

def sleeve_light(adjusted=False):
    im=soft_ellipses([((353,532,436,690),(255,179,94,121),25),
       ((373,545,428,637),(255,211,143,120),17),((345,639,414,727),(255,160,85,73),21)])
    if adjusted:stroke(im,C((394,548),(410,562,416,611,410,643),(406,661,400,675,390,686)),(255,226,175,136),1.3)
    else:stroke(im,C((393,548),(409,562,414,611,407,645),(404,666,396,679,386,687)),(255,226,175,136),1.3)
    return im

def hand_light(adjusted=False):
    im=soft_ellipses([((382,503,435,563),(255,181,94,170),13),
       ((404,516,432,548),(255,222,155,139),9)])
    if adjusted:
        stroke(im,C((409,508),(416,511,420,519,419,522)),(255,237,198,174),1.1)
        stroke(im,C((416,528),(422,530,426,533,423,539)),(255,229,175,156),.85)
    else:
        stroke(im,C((407,509),(414,512,417,519,416,522)),(255,237,198,174),1.1)
        stroke(im,C((413,528),(419,530,422,533,420,538)),(255,229,175,156),.85)
    return im

def engraving():
    im=I.canvas();x,y=423,348
    # Doorway's physical engraved brass/stone plate, dark prior to reveal.
    for r,c,w in [(66,'#17283a',3),(63,'#5b6873',1.1),(56,'#46596a',1.15),(43,'#3f5364',1.1),(29,'#526270',1.2)]:
        oval(im,(x-r,y-r,x+r,y+r),None,c,w)
    for n in range(32):
        a=n*math.pi/16;r0=50 if n%4==0 else 54;r1=57
        stroke(im,[(x+r0*math.cos(a),y+r0*math.sin(a)),(x+r1*math.cos(a),y+r1*math.sin(a))],'#61707b',.8)
    shape(im,[(x,y-41),(x+11,y-10),(x+38,y),(x+10,y+11),(x,y+40),(x-10,y+10),(x-38,y),(x-11,y-10)],'#2e4352','#66717a',1)
    shape(im,[(x,y-30),(x+8,y),(x,y+15),(x-7,y)],'#324654','#67757c',.8)
    oval(im,(x-6,y-6,x+6,y+6),'#4b6570','#253b46',1)
    # Physical plate corners and the surrounding panel join.
    for xx,yy in [(x-73,y-73),(x+73,y-73),(x-73,y+73),(x+73,y+73)]:
        oval(im,(xx-2.6,yy-2.6,xx+2.6,yy+2.6),'#566575','#253849',.55)
    return im

def door_reveal():
    im=soft_ellipses([((335,259,513,444),(255,159,62,50),25),
                       ((366,292,479,404),(255,194,111,61),17)])
    x,y=423,348
    for r,a,w in [(63,105,1.2),(56,175,1.6),(43,145,1.3),(29,152,1.3)]:
        oval(im,(x-r,y-r,x+r,y+r),None,(249,209,139,a),w)
    for n in range(32):
        a=n*math.pi/16;r0=49 if n%4==0 else 54;r1=57
        stroke(im,[(x+r0*math.cos(a),y+r0*math.sin(a)),(x+r1*math.cos(a),y+r1*math.sin(a))],(255,225,159,183),1)
    shape(im,[(x,y-40),(x+10,y-10),(x+38,y),(x+10,y+10),(x,y+40),(x-10,y+10),(x-38,y),(x-10,y-10)],(255,194,91,115),(255,230,173,210),1)
    shape(im,[(x,y-29),(x+8,y),(x,y+15),(x-7,y)],'#ffe5ac','#b9985e',.8)
    oval(im,(x-5,y-5,x+5,y+5),'#fff0b8')
    return im

def build_lit(folder):
    out=Path(folder)
    initial=out/'three-quarter-scene.json'
    if not initial.is_file():raise ValueError('generate original three-quarter source first')
    entries=[('head-mid',intermediate_head),('sleeve-adjusted',adjusted_sleeve),('hand-grip-adjusted',adjusted_hand),
      ('cloth-light',cloth_light),('sleeve-light',sleeve_light),('sleeve-light-adjusted',lambda:sleeve_light(True)),
      ('hand-light',hand_light),('hand-light-adjusted',lambda:hand_light(True)),('door-engraving',engraving),('door-reveal',door_reveal)]
    for p in ('down','mid','up'):entries.append(('face-light-'+p,lambda p=p:face_light(p)))
    for n in ('neutral','look-right','half','closed','surprise'):entries.append(('eyes-mid-'+n,lambda n=n:intermediate_eyes(n)))
    for n in ('neutral','raised','curious'):entries.append(('brows-mid-'+n,lambda n=n:intermediate_brows(n)))
    for n in ('neutral','wonder'):entries.append(('mouth-mid-'+n,lambda n=n:intermediate_mouth(n)))
    for name,fn in entries:I.save(fn(),out/(name+'.png'))
    doc=json.loads(initial.read_text())
    layers=doc['layers']
    lights=[
      ('door-engraving','door-engraving','depth-mid',-18,None,'normal',1),
      ('door-reveal','door-reveal','depth-mid',-17,None,'screen',0),
      ('cloth-light','cloth-light','torso',.5,'torso-art','screen',0),
      ('face-light','face-light-down','head',1.5,'head-art','screen',0),
      ('sleeve-light','sleeve-light','right-upper',5.1,'sleeve-art','screen',0),
      ('hand-light','hand-light','right-hand',7.5,'hand-art','screen',0)]
    for ident,asset,parent,z,matte,blend,op in lights:
        r={'id':ident,'asset':asset+'.png','parent':parent,'z':z,'transform':{'opacity':op}}
        if matte:r['alpha_matte']=matte
        if blend!='normal':r['blend_mode']=blend
        layers.append(r)
    scene=out/'lit-explorer-scene.json';scene.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(scene);s.frame(0).save(out/'lit-dark-preview.png')
    # Independent exact same pose and background test at higher intensity to
    # measure actual RGB relight on skin, hand and cloth, not a camera change.
    bright=copy.deepcopy(doc)
    for r in bright['layers']:
        if r['id'] in ('face-light','cloth-light','sleeve-light','hand-light'):r['transform']['opacity']=.85
        if r['id']=='door-reveal':r['transform']['opacity']=1
        if r['id']=='lantern-glow':r['transform']['opacity']=.85
    f=out/'lit-bright-scene.json';f.write_text(json.dumps(bright,indent=2)+'\n');Scene(f).frame(0).save(out/'lit-bright-preview.png')
    # Intentional light cue: warm face/cloth/hand illumination precedes the
    # delayed engraved doorway response. Independent of character movement.
    motion=copy.deepcopy(doc)
    for r in motion['layers']:
        if r['id'] in ('face-light','cloth-light','sleeve-light','hand-light'):
            r['keyframes']=[{'t':0,'opacity':0},{'t':.6,'opacity':.08},{'t':1.8,'opacity':.85,'ease':'smooth'},{'t':4.9,'opacity':.75,'ease':'smooth'}]
        if r['id']=='lantern-glow':
            r['keyframes']=[{'t':0,'opacity':.15},{'t':.6,'opacity':.18},{'t':1.8,'opacity':.85,'ease':'smooth'}]
        if r['id']=='door-reveal':
            r['keyframes']=[{'t':0,'opacity':0},{'t':1.6,'opacity':0},{'t':2.7,'opacity':1,'ease':'smooth'}]
    f=out/'lit-progress-scene.json';f.write_text(json.dumps(motion,indent=2)+'\n');motion_scene=Scene(f)
    for index in (0,24,48,72):motion_scene.frame(index).save(out/f'lit-progress-{index:03d}.png')

    # Third original head/gesture bank; all static state assets remain fully
    # registered and will be selected atomically by acting over time.
    mid=copy.deepcopy(bright)
    swap={'head-art':'head-mid','eyes-art':'eyes-mid-look-right','brows-art':'brows-mid-curious','mouth-art':'mouth-mid-neutral',
          'face-light':'face-light-mid','hand-art':'hand-grip-adjusted','sleeve-art':'sleeve-adjusted',
          'hand-light':'hand-light-adjusted','sleeve-light':'sleeve-light-adjusted'}
    for r in mid['layers']:
        if r['id'] in swap:r['asset']=swap[r['id']]+'.png'
    f=out/'lit-mid-scene.json';f.write_text(json.dumps(mid,indent=2)+'\n');Scene(f).frame(0).save(out/'lit-mid-preview.png')
    contract=json.loads((out/'model-sheet.json').read_text())
    contract['pose_variants']['mid']={'head':'head-mid.png','eyes':'eyes-mid-look-right.png','brows':'brows-mid-curious.png','mouth':'mouth-mid-neutral.png'}
    contract['face_light']={p:'face-light-'+p+'.png' for p in ('down','mid','up')}
    contract['gesture_variants']={'base':{'hand':'hand-grip.png','sleeve':'sleeve-art.png','light_hand':'hand-light.png','light_sleeve':'sleeve-light.png'},
       'adjusted':{'hand':'hand-grip-adjusted.png','sleeve':'sleeve-adjusted.png','light_hand':'hand-light-adjusted.png','light_sleeve':'sleeve-light-adjusted.png'}}
    contract['door']={'center':[846,696],'engraving_layer':'door-engraving','reveal_layer':'door-reveal','reveal_opacity':[0,1]}
    pin=tuple(round(x) for x in contract['grip']);wrist=tuple(round(x) for x in contract['controls']['right-hand'])
    for name in ('hand-grip-adjusted','sleeve-adjusted'):
        with Image.open(out/(name+'.png')) as im:
            if im.getpixel(wrist)[3]<128:raise ValueError('adjusted pose loses wrist')
            if name.startswith('hand') and im.getpixel(pin)[3]<128:raise ValueError('adjusted grip loses prop pin')
    (out/'lit-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    return scene

def make(folder):
    base.make(folder);return build_lit(folder)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-base',action='store_true')
    a=p.parse_args();print(build_lit(a.folder) if a.existing_base else make(a.folder))
