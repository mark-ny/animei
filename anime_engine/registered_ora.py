"""Export named registered scene drawings to editable ORA; import as a new scene revision.

The sidecar is separate from the editor's ORA because editors may discard custom
metadata. This first workflow is intentionally silhouette-preserving: exact alpha
geometry, including mesh boundaries and grip anchors, remains unchanged.
"""
from __future__ import annotations
import argparse,hashlib,io,json,re,stat,tempfile,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageChops
from .core import Scene,fail,MAX_FILE,MAX_TOTAL_PIXELS
from .project_bundle import _open_contained,_fdstamp,_rename_noreplace,_target
from .project_history import _relative,_canonical,_digest,_unique_object
from .ora import LIMIT

FORMAT='animei-registered-ora-1'
MAX_DRAWINGS=32
MAX_SOURCE=256*1024*1024
ID=re.compile(r'[A-Za-z0-9_.-]{1,64}\Z')

def _read(root,name,limit=MAX_FILE):
    _relative(name)
    with _open_contained(root,name) as f:
        stamp=_fdstamp(f)
        if stamp[2]>limit:fail('source dependency too large')
        data=f.read(limit+1)
        if len(data)!=stamp[2] or _fdstamp(f)!=stamp:fail('source dependency changed')
    return data

def _file(path,limit):
    p=Path(path).absolute()
    if p.is_symlink():fail('file may not be symlink')
    return _read(p.parent.resolve(strict=True),p.name,limit)

def _json(data):
    return json.loads(data.decode('utf-8'),object_pairs_hook=_unique_object,
        parse_constant=lambda x:fail('invalid JSON constant'))

def _slots(row):
    if 'asset' in row:yield ('asset',None,row['asset'])
    if 'mouths' in row:
        for k,v in sorted(row['mouths'].items()):yield ('mouths',k,v)
    if 'cels' in row:
        for i,v in enumerate(row['cels']):yield ('cels',i,v['asset'])

def _snapshot(scene_path):
    p=Path(scene_path).absolute()
    if p.is_symlink() or p.suffix.lower()!='.json':fail('source must be a direct scene JSON')
    root=p.parent.resolve(strict=True);p=root/p.name
    doc=_json(_read(root,p.name));names={p.name};art=set()
    for r in doc['layers']:
        art.update(v for _,_,v in _slots(r))
        if 'mouths' in r:names.add(r['cues'])
    names.update(art)
    if 'audio' in doc:names.add(doc['audio'])
    if len(names)>1024 or p.name in art:fail('invalid dependency set')
    blobs={};total=0
    for n in sorted(names):
        b=_read(root,n);total+=len(b)
        if total>MAX_SOURCE:fail('source scene exceeds byte budget')
        blobs[n]=b
    if _json(blobs[p.name])!=doc:fail('scene changed during read')
    s=Scene(p)
    if any(_read(root,n)!=b for n,b in blobs.items()):fail('source changed during validation')
    return p,doc,s.size,blobs

def _fingerprint(blobs):return {n:hashlib.sha256(b).hexdigest() for n,b in sorted(blobs.items())}

def _select(doc,ids):
    selected=[]
    if not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)) or any(not isinstance(i,str) or not ID.fullmatch(i) for i in ids):fail('select distinct printable layer IDs')
    rows={r['id']:r for r in doc['layers']}
    for ident in ids:
        if ident not in rows:fail('unknown drawable layer')
        groups={}
        for kind,key,asset in _slots(rows[ident]):
            groups.setdefault(asset,[]).append([kind,key])
        if not groups:fail('selected layer has no artwork')
        for idx,(asset,slots) in enumerate(groups.items()):
            selected.append({'name':f'{ident}__drawing-{idx+1:03d}', 'layer':ident,'asset':asset,'slots':slots})
    if len(selected)>MAX_DRAWINGS:fail('too many selected drawings')
    # Order primary drawings by the scene's actual base depth for an intelligible ORA composite.
    order={r['id']:(r.get('z',i),i) for i,r in enumerate(doc['layers'])}
    return sorted(selected,key=lambda r:order[r['layer']])

def _png(data,size=None):
    with Image.open(io.BytesIO(data)) as im:
        if im.format!='PNG' or getattr(im,'n_frames',1)!=1 or not (1<=im.width<=3840 and 1<=im.height<=3840) or im.width*im.height>16_777_216:fail('invalid single-frame PNG')
        if size is not None and im.size!=size:fail('selected drawings must be registered full-canvas PNGs')
        return im.convert('RGBA')

def _png_bytes(im):
    f=io.BytesIO();im.save(f,format='PNG');return f.getvalue()

def _bound(size,entries):
    if size[0]*size[1]*len(entries)>min(MAX_TOTAL_PIXELS,32_000_000):fail('selected artwork exceeds pixel budget')

def _write_ora(path,size,drawings):
    root=ET.Element('image',{'w':str(size[0]),'h':str(size[1]),'name':'Animei registered artwork'})
    stack=ET.SubElement(root,'stack')
    merged=Image.new('RGBA',size)
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        z.writestr('mimetype',b'image/openraster')
        for i,(row,im) in enumerate(reversed(drawings)):
            # Only the primary variant per logical layer is visible in the editor.
            primary=row['name'].endswith('__drawing-001')
            src=f'data/drawing-{i:03d}.png'
            ET.SubElement(stack,'layer',{'name':row['name'],'src':src,'x':'0','y':'0','opacity':'1','visibility':'visible' if primary else 'hidden','composite-op':'svg:src-over'})
            z.writestr(src,_png_bytes(im))
        for row,im in drawings:
            if row['name'].endswith('__drawing-001'):merged.alpha_composite(im)
        z.writestr('stack.xml',ET.tostring(root,encoding='utf-8',xml_declaration=True))
        z.writestr('mergedimage.png',_png_bytes(merged))
        merged.thumbnail((256,256),Image.Resampling.LANCZOS)
        z.writestr('Thumbnails/thumbnail.png',_png_bytes(merged))
    if path.stat().st_size>LIMIT:fail('ORA exceeds byte budget')

def export(scene_path,layer_ids,target):
    p,doc,size,blobs=_snapshot(scene_path);entries=_select(doc,layer_ids);_bound(size,entries)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.ora-export-') as td:
        stage=Path(td)/'handoff';stage.mkdir()
        drawings=[(r,_png(blobs[r['asset']],size)) for r in entries]
        _write_ora(stage/'artwork.ora',size,drawings)
        record={'format':FORMAT,'scene':p.name,'canvas':list(size),'layer_ids':layer_ids,'drawings':entries,'source_sha256':_fingerprint(blobs)}
        record['record_sha256']=_digest(record)
        (stage/'registration.json').write_bytes(_canonical(record))
        _rename_noreplace(stage,target)
    return record

def _read_ora(path,size,entries):
    data=_file(path,LIMIT)
    # Bounded archive entry count before ZipFile central-directory parsing.
    import struct
    if len(data)<22:fail('short ORA')
    eocd=data.rfind(b'PK\x05\x06',max(0,len(data)-65557))
    if eocd<0 or eocd+22>len(data):fail('missing ORA directory')
    sig,disk,cddisk,diskcount,count,cdsize,cdoff,comment=struct.unpack('<4s4H2LH',data[eocd:eocd+22])
    if disk or cddisk or diskcount!=count or not 3<=count<=256 or cdsize>1024*1024 or cdoff+cdsize!=eocd or eocd+22+comment!=len(data):fail('invalid ORA directory')
    wanted={r['name'] for r in entries};out={}
    with zipfile.ZipFile(io.BytesIO(data),allowZip64=False) as z:
        infos=z.infolist()
        if len(infos)!=count or len({r.filename for r in infos})!=count or sum(r.file_size for r in infos)>LIMIT:fail('invalid ORA member budget')
        for r in infos:
            if r.is_dir():
                _relative(r.filename.rstrip('/'));continue
            _relative(r.filename)
            if r.flag_bits&1 or r.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) or stat.S_ISLNK(r.external_attr>>16):fail('unsupported ORA member')
        if z.read('mimetype')!=b'image/openraster':fail('invalid ORA mimetype')
        xml=z.read('stack.xml')
        if len(xml)>512*1024 or b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():fail('unsafe ORA XML')
        root=ET.fromstring(xml);stack=root.find('stack')
        if root.tag!='image' or root.get('w')!=str(size[0]) or root.get('h')!=str(size[1]) or stack is None or len(root)!=1:fail('ORA canvas or structure changed')
        if len(stack)!=len(wanted):fail('ORA named drawings missing or duplicated')
        members=set()
        for node in stack:
            name=node.get('name');src=node.get('src','');_relative(src)
            if node.tag!='layer' or name not in wanted or name in out or src in members or not src.lower().endswith('.png') or node.get('composite-op','svg:src-over') not in ('svg:src-over','src-over') or float(node.get('opacity','1'))!=1:fail('ORA must retain distinct named, ungrouped, normal opaque layer settings')
            x,y=int(node.get('x','0')),int(node.get('y','0'));im=_png(z.read(src))
            if x<0 or y<0 or x+im.width>size[0] or y+im.height>size[1]:fail('ORA artwork extends outside registered canvas')
            full=Image.new('RGBA',size);full.paste(im,(x,y));out[name]=full;members.add(src)
    if set(out)!=wanted:fail('ORA named drawing set changed')
    return out

def revise(scene_path,registration,edited_ora,target):
    p,doc,size,blobs=_snapshot(scene_path);record=_json(_file(registration,2*1024*1024))
    if not isinstance(record,dict) or set(record)!={'format','scene','canvas','layer_ids','drawings','source_sha256','record_sha256'}:fail('invalid registration record')
    expected={'format':FORMAT,'scene':p.name,'canvas':list(size),'layer_ids':record['layer_ids'],'drawings':_select(doc,record['layer_ids']),'source_sha256':_fingerprint(blobs)}
    expected['record_sha256']=_digest(expected)
    if record!=expected:fail('source scene, dependencies, or registration has changed; export again')
    entries=record['drawings'];_bound(size,entries);edited=_read_ora(edited_ora,size,entries)
    target=_target(target,folder=True)
    changed=[];rows={r['id']:r for r in doc['layers']}
    existing=set(blobs);new={}
    for idx,r in enumerate(entries):
        before=_png(blobs[r['asset']],size);after=edited[r['name']]
        if ImageChops.difference(before.getchannel('A'),after.getchannel('A')).getbbox():fail('registered alpha silhouette changed: '+r['name'])
        # Fully transparent RGB is not visible and editors may reset it.
        diff=ImageChops.difference(before.convert('RGB'),after.convert('RGB'))
        if not ImageChops.multiply(diff,before.getchannel('A').point(lambda a:255 if a else 0).convert('RGB')).getbbox():continue
        name=f'animei-revisions/drawing-{idx+1:03d}.png'
        if name in existing or any(n.startswith(name+'/') or name.startswith(n+'/') for n in existing):fail('revision filename collides with source')
        new[name]=_png_bytes(after);row=rows[r['layer']]
        for kind,key in r['slots']:
            if kind=='asset':row[kind]=name
            elif kind=='mouths':row[kind][key]=name
            else:row[kind][key]['asset']=name
        changed.append({'drawing':r['name'],'original':r['asset'],'replacement':name,'sha256':hashlib.sha256(new[name]).hexdigest()})
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.ora-revise-') as td:
        stage=Path(td)/'revision';stage.mkdir()
        for n,b in {**blobs,**new}.items():
            if n==p.name:continue
            f=stage/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
        (stage/p.name).write_bytes(_canonical(doc))
        Scene(stage/p.name)
        if _fingerprint(_snapshot(p)[3])!=record['source_sha256']:fail('source changed before publication')
        report={'scene':p.name,'changed':changed,'unchanged_original_files':len(blobs)-1,'source_sha256':record['source_sha256'],'registered_alpha':'exact'}
        if any(n=='revision-report.json' or n.startswith('revision-report.json/') for n in blobs):fail('source name collides with revision report')
        (stage/'revision-report.json').write_bytes(_canonical(report))
        _rename_noreplace(stage,target)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    ex=s.add_parser('export');ex.add_argument('scene');ex.add_argument('target');ex.add_argument('--layer',action='append',required=True)
    im=s.add_parser('revise');im.add_argument('scene');im.add_argument('registration');im.add_argument('edited_ora');im.add_argument('target')
    a=p.parse_args()
    try:print(json.dumps(export(a.scene,a.layer,a.target) if a.command=='export' else revise(a.scene,a.registration,a.edited_ora,a.target),indent=2))
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,ET.ParseError) as e:p.exit(2,f'animei registered-ora: {e}\n')
if __name__=='__main__':main()
