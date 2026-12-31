"""Guarded multi-scene registered artist handoff.

This orchestrates the existing inspector and registered ORA machinery; each
pose remains a normal Scene and keeps its own exact named slots. A batch is
published atomically only after every selected scene and edit validates.
"""
from __future__ import annotations
import argparse,copy,hashlib,io,json,math,os,re,tempfile,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image,ImageDraw,ImageChops
import xml.etree.ElementTree as ET

from .core import Scene,fail,integer,number
from .asset_inspector import inspect as inspect_assets,MAX_LAYERS
from .registered_ora import (_file,_read,_json,_snapshot,_select,_fingerprint,_png,
    _bound,revise as revise_ora)
from .project_bundle import _target,_rename_noreplace
from .project_history import _canonical,_digest,_relative,MAX_RECORD_BYTES
from .ora import LIMIT as ORA_LIMIT

FORMAT='animei-registered-pose-batch-1'
RESULT_FORMAT='animei-registered-pose-batch-revision-1'
MAX_POSES=8
MAX_PINS=32
MAX_SPEC=128*1024
MAX_BATCH_SOURCE=512*1024*1024
MAX_BATCH_ORA=256*1024*1024
MAX_BATCH_DRAW_PIXELS=96_000_000
_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z')

def _id(v,label):
    if not isinstance(v,str) or not _ID.fullmatch(v):fail(f'{label} requires a printable local ID')
    return v

def _hash(raw):return hashlib.sha256(raw).hexdigest()
def _doc(path,limit):return _json(_file(path,limit))
def _write(path,value,limit=MAX_RECORD_BYTES):
    raw=_canonical(value)
    if len(raw)>limit:fail('batch record exceeds byte budget')
    with open(path,'xb') as f:f.write(raw)

def _canonicalize_generated_ora(path):
    """Normalize ZIP timestamps of an ORA we generated in private staging.

    This does not reinterpret or repair any user-edited archive. The
    registered ORA content/order is preserved byte-for-byte per member;
    only container metadata is made deterministic for batch fingerprints.
    """
    raw=_file(path,ORA_LIMIT);buf=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw),allowZip64=False) as src,zipfile.ZipFile(buf,'w',allowZip64=False) as dst:
        infos=src.infolist()
        if not 3<=len(infos)<=256 or sum(v.file_size for v in infos)>ORA_LIMIT:
            fail('generated ORA exceeds archive budget')
        for row in infos:
            name=_relative(row.filename)
            if row.is_dir() or row.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                fail('unexpected generated ORA member')
            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            entry.compress_type=row.compress_type;entry.create_system=3
            entry.external_attr=0o100644<<16
            dst.writestr(entry,src.read(row))
    result=buf.getvalue()
    if len(result)>ORA_LIMIT:fail('generated ORA exceeds archive budget')
    # Only a private generated file is replaced, never a user's source/edit.
    with tempfile.NamedTemporaryFile(dir=Path(path).parent,prefix='.ora-canonical-',delete=False) as f:
        temp=Path(f.name);f.write(result)
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def _relative_file(root,name,limit):
    _relative(name)
    # Open every component through the guarded local reader before using
    # the ordinary path for the underlying Scene API.
    data=_read(root,name,limit)
    p=(root/name).resolve(strict=True)
    try:p.relative_to(root)
    except ValueError:fail('batch path escapes specified local directory')
    if p!=(root/name):fail('batch source cannot use symlink traversal')
    return p,data

def _root(path):
    p=Path(path).absolute()
    if p.is_symlink():fail('choose a direct local JSON file')
    return p.parent.resolve(strict=True),p

def _spec(path):
    root,p=_root(path);raw=_file(p,MAX_SPEC);d=_json(raw)
    if (not isinstance(d,dict) or set(d)!={'version','poses'} or
        type(d['version']) is not int or d['version']!=1 or
        not isinstance(d['poses'],list) or not 2<=len(d['poses'])<=MAX_POSES):
        fail('batch spec requires version 1 and 2–8 explicit poses')
    poses=[];seen=set();paths=set();common=None
    for row in d['poses']:
        if (not isinstance(row,dict) or set(row)!={'id','scene','frame','layers','pins'}):
            fail('each pose requires id, scene, frame, layers and pins')
        ident=_id(row['id'],'pose')
        if ident in seen:fail('duplicate pose ID')
        seen.add(ident)
        name=_relative(row['scene'])
        if not name.lower().endswith('.json'):fail('pose scene must be local JSON')
        frame=integer(row['frame'],'pose frame',0,18000)
        # Multiple request frames of the same scene are allowed, but
        # duplicate scene/frame entries are not useful or unambiguous.
        if (name,frame) in paths:fail('duplicate scene/frame pose')
        paths.add((name,frame))
        ids=row['layers']
        if not isinstance(ids,list) or not 1<=len(ids)<=MAX_LAYERS:fail('select 1–8 drawable layers per pose')
        ids=[_id(v,'drawable layer') for v in ids]
        if len(set(ids))!=len(ids):fail('duplicate selected layer')
        if common is None:common=ids
        elif ids!=common:fail('all poses must select the same ordered logical layer IDs')
        pins=row['pins']
        if not isinstance(pins,list) or not 1<=len(pins)<=MAX_PINS:fail('each pose requires 1–32 explicit pins')
        checked=[];used=set()
        for a in pins:
            if (not isinstance(a,dict) or not {'id','layer','point'}<=set(a)<={'id','layer','point','required'} or
                not isinstance(a['point'],list) or len(a['point'])!=2):
                fail('pin requires id, selected layer, asset-local point and optional required flag')
            pin=_id(a['id'],'pin')
            if pin in used or a['layer'] not in ids:fail('duplicate pin or unknown selected layer')
            used.add(pin)
            required=a.get('required',True)
            if type(required) is not bool:fail('pin required flag must be boolean')
            checked.append({'id':pin,'layer':a['layer'],'point':[number(v,'anchor coordinate',0,3839) for v in a['point']],
                            'required':required})
        poses.append({'id':ident,'scene':name,'frame':frame,'layers':ids,'pins':checked})
    return root,p,raw,poses

def _source(root,row):
    p,raw=_relative_file(root,row['scene'],MAX_RECORD_BYTES)
    path,doc,size,blobs=_snapshot(p)
    if path!=p or blobs.get(p.name)!=raw:fail('batch scene changed during read')
    selections=_select(doc,row['layers']);_bound(size,selections)
    # Reuse the existing full-canvas registered ORA restriction before
    # allocating the inspector. Cropped drawings use existing intake.
    for selected in selections:_png(blobs[selected['asset']],size)
    return p,doc,size,blobs,selections

def _source_key(root,p,asset):
    # Asset paths are already explicit and verified by the source snapshot.
    rel=(p.parent/asset).relative_to(root).as_posix()
    return _relative(rel)

def _copy_source(dest,blobs):
    dest.mkdir()
    for name,data in blobs.items():
        f=dest/name;f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('xb') as stream:stream.write(data)

def _inspect(scene,row,target,anchor_path,*,handoff):
    _write(anchor_path,{'version':1,'anchors':[{k:a[k] for k in ('id','layer','point')} for a in row['pins']]},MAX_SPEC)
    r=inspect_assets(scene,row['layers'],target,frame=row['frame'],anchors=anchor_path,
        handoff_layers=True if handoff else ())
    requirements={a['id']:a['required'] for a in row['pins']}
    for a in r['anchors']:
        # Required is an explicitly declared geometry condition, not a
        # creative score. Advisory weak pins remain in the report.
        if requirements[a['id']]:
            if a['center_alpha']<128:fail(f'required pin {row["id"]}/{a["id"]} has no solid source alpha')
            if a['projection']=='rigid-camera' and (a['posed_center_alpha'] is None or a['posed_center_alpha']<128):
                fail(f'required pin {row["id"]}/{a["id"]} has no solid isolated posed alpha')
    return r

def _sheet(pictures,path):
    # At most 8 native-frame thumbnails. No arbitrary image path from
    # a manifest can be supplied to this function.
    cellw,cellh=360,340
    cols=min(4,len(pictures));rows=math.ceil(len(pictures)/cols)
    sheet=Image.new('RGB',(cols*cellw,rows*cellh),'#192b3b');dr=ImageDraw.Draw(sheet)
    for i,(ident,scene_path,frame) in enumerate(pictures):
        im=Scene(scene_path).frame(frame).convert('RGB')
        im.thumbnail((cellw-20,cellh-40),Image.Resampling.LANCZOS)
        x=i%cols*cellw;y=i//cols*cellh
        sheet.paste(im,(x+(cellw-im.width)//2,y+30))
        dr.text((x+10,y+8),f'{ident} | frame {frame}',fill='white')
    sheet.save(path,format='PNG')

def _check_source(root,row,expected):
    p,_,_,blobs,_=_source(root,row)
    if _fingerprint(blobs)!=expected:fail(f'stale source pose {row["id"]}; export again')
    return p

def export(spec_path,target):
    root,spec_p,spec_raw,rows=_spec(spec_path)
    target=_target(target,folder=True)
    total_bytes=total_pixels=total_ora=0;canvas=fps=None;entries=[];pictures=[]
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.registered-pose-export-') as td:
        tmp=Path(td);stage=tmp/'batch';stage.mkdir();(stage/'poses').mkdir()
        for i,row in enumerate(rows):
            p,doc,size,blobs,selections=_source(root,row)
            total_bytes+=sum(map(len,blobs.values()));total_pixels+=size[0]*size[1]*len(selections)
            if total_bytes>MAX_BATCH_SOURCE or total_pixels>MAX_BATCH_DRAW_PIXELS:fail('pose batch exceeds source/drawing budget')
            source=tmp/f'source-{i}';_copy_source(source,blobs)
            scene=Scene(source/p.name)
            if canvas is None:canvas=list(size);fps=scene.fps
            elif canvas!=list(size) or fps!=scene.fps:fail('registered poses must share canvas and frame rate')
            dest=stage/'poses'/row['id']
            r=_inspect(source/p.name,row,dest,tmp/f'pins-{i}.json',handoff=True)
            source_sha=_fingerprint(blobs)
            if r['source_sha256']!=source_sha:fail('inspection fingerprint mismatch')
            reg_raw=_file(dest/'handoff'/'registration.json',MAX_RECORD_BYTES)
            _canonicalize_generated_ora(dest/'handoff'/'artwork.ora')
            ora_raw=_file(dest/'handoff'/'artwork.ora',ORA_LIMIT)
            total_ora+=len(ora_raw)
            if total_ora>MAX_BATCH_ORA:fail('pose handoff ORA total exceeds budget')
            reg=_json(reg_raw)
            # Local shared source identity is distinct from an ORA drawing
            # name. Repeated selected assets must be edited consistently.
            drawings=[{**sel,'source_key':_source_key(root,p,sel['asset']),
                       'asset_sha256':source_sha[sel['asset']]} for sel in selections]
            if reg['drawings']!=selections:fail('registered drawing slots mismatch')
            e={'id':row['id'],'scene':row['scene'],'frame':row['frame'],'layers':row['layers'],'pins':row['pins'],
               'source_sha256':source_sha,'drawings':drawings,
               'inspection_sha256':_hash(_file(dest/'inspector.json',MAX_RECORD_BYTES)),
               'registration_sha256':_hash(reg_raw),'ora_sha256':_hash(ora_raw),
               'inspection_record_sha256':r['record_sha256'],'registration_record_sha256':reg['record_sha256']}
            entries.append(e);pictures.append((row['id'],source/p.name,row['frame']))
        _sheet(pictures,stage/'batch-review.png')
        for row,e in zip(rows,entries):_check_source(root,row,e['source_sha256'])
        if _file(spec_p,MAX_SPEC)!=spec_raw:fail('batch spec changed during export')
        record={'format':FORMAT,'spec_sha256':_hash(spec_raw),'canvas':canvas,'fps':fps,
            'poses':entries,'review_sha256':_hash(_file(stage/'batch-review.png',32*1024*1024))}
        record['record_sha256']=_digest(record)
        _write(stage/'batch.json',record)
        _rename_noreplace(stage,target)
    return record

def _handoff_root(path):
    p=Path(path).absolute()
    if p.is_symlink() or not p.is_dir():fail('choose a direct local handoff folder')
    return p.resolve(strict=True)

def _batch(handoff,root,spec_raw,rows):
    p,raw=_relative_file(handoff,'batch.json',MAX_RECORD_BYTES)
    d=_json(raw)
    if not isinstance(d,dict) or set(d)!={'format','spec_sha256','canvas','fps','poses','review_sha256','record_sha256'} or d['format']!=FORMAT:
        fail('invalid batch record')
    record_hash=d['record_sha256'];base={k:v for k,v in d.items() if k!='record_sha256'}
    if record_hash!=_digest(base) or d['spec_sha256']!=_hash(spec_raw):
        fail('batch record or specification changed; export again')
    if not isinstance(d['poses'],list) or len(d['poses'])!=len(rows):fail('batch pose list differs')
    for row,e in zip(rows,d['poses']):
        if not isinstance(e,dict) or set(e)!={'id','scene','frame','layers','pins','source_sha256','drawings','inspection_sha256',
           'registration_sha256','ora_sha256','inspection_record_sha256','registration_record_sha256'} or any(e[k]!=row[k] for k in ('id','scene','frame','layers','pins')):
            fail('batch pose specification differs')
    # Verify fixed review artifact too, not arbitrary paths in a report.
    if _hash(_read(handoff,'batch-review.png',32*1024*1024))!=d['review_sha256']:fail('batch review changed')
    return d,raw

def _edits(path,poses):
    root,p=_root(path);raw=_file(p,MAX_SPEC);d=_json(raw)
    if not isinstance(d,dict) or set(d)!={'version','edits'} or type(d['version']) is not int or d['version']!=1 or not isinstance(d['edits'],list) or len(d['edits'])>MAX_POSES:
        fail('edit manifest requires version 1 and explicit edited ORA rows')
    out={}
    for row in d['edits']:
        if not isinstance(row,dict) or set(row)!={'pose','ora'} or row['pose'] not in poses or row['pose'] in out:
            fail('edit row requires a distinct known pose and local ORA path')
        name=_relative(row['ora'])
        if not name.lower().endswith('.ora'):fail('edit must be an ORA file')
        out[row['pose']]=name
    return root,p,raw,out

def _visible_fingerprint(im):
    alpha=im.getchannel('A')
    # Same semantics as registered ORA: transparent RGB differences are
    # not artwork changes, and may be reset by editors.
    visible=ImageChops.multiply(im.convert('RGB'),alpha.point(lambda v:255 if v else 0).convert('RGB'))
    h=hashlib.sha256();h.update(alpha.tobytes());h.update(visible.tobytes());return h.hexdigest()

def _verify_revision_slots(doc,selections,changes,root,name):
    """Verify every nonselected field and exact selected slot routing."""
    expected=copy.deepcopy(doc);layers={r['id']:r for r in expected['layers']}
    changed={r['drawing']:r for r in changes}
    if len(changed)!=len(changes) or not set(changed)<={s['name'] for s in selections}:
        fail('registered revision returned unexpected drawing changes')
    for sel in selections:
        ch=changed.get(sel['name'])
        if ch is None:continue
        if ch['original']!=sel['asset']:fail('registered revision changed wrong source drawing')
        _relative(ch['replacement'])
        row=layers[sel['layer']]
        for kind,key in sel['slots']:
            if kind=='asset':row[kind]=ch['replacement']
            elif kind=='mouths':row[kind][key]=ch['replacement']
            elif kind=='cels':row[kind][key]['asset']=ch['replacement']
            else:fail('unknown registered drawing slot')
    if _json(_read(root,name,MAX_RECORD_BYTES))!=expected:
        fail('revision changed nonselected scene fields or drawing slots')

def _geometry_view(r):
    # Asset filenames and source hashes legitimately change when an
    # accepted artist revision creates new files. These fields do not.
    layer_fields=('id','parent','z','blend_mode','alpha_matte','matte_only','mesh','active_slot','size','alpha_bounds',
                  'opacity','pivot_local','bind_matrix','posed_world_matrix','posed_screen_matrix','posed_pivot',
                  'pivot_declared','review_pivots','posed_alpha_bounds')
    anchor_fields=('id','layer','point','center_alpha','neighborhood_min_alpha','solid_3x3','bind_scene_point',
                   'posed_screen_point','projection','posed_center_alpha','posed_pixel_in_canvas')
    return {'frame':r['frame'],'canvas':r['canvas'],'fps':r['fps'],'camera_matrix':r['camera_matrix'],
            'layers':[{k:v[k] for k in layer_fields} for v in r['layers']],
            'anchors':[{k:v[k] for k in anchor_fields} for v in r['anchors']],'controls':r['controls']}

def revise(spec_path,handoff_path,edit_path,target):
    root,spec_p,spec_raw,rows=_spec(spec_path);handoff=_handoff_root(handoff_path)
    batch,batch_raw=_batch(handoff,root,spec_raw,rows)
    edits_root,edits_p,edits_raw,edits=_edits(edit_path,{r['id'] for r in rows})
    target=_target(target,folder=True)
    total_bytes=total_pixels=total_original_ora=total_edited_ora=0;shared={};pictures=[];results=[]
    checked_inputs={};checked_inspector_images={}
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.registered-pose-revise-') as td:
        tmp=Path(td);stage=tmp/'batch';stage.mkdir();(stage/'poses').mkdir()
        for i,(row,e) in enumerate(zip(rows,batch['poses'])):
            p,doc,size,blobs,selections=_source(root,row);source_sha=_fingerprint(blobs)
            total_bytes+=sum(map(len,blobs.values()));total_pixels+=size[0]*size[1]*len(selections)
            if total_bytes>MAX_BATCH_SOURCE or total_pixels>MAX_BATCH_DRAW_PIXELS:fail('pose batch exceeds source/drawing budget')
            expected=[{**sel,'source_key':_source_key(root,p,sel['asset']),
                       'asset_sha256':source_sha[sel['asset']]} for sel in selections]
            if source_sha!=e['source_sha256'] or expected!=e['drawings'] or list(size)!=batch['canvas']:
                fail(f'stale source or selected drawings for {row["id"]}; export again')
            prefix=f'poses/{row["id"]}/'
            ins_raw=_read(handoff,prefix+'inspector.json',MAX_RECORD_BYTES)
            reg_raw=_read(handoff,prefix+'handoff/registration.json',MAX_RECORD_BYTES)
            original_ora=_read(handoff,prefix+'handoff/artwork.ora',ORA_LIMIT)
            for data,key in [(ins_raw,'inspection_sha256'),(reg_raw,'registration_sha256'),(original_ora,'ora_sha256')]:
                if _hash(data)!=e[key]:fail('original handoff artifact changed; supply edits as separate copies')
            ins,reg=_json(ins_raw),_json(reg_raw)
            image_hash=ins['image']['sha256']
            if _hash(_read(handoff,prefix+'inspector.png',32*1024*1024))!=image_hash:fail('original inspector preview changed')
            checked_inspector_images[prefix+'inspector.png']=image_hash
            if (ins['record_sha256']!=e['inspection_record_sha256'] or ins['source_sha256']!=source_sha or
                ins['record_sha256']!=_digest({k:v for k,v in ins.items() if k!='record_sha256'}) or
                reg['record_sha256']!=e['registration_record_sha256'] or reg['drawings']!=selections or
                reg['source_sha256']!=source_sha or ins['frame']!=row['frame'] or list(size)!=ins['canvas'] or
                ins['fps']!=batch['fps']):fail('stale source inspector or registration')
            edited=edits.get(row['id'])
            edited_raw=original_ora if edited is None else _relative_file(edits_root,edited,ORA_LIMIT)[1]
            total_original_ora+=len(original_ora);total_edited_ora+=len(edited_raw)
            if total_original_ora>MAX_BATCH_ORA or total_edited_ora>MAX_BATCH_ORA:fail('pose edit ORA total exceeds budget')
            if edited is not None:checked_inputs[edited]=_hash(edited_raw)
            # Stage exact source and edit bytes. Existing registered ORA
            # validation is the single authority for archive/alpha/slots.
            src=tmp/f'source-{i}';_copy_source(src,blobs)
            staged_reg=tmp/f'registration-{i}.json';staged_reg.write_bytes(reg_raw)
            staged_ora=tmp/f'edited-{i}.ora';staged_ora.write_bytes(edited_raw)
            pose_dir=stage/'poses'/row['id'];pose_dir.mkdir()
            dst=pose_dir/'scene';result=revise_ora(src/p.name,staged_reg,staged_ora,dst)
            _verify_revision_slots(doc,selections,result['changed'],dst,p.name)
            changed={v['drawing']:v for v in result['changed']}
            for sel,declared in zip(selections,expected):
                updated=changed[sel['name']]['replacement'] if sel['name'] in changed else sel['asset']
                asset=_png(_read(dst,updated),size)
                fp=_visible_fingerprint(asset);key=declared['source_key']
                if key in shared and shared[key]['fingerprint']!=fp:
                    fail(f'divergent edits of shared selected drawing {key}; revise all selected occurrences consistently')
                shared.setdefault(key,{'fingerprint':fp,'occurrences':[]})['occurrences'].append({'pose':row['id'],'drawing':sel['name']})
            r=_inspect(dst/p.name,row,pose_dir/'inspection',tmp/f'pins-{i}.json',handoff=False)
            if _geometry_view(r)!=_geometry_view(ins):
                fail(f'pose {row["id"]} changed transform, slot, alpha or pin registration')
            pictures.append((row['id'],dst/p.name,row['frame']))
            results.append({'id':row['id'],'scene':f'poses/{row["id"]}/scene/{p.name}',
              'frame':row['frame'],'source_sha256':source_sha,'edited_ora_sha256':_hash(edited_raw),
              'explicit_edit':edited is not None,'changed':result['changed'],'registered_alpha':'exact',
              'geometry_registration':'exact','inspection_record_sha256':r['record_sha256'],
              'unchanged_original_files':result['unchanged_original_files']})
            # Confirm source dependencies in each independent revision
            # (scene manifest naturally differs when new slots are written).
            for name,data in blobs.items():
                if name!=p.name and _read(dst,name)!=data:fail('unrelated source asset changed in revision')
        _sheet(pictures,stage/'revision-review.png')
        for row,e in zip(rows,batch['poses']):_check_source(root,row,e['source_sha256'])
        if _file(spec_p,MAX_SPEC)!=spec_raw or _file(edits_p,MAX_SPEC)!=edits_raw or _read(handoff,'batch.json',MAX_RECORD_BYTES)!=batch_raw:
            fail('batch spec, edit list or handoff changed before publication')
        for name,digest in checked_inputs.items():
            if _hash(_relative_file(edits_root,name,ORA_LIMIT)[1])!=digest:fail('edited ORA changed before publication')
        if _hash(_read(handoff,'batch-review.png',32*1024*1024))!=batch['review_sha256']:
            fail('batch review changed before publication')
        for name,digest in checked_inspector_images.items():
            if _hash(_read(handoff,name,32*1024*1024))!=digest:fail('original inspector preview changed before publication')
        for e in batch['poses']:
            prefix=f'poses/{e["id"]}/'
            for path,key,limit in [('inspector.json','inspection_sha256',MAX_RECORD_BYTES),
                 ('handoff/registration.json','registration_sha256',MAX_RECORD_BYTES),('handoff/artwork.ora','ora_sha256',ORA_LIMIT)]:
                if _hash(_read(handoff,prefix+path,limit))!=e[key]:fail('handoff changed before publication')
        record={'format':RESULT_FORMAT,'source_batch_sha256':batch['record_sha256'],
           'spec_sha256':_hash(spec_raw),'edit_manifest_sha256':_hash(edits_raw),'poses':results,
           'shared_selected_drawings':shared,'review_sha256':_hash(_file(stage/'revision-review.png',32*1024*1024))}
        record['record_sha256']=_digest(record);_write(stage/'revision.json',record)
        _rename_noreplace(stage,target)
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    ex=sub.add_parser('export');ex.add_argument('spec');ex.add_argument('target')
    re=sub.add_parser('revise');re.add_argument('spec');re.add_argument('handoff');re.add_argument('edits');re.add_argument('target')
    a=p.parse_args()
    try:r=export(a.spec,a.target) if a.command=='export' else revise(a.spec,a.handoff,a.edits,a.target)
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,ET.ParseError) as e:p.exit(2,f'animei registered-pose-batch: {e}\n')
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
