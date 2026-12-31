"""Original four-pose courier registered artist correction demo."""
from __future__ import annotations
import argparse,hashlib,json,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops
from anime_engine.core import Scene
from anime_engine.registered_ora import _snapshot,_read,_read_ora,_write_ora
from anime_engine.project_history import _canonical
from anime_engine.project_bundle import _target,_rename_noreplace
from anime_engine.registered_pose_batch import export,revise,_canonicalize_generated_ora
from examples.courier_identity_reink import mapping
from examples.registration_portrait_demo import curve as C

POSES=('upright','anticipate','bend','inspect')
STUDS={'upright':(343,689),'anticipate':(350,692),'bend':(359,697),'inspect':(365,699)}

def _hash(raw):return hashlib.sha256(raw).hexdigest()
def prepare(source_folder,target):
    root=Path(source_folder).absolute()
    if root.is_symlink() or not root.is_dir():raise ValueError('choose direct original courier fixture folder')
    root=root.resolve(strict=True);target=_target(target,folder=True)
    allbytes={};rows=[]
    for pose in POSES:
        name=f'courier-identity-{pose}-scene.json';p,doc,size,blobs=_snapshot(root/name)
        if p.parent!=root or size!=(1080,1920):raise ValueError('choose original native corrected wide courier fixture')
        by={r['id']:r for r in doc['layers']}
        if by['head-art']['asset']!=f'head-{pose}.png' or by['face-art']['asset']!=f'face-{pose}.png' or by['head']['pivot']!=[420,680]:
            raise ValueError('original courier pose registration differs')
        for k,v in blobs.items():
            if k in allbytes and allbytes[k]!=v:raise ValueError('inconsistent shared original asset')
            allbytes[k]=v
        rows.append({'id':pose,'scene':name,'frame':0,'layers':['head-art','face-art','hand-art'],
           'pins':[{'id':'neck','layer':'head-art','point':[420,680]},
                   {'id':'stud','layer':'head-art','point':list(mapping(STUDS[pose]))},
                   {'id':'wrist','layer':'hand-art','point':[650,1090]}]})
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-batch-input-') as td:
        stage=Path(td)/'input';stage.mkdir()
        for name,raw in allbytes.items():
            p=stage/name;p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(raw)
        (stage/'poses.json').write_bytes(_canonical({'version':1,'poses':rows}))
        if any(_read(root,n)!=b for n,b in allbytes.items()):raise ValueError('original source changed')
        _rename_noreplace(stage,target)
    return target/'poses.json'

def edit(handoff,target):
    """Demonstrate explicit local artist paint only; never alter handoff."""
    handoff=Path(handoff).resolve(strict=True);target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-batch-edits-') as td:
        out=Path(td)/'edits';out.mkdir();rows=[]
        for pose in POSES:
            src=handoff/'poses'/pose/'handoff'
            raw=(src/'registration.json').read_bytes();record=json.loads(raw)
            art=_read_ora(src/'artwork.ora',(1080,1920),record['drawings'])
            head=next(r for r in record['drawings'] if r['layer']=='head-art')
            im=art[head['name']];alpha=im.getchannel('A');paint=Image.new('RGBA',im.size)
            # Explicit coherent local warm hair rim accent, applied to each
            # independently inked pose drawing without changing alpha.
            coords=[tuple(round(v) for v in mapping(q)) for q in C((519,219),(565,217,621,234,656,253))]
            ImageDraw.Draw(paint).line(coords,fill=(188,170,130,200),width=1)
            paint.putalpha(ImageChops.multiply(paint.getchannel('A'),alpha));im.alpha_composite(paint);im.putalpha(alpha)
            name=pose+'.ora';_write_ora(out/name,(1080,1920),[(r,art[r['name']]) for r in record['drawings']]);_canonicalize_generated_ora(out/name)
            rows.append({'pose':pose,'ora':name})
        (out/'edits.json').write_bytes(_canonical({'version':1,'edits':rows}))
        _rename_noreplace(out,target)
    return target/'edits.json'

def demo(source_folder,target):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-batch-demo-') as td:
        root=Path(td)/'demo';root.mkdir()
        spec=prepare(source_folder,root/'input')
        batch=export(spec,root/'handoff')
        edits=edit(root/'handoff',root/'edits')
        result=revise(spec,root/'handoff',edits,root/'revision')
        # Compare actual evaluated full scenes, not ORA merged thumbnails.
        sheet=Image.new('RGB',(len(POSES)*340,2*550),'#203442');dr=ImageDraw.Draw(sheet)
        stats={}
        for i,pose in enumerate(POSES):
            name=f'courier-identity-{pose}-scene.json'
            a=Scene(root/'input'/name).frame(0).convert('RGB')
            b=Scene(root/'revision'/'poses'/pose/'scene'/name).frame(0).convert('RGB')
            diff=ImageChops.difference(a,b);bbox=diff.getbbox()
            if not bbox:raise ValueError('artist paint did not affect actual frame')
            vals=diff.crop(bbox).get_flattened_data() if hasattr(diff,'get_flattened_data') else diff.crop(bbox).getdata()
            count=sum(1 for v in vals if any(v))
            stats[pose]={'changed_pixels':count,'bounds':list(bbox)}
            for j,(lab,im) in enumerate([('before',a),('registered revision',b)]):
                c=im.crop((330,420,510,710)).resize((320,515),Image.Resampling.NEAREST)
                sheet.paste(c,(i*340+10,j*550+30));dr.text((i*340+10,j*550+9),f'{pose}: {lab}',fill='white')
        sheet.save(root/'actual-artist-review.png')
        report={'batch_record_sha256':batch['record_sha256'],'revision_record_sha256':result['record_sha256'],
            'changed_visible_pixels':stats,'review_sha256':_hash((root/'actual-artist-review.png').read_bytes())}
        (root/'demo-report.json').write_bytes(_canonical(report))
        _rename_noreplace(root,target)
    return target/'demo-report.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_folder');p.add_argument('target')
    a=p.parse_args();print(demo(a.source_folder,a.target))
