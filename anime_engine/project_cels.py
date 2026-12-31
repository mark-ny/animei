"""Author a new registered cel pass at project-time, review in context, and apply one shot."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from . import cel_batch, cel_inbetween, shot_replace
from .artist_map import _thumb, _hash_file
from .core import fail, integer, MAX_FILE
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest, _direct_json, MAX_RECORD_BYTES
from .registered_ora import _read, _file, _json
from .cel_inbetween import _folder, MAX_INTERVAL
from .scene_revision import MAX_WORK_PIXELS
from .timeline import Project
from .storyboard import _fit

HANDOFF = 'animei-project-cel-handoff-1'
PLAN = 'animei-project-cel-plan-1'
HANDOFF_NAME = 'project-handoff.json'
PLAN_NAME = 'project-cel-plan.json'
MAX_PNG_BYTES = 128 * 1024 * 1024


def _document(path):
    path = _direct_json(path)
    raw = _file(path, 64 * 1024)
    return path, raw, _json(raw)


def _write_record(root, name, record):
    payload = _canonical(record)
    if len(payload) > MAX_RECORD_BYTES:
        fail('project cel metadata exceeds 2 MiB')
    (root / name).write_bytes(payload)


def _record(root, name, fmt):
    raw = _read(root, name, MAX_RECORD_BYTES)
    rec = _json(raw)
    if (not isinstance(rec, dict) or rec.get('format') != fmt
            or rec.get('sha256') != _digest({k:v for k,v in rec.items() if k != 'sha256'})):
        fail('invalid or corrupted project cel record')
    return rec, raw


def _selection(project, request):
    if (not isinstance(request, dict) or set(request) != {'version','shot','start','end','layers'}
            or type(request['version']) is not int or request['version'] != 1):
        fail('request requires version 1, shot, project start/end and layers')
    if type(request['shot']) is not str:
        fail('choose an explicit existing shot ID')
    shot = next((s for s in project.shots if s.id == request['shot']), None)
    if shot is None:
        fail('unknown project shot')
    start = integer(request['start'], 'first project edit frame', max(1, shot.timeline_start),
                    min(project.frames-2, shot.timeline_end-1))
    end = integer(request['end'], 'first restored project frame', start+1,
                  min(project.frames-1, shot.timeline_end, start+MAX_INTERVAL))
    layers = request['layers']
    if (not isinstance(layers, list) or not 1 <= len(layers) <= 4
            or any(not isinstance(r, dict) or set(r) != {'layer','pins'}
                   or not isinstance(r['layer'], str) for r in layers)
            or len({r['layer'] for r in layers}) != len(layers)):
        fail('choose one to four distinct registered held cel layers with explicit pins')
    a = shot.start + start - shot.timeline_start
    b = shot.start + end - shot.timeline_start
    sc_req = {'version':1,'start':a,'end':b}
    if len(layers) == 1:
        sc_req.update(layers[0])
    else:
        sc_req['layers'] = layers
    others = [s.summary() for s in project.shots if s.scene == shot.scene and s.id != shot.id]
    frames = list(range(start-1, end+1))
    # Review every edited frame and both adjacent project frames, and a
    # representative unedited frame from other shared source shots when possible.
    # Sampling outside the edit is described as sampled, not full-project proof.
    limit = MAX_WORK_PIXELS // (2 * project.width * project.height)
    if len(frames) > limit:
        fail('project native review exceeds 64 million pixels; shorten the interval')
    for s in project.shots:
        if len(frames) >= min(10,limit):
            break
        if s.id == shot.id or s.scene != shot.scene:
            continue
        middle = (s.timeline_start + s.timeline_end - 1)//2
        if middle not in frames:
            frames.append(middle)
    facts = {'shot':shot.summary(),'source_interval':[a,b],'project_interval':[start,end],
             'scene_request':sc_req,'other_shots_using_source':others,
             'context_frames':[start-1,start,end], 'review_frames': sorted(frames),
             'mode':'single' if len(layers)==1 else 'batch'}
    return shot, facts


def _contributors(project, frame):
    return [{'shot':s.id,'source_frame':f,'weight':[w.numerator,w.denominator]}
            for s,f,w in project.frame_sources(frame)]


def _native(project, frame, folder, prefix):
    im = project.frame(frame).convert('RGBA')
    name = f'{prefix}-{frame:05d}.png'
    im.save(folder/name, format='PNG')
    info = _hash_file(folder/name)
    if info['bytes'] > MAX_FILE:
        fail('native review PNG exceeds file limit')
    return im, {'frame':frame,'file':name,'raw_rgba_sha256':hashlib.sha256(im.tobytes()).hexdigest(),
                'image':info,'contributors':_contributors(project,frame)}


def _context_sheet(project, facts, root, reference=None):
    root.mkdir()
    records=[]
    sheet=Image.new('RGB',(1080,720),'#182831')
    d=ImageDraw.Draw(sheet); title=ImageFont.load_default(size=22); body=ImageFont.load_default(size=15)
    d.text((16,12),'ANIMEI / PROJECT CEL CONTEXT',font=title,fill='white')
    d.text((16,44),_fit(d, f"{facts['shot']['id']} | project {facts['project_interval']} | source {facts['source_interval']}",body,1048),font=body,fill='#b8d9dd')
    for i,frame in enumerate(facts['context_frames']):
        if reference is None:
            im,row=_native(project,frame,root,'before')
        else:
            # Rebuild the exact prepared board using the freshly evaluated
            # before PNGs instead of evaluating the same project frame twice.
            ref_rows, ref_dir = reference
            row=ref_rows[frame]
            data=_read(ref_dir,row['file'],MAX_FILE)
            (root/row['file']).write_bytes(data)
            with Image.open(root/row['file']) as source:
                im=source.convert('RGBA')
        records.append(row)
        x=12+i*354
        d.text((x,77),f'PROJECT F{frame:05d}',font=title,fill='#f6d68a')
        for j,c in enumerate(row['contributors']):
            d.text((x,109+18*j),_fit(d,f"{c['shot']} / F{c['source_frame']} ({c['weight'][0]}/{c['weight'][1]})",body,344),font=body,fill='white')
        sheet.paste(_thumb(im,(345,516)),(x,150))
        del im
    sheet.save(root/'project-context.png')
    artifacts={p.name:_hash_file(p) for p in root.iterdir()}
    if sum(v['bytes'] for v in artifacts.values())>MAX_PNG_BYTES:
        fail('project context exceeds 128 MiB')
    return records,artifacts


def _artifact(root, name, limit=MAX_FILE):
    data=_read(root,name,limit)
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def _check_items(root, names, expected, *, budget=MAX_PNG_BYTES):
    if not isinstance(expected,dict) or set(names)!=set(expected):
        fail('project review artifact inventory differs')
    used=0
    for name in names:
        actual=_artifact(root,name,min(MAX_FILE,budget-used))
        used+=actual['bytes']
        if actual!=expected[name]:
            fail('project review artwork or native context changed')


def _underlying_names(facts):
    if facts['mode']=='single':
        return cel_inbetween,'handoff.json','insert-plan.json'
    return cel_batch,cel_batch.HANDOFF_NAME,cel_batch.PLAN_NAME


def _candidate_identity(facts, folder):
    count=len(facts['scene_request'].get('layers',[facts['scene_request']]))
    result={};remaining=cel_batch.MAX_CANDIDATE_BYTES
    for i in range(1,count+1):
        name=f'{i:02d}.png'
        value=_artifact(folder,name,min(MAX_FILE,remaining))
        result[name]=value;remaining-=value['bytes']
    return result


def _drawings(facts, folder):
    folder=_folder(folder)
    # Explicit direct filenames; no paths obtained from saved plans.
    return folder/'01.png' if facts['mode']=='single' else folder


def _write_guide(root, facts):
    st, en=facts['project_interval']
    a,b=facts['source_interval']
    lines=['ANIMEI / PROJECT CEL PASS','',f"Selected shot: {facts['shot']['id']}",
           f'Project [{st}, {en}) maps to source [{a}, {b}).',
           'Open context/project-context.png for actual composed project views.',
           'Open a copy of each layered ORA guide in your drawing editor; preserve local registration.',
           'Hide all pins, onion guides and reference layers before exporting each transparent new PNG.',
           'Do not edit the archived guide files. Export candidates to a separate drawings folder.',
           'Candidate filenames:']
    rows=facts['scene_request'].get('layers',[facts['scene_request']])
    for i,row in enumerate(rows,1):
        slot=f'{i:02d}';guide='cel/onion-skin.ora' if facts['mode']=='single' else f'cel/{slot}/onion-skin.ora'
        lines.append(f"- {row['layer']}: {guide} -> drawings/{slot}.png")
    if facts['other_shots_using_source']:
        lines+=['','The same source also supplies the following shots, which remain on their original source after apply:']
        for s in facts['other_shots_using_source']:
            lines.append(f"- {s['id']}: source [{s['start']}, {s['end']})")
    lines+=['','Next: project_cels plan with the same project/request, this handoff and your drawings folder.',
           'Review the entire selected project interval and adjacent frames. Apply only using its exact reviewed plan SHA.',
           'No original artwork/project changes; no human artistic acceptance is inferred.']
    (root/'START-HERE.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def prepare(project_path, request_path, target):
    target=_target(target,folder=True)
    req_path,raw,req=_document(request_path)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.project-cels-prepare-') as td:
        work=Path(td)
        src,_,files,project,_,_=shot_replace._project_snapshot(project_path,work/'source')
        shot,facts=_selection(project,req)
        tool,hand_name,_=_underlying_names(facts)
        stage=work/'handoff';stage.mkdir()
        scene_req=work/'scene-request.json';scene_req.write_bytes(_canonical(facts['scene_request']))
        hand=tool.prepare(shot.scene_path,scene_req,stage/'cel')
        records,artifacts=_context_sheet(project,facts,stage/'context')
        _write_guide(stage,facts)
        record={'format':HANDOFF,'source':{'manifest':src.name,'files':files,'sha256':_digest(files)},
                'request':req,'selection':facts,'scene_handoff_sha256':hand['sha256'],
                'scene_handoff_file':_artifact(stage,'cel/'+hand_name),
                'context':records,'artifacts':artifacts,'guide':_artifact(stage,'START-HERE.txt')}
        record['sha256']=_digest(record);_write_record(stage,HANDOFF_NAME,record)
        shot_replace._transfer_files(src.parent,files,expected=files)
        if _file(req_path,64*1024)!=raw:
            fail('project cel request changed during preparation')
        _rename_noreplace(stage,target)
    return record


def _handoff(project,src,files,req,facts,folder):
    record,raw=_record(folder,HANDOFF_NAME,HANDOFF)
    if (record.get('source')!={'manifest':src.name,'files':files,'sha256':_digest(files)}
            or record.get('request')!=req or record.get('selection')!=facts):
        fail('project, request or shot mapping changed; prepare again')
    tool,hand_name,_=_underlying_names(facts)
    if _artifact(folder,'cel/'+hand_name)!=record['scene_handoff_file']:
        fail('scene handoff changed')
    scene_raw=_read(folder,'cel/'+hand_name,MAX_RECORD_BYTES)
    scene_hand=_json(scene_raw)
    if (scene_hand.get('sha256')!=record['scene_handoff_sha256']
            or scene_hand.get('request')!=facts['scene_request']):
        fail('scene handoff does not match mapped project request')
    tool._check_artifacts(_folder(folder/'cel'),scene_raw,scene_hand)
    # The nested tool independently regenerates the local guide inputs and
    # checks every ORA/PNG/scene artifact at both review and apply.
    names=['context/project-context.png',*(f'context/before-{f:05d}.png' for f in facts['context_frames'])]
    _check_items(folder,names,{'context/'+n:v for n,v in record['artifacts'].items()})
    if _artifact(folder,'START-HERE.txt')!=record['guide']:
        fail('project artist instructions changed')
    return record,raw


def _project_review(before,after,facts,folder):
    folder.mkdir()
    start,end=facts['project_interval']; frames=facts['review_frames']
    # Two columns, one row per project frame, actual native PNGs alongside.
    w=760; h=216
    sheet=Image.new('RGB',(w,len(frames)*h+85),'#182831')
    d=ImageDraw.Draw(sheet); t=ImageFont.load_default(size=20); b=ImageFont.load_default(size=14)
    d.text((12,10),'ANIMEI / EXACT PROJECT CEL REVIEW',font=t,fill='white')
    d.text((12,34),'Before (left) / candidate (right). Native source PNGs beside this sheet.',font=b,fill='#b8d9dd')
    d.text((12,53),f"Project [{start}, {end}) / source {facts['source_interval']}",font=b,fill='#f7d995')
    rows=[]; changed=[];total=0
    for i,frame in enumerate(frames):
        first,x=_native(before,frame,folder,'before')
        second,y=_native(after,frame,folder,'after')
        total+=x['image']['bytes']+y['image']['bytes']
        if total>MAX_PNG_BYTES:
            fail('complete project review exceeds 128 MiB')
        if x['contributors']!=y['contributors']:
            fail('source frame mapping changed')
        different=x['raw_rgba_sha256']!=y['raw_rgba_sha256']
        if different and not start<=frame<end:
            fail('project review changed a frame outside selected interval')
        if different:
            changed.append(frame)
        label='CHANGED' if different else 'EXACT'
        top=80+i*h
        d.text((12,top+4),f'F{frame:05d} / {label}',font=t,fill='#f6d68a' if different else '#b7e7d3')
        for j,c in enumerate(x['contributors']):
            d.text((12,top+31+17*j),_fit(d,f"{c['shot']} / source {c['source_frame']} ({c['weight'][0]}/{c['weight'][1]})",b,270),font=b,fill='white')
        sheet.paste(_thumb(first,(224,198)),(294,top+2));sheet.paste(_thumb(second,(224,198)),(526,top+2))
        rows.append({'frame':frame,'before':x,'after':y,'changed':different})
        del first,second
    if not changed:
        fail('new drawings have no visible project effect in selected interval')
    sheet.save(folder/'comparison.png')
    artifacts={p.name:_hash_file(p) for p in folder.iterdir()}
    if sum(v['bytes'] for v in artifacts.values())>MAX_PNG_BYTES:
        fail('complete project review exceeds 128 MiB')
    return rows,changed,artifacts


def _verify_context_match(before,handoff,rows,review_folder,work):
    by_frame={r['frame']:r['before'] for r in rows}
    records,artifacts=_context_sheet(before,handoff['selection'],work/'regenerated-context',
                                    reference=(by_frame,review_folder))
    if records!=handoff['context'] or artifacts!=handoff['artifacts']:
        fail('archived prepared native project board differs from current review')
    guide=work/'regenerated-guide';guide.mkdir()
    _write_guide(guide,handoff['selection'])
    if _artifact(guide,'START-HERE.txt')!=handoff['guide']:
        fail('archived project artist instructions differ from mapped selection')


def _review_items(facts, artifacts):
    names=['comparison.png',*(f'{prefix}-{f:05d}.png' for f in facts['review_frames'] for prefix in ('before','after'))]
    return ['project-review/'+n for n in names],{'project-review/'+n:v for n,v in artifacts.items()}


def _source_check(src,files,path,raw):
    shot_replace._transfer_files(src.parent,files,expected=files)
    if _file(path,64*1024)!=raw:
        fail('source request changed')


def _final_record(hand,scene_plan,shot_plan,rows,changed,artifacts):
    rec={'format':PLAN,'handoff_sha256':hand['sha256'],'request':hand['request'],
         'selection':hand['selection'],'scene_plan_sha256':scene_plan['sha256'],
         'shot_plan_sha256':shot_plan['sha256'],'output_revision':shot_plan['output']['revision'],
         'review_frames':rows,'changed_project_frames':changed,'artifacts':artifacts,
         'note':'Actual selected project frames and sampled shared-use frames compared; not full playback or artistic approval.'}
    rec['sha256']=_digest(rec)
    return rec


def _preview_or_apply(project_path,request_path,handoff_dir,drawings_dir,target,review_dir=None,accept=None):
    target=_target(target,folder=True)
    handoff_dir=_folder(handoff_dir)
    req_path,raw,req=_document(request_path)
    supplied,saved_raw=(None,None) if review_dir is None else _record(review_dir,PLAN_NAME,PLAN)
    if supplied is not None and supplied['sha256']!=accept:
        fail('explicit exact reviewed project plan SHA-256 required')
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.project-cels-review-') as td:
        work=Path(td)
        src,_,files,before,_,_=shot_replace._project_snapshot(project_path,work/'source')
        shot,facts=_selection(before,req)
        hand,hand_raw=_handoff(before,src,files,req,facts,handoff_dir)
        tool,_,plan_name=_underlying_names(facts)
        drawings_dir=_folder(drawings_dir)
        drawing_identity=_candidate_identity(facts,drawings_dir)
        drawing=_drawings(facts,drawings_dir)
        stage=work/'review';stage.mkdir()
        # A prospective candidate is materialized ONLY inside this private
        # temporary staging directory for actual project evaluation. The final
        # project isn't exposed without the operator's exact project plan SHA.
        if supplied is None:
            scene_review=stage/'scene-review'
            scene_plan=tool.plan(shot.scene_path,handoff_dir/'cel',drawing,scene_review)
            shot_plan_path=stage/'shot-plan.json'
        else:
            if (supplied.get('handoff_sha256')!=hand['sha256'] or supplied.get('request')!=req
                    or supplied.get('selection')!=facts):
                fail('approved project pass differs from current handoff')
            names,expected=_review_items(facts,supplied['artifacts'])
            _check_items(review_dir,names,expected)
            scene_review=_folder(review_dir/'scene-review')
            scene_plan=_json(_read(review_dir,'scene-review/'+plan_name,MAX_RECORD_BYTES))
            if scene_plan.get('sha256')!=supplied.get('scene_plan_sha256'):
                fail('approved scene plan changed')
            shot_plan_path=review_dir/'shot-plan.json'
        applied=tool.apply(shot.scene_path,handoff_dir/'cel',drawing,scene_review/plan_name,
                           work/'scene-candidate',scene_plan['sha256'])
        if applied!=scene_plan:
            fail('scene candidate differs from reviewed plan')
        scene_path=work/'scene-candidate'/shot.scene_path.name
        # Both underlying operations revalidate exact frozen inputs.
        if supplied is None:
            shot_plan=shot_replace.plan(before.root/src.name,shot.id,scene_path,shot_plan_path)
        else:
            shot_plan=_json(_read(review_dir,'shot-plan.json',MAX_RECORD_BYTES))
            if shot_plan.get('sha256')!=supplied.get('shot_plan_sha256'):
                fail('approved shot replacement plan changed')
        candidate=work/'project-candidate'
        result=shot_replace.apply(before.root/src.name,shot.id,scene_path,shot_plan_path,candidate)
        after=Project(result['project'])
        rows,changed,artifacts=_project_review(before,after,facts,stage/'project-review')
        # Bind the original project context to actual re-evaluated pixels.
        _verify_context_match(before,hand,rows,stage/'project-review',work)
        record=_final_record(hand,scene_plan,shot_plan,rows,changed,artifacts)
        _source_check(src,files,req_path,raw)
        if _candidate_identity(facts,drawings_dir)!=drawing_identity:
            fail('artist drawings changed during project review')
        if _handoff(before,src,files,req,facts,handoff_dir)[1]!=hand_raw:
            fail('handoff changed before publication')
        if supplied is None:
            _write_record(stage,PLAN_NAME,record)
            _rename_noreplace(stage,target)
        else:
            if record!=supplied or _read(review_dir,PLAN_NAME,MAX_RECORD_BYTES)!=saved_raw:
                fail('reviewed project output differs; generate a fresh review')
            _check_items(review_dir,names,expected)
            # These exact prospective project files are the approved result.
            if (candidate/PLAN_NAME).exists():
                fail('project dependency conflicts with approval receipt filename')
            _write_record(candidate,PLAN_NAME,record)
            checked=shot_replace.verify(candidate)
            if checked['revision']!=record['output_revision']:
                fail('verified project revision differs from reviewed output')
            # Recheck the archived lower-level reviews and individual guides
            # after the candidate render; never publish stale approval artifacts.
            if (_json(_read(review_dir,'scene-review/'+plan_name,MAX_RECORD_BYTES))!=scene_plan
                    or _json(_read(review_dir,'shot-plan.json',MAX_RECORD_BYTES))!=shot_plan):
                fail('reviewed scene or shot plan changed during publication')
            tool._check_review_files(scene_review/plan_name,scene_plan)
            # Known nested handoff names and artifact hashes are independently
            # validated by the underlying cel apply path.
            if _candidate_identity(facts,drawings_dir)!=drawing_identity:
                fail('artist drawings changed during publication')
            _source_check(src,files,req_path,raw)
            if _handoff(before,src,files,req,facts,handoff_dir)[1]!=hand_raw:
                fail('handoff changed during publication')
            _rename_noreplace(candidate,target)
    return record


def plan(project_path,request_path,handoff,drawings,target):
    return _preview_or_apply(project_path,request_path,handoff,drawings,target)


def apply(project_path,request_path,handoff,drawings,review,target,accept):
    return _preview_or_apply(project_path,request_path,handoff,drawings,target,_folder(review),accept)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='command',required=True)
    for action in ('prepare','plan','apply'):
        p=subs.add_parser(action);p.add_argument('project');p.add_argument('request');p.add_argument('--out',required=True)
        if action!='prepare':
            p.add_argument('handoff');p.add_argument('drawings')
        if action=='apply':
            p.add_argument('review');p.add_argument('--accept',required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='prepare':
            result=prepare(args.project,args.request,args.out)
        elif args.command=='plan':
            result=plan(args.project,args.request,args.handoff,args.drawings,args.out)
        else:
            result=apply(args.project,args.request,args.handoff,args.drawings,args.review,args.out,args.accept)
        print(json.dumps({'sha256':result['sha256'],'selection':result['selection'],
                          'changed_project_frames':result.get('changed_project_frames')},indent=2));return 0
    except (OSError,ValueError,IndexError,KeyError,TypeError,RuntimeError,AttributeError) as exc:
        print('animei project cels: '+str(exc),file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
