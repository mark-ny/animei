"""Editable original face base/cel-shadow/highlight/ink banks and map light reveal."""
from __future__ import annotations
import argparse,copy,json,io,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops
from anime_engine.core import Scene
from anime_engine.registered_ora import export,revise
from examples import refined_dialogue_portrait as previous

I=previous.I;C=previous.C;shape=previous.shape;stroke=previous.stroke;oval=previous.oval;gradient=previous.gradient;tapered=previous.tapered
INK='#293348';GOLD='#dfb879';RIM='#f4d6a4'

def geometry(pose):
    """Explicit stable artist contours shared by independently editable ink/paint layers."""
    front=pose=='front'
    if front:
        outer=C((121,459),(84,420,82,345,91,270),(88,209,118,159,180,148),
          (250,128,324,137,376,174),(425,212,434,271,423,329),(418,385,426,441,438,488),
          (407,514,370,518,331,495),(295,511,246,520,207,502),(171,517,139,509,114,491),(122,479,120,467,121,459))
        face=C((166,244),(181,218,222,204,263,208),(306,202,346,216,366,240),(387,260,392,291,387,326),
          (383,362,368,397,350,425),(329,451,299,469,271,477),(242,473,212,454,190,429),(169,403,155,369,151,334),(145,298,151,266,166,244))
        fringe=C((95,267),(99,201,134,163,187,149),(251,135,318,142,370,176),(411,204,421,247,398,284),
          (386,263,369,252,343,242),(317,249,289,245,266,229),(239,244,214,253,192,247),
          (174,266,166,285,159,306),(145,308,125,287,111,273),(104,270,99,268,95,267))
        ears=[(141,321,163,365),(377,321,397,365)]
    else:
        outer=C((125,458),(89,416,86,347,92,272),(90,210,121,161,180,148),(249,128,321,143,371,180),
          (416,216,429,268,419,327),(416,381,420,441,436,488),(404,515,367,515,332,494),(294,511,246,519,207,503),
          (173,516,141,509,117,493),(124,479,124,467,125,458))
        face=C((171,242),(190,217,228,207,263,211),(299,210,334,224,355,250),(374,271,377,295,376,318),
          (379,331,388,340,397,350),(400,359,390,363,384,367),(380,373,382,380,377,389),
          (372,401,367,413,355,426),(334,452,302,470,275,476),(249,476,222,459,200,437),
          (177,414,163,380,157,344),(151,305,157,266,171,242))
        fringe=C((96,268),(99,202,134,163,187,150),(250,136,317,145,368,180),(408,210,416,250,397,287),
          (386,265,367,253,343,243),(314,252,287,249,263,232),(239,250,215,257,193,250),
          (176,270,166,289,159,309),(145,310,126,288,111,274),(105,270,100,269,96,268))
        ears=[(149,322,169,366),(371,321,389,351)]
    ear_paths=[C((x0+3,y0+3),(x0-5,y0-1,x0-6,y0+18,x0+2,y0+31),(x0+7,y1-3,x1-2,y1,x1,y1-10),(x1+4,y0+18,x1-3,y0+2,x0+3,y0+3)) for x0,y0,x1,y1 in ears]
    return outer,face,fringe,ears,ear_paths

def base_face(pose):
    im=I.canvas();outer,face,fringe,ears,ear_paths=geometry(pose)
    # Base carries opaque artist colors and major silhouette only; lighting,
    # inks and small detail remain separate editable layers.
    gradient(im,outer,('#273b56','#334760'))
    for p in ear_paths:gradient(im,p,('#b6806e','#dba58a'))
    gradient(im,face,('#ca9580','#dda98b'))
    gradient(im,fringe,('#31445e','#3f526b'))
    return im

def region_mask(region):
    m=I.canvas();shape(m,region,'white');return m.getchannel('A')

def visible_masks(pose):
    outer,face,fringe,_,ears=geometry(pose)
    o,f,b=region_mask(outer),region_mask(face),region_mask(fringe)
    ear=Image.new('L',o.size)
    for p in ears:ear=ImageChops.lighter(ear,region_mask(p))
    skin=ImageChops.subtract(f,b)
    visible_ear=ImageChops.subtract(ear,ImageChops.lighter(f,b))
    back=ImageChops.subtract(o,ImageChops.lighter(ImageChops.lighter(f,b),ear))
    hair=ImageChops.lighter(back,b)
    return hair,skin,visible_ear,b,back

def clipped_mask(im,mask):
    im.putalpha(ImageChops.multiply(im.getchannel('A'),mask));return im

def clipped_paint(im,region):
    return clipped_mask(im,region_mask(region))

def face_shadow(pose):
    im=I.canvas();outer,face,fringe,_,_=geometry(pose);front=pose=='front'
    hair_mask,skin_mask,_,fringe_mask,_=visible_masks(pose)
    # Separate opaque/alpha cel planes let artist pick value/silhouette
    # without a transparent-black blur. Draw inside each actual region.
    hair=I.canvas()
    for p,c in [
       (C((105,263),(99,332,111,404,150,450),(174,479,195,494,215,499),
           (182,459,167,408,161,367),(153,316,128,264,105,263)),(24,36,58,170)),
       (C((394,270),(421,330,407,400,414,451),(421,477,429,488,432,491),
           (401,508,368,501,351,478),(377,436,384,385,385,338),(386,299,387,280,394,270)),(21,33,53,158)),
       (C((142,451),(167,479,194,496,213,502),(177,516,149,505,131,489),(140,475,142,464,142,451)),(23,35,57,120))]:
        shape(hair,p,c)
    im.alpha_composite(clipped_mask(hair,hair_mask))
    skin=I.canvas()
    # Deliberate two-tone jaw and temple planes. No gradient halo around nose.
    if front:
        shadow=C((151,260),(162,245,185,239,196,249),(180,275,173,300,176,332),(176,367,192,411,221,443),
          (236,457,254,470,271,477),(240,473,212,454,190,429),(169,403,154,371,151,334),(145,299,148,276,151,260))
        far=C((370,246),(386,265,393,294,386,326),(382,364,368,397,350,425),(329,451,298,469,271,477),
          (308,459,331,438,347,409),(362,378,370,345,370,310),(370,284,368,261,370,246))
        nose=C((264,334),(262,344,256,353,258,359),(261,363,265,363,269,361),(269,355,270,350,269,344),(268,339,266,335,264,334))
    else:
        shadow=C((158,263),(171,245,193,239,205,251),(188,280,181,303,185,337),(187,377,203,414,230,445),
          (244,459,261,471,275,476),(249,476,222,459,200,437),(177,414,163,380,157,344),(151,305,153,281,158,263))
        far=C((358,254),(372,273,378,295,376,318),(379,331,388,340,397,350),(394,359,390,363,384,367),
          (380,373,382,380,377,389),(365,410,348,435,330,450),(310,466,290,474,275,476),
          (304,464,324,442,340,415),(355,389,359,359,356,333),(359,298,356,277,358,254))
        nose=C((369,331),(376,341,385,348,389,353),(387,358,383,359,379,356),(375,351,371,344,369,331))
    shape(skin,shadow,(125,83,86,132));shape(skin,far,(173,105,91,88));shape(skin,nose,(158,102,92,100))
    # One soft-color but sharply bounded shadow under bangs and cheekbone.
    shade=C((168,249),(193,233,220,233,250,239),(280,247,314,245,343,242),
      (355,250,367,260,371,273),(343,258,318,258,287,257),(245,254,207,259,181,271),(175,279,168,266,168,249))
    shape(skin,shade,(138,87,94,78))
    im.alpha_composite(clipped_mask(skin,skin_mask))
    # Fringe itself can carry independent deeper sculpted lock shadows.
    bang=I.canvas();shape(bang,C((111,249),(138,196,169,173,202,159),(181,185,168,212,151,239),(134,252,122,257,111,249)),(30,48,74,86))
    shape(bang,C((233,156),(273,155,319,171,347,194),(319,185,284,180,260,183),(248,173,242,164,233,156)),(28,45,68,74))
    im.alpha_composite(clipped_mask(bang,fringe_mask))
    return im

def face_highlight(pose):
    im=I.canvas();outer,face,fringe,_,_=geometry(pose);front=pose=='front'
    hair_mask,skin_mask,_,fringe_mask,_=visible_masks(pose)
    hair=I.canvas()
    for p,c in [
      (C((107,265),(112,211,150,172,188,155),(167,181,145,206,137,231),(122,249,115,259,107,265)),(121,158,181,105)),
      (C((198,149),(236,142,278,147,308,162),(280,159,244,166,224,179),(211,167,203,158,198,149)),(133,157,173,85)),
      (C((307,157),(354,173,383,202,399,246),(375,224,347,206,322,198),(314,181,311,169,307,157)),(168,173,167,69)),
      (C((117,305),(127,370,147,430,175,460),(185,470,195,477,204,482),(165,462,144,426,132,388),(119,352,115,325,117,305)),(119,163,184,65))]:
        shape(hair,p,c)
    im.alpha_composite(clipped_mask(hair,hair_mask))
    skin=I.canvas()
    # Motivated bounced map light from lower screen-left; coherent flat planes
    # instead of a broad full-screen overlay. Nose highlight is a slim line.
    if front:
        planes=[C((174,346),(178,374,195,407,221,433),(240,452,256,462,271,466),(244,469,212,449,190,421),(174,398,165,373,174,346)),
                C((193,330),(203,325,215,328,222,338),(212,347,198,348,188,342),(187,338,189,334,193,330))]
        nose_line=C((270,326),(269,338,270,347,272,354))
    else:
        planes=[C((183,345),(185,374,202,411,229,436),(244,452,261,464,275,466),(249,470,221,450,201,423),(184,400,174,370,183,345)),
                C((202,330),(212,325,224,329,231,339),(221,348,208,349,197,342),(196,338,198,334,202,330))]
        nose_line=C((369,329),(372,339,383,347,391,352))
    for p in planes:shape(skin,p,(255,206,140,100))
    tapered(skin,nose_line,(255,222,168,191),.85,.25)
    # Small lip/chin and jaw reflection accent.
    tapered(skin,C((245,462),(255,466,265,469,274,469)),(255,222,171,132),.9,.25)
    im.alpha_composite(clipped_mask(skin,skin_mask))
    # Warm key catches selected hair edge from below, not a full-face pulse.
    tapered(im,C((136,436),(151,466,181,489,209,501)),(226,186,125,127),1.15,.3)
    return im

def line_art(pose):
    im=I.canvas();outer,face,fringe,ears,ear_paths=geometry(pose);front=pose=='front'
    # Ink independently painted in its own visible region: face outline
    # hidden behind hair, ear line clipped to the actual visible ear, fringe
    # line remains on the front. No hidden contour shows through another part.
    hair_mask,skin_mask,ear_mask,fringe_mask,back_mask=visible_masks(pose)
    outer_ink=I.canvas();tapered(outer_ink,outer,'#253146',1.65,.95)
    im.alpha_composite(clipped_mask(outer_ink,hair_mask))
    ear_ink=I.canvas()
    for p in ear_paths:tapered(ear_ink,p,'#76545b',.85,.43)
    for x0,y0,x1,y1 in ears:
        tapered(ear_ink,C((x0+6,y0+10),(x0+2,y0+21,x0+7,y0+30,x0+13,y0+34)),'#97685e',.85,.3)
        tapered(ear_ink,C((x0+7,y0+14),(x0+17,y0+14,x0+18,y0+22,x0+12,y0+25)),'#bd8574',.6,.3)
    im.alpha_composite(clipped_mask(ear_ink,ear_mask))
    skin_ink=I.canvas();tapered(skin_ink,face,'#79595c',1.04,.56)
    if front:
        tapered(skin_ink,C((263,327),(261,339,257,350,259,357),(263,362,266,362,270,360)),'#9a6a60',.85,.26)
        tapered(skin_ink,C((273,361),(277,362,280,361,283,359)),'#98645b',.65,.24)
        oval(skin_ink,(266,360,268.6,361.3),'#996b61')
        pts=[(180,364),(193,367),(205,363),(334,363),(345,367),(355,364)]
    else:
        tapered(skin_ink,C((368,320),(371,333,383,345,393,352),(391,358,386,360,381,358)),'#995f55',.95,.35)
        tapered(skin_ink,C((382,357),(385,359,388,358,391,356)),'#986359',.55,.25)
        pts=[(190,364),(201,361),(211,364),(335,359),(345,362)]
    for x,y in pts:oval(skin_ink,(x-.65,y-.65,x+.65,y+.65),'#a37167')
    im.alpha_composite(clipped_mask(skin_ink,skin_mask))
    fringe_ink=I.canvas();tapered(fringe_ink,fringe,'#263348',1.55,.72)
    im.alpha_composite(clipped_mask(fringe_ink,fringe_mask))
    strands=I.canvas()
    for p,col,w0,w1 in [
       (C((106,283),(105,352,129,422,163,461),(183,482,195,493,211,498)),'#6d899f',1.0,.25),
       (C((119,313),(128,370,149,420,177,454)),'#607e97',.72,.25),
       (C((408,267),(424,335,401,399,411,457),(415,478,419,486,426,494)),'#6e838f',.7,.25),
       (C((108,246),(130,195,161,170,195,154)),'#89a3b2',1.15,.25),
       (C((119,239),(145,195,176,177,198,166)),'#668ba3',.75,.2),
       (C((205,149),(236,143,267,146,294,158)),'#93a7b1',.9,.2),
       (C((314,164),(352,182,382,210,396,245)),'#a9a99c',.85,.25),
       (C((325,178),(356,195,381,223,390,248)),'#6e8da1',.7,.2)]:
        tapered(strands,p,col,w0,w1)
    im.alpha_composite(clipped_mask(strands,hair_mask))
    hp=(362,215) if front else (356,214)
    stroke(im,[hp,(hp[0]+19,hp[1]+23)],'#90704c',2.7);stroke(im,[hp,(hp[0]+18,hp[1]+22)],GOLD,1.7)
    stroke(im,[(hp[0]-5,hp[1]+7),(hp[0]+14,hp[1]+30)],'#e9cb94',1.4)
    ex,ey=(151,347) if front else (160,347)
    oval(im,(ex-6,ey,ex+8,ey+24),None,'#a27e52',2.3)
    tapered(im,C((ex,ey),(ex+10,ey+3,ex+9,ey+21,ex+1,ey+24)),RIM,1.2,.4)
    return im

def map_mark_light():
    im=I.canvas();x,y=previous.base.TARGET
    # Crisp luminous etched mark and artist-controlled colored halo with
    # concentric alpha circles; no Gaussian-black edge artifact.
    for r,a in [(30,14),(23,22),(16,38),(10,68)]:oval(im,(x-r,y-r,x+r,y+r),(255,211,129,a))
    oval(im,(x-8,y-8,x+8,y+8),None,(255,242,180,225),1.3)
    stroke(im,[(x-11,y),(x+11,y)],(255,236,168,225),1.25);stroke(im,[(x,y-11),(x,y+11)],(255,236,168,225),1.25)
    oval(im,(x-3,y-3,x+3,y+3),'#fff1c2')
    return im

def reflected_cloth():
    im=I.canvas()
    for p,c in [
       (C((160,576),(190,557,222,554,245,574),(231,612,224,654,222,687),(209,720,204,748,204,780),(179,747,166,695,165,644),(160,615,161,591,160,576)),(255,193,123,76)),
       (C((238,666),(261,657,280,672,304,702),(328,742,337,781,350,821),(311,795,286,763,265,732),(249,713,240,691,238,666)),(255,202,136,53))]:
        shape(im,p,c)
    tapered(im,C((176,580),(194,597,212,623,224,649)),(255,224,165,104),.8,.22)
    return im

def reflected_hand():
    im=I.canvas()
    # Broad local key clipped against the active hand variant in runtime.
    oval(im,(382,726,455,792),(255,199,128,93))
    tapered(im,C((401,741),(415,736,430,740,439,748)),(255,227,173,146),.85,.25)
    return im

def _write(out):
    for pose in ('attentive','front'):
        for n,fn in [(f'head-{pose}-base',base_face),(f'head-shadow-{pose}',face_shadow),(f'head-highlight-{pose}',face_highlight),(f'head-line-{pose}',line_art)]:
            I.save(fn(pose),out/(n+'.png'))
    for n,fn in [('map-mark-light',map_mark_light),('cloth-reflected',reflected_cloth),('right-hand-reflected',reflected_hand)]:I.save(fn(),out/(n+'.png'))

def build(folder):
    out=Path(folder);initial=out/'dialogue-portrait-scene.json'
    if not initial.is_file():raise ValueError('generate refined portrait source first')
    _write(out)
    doc=json.loads(initial.read_text())
    for r in doc['layers']:
        if r['id']=='head-art':r['asset']='head-attentive-base.png'
    rows=[('head-shadow','head-shadow-attentive','head',1.1,'head-art',1),
          ('head-highlight','head-highlight-attentive','head',1.2,'head-art',.25),
          ('head-line','head-line-attentive','head',1.3,'head-art',1),
          ('map-mark-light','map-mark-light','map-control',6.2,'map-art',0),
          ('cloth-reflected','cloth-reflected','torso',.5,'torso-art',0),
          ('right-hand-reflected','right-hand-reflected','right-hand',9.5,'hand-art',0)]
    for n,asset,parent,z,matte,opacity in rows:
        doc['layers'].append({'id':n,'asset':asset+'.png','parent':parent,'z':z,'alpha_matte':matte,'transform':{'opacity':opacity}})
    scene=out/'dialogue-layered-scene.json';scene.write_text(json.dumps(doc,indent=2)+'\n');Scene(scene).frame(0).save(out/'layered-attentive-preview.png')
    states=json.loads((out/'dialogue-model-sheet.json').read_text())['pose_states']
    for pose in states:
        states[pose]['head-art']=f'head-{pose}-base.png'
        states[pose].update({'head-shadow':f'head-shadow-{pose}.png','head-highlight':f'head-highlight-{pose}.png','head-line':f'head-line-{pose}.png'})
    front=copy.deepcopy(doc)
    for r in front['layers']:
        if r['id'] in states['front']:r['asset']=states['front'][r['id']]
        if r['id']=='head-shadow':r['transform']['opacity']=.7
        if r['id']=='head-highlight':r['transform']['opacity']=1
        if r['id']=='map-mark-light':r['transform']['opacity']=1
        if r['id'] in ('cloth-reflected','right-hand-reflected'):r['transform']['opacity']=.75
        if r['id']=='map-glow':r['transform']['opacity']=.85
    f=out/'dialogue-layered-front.json';f.write_text(json.dumps(front,indent=2)+'\n');Scene(f).frame(0).save(out/'layered-front-preview.png')
    # Actual registered opacity cue without any face silhouette shift.
    light=copy.deepcopy(doc)
    for r in light['layers']:
        keys={}
        if r['id']=='head-shadow':keys={0:1,1:.95,2.2:.58,4:.8}
        if r['id']=='head-highlight':keys={0:.25,1:.3,2.2:1,4:.6}
        if r['id']=='map-mark-light':keys={0:0,1:0,2.2:1,4:.45}
        if r['id'] in ('cloth-reflected','right-hand-reflected'):keys={0:0,1:0,2.2:.8,4:.3}
        if r['id']=='map-glow':keys={0:.35,1:.35,2.2:.9,4:.5}
        if keys:r['keyframes']=[{'t':t,'opacity':v,'ease':'smooth'} for t,v in keys.items()]
    f=out/'dialogue-layered-light.json';f.write_text(json.dumps(light,indent=2)+'\n');s=Scene(f)
    for n in (0,24,54,96):s.frame(n).save(out/f'layered-light-{n:03d}.png')
    contract=json.loads((out/'dialogue-model-sheet.json').read_text());contract['pose_states']=states
    contract['layered_face']={'head-art':'opaque registered base','head-shadow':'editable localized cel paint','head-highlight':'editable motivated key','head-line':'editable ink; no blur'}
    contract['light_layers']=['head-shadow','head-highlight','map-mark-light','map-glow','cloth-reflected','right-hand-reflected']
    contract['shield_palm']=[826,1502]
    for pose in ('attentive','front'):
        with Image.open(out/f'head-{pose}-base.png') as im:
            if im.getpixel((540,1010))[3]<128:raise ValueError('head silhouette lost neck attachment')
    with Image.open(out/'hand-open.png') as im:
        if im.getpixel(tuple(contract['shield_palm']))[3]<128:raise ValueError('shield palm outside alpha')
    (out/'layered-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    return scene

def edit_ora_layers(source,target):
    # Reproduce a local artist recolor of paint layers only. Preserve exact
    # alpha geometry, leave base/line drawing bytes untouched on import.
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as new:
        import xml.etree.ElementTree as ET
        stack=ET.fromstring(old.read('stack.xml')).find('stack')
        names={n.get('src'):n.get('name','').split('__drawing-')[0] for n in stack}
        for item in old.infolist():
            data=old.read(item);name=names.get(item.filename)
            if name in ('head-shadow','head-highlight'):
                im=Image.open(io.BytesIO(data)).convert('RGBA');r,g,b,a=im.split()
                # Artist-selected palette adjustment: cool down deep hair/skin
                # shadows; warm only the active highlight pigment.
                if name=='head-shadow':r=r.point(lambda v:max(0,v-7));g=g.point(lambda v:min(255,v+2));b=b.point(lambda v:min(255,v+14))
                else:r=r.point(lambda v:min(255,v+7));g=g.point(lambda v:min(255,v+3));b=b.point(lambda v:max(0,v-9))
                im=Image.merge('RGBA',(r,g,b,a));buf=io.BytesIO();im.save(buf,format='PNG');data=buf.getvalue()
            new.writestr(item.filename,data)

def review(folder,target):
    p=Path(folder);out=Path(target);out.mkdir(parents=True,exist_ok=False)
    scene=p/'dialogue-layered-front.json'
    export(scene,['head-art','head-shadow','head-highlight','head-line'],out/'handoff')
    edit_ora_layers(out/'handoff/artwork.ora',out/'artist-edited.ora')
    report=revise(scene,out/'handoff/registration.json',out/'artist-edited.ora',out/'revision')
    Scene(out/'revision'/scene.name).frame(0).save(out/'artist-preview.png')
    return report

def make(folder):
    previous.make(folder);return build(folder)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-refined',action='store_true');p.add_argument('--review-folder')
    a=p.parse_args();print(build(a.folder) if a.existing_refined else make(a.folder))
    if a.review_folder:print(json.dumps(review(a.folder,a.review_folder),indent=2))
