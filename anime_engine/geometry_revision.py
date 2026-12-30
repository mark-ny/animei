"""Review and explicitly approve a registered silhouette-changing static art revision.

Unlike alpha-preserving ORA round-trip, this operation admits new silhouette
geometry only after showing changes and checking declared attachment anchors.
Never replaces original files. No mesh topology or motion tracks are changed.
"""
from __future__ import annotations
import argparse,hashlib,json,math,tempfile
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from .core import Scene,fail,number
from .registered_ora import _snapshot,_fingerprint,_file,_png,_json
from .project_history import _canonical,_digest
from .project_bundle import _target,_rename_noreplace
from .mesh_strip import _verify

FORMAT='animei-geometry-revision-1'
MAX_BOUNDS_SHIFT=128
MAX_REPLACEMENT_BYTES=32*1024*1024

def _anchors(path,size,before,after,required):
    doc=_json(_file(path,64*1024))
    if not isinstance(doc,dict) or set(doc)!={'version','anchors'} or doc['version']!=1 or not isinstance(doc['anchors'],list) or not 2<=len(doc['anchors'])<=32:fail('declare 2–32 attachment landmarks')
    out=[];names=set();points=set()
    for r in doc['anchors']:
        if not isinstance(r,dict) or set(r)!={'id','point'} or not isinstance(r['id'],str) or not r['id'] or len(r['id'])>64 or r['id'] in names or not isinstance(r['point'],list) or len(r['point'])!=2:fail('anchor must have unique ID and [x,y]')
        pt=tuple(number(v,'coordinate',0,b-1) for v,b in zip(r['point'],size));px=tuple(round(v) for v in pt)
        if px in points:fail('duplicate anchor coordinate')
        # Require an actual attached solid ink neighborhood, not one isolated pixel.
        for im in (before,after):
            a=im.getchannel('A');x,y=px
            if x<1 or y<1 or x+1>=size[0] or y+1>=size[1] or a.crop((x-1,y-1,x+2,y+2)).getextrema()[0]<128:fail('attachment anchor loses solid 3×3 support: '+r['id'])
        out.append({'id':r['id'],'point':list(pt),'before_alpha':before.getpixel(px)[3],'after_alpha':after.getpixel(px)[3]});names.add(r['id']);points.add(px)
    for name,pt in required:
        if not any(math.dist(row['point'],pt)<=.75 for row in out):fail('include covered rig pivot in approval: '+name)
    return out

def _review(scene_path,layer_id,new_png,anchors):
    p,doc,size,blobs=_snapshot(scene_path);rows={r['id']:r for r in doc['layers']};r=rows.get(layer_id)
    if r is None or 'asset' not in r:fail('select a static drawable layer; variants need an explicit edited cel')
    old=_png(blobs[r['asset']],size);newbytes=_file(new_png,MAX_REPLACEMENT_BYTES);new=_png(newbytes,size)
    ob=old.getbbox(alpha_only=True);nb=new.getbbox(alpha_only=True)
    if ob is None or nb is None:fail('registered artwork cannot be blank')
    if max(abs(a-b) for a,b in zip(ob,nb))>MAX_BOUNDS_SHIFT:fail('silhouette bounds move beyond 128px; re-register artwork')
    required=[]
    controls={r.get('parent')}
    if 'mesh' in r:
        controls.update(k for weights in r['mesh'].get('weights',[]) for k in weights)
    for name in sorted(k for k in controls if k is not None):
        pivot=rows[name].get('pivot',[0,0]);px=tuple(round(v) for v in pivot)
        if 0<=px[0]<size[0] and 0<=px[1]<size[1] and old.getpixel(px)[3]>=128:required.append((name,pivot))
    checks=_anchors(anchors,size,old,new,required)
    oa,na=old.getchannel('A'),new.getchannel('A')
    diff=ImageChops.difference(oa,na);count=sum(diff.histogram()[1:])
    if not count:fail('alpha geometry unchanged; use registered ORA for interior edits')
    # Compare changed geometry, present exact source and replacement fingerprints.
    report={'format':FORMAT,'scene':p.name,'layer':layer_id,'old_asset':r['asset'],
      'source_sha256':_fingerprint(blobs),'replacement_sha256':hashlib.sha256(newbytes).hexdigest(),
      'canvas':list(size),'old_alpha_bounds':list(ob),'new_alpha_bounds':list(nb),
      'changed_alpha_pixels':count,'changed_alpha_bounds':list(diff.getbbox()),'anchors':checks,
      'mesh_preserved':'mesh' in r,'covered_pivots':[name for name,_ in required]}
    report['approval_sha256']=_digest(report)
    return p,doc,blobs,newbytes,report,old,new

def _comparison(old,new,report):
    a,b=report['old_alpha_bounds'],report['new_alpha_bounds']
    x0=max(0,min(a[0],b[0])-16);y0=max(0,min(a[1],b[1])-16)
    x1=min(old.width,max(a[2],b[2])+16);y1=min(old.height,max(a[3],b[3])+16)
    box=(x0,y0,x1,y1);crop=[im.crop(box) for im in (old,new)]
    # Three panels actual artwork, exact alpha difference in red/green, anchor crosshairs.
    w,h=crop[0].size;scale=min(3,480/w,700/h);sw,sh=round(w*scale),round(h*scale)
    out=Image.new('RGB',(3*(sw+14),sh+42),'#182638');d=ImageDraw.Draw(out)
    oa,na=(im.getchannel('A') for im in crop)
    removed=ImageChops.subtract(oa,na);added=ImageChops.subtract(na,oa)
    overlay=Image.new('RGBA',crop[0].size,(255,88,88));overlay.putalpha(removed);o=Image.new('RGBA',overlay.size,(91,225,151));o.putalpha(added);overlay.alpha_composite(o)
    for i,im in enumerate([*crop,overlay]):
        x=i*(sw+14)+7;y=30;large=im.resize((sw,sh),Image.Resampling.LANCZOS)
        out.paste(large,(x,y),large);d.text((x,9),('ORIGINAL','PROPOSED','ALPHA CHANGE')[i],fill='white')
        for anchor in report['anchors']:
            px,py=anchor['point'];xx=x+(px-x0)*scale;yy=y+(py-y0)*scale
            d.line((xx-4,yy,xx+4,yy),fill='#f7d477',width=1);d.line((xx,yy-4,xx,yy+4),fill='#f7d477',width=1)
    return out

def inspect(scene,layer,new_png,anchors,target):
    p,doc,blobs,newbytes,report,old,new=_review(scene,layer,new_png,anchors);target=_target(target,folder=True)
    # Run actual bind mesh check for proposed geometry before presenting approval.
    _check_replacement(p,doc,blobs,newbytes,report,None,target.parent)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.geometry-review-') as td:
        stage=Path(td)/'review';stage.mkdir();(stage/'approval.json').write_bytes(_canonical(report))
        _comparison(old,new,report).save(stage/'geometry-review.png');_rename_noreplace(stage,target)
    return report

def _check_replacement(p,doc,blobs,newbytes,report,target,staging_parent=None):
    name='animei-geometry/replacement.png'
    reserved={'geometry-revision.json',name}
    if any(n in reserved or any(q.startswith(n+'/') or n.startswith(q+'/') for q in reserved) for n in blobs):fail('revision filename collides with source')
    row=next(r for r in doc['layers'] if r['id']==report['layer']);row['asset']=name
    # Staging uses only contained validated dependencies and replacement bytes.
    with tempfile.TemporaryDirectory(dir=target.parent if target else staging_parent,prefix='.geometry-stage-') as td:
        stage=Path(td)/'revision';stage.mkdir()
        for n,data in {**blobs,name:newbytes}.items():
            if n==p.name:continue
            f=stage/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
        (stage/p.name).write_bytes(_canonical(doc))
        s=Scene(stage/p.name)
        mesh_report=_verify(s,report['layer'],[],[]) if report['mesh_preserved'] else None
        if target is not None:
            if _fingerprint(_snapshot(p)[3])!=report['source_sha256']:fail('source changed while staging revision')
            (stage/'geometry-revision.json').write_bytes(_canonical({**report,'replacement':name,'mesh_bind_check':mesh_report}))
            _rename_noreplace(stage,target)

def apply(scene,layer,new_png,anchors,approval_sha256,target):
    p,doc,blobs,newbytes,report,old,new=_review(scene,layer,new_png,anchors)
    if approval_sha256!=report['approval_sha256']:fail('approval digest does not match exact source, art and anchor geometry; review again')
    target=_target(target,folder=True);_check_replacement(p,doc,blobs,newbytes,report,target)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);subs=p.add_subparsers(dest='command',required=True)
    for cmd in ('inspect','apply'):
        a=subs.add_parser(cmd);a.add_argument('scene');a.add_argument('layer');a.add_argument('art');a.add_argument('anchors');a.add_argument('target')
        if cmd=='apply':a.add_argument('--accept',required=True)
    a=p.parse_args()
    try:print(json.dumps(inspect(a.scene,a.layer,a.art,a.anchors,a.target) if a.command=='inspect' else apply(a.scene,a.layer,a.art,a.anchors,a.accept,a.target),indent=2))
    except (OSError,ValueError,TypeError,KeyError) as exc:p.exit(2,f'animei geometry: {exc}\n')
if __name__=='__main__':main()
