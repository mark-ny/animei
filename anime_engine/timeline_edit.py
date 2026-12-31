"""Guard existing-shot timeline edits with actual before/after frame review."""
from __future__ import annotations

import argparse
import copy
import gc
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image,ImageDraw,ImageFont

from .audio_edit import _revision
from .audio_mixer import sample_at
from .core import fail,integer
from .project_bundle import _target,_rename_noreplace,_path
from .project_history import _canonical,_digest,_direct_json,_fingerprint,MAX_RECORD_BYTES
from .scene_revision import _flatten
from .shot_replace import _project_snapshot,_read,_safe_paths,_transfer_files
from .timeline import Project,MAX_MANIFEST_BYTES

FORMAT='animei-timeline-edit-plan-1'
REVIEW='timeline-edit-review'
PLAN='plan.json'
SHEET='timeline.png'
FIELDS={'start','end','dissolve','dissolve_alpha'}
MAX_REQUEST_BYTES=32*1024
MAX_ANCHORS=8
MAX_PIXELS=64_000_000


def _request(doc,project,request):
    if (not isinstance(request,dict) or not {'version','edits','review_frames','acknowledge_audio_timeline'}<=set(request)<=
        {'version','edits','review_frames','acknowledge_audio_timeline','order'} or
        type(request['version']) is not int or request['version']!=1 or
        type(request['acknowledge_audio_timeline']) is not bool):
        fail('request requires version 1, edits, review_frames and boolean acknowledge_audio_timeline; optional order')
    edits=request['edits'];anchors=request['review_frames']
    if not isinstance(edits,list) or len(edits)>100:
        fail('edits must be a bounded list of existing shot edits')
    if not isinstance(anchors,list) or not 1<=len(anchors)<=MAX_ANCHORS or any(type(i) is not int or i<0 for i in anchors) or len(set(anchors))!=len(anchors):
        fail('review_frames requires 1–8 distinct nonnegative integer project frames')
    if not edits and 'order' not in request:fail('request contains no edit or order')
    changed=copy.deepcopy(doc)
    byid={r['id']:r for r in changed['shots']}
    old={r['id']:r for r in project.manifest()['shots']}
    seen=set()
    for edit in edits:
        if (not isinstance(edit,dict) or set(edit)!={'id','set'} or not isinstance(edit['id'],str) or
            edit['id'] not in byid or edit['id'] in seen or not isinstance(edit['set'],dict) or
            not edit['set'] or not set(edit['set'])<=FIELDS):
            fail('each edit requires a unique existing shot ID and explicit trim/dissolve fields; scene and ID are immutable')
        ident=edit['id'];seen.add(ident)
        row=byid[ident]
        row.update(edit['set'])
        if 'dissolve' in edit['set']:
            integer(row['dissolve'],'dissolve frames',0,min(120,2*project.fps))
            if row['dissolve']==0:
                if 'dissolve_alpha' in edit['set']:fail('dissolve alpha requires positive dissolve')
                row.pop('dissolve_alpha',None)
        if 'dissolve_alpha' in edit['set'] and (row.get('dissolve',0)<=0 or row['dissolve_alpha'] not in ('straight','premultiplied')):
            fail('dissolve alpha requires positive dissolve and valid mode')
    if 'order' in request:
        order=request['order']
        if not isinstance(order,list) or any(not isinstance(v,str) for v in order) or len(order)!=len(byid) or set(order)!=set(byid):
            fail('order must contain every existing shot ID exactly once')
        changed['shots']=[byid[i] for i in order]
    return changed,sorted(anchors),seen,old


def _contributors(project,index):
    if index>=project.frames:return None
    sources=project.frame_sources(index)
    return {'contributors':[{'shot':s.id,'scene':s.scene,'source_frame':f,
                             'weight':[w.numerator,w.denominator]} for s,f,w in sources],
            'alpha_mode':sources[-1][0].dissolve_alpha if len(sources)==2 else None}


def _ranges(before,after):
    result=[]
    for i in range(max(before.frames,after.frames)):
        a,b=_contributors(before,i),_contributors(after,i)
        kind='before_only' if b is None else 'after_only' if a is None else 'unchanged_mapping' if a==b else 'changed_mapping'
        if result and result[-1]['kind']==kind:
            result[-1]['end']=i+1
        else:result.append({'kind':kind,'start':i,'end':i+1})
    return result


def _side(project,frames):
    values={}
    for f in frames:
        mapping=_contributors(project,f)
        if mapping is None:
            values[f]=({'mapping':None,'rgba_sha256':None},None);continue
        image=project.frame(f)
        raw_hash=hashlib.sha256(image.tobytes()).hexdigest()
        thumb=_flatten(image,48);thumb.thumbnail((330,250),Image.Resampling.LANCZOS)
        values[f]=({'mapping':mapping,'rgba_sha256':raw_hash},thumb)
        del image
    # No decoded before scene pool may overlap the after review.
    project._active_scene=project._overlap_scene=None
    project._active_path=project._overlap_path=None
    gc.collect()
    return values


def _label(mapping):
    if mapping is None:return 'Outside project'
    return ' + '.join(f"{v['shot']} F{v['source_frame']} ({v['weight'][0]}/{v['weight'][1]})" for v in mapping['contributors'])


def _sheet(rows,first,second,target):
    h=64+len(rows)*306
    board=Image.new('RGB',(718,h),'#142030')
    draw=ImageDraw.Draw(board)
    font=ImageFont.load_default(size=13)
    draw.text((12,8),'TIMELINE REVISION / MATCHED PROJECT FRAMES',font=ImageFont.load_default(size=20),fill='white')
    draw.text((12,37),'Actual native source frames; thumbnails scaled for review.',font=font,fill='#a8bfca')
    for n,row in enumerate(rows):
        y=64+n*306;f=row['frame']
        status='exact RGBA equal' if row['rgba_equal'] is True else 'RGBA differs' if row['rgba_equal'] is False else 'one side absent'
        draw.text((12,y),f'PROJECT F{f} / {status}',font=font,fill='white')
        for i,(name,side) in enumerate((('BEFORE',first),('AFTER',second))):
            x=12+i*353;detail,im=side[f]
            label=f'{name}: '+_label(detail['mapping'])
            while label and draw.textlength(label,font=font)>330:label=label[:-1]
            draw.text((x,y+22),label,font=font,fill='#81d5cd')
            draw.rectangle((x,y+43,x+329,y+292),fill='#203246')
            if im is not None:board.paste(im,(x+(330-im.width)//2,y+43+(250-im.height)//2))
            else:draw.text((x+90,y+155),'No frame',font=font,fill='#a8bfca')
    board.save(target,format='PNG')


def _audio(before,after):
    kind='clips' if before.audio_clips else 'master' if before.audio is not None else 'silent'
    if [c.summary() for c in before.audio_clips]!=[c.summary() for c in after.audio_clips] or bool(before.audio)!=bool(after.audio):
        fail('timeline edit unexpectedly changed audio clip semantics')
    return {'kind':kind,'source_and_clip_rows_preserved':True,'retimed':False,
            'before_output_samples':sample_at(before.frames,before.fps) if before.audio else None,
            'after_output_samples':sample_at(after.frames,after.fps) if after.audio else None,
            'warning':None if kind=='silent' else
                'Audio remains at absolute project time; a changed visual mapping may desynchronize dialogue, cues or action. Master or mix is fitted to new project length; no source/clip retime.'}


def _analyze(before,after,anchors,sheet,acknowledged):
    if before.size!=after.size or before.fps!=after.fps:fail('timeline edit cannot change canvas or fps')
    if any(f>=max(before.frames,after.frames) for f in anchors):fail('review frame outside both revisions')
    if before.width*before.height*sum((f<before.frames)+(f<after.frames) for f in anchors)>MAX_PIXELS:
        fail('native anchor review exceeds 64 million pixels; select fewer frames')
    ranges=_ranges(before,after)
    if all(r['kind']=='unchanged_mapping' for r in ranges):fail('timeline edit has no changed project mapping')
    if before.audio and acknowledged is not True:
        fail('audio stays at absolute project time; acknowledge possible audio/visual desynchronization explicitly')
    first=_side(before,anchors);second=_side(after,anchors);rows=[]
    for f in anchors:
        a,b=first[f][0],second[f][0]
        same=None if a['mapping'] is None or b['mapping'] is None else a['rgba_sha256']==b['rgba_sha256']
        if a['mapping']==b['mapping'] and same is not True:
            fail('unchanged source mapping unexpectedly changed evaluated RGBA')
        rows.append({'frame':f,'before':a,'after':b,'rgba_equal':same})
    _sheet(rows,first,second,sheet)
    return {'before':before.summary(),'after':after.summary(),'mapping_ranges':ranges,
            'anchors':rows,'audio':_audio(before,after),
            'sheet':_transfer_files(sheet.parent,{sheet.name})[sheet.name],
            'note':'Mapping ranges compare exact shot/source-frame/weight/alpha-mode signatures, not every raw pixel. Anchor hashes are actual native frames. Creative continuity and audio sync require review.'}


def _validate_change(before,after,seen,old,files,manifest):
    if _fingerprint(after)!={k:v for k,v in files.items() if k!=manifest}:
        fail('timeline edit changed the source dependency closure')
    new={r['id']:r for r in after.manifest()['shots']}
    if set(new)!=set(old) or any(new[i]['scene']!=old[i]['scene'] for i in old):
        fail('timeline edit changed shot IDs or sources')
    if any(new[i]==old[i] for i in seen):fail('each selected shot edit must change its normalized values')
    if any(new[i]!=old[i] for i in old if i not in seen):fail('unselected shot row changed')
    if before.manifest()==after.manifest():fail('timeline edit is a no-op')


def _candidate(project_path,request,request_file,temp):
    src,doc,files,before,_,_=_project_snapshot(project_path,temp/'project')
    if any(n.split('/')[0].casefold()==REVIEW.casefold() for n in files):fail('timeline review namespace collides with source dependency')
    _safe_paths(set(files)|{f'{REVIEW}/{PLAN}',f'{REVIEW}/{SHEET}'})
    changed,anchors,seen,old=_request(doc,before,request)
    stage=before.root;review=temp/'review';review.mkdir(mode=0o700)
    payload=_canonical(changed)
    if len(payload)>MAX_MANIFEST_BYTES:fail('edited manifest exceeds 1 MiB')
    before_revision=_revision(before,files,src.name)
    (stage/src.name).write_bytes(payload)
    after=Project(stage/src.name)
    _validate_change(before,after,seen,old,files,src.name)
    analysis=_analyze(before,after,anchors,review/SHEET,request['acknowledge_audio_timeline'])
    newfiles={**files,src.name:{'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}}
    result={'format':FORMAT,'request':request,'request_file':request_file,
            'source':{'manifest':src.name,'files':files,'revision':before_revision,'raw_shots':doc['shots']},
            'output':{'manifest':src.name,'files':newfiles,'revision':_revision(after,newfiles,src.name)},
            'analysis':analysis}
    result['sha256']=_digest(result)
    if len(_canonical(result))>MAX_RECORD_BYTES:fail('timeline edit plan exceeds 2 MiB')
    return result,stage,review,src


def _request_file(path):
    selected=_direct_json(path);request,info=_read(selected.parent,selected.name,MAX_REQUEST_BYTES)
    return selected,request,info


def _guard(result,src,path,info):
    _transfer_files(src.parent,result['source']['files'],expected=result['source']['files'])
    if _read(path.parent,path.name,MAX_REQUEST_BYTES)[1]!=info:fail('timeline edit request changed; replan')


def _check_plan(value):
    if not isinstance(value,dict) or value.get('format')!=FORMAT or not isinstance(value.get('sha256'),str):
        fail('invalid timeline edit plan')
    if value['sha256']!=_digest({k:v for k,v in value.items() if k!='sha256'}):fail('timeline edit plan checksum mismatch')


def plan(project_path,request_path,target):
    path,request,info=_request_file(request_path);target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.timeline-edit-plan-') as td:
        result,_,review,src=_candidate(project_path,request,info,Path(td))
        (review/PLAN).write_bytes(_canonical(result));_guard(result,src,path,info)
        _rename_noreplace(review,target)
    return result


def apply(project_path,request_path,plan_path,target):
    path,request,info=_request_file(request_path)
    saved_path=_direct_json(plan_path);saved,saved_info=_read(saved_path.parent,saved_path.name,MAX_RECORD_BYTES);_check_plan(saved)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.timeline-edit-apply-') as td:
        result,stage,review,src=_candidate(project_path,request,info,Path(td))
        if result!=saved:fail('timeline edit plan no longer matches source/request; replan')
        (review/PLAN).write_bytes(_canonical(result));_rename_noreplace(review,stage/REVIEW)
        _guard(result,src,path,info)
        if _read(saved_path.parent,saved_path.name,MAX_RECORD_BYTES)[1]!=saved_info:fail('timeline edit plan changed during apply')
        _transfer_files(saved_path.parent,{SHEET},expected={SHEET:saved['analysis']['sheet']})
        _rename_noreplace(stage,target)
    return {'output':str(target),'project':str(target/result['output']['manifest']),
            'plan_sha256':result['sha256'],'revision':result['output']['revision'],'mapping_ranges':result['analysis']['mapping_ranges']}


def verify(directory):
    root=Path(directory).absolute()
    if root.is_symlink() or not root.is_dir():fail('select an ordinary revised project folder')
    root=root.resolve(strict=True)
    result,report_info=_read(root,f'{REVIEW}/{PLAN}',MAX_RECORD_BYTES);_check_plan(result)
    manifest=result['output']['manifest']
    if not isinstance(manifest,str) or Path(manifest).name!=manifest or not manifest.lower().endswith('.json'):fail('invalid revised manifest name')
    _path(manifest)
    with tempfile.TemporaryDirectory(prefix='.timeline-edit-verify-') as td:
        temp=Path(td);_,doc,files,after,_,_=_project_snapshot(root/manifest,temp/'project')
        if files!=result['output']['files'] or _revision(after,files,manifest)!=result['output']['revision']:
            fail('revised project differs from recorded revision')
        if result['source']['manifest']!=manifest or {k:v for k,v in result['source']['files'].items() if k!=manifest}!={k:v for k,v in files.items() if k!=manifest}:
            fail('original dependency closure differs from revised project')
        old_doc=copy.deepcopy(doc);old_doc['shots']=result['source']['raw_shots']
        (after.root/manifest).write_bytes(_canonical(old_doc));before=Project(after.root/manifest)
        if _revision(before,files,manifest)!=result['source']['revision']:fail('original timeline semantics differ from source revision')
        changed,anchors,seen,old=_request(old_doc,before,result['request'])
        if changed!=doc:fail('recorded request does not reproduce revised project')
        _validate_change(before,after,seen,old,files,manifest)
        analysis=_analyze(before,after,anchors,temp/SHEET,result['request']['acknowledge_audio_timeline'])
        if analysis!=result['analysis']:fail('actual timeline mapping or native anchor review differs from recorded plan')
        _transfer_files(root,{f'{REVIEW}/{SHEET}'},expected={f'{REVIEW}/{SHEET}':analysis['sheet']})
        _transfer_files(root,files,expected=files)
        if _read(root,f'{REVIEW}/{PLAN}',MAX_RECORD_BYTES)[1]!=report_info:fail('timeline edit plan changed during verification')
    return {'valid':True,'project':str(root/manifest),'revision':result['output']['revision'],
            'plan_sha256':result['sha256'],'note':'Local closure, exact mapping and native anchor hashes verified; not creative approval or audio-sync certification.'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='command',required=True)
    for name in ('plan','apply'):
        q=commands.add_parser(name);q.add_argument('project');q.add_argument('--request',required=True);q.add_argument('--out',required=True)
        if name=='apply':q.add_argument('--plan',required=True)
    q=commands.add_parser('verify');q.add_argument('directory');args=parser.parse_args(argv)
    try:
        if args.command=='plan':
            data=plan(args.project,args.request,args.out)
            result={'output':args.out,'plan_sha256':data['sha256'],'mapping_ranges':data['analysis']['mapping_ranges'],'audio':data['analysis']['audio']}
        elif args.command=='apply':result=apply(args.project,args.request,args.plan,args.out)
        else:result=verify(args.directory)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AttributeError) as exc:
        print(f'animei timeline-edit: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
