"""Guarded independent project audio clip edits with actual before/after audition."""
from __future__ import annotations

import argparse
from array import array
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import wave

from .audio_mixer import RATE, normalize_rows, sample_at, write_mix
from .audio_review import _frame_stats, MAX_FRAMES, MAX_SECONDS
from .core import fail, integer
from .project_bundle import _target, _rename_noreplace, _path
from .project_history import _canonical, _digest, _direct_json, _fingerprint, MAX_RECORD_BYTES
from .shot_replace import _project_snapshot, _read, _safe_paths, _transfer_files
from .timeline import Project, MAX_MANIFEST_BYTES

FORMAT='animei-audio-edit-plan-1'
PLAN='plan.json'
REVIEW='audio-edit-review'
WAVS=('before.wav','after.wav')
FIELDS={'start','end','timeline_start','gain','fade_in','fade_out'}
MAX_REQUEST_BYTES=32*1024


def _revision(project,files,manifest):
    return _digest({'manifest':project.manifest(),
                    'dependencies':{k:v for k,v in files.items() if k!=manifest}})


def _request(doc,project,request):
    if (not isinstance(request,dict) or set(request)!={'version','edits','review_range'} or
        type(request['version']) is not int or request['version']!=1):
        fail('request requires version 1, edits and review_range')
    if not project.audio_clips or 'audio_clips' not in doc:
        fail('audio edit requires existing project audio_clips; master WAV is unchanged by this tool')
    edits=request['edits'];interval=request['review_range']
    if not isinstance(edits,list) or not 1<=len(edits)<=8:
        fail('request requires 1–8 explicit existing clip edits')
    if not isinstance(interval,list) or len(interval)!=2:
        fail('review_range requires [start,end) project frames')
    start=integer(interval[0],'review start',0,project.frames-1)
    end=integer(interval[1],'review end',start+1,project.frames)
    if end-start>min(MAX_FRAMES,MAX_SECONDS*project.fps):
        fail('audition exceeds 300 frames or 15 seconds')
    changed=copy.deepcopy(doc)
    rows={r['id']:r for r in changed['audio_clips']}
    old={r['id']:r for r in normalize_rows(doc['audio_clips'],project.fps,project.frames)}
    seen=set()
    for edit in edits:
        if (not isinstance(edit,dict) or set(edit)!={'id','set'} or not isinstance(edit['id'],str) or
            edit['id'] not in rows or edit['id'] in seen or not isinstance(edit['set'],dict) or
            not edit['set'] or not set(edit['set'])<=FIELDS):
            fail('each edit selects a unique existing clip ID and one or more timing/gain/fade fields; files and IDs cannot change')
        seen.add(edit['id']);rows[edit['id']].update(edit['set'])
    new={r['id']:r for r in normalize_rows(changed['audio_clips'],project.fps,project.frames)}
    if any(old[i]==new[i] for i in seen):
        fail('each selected clip edit must change its normalized timing/gain/fade values')
    return changed,start,end,seen


def _affected(before,after,selected):
    ranges=sorted([c.timeline_start,c.timeline_start+c.end-c.start]
                  for c in (*before,*after) if c.id in selected)
    result=[]
    for left,right in ranges:
        if result and left<=result[-1][1]:
            result[-1][1]=max(result[-1][1],right)
        else:
            result.append([left,right])
    return result


def _wav_bytes(path):
    return _transfer_files(path.parent,{path.name})[path.name]


def _difference(first,second,start,end,fps,affected):
    result=[]
    with wave.open(str(first),'rb') as a,wave.open(str(second),'rb') as b:
        for frame in range(start,end):
            left,right=sample_at(frame,fps),sample_at(frame+1,fps)
            n=right-left
            x,y=array('h'),array('h')
            x.frombytes(a.readframes(n));y.frombytes(b.readframes(n))
            if sys.byteorder=='big':x.byteswap();y.byteswap()
            if len(x)!=2*n or len(y)!=2*n:
                fail('audition sample count mismatch')
            changed=sum(v!=w for v,w in zip(x,y))
            changed_pairs=sum(x[i]!=y[i] or x[i+1]!=y[i+1] for i in range(0,2*n,2))
            if changed and not any(l<=frame<r for l,r in affected):
                fail('PCM changed outside declared affected clip ranges')
            result.append({'frame':frame,'start_sample':left,'end_sample':right,
                           'changed_channel_samples':changed,'changed_stereo_sample_pairs':changed_pairs,
                           'max_abs_pcm_delta':max(abs(v-w) for v,w in zip(x,y))})
    return result


def _audition(project,target,start,end):
    write_mix(project,target,start_sample=sample_at(start,project.fps),end_sample=sample_at(end,project.fps))
    channels,stats=_frame_stats(target,start,end,project.fps)
    if channels!=2:
        fail('expected exact stereo PCM mix')
    return {'file':_wav_bytes(target),'frames':stats}


def _candidate(project_path,request,request_file,temp):
    src,doc,files,before,_,_=_project_snapshot(project_path,temp/'project')
    # Review package is outside the Project closure: never collide with art.
    if any(n.split('/')[0].casefold()==REVIEW.casefold() for n in files):
        fail('audio edit review namespace collides with source dependency')
    _safe_paths(set(files)|{f'{REVIEW}/{n}' for n in (PLAN,*WAVS)})
    changed,start,end,selected=_request(doc,before,request)
    review=temp/'audition';review.mkdir(mode=0o700)
    before_audio=before.audio_clips
    before_manifest=before.manifest()
    before_revision=_revision(before,files,src.name)
    before_stats=_audition(before,review/WAVS[0],start,end)
    stage=before.root
    payload=_canonical(changed)
    if len(payload)>MAX_MANIFEST_BYTES:
        fail('edited manifest exceeds 1 MiB')
    # Only modify the privately copied manifest. The source closure remains
    # unchanged on disk and no audio source is duplicated/re-encoded.
    (stage/src.name).write_bytes(payload)
    after=Project(stage/src.name)
    actual=_fingerprint(after)
    dependencies={k:v for k,v in files.items() if k!=src.name}
    if actual!=dependencies:
        fail('audio edit unexpectedly changed dependency closure')
    if ({k:v for k,v in before_manifest.items() if k!='audio_clips'} !=
        {k:v for k,v in after.manifest().items() if k!='audio_clips'}):
        fail('audio edit unexpectedly changed visual timeline')
    after_audio=after.audio_clips
    if [(c.id,c.file) for c in before_audio]!=[(c.id,c.file) for c in after_audio]:
        fail('audio edit unexpectedly changed clip IDs or sources')
    if any(a.summary()!=b.summary() for a,b in zip(before_audio,after_audio) if a.id not in selected):
        fail('audio edit unexpectedly changed unselected clip')
    after_stats=_audition(after,review/WAVS[1],start,end)
    affected=_affected(before_audio,after_audio,selected)
    difference=_difference(review/WAVS[0],review/WAVS[1],start,end,before.fps,affected)
    output_files={**dependencies,src.name:{'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}}
    after_revision=_revision(after,output_files,src.name)
    # Preserve original explicit rows to permit offline replay verification
    # without reaching back to the original project/source paths.
    result={'format':FORMAT,'request':request,'request_file':request_file,
            'source':{'manifest':src.name,'files':files,'revision':before_revision,
                      'raw_audio_clips':copy.deepcopy(doc['audio_clips'])},
            'output':{'manifest':src.name,'files':output_files,'revision':after_revision},
            'canvas':list(before.size),'fps':before.fps,'project_frames':before.frames,
            'clip_before':[c.summary() for c in before_audio],
            'clip_after':[c.summary() for c in after_audio],
            'edited_clip_ids':sorted(selected),'affected_project_frame_ranges':affected,
            'visual_timeline_preserved':True,
            'audition':{'range':[start,end],'sample_rate':RATE,'channels':2,
                        'start_sample':sample_at(start,before.fps),'end_sample':sample_at(end,before.fps),
                        'before':before_stats,'after':after_stats,'difference':difference},
            'note':'Exact pre-AAC PCM for selected range; retiming spoken clips may require separate lip-sync review. No visual changes or artistic approval.'}
    result['sha256']=_digest(result)
    if len(_canonical(result))>MAX_RECORD_BYTES:
        fail('audio edit plan exceeds 2 MiB')
    return result,stage,review,src


def _request_file(path):
    selected=_direct_json(path)
    doc,info=_read(selected.parent,selected.name,MAX_REQUEST_BYTES)
    return selected,doc,info


def _guard(plan,src,request_path,request_file):
    _transfer_files(src.parent,plan['source']['files'],expected=plan['source']['files'])
    if _read(request_path.parent,request_path.name,MAX_REQUEST_BYTES)[1]!=request_file:
        fail('audio edit request changed during operation; replan')


def _check_plan(value):
    if not isinstance(value,dict) or value.get('format')!=FORMAT or not isinstance(value.get('sha256'),str):
        fail('invalid audio edit plan')
    if value['sha256']!=_digest({k:v for k,v in value.items() if k!='sha256'}):
        fail('audio edit plan checksum mismatch')
    return value


def plan(project_path,request_path,target):
    selected,request,request_file=_request_file(request_path)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.audio-edit-plan-') as td:
        result,_,review,src=_candidate(project_path,request,request_file,Path(td))
        (review/PLAN).write_bytes(_canonical(result))
        _guard(result,src,selected,request_file)
        _rename_noreplace(review,target)
    return result


def apply(project_path,request_path,plan_path,target):
    selected,request,request_file=_request_file(request_path)
    saved_path=_direct_json(plan_path)
    saved,plan_file=_read(saved_path.parent,saved_path.name,MAX_RECORD_BYTES)
    _check_plan(saved)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.audio-edit-apply-') as td:
        result,stage,review,src=_candidate(project_path,request,request_file,Path(td))
        if result!=saved:
            fail('audio edit plan no longer matches current source and request; replan')
        # The input audition folder is itself integrity-checked. Applying
        # from only a copied JSON with absent/altered WAVs is refused.
        _transfer_files(saved_path.parent,set(WAVS),expected={
            WAVS[0]:saved['audition']['before']['file'],WAVS[1]:saved['audition']['after']['file']})
        (review/PLAN).write_bytes(_canonical(result))
        _rename_noreplace(review,stage/REVIEW)
        _guard(result,src,selected,request_file)
        if _read(saved_path.parent,saved_path.name,MAX_RECORD_BYTES)[1]!=plan_file:
            fail('audio edit plan changed during apply')
        _transfer_files(saved_path.parent,set(WAVS),expected={
            WAVS[0]:saved['audition']['before']['file'],WAVS[1]:saved['audition']['after']['file']})
        _rename_noreplace(stage,target)
    return {'output':str(target),'project':str(target/result['output']['manifest']),
            'plan_sha256':result['sha256'],'revision':result['output']['revision'],
            'audition_range':result['audition']['range']}


def verify(directory):
    root=Path(directory).absolute()
    if root.is_symlink() or not root.is_dir():
        fail('select an ordinary revised project directory')
    root=root.resolve(strict=True)
    report,report_file=_read(root,f'{REVIEW}/{PLAN}',MAX_RECORD_BYTES)
    _check_plan(report)
    manifest=report['output']['manifest']
    if not isinstance(manifest,str) or Path(manifest).name!=manifest or not manifest.lower().endswith('.json'):
        fail('invalid edited project manifest name')
    _path(manifest)
    with tempfile.TemporaryDirectory(prefix='.audio-edit-verify-') as td:
        temp=Path(td)
        _,doc,actual,after,_,_=_project_snapshot(root/manifest,temp/'snapshot')
        if actual!=report['output']['files'] or _revision(after,actual,manifest)!=report['output']['revision']:
            fail('edited project differs from recorded revision')
        if (report['source']['manifest']!=manifest or
                {k:v for k,v in report['source']['files'].items() if k!=manifest}!=
                {k:v for k,v in actual.items() if k!=manifest}):
            fail('recorded original dependency closure differs from revised project')
        if (report['canvas']!=list(after.size) or report['fps']!=after.fps or
                report['project_frames']!=after.frames or report['visual_timeline_preserved'] is not True):
            fail('recorded visual timeline facts differ from actual project')
        old=copy.deepcopy(doc)
        old['audio_clips']=report['source']['raw_audio_clips']
        stage=after.root
        (stage/manifest).write_bytes(_canonical(old))
        before=Project(stage/manifest)
        if _revision(before,actual,manifest)!=report['source']['revision']:
            fail('recorded original clip semantics do not match source revision')
        new,start,end,selected=_request(old,before,report['request'])
        if new!=doc:
            fail('recorded request does not reproduce edited project')
        if ([c.summary() for c in before.audio_clips]!=report['clip_before'] or
            [c.summary() for c in after.audio_clips]!=report['clip_after'] or
            sorted(selected)!=report['edited_clip_ids']):
            fail('recorded clip timings differ from actual validated rows')
        affected=_affected(before.audio_clips,after.audio_clips,selected)
        if affected!=report['affected_project_frame_ranges']:
            fail('recorded affected range differs from actual clip timings')
        first=_audition(before,temp/WAVS[0],start,end)
        second=_audition(after,temp/WAVS[1],start,end)
        difference=_difference(temp/WAVS[0],temp/WAVS[1],start,end,after.fps,affected)
        expected_review={'range':[start,end],'sample_rate':RATE,'channels':2,
                         'start_sample':sample_at(start,after.fps),'end_sample':sample_at(end,after.fps),
                         'before':first,'after':second,'difference':difference}
        if expected_review!=report['audition']:
            fail('audition no longer matches actual mixed PCM')
        _transfer_files(root,{f'{REVIEW}/{n}' for n in WAVS},expected={
            f'{REVIEW}/{WAVS[0]}':first['file'],f'{REVIEW}/{WAVS[1]}':second['file']})
        _transfer_files(root,actual,expected=actual)
        if _read(root,f'{REVIEW}/{PLAN}',MAX_RECORD_BYTES)[1]!=report_file:
            fail('audio edit report changed during verification')
    return {'valid':True,'project':str(root/manifest),'revision':report['output']['revision'],
            'plan_sha256':report['sha256'],'audition_range':report['audition']['range'],
            'note':'Local closure and both exact mixed audition WAVs verified; not a signed authorization or creative review.'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    for name in ('plan','apply'):
        q=commands.add_parser(name);q.add_argument('project');q.add_argument('--request',required=True)
        q.add_argument('--out',required=True)
        if name=='apply':q.add_argument('--plan',required=True)
    q=commands.add_parser('verify');q.add_argument('directory')
    args=parser.parse_args(argv)
    try:
        if args.command=='plan':
            data=plan(args.project,args.request,args.out)
            result={'output':args.out,'plan_sha256':data['sha256'],'audition_range':data['audition']['range'],
                    'edited_clip_ids':data['edited_clip_ids'],'affected_project_frame_ranges':data['affected_project_frame_ranges']}
        elif args.command=='apply':
            result=apply(args.project,args.request,args.plan,args.out)
        else:
            result=verify(args.directory)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AttributeError,wave.Error) as exc:
        print(f'animei audio-edit: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
