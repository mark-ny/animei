"""Native vector-path identity correction for the original wide courier.

Re-ink the established portrait anatomy directly at wide-shot coordinates.
Only the explicit head/face bank and derived previews change. The old body,
rig, prop, hands, poses, mesh, sleeve and contact metadata remain untouched.
Normalized raster comparisons below are diagnostics, never source artwork.
"""
from __future__ import annotations
import argparse,copy,hashlib,io,json,math,tempfile
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from anime_engine.core import Scene
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _target,_rename_noreplace
from anime_engine.registered_ora import _snapshot,_read,_json
from examples import courier_dialogue_portrait as portrait
from examples import courier_turn_portrait as turn
from examples import courier_pickup_demo as original
from examples import courier_refinement_demo as refined
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing

W,H=1080,1920
SCALE=.315;OFFSET=(249.9,380.75)
PIVOT=(420,680)
# Independent source orientation banks from the published portrait anatomy,
# not a single resized picture. The final inspect matches the attentive angle.
BANK={
 'upright':('front','side','neutral'),
 'anticipate':('turn-2','open','neutral'),
 'bend':('turn-1','half','neutral'),
 'inspect':('attentive','down','concern'),
}
LANDMARKS={
 'hair-highlight':(514,219),'stud':(365,699),'nose-rim':(738,716),
 'chin':(548,915),'jaw-stubble':(581,885),
}
FACE_REVISIONS={f'head-{p}.png' for p in BANK}|{f'face-{p}.png' for p in BANK}|{'face-bend-blink.png','face-inspect-blink.png'}
PREVIEWS={'courier-refined-preview.png','courier-refined-inspect-preview.png'}
EXTRA=('courier-model-sheet.json','courier-refined-model-sheet.json','courier-refinement-report.json',
       'courier-refined-inspect-scene.json','courier-refined-preview.png','courier-refined-inspect-preview.png')
def mapping(p):return (p[0]*SCALE+OFFSET[0],p[1]*SCALE+OFFSET[1])
def _hash(b):return hashlib.sha256(b).hexdigest()
def _write(p,obj):p.write_text(json.dumps(obj,indent=2)+'\n')
def _drawing(ss,wide=True):
    d=Drawing(ss=ss)
    if wide:d.ink=NativeInk(W,H,SCALE,OFFSET,supersample=ss)
    return d

def _with_ink(d,fn):
    a,b=portrait.D,turn.D;portrait.D=turn.D=d
    try:return fn()
    finally:portrait.D,turn.D=a,b

def _module(angle):return turn if angle in turn.POSES else portrait

def _back_for(angle):
    if angle=='turn-1':
        return C((350,432),(326,516,338,653,363,745),(386,815,424,862,474,880),
             (453,833,438,792,424,742),(398,629,385,503,350,432))
    if angle=='turn-2':
        return C((347,436),(323,520,332,646,360,741),(382,813,420,862,472,880),
             (451,834,435,793,420,739),(395,623,381,500,347,436))
    return C((353,435),(329,516,341,656,366,748),(388,821,425,866,477,882),
             (457,836,439,791,426,742),(400,629,389,503,353,435))

def _skin_for(angle):
    return turn.geometry(angle)['skin'] if angle in turn.POSES else portrait.head_geometry(angle)[0]

def _wide_neck(d):
    """A small separately re-inked neck overlap aligned to the old scarf.

    The portrait's lower neck is narrower than the existing wide torso
    neckline. Retaining its bottom outline creates a false double-neck
    seam. This artist-authored overlap is beneath the unchanged face and
    uses a soft lower alpha fade only where it joins the torso skin.
    """
    n=d.canvas()
    contour=C((388,646),(394,658,395,674,387,691),(406,702,434,703,453,692),
        (444,675,445,658,452,647),(433,641,407,642,388,646))
    d.grad(n,contour,('#a26b59','#dba27a'),'x')
    d.shape(n,C((392,649),(410,664,436,665,450,649),(444,667,447,678,452,687),
        (429,693,407,690,390,681),(393,670,393,660,392,649)),'#a66f5c')
    # Preserve a solid shared pivot, avoid a dark outlined lower patch.
    ss=d.ink.ss;fade=Image.new('L',n.size,255);fd=ImageDraw.Draw(fade)
    for y in range(689*ss,704*ss):
        fd.line((0,y,fade.width,y),fill=max(0,round(255*(704*ss-y)/(15*ss))))
    fd.rectangle((0,704*ss,fade.width,fade.height),fill=0)
    n.putalpha(ImageChops.multiply(n.getchannel('A'),fade))
    return n

def head(pose,ss=2):
    if pose not in BANK:raise ValueError('choose an established wide pose')
    angle,_,_=BANK[pose];d=_drawing(ss)
    full=_with_ink(d,lambda:_module(angle).head(angle))
    # Isolate only the lower neck behind the actual native jaw/back hair.
    # Above that region the original portrait paths are preserved exactly.
    # No raster resize and no generated approximation of the head.
    matte=d.canvas();d.shape(matte,_skin_for(angle),'white','white',5.5)
    d.shape(matte,_back_for(angle),'white','white',5)
    ImageDraw.Draw(matte).rectangle((0,0,matte.width,round(650*ss)),fill='white')
    full.putalpha(ImageChops.multiply(full.getchannel('A'),matte.getchannel('A')))
    n=Drawing(ss=ss);support=_wide_neck(n);support.alpha_composite(full)
    result=n.ink.finish(support)
    if result.getpixel(PIVOT)[3]<128:raise ValueError('wide head lost registered neck pivot')
    return result

def _face_layers(angle,eye,brow):
    mod=_module(angle)
    if mod is turn:return [turn.eyes(angle,eye),turn.brows(angle,brow),turn.mouth(angle)]
    return [portrait.eyes(angle,eye),portrait.brows(angle,brow),portrait.mouth(angle,'X')]

def face(pose,blink=False,ss=2):
    if pose not in BANK:raise ValueError('choose an established wide pose')
    angle,eye,brow=BANK[pose]
    if blink:eye='closed'
    d=_drawing(ss)
    def draw():
        f=d.canvas()
        for im in _face_layers(angle,eye,brow):f.alpha_composite(im)
        return d.ink.finish(f)
    return _with_ink(d,draw)

def _reference(ss=2):
    d=_drawing(ss,wide=False)
    def draw():
        head=portrait.head('attentive');face=d.canvas()
        for im in _face_layers('attentive','down','concern'):face.alpha_composite(im)
        body=portrait.stage();body.alpha_composite(portrait.torso());body.alpha_composite(head);body.alpha_composite(face)
        return d.ink.finish(head),d.ink.finish(face),d.ink.finish(body)
    return _with_ink(d,draw)

def _mask(a):
    return a.point(lambda v:255 if v>=128 else 0)
def _iou(a,b):
    a,b=_mask(a),_mask(b)
    intersect=ImageChops.multiply(a,b).histogram()[255]
    union=ImageChops.lighter(a,b).histogram()[255]
    return intersect/max(1,union)

def _load(source):
    p,doc,size,blobs=_snapshot(source)
    if p.name!='courier-refined-scene.json' or size!=(W,H):
        raise ValueError('choose the established native refined courier scene')
    model=_json(_read(p.parent,'courier-model-sheet.json',2*1024*1024))
    expected={pose:{'torso-art':f'torso-{pose}.png','head-art':f'head-{pose}.png','face-art':f'face-{pose}.png'} for pose in BANK}
    if (model['pivots']!=original.PIVOTS or model['pose_states']!=expected or
        model['blink_variants']!={'bend':'face-bend-blink.png','inspect':'face-inspect-blink.png'} or
        tuple(model['grip_bind'])!=original.HAND_GRIP or tuple(model['prop_grip'])!=original.PROP_GRIP):
        raise ValueError('source courier pose/rig registration differs')
    rows={l['id']:l for l in doc['layers']}
    if rows['head']['pivot']!=list(PIVOT) or rows['head-art']['parent']!='head' or rows['face-art']['parent']!='head':
        raise ValueError('source head/face rig differs')
    if not all(n in rows for n in (refined.NORMAL,refined.BENT,refined.BEND_ART)):
        raise ValueError('source refined sleeve art is missing')
    names=set(EXTRA)|{n for bank in expected.values() for n in bank.values()}|set(model['blink_variants'].values())|set(model['hand_states'].values())
    for name in sorted(names):
        if name not in blobs:blobs[name]=_read(p.parent,name,4*1024*1024)
    if _json(blobs['courier-refined-model-sheet.json'])!=model:
        raise ValueError('source model aliases differ')
    return p,doc,model,blobs

def make(source,folder,ss=2):
    target=_target(folder,folder=True)
    p,doc,model,blobs=_load(source)
    before={n:_hash(raw) for n,raw in sorted(blobs.items())}
    replacements={}
    heads={}
    for pose in BANK:
        heads[pose]=head(pose,ss);replacements[f'head-{pose}.png']=heads[pose]
        replacements[f'face-{pose}.png']=face(pose,False,ss)
    for pose in ('bend','inspect'):
        replacements[f'face-{pose}-blink.png']=face(pose,True,ss)
    if set(replacements)!=FACE_REVISIONS:raise ValueError('unexpected correction scope')
    checks=[]
    for pose in BANK:
        h=heads[pose]
        for n in [f'face-{pose}.png']+([f'face-{pose}-blink.png'] if pose in ('bend','inspect') else []):
            f=replacements[n]
            outside=ImageChops.multiply(f.getchannel('A'),ImageChops.invert(h.getchannel('A'))).getextrema()[1]
            if outside>8:raise ValueError(f'{n} face outside authored head by alpha={outside}')
            checks.append({'asset':n,'outside_head_alpha_max':outside})
        # Existing source metadata pin must not silently change.
        a=h.getpixel(PIVOT)[3]
        old=next(v for v in model['pin_checks'] if v['asset']==f'head-{pose}')
        if a!=old['alpha']:raise ValueError('registered head source pin changed')
        checks.append({'asset':f'head-{pose}.png','point':list(PIVOT),'alpha':a})
    ref_head,ref_face,ref_body=_reference(ss)
    landmarks=[]
    for key,point in LANDMARKS.items():
        q=mapping(point);a=ref_head.getpixel(point)[3];b=heads['inspect'].getpixel(tuple(round(v) for v in q))[3]
        if min(a,b)<128:raise ValueError(f'visible head landmark {key} not on actual source ink')
        landmarks.append({'id':key,'portrait':list(point),'wide':list(q),'portrait_alpha':a,'wide_alpha':b})
    # Relative geometry derived from explicitly authored path landmarks;
    # the alpha checks above verify actual raster support at each.
    pa=math.dist(LANDMARKS['stud'],LANDMARKS['nose-rim'])
    pb=math.dist(LANDMARKS['hair-highlight'],LANDMARKS['chin'])
    wa=math.dist(mapping(LANDMARKS['stud']),mapping(LANDMARKS['nose-rim']))
    wb=math.dist(mapping(LANDMARKS['hair-highlight']),mapping(LANDMARKS['chin']))
    # Diagnostic mask reprojection only: contrast original full-body head
    # against the matching portrait pose at identical wide coordinates.
    # This is never inserted into the source bank (all art is native paths).
    mapped_ref=ref_head.getchannel('A').transform((W,H),Image.Transform.AFFINE,
        (1/SCALE,0,-OFFSET[0]/SCALE,0,1/SCALE,-OFFSET[1]/SCALE),Image.Resampling.BILINEAR)
    crop=(285,390,560,670)
    with Image.open(io.BytesIO(blobs['head-inspect.png'])) as old:
        before_iou=_iou(old.getchannel('A').crop(crop),mapped_ref.crop(crop))
    after_iou=_iou(heads['inspect'].getchannel('A').crop(crop),mapped_ref.crop(crop))
    if after_iou<=before_iou:raise ValueError('matching native re-ink did not improve normalized contour')
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-identity-') as work:
        out=Path(work)/'fixture';out.mkdir()
        for n,raw in blobs.items():
            f=out/n;f.parent.mkdir(parents=True,exist_ok=True)
            if n in replacements:replacements[n].save(f,format='PNG')
            elif n not in PREVIEWS:f.write_bytes(raw)
        # These two source scene manifests remain byte-exact. Their actual
        # evaluated preview images are regenerated with the revised art.
        path=out/p.name
        s=Scene(path);s.frame(0).save(out/'courier-refined-preview.png')
        inspect=Scene(out/'courier-refined-inspect-scene.json').frame(0)
        inspect.save(out/'courier-refined-inspect-preview.png')
        # Actual engine-evaluated four-pose art and before/after source crops.
        sheet=Image.new('RGB',(4*350,690),'#203442');draw=ImageDraw.Draw(sheet)
        for i,pose in enumerate(BANK):
            d=copy.deepcopy(doc)
            for r in d['layers']:
                if r['id'] in model['pose_states'][pose]:r['asset']=model['pose_states'][pose][r['id']]
                if pose=='inspect' and r['id']=='hand-art':r['asset']='hand-pinch.png'
            f=out/f'courier-identity-{pose}-scene.json';_write(f,d)
            frame=Scene(f).frame(0)
            crop_img=frame.crop((280,390,560,780)).resize((350,488),Image.Resampling.LANCZOS)
            sheet.paste(crop_img,(i*350,40));draw.text((i*350+12,14),pose,fill='white')
        sheet.save(out/'courier-identity-pose-review.png')
        review=Image.new('RGB',(3*350,650),'#203442');dr=ImageDraw.Draw(review)
        with Image.open(io.BytesIO(blobs['courier-refined-inspect-preview.png'])) as im:
            before_frame=im.convert('RGB')
        # Normalize review crop to the same portrait local extent. Diagnostic
        # cropping/resampling is intentionally distinguished from artist art.
        portrait_crop=(285,180,775,1100)
        wide_crop=tuple(round(v) for v in (*mapping(portrait_crop[:2]),*mapping(portrait_crop[2:])))
        for i,(lab,im,box) in enumerate([('prior wide (diagnostic)',before_frame,wide_crop),
             ('new wide native re-ink',inspect.convert('RGB'),wide_crop),
             ('portrait attentive reference',ref_body.convert('RGB'),portrait_crop)]):
            c=im.crop(box).resize((330,605),Image.Resampling.LANCZOS);review.paste(c,(i*350+10,40))
            dr.text((i*350+10,13),lab,fill='white')
        review.save(out/'courier-identity-match-review.png')
        # A less cropped comparison shows actual body/neck silhouette and
        # shared scarf. It does not misrepresent normalized review as art.
        torso=Image.new('RGB',(2*440,610),'#203442');dr=ImageDraw.Draw(torso)
        for i,(lab,im) in enumerate([('prior wide',before_frame),('corrected wide native',inspect.convert('RGB'))]):
            c=im.crop((280,390,560,780)).resize((430,600),Image.Resampling.LANCZOS)
            torso.paste(c,(i*440+5,10));dr.text((i*440+9,2),lab,fill='white')
        torso.save(out/'courier-identity-neck-review.png')
        unchanged={n:v for n,v in before.items() if n not in FACE_REVISIONS|PREVIEWS}
        if any(_hash((out/n).read_bytes())!=v for n,v in unchanged.items()):
            raise ValueError('unrelated prior source altered')
        if any(_read(p.parent,n,4*1024*1024 if n in EXTRA else 32*1024*1024)!=raw for n,raw in blobs.items()):
            raise ValueError('prior source changed during revision')
        report={'version':1,'source_scene':p.name,'affine':{'scale':SCALE,'translate':list(OFFSET)},
           'head_pivot':list(PIVOT),'portrait_pivot':list(portrait.PIVOTS['head']),
           'pose_bank':{p:{'portrait_angle':a,'eye':e,'brow':b,'mouth':'X'} for p,(a,e,b) in BANK.items()},
           'landmarks':landmarks,'head_landmark_geometry':{'portrait_stud_nose_to_hair_chin_ratio':pa/pb,
                 'wide_ratio':wa/wb,'portrait_stud_nose_px':pa,'wide_stud_nose_px':wa,
                 'portrait_hair_chin_px':pb,'wide_hair_chin_px':wb},
           'normalized_contour_diagnostic':{'crop':list(crop),'threshold':128,'original_iou':before_iou,'reink_iou':after_iou,
                 'reference':'diagnostic raster projection only; native source drawn separately'},
           'source_checks':checks,'changed_artwork':{n:{'prior':before[n],'reink':_hash((out/n).read_bytes())} for n in sorted(FACE_REVISIONS)},
           'regenerated_previews':{n:_hash((out/n).read_bytes()) for n in sorted(PREVIEWS)},
           'unchanged_prior_files':unchanged,'prior_source_files':before}
        _write(out/'courier-head-match.json',report)
        _rename_noreplace(out,target)
    return target/'courier-refined-scene.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_scene');p.add_argument('folder')
    p.add_argument('--supersample',type=int,choices=(1,2),default=2);a=p.parse_args()
    print(make(a.source_scene,a.folder,a.supersample))
