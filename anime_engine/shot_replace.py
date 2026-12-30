"""Plan and apply one scene substitution in an independent portable project."""
from __future__ import annotations
import argparse
import copy
import gc
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from .core import Scene, MAX_FILE, fail
from .project_bundle import _open_contained, _fdstamp, _transfer, _target, _rename_noreplace, _path
from .project_history import (_direct_json, _canonical, _digest, _fingerprint, _publish,
                              _unique_object, MAX_DEPENDENCIES, MAX_HASH_BYTES,
                              MAX_DEPENDENCY_BYTES, MAX_RECORD_BYTES)
from .scene_revision import _dependencies, _snapshot
from .timeline import Project, MAX_MANIFEST_BYTES, MAX_SHOTS

FORMAT = 'animei-shot-replacement-plan-1'
REPORT = 'shot-replacement.json'


def _read(root, name, limit):
    with _open_contained(root, name) as stream:
        stamp = _fdstamp(stream)
        if not 0 < stamp[2] <= limit:
            fail('local JSON exceeds byte limit or is empty')
        raw = stream.read(limit + 1)
        if len(raw) != stamp[2] or _fdstamp(stream) != stamp:
            fail('local JSON changed while reading')
    try:
        doc = json.loads(raw.decode('utf-8'),object_pairs_hook=_unique_object,
                         parse_constant=lambda value: fail('invalid JSON scalar'))
    except RecursionError as exc:
        raise ValueError('JSON is nested too deeply') from exc
    return doc, {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def _safe_paths(names):
    """Reject case or file/directory collisions, including directory spellings."""
    files = set(names)
    folded = {}
    for name in files:
        _path(name)
        parts = name.split('/')
        for i in range(1,len(parts)+1):
            path='/'.join(parts[:i]);old=folded.setdefault(path.casefold(),path)
            if old!=path:
                fail('case-insensitive portable path collision')
            if i<len(parts) and path in files:
                fail('file is also used as a directory')


def _transfer_files(root, names, *, target=None, expected=None):
    """Stream only the named local files, optionally copy to a private stage."""
    if len(names)>MAX_DEPENDENCIES+1:
        fail('dependency count exceeds portable project limit')
    result={};total=0
    for name in sorted(names):
        with _open_contained(root,name) as source:
            stamp=_fdstamp(source);total+=stamp[2]
            if stamp[2]>MAX_DEPENDENCY_BYTES or total>MAX_HASH_BYTES+MAX_MANIFEST_BYTES:
                fail('project source byte budget exceeded')
            if expected is not None and stamp[2]!=expected[name]['bytes']:
                fail('source dependency changed since preflight')
            if target is not None:
                path=target/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                with path.open('xb') as sink:
                    digest=_transfer(source,sink,stamp[2])
            else:
                digest=_transfer(source,None,stamp[2])
            result[name]={'bytes':stamp[2],'sha256':digest}
            if _fdstamp(source)!=stamp or expected is not None and result[name]!=expected[name]:
                fail('source dependency changed since preflight')
    return result


def _prefix(parent, name):
    return name if parent=='.' else parent+'/'+name


def _project_snapshot(path, stage):
    source=_direct_json(path);doc,manifest_file=_read(source.parent,source.name,MAX_MANIFEST_BYTES)
    if (not isinstance(doc,dict) or not isinstance(doc.get('shots'),list) or not 1<=len(doc['shots'])<=MAX_SHOTS):
        fail('expected a bounded project shot list')
    scene_sets={};scene_docs={};audio=set();names=set()
    for row in doc['shots']:
        if not isinstance(row,dict) or 'scene' not in row:fail('shot requires a local scene')
        name=_path(row['scene'])
        if name in scene_sets:continue
        if not name.lower().endswith('.json'):fail('shot scene must be a local JSON')
        data,info=_read(source.parent,name,MAX_FILE);scene_docs[name]=info
        parent=Path(name).parent.as_posix();deps={_path(_prefix(parent,v)) for v in _dependencies(data,Path(name).name)}
        scene_sets[name]=deps;names.update(deps)
        if len(names)>MAX_DEPENDENCIES:fail('project dependency count exceeds limit')
    if 'audio' in doc:audio.add(_path(doc['audio']))
    if 'audio_clips' in doc:
        rows=doc['audio_clips']
        if not isinstance(rows,list) or not 1<=len(rows)<=8:fail('expected 1–8 project audio clips')
        for row in rows:
            if not isinstance(row,dict) or 'file' not in row:fail('audio clip requires a local file')
            audio.add(_path(row['file']))
    names.update(audio)
    if source.name in names:fail('project manifest must not also be a source dependency')
    _safe_paths(names|{source.name})
    stage.mkdir(mode=0o700)
    files=_transfer_files(source.parent,names|{source.name},target=stage)
    if files[source.name]!=manifest_file or any(files[n]!=v for n,v in scene_docs.items()):
        fail('project declarations changed before snapshot')
    # All validation runs on the contained copied closure; never resolve a
    # possibly hostile source alias while loading the original project.
    project=Project(stage/source.name)
    actual=_fingerprint(project)
    if actual!={k:v for k,v in files.items() if k!=source.name}:
        fail('declared project files differ from validated dependency closure')
    return source,doc,files,project,scene_sets,audio


def _namespace(names):
    lowered={n.casefold() for n in names}
    for i in range(1,MAX_SHOTS+2):
        candidate='animei-shot-revision'+('' if i==1 else '-'+str(i))
        if not any(x==candidate or x.startswith(candidate+'/') for x in lowered):
            return candidate
    fail('no fresh portable replacement namespace available')


def _timeline_facts(shot):
    return (shot.id,shot.start,shot.end,shot.timeline_start,shot.timeline_end,
            shot.dissolve,shot.dissolve_alpha)


def _candidate(project_path, shot_id, scene_path, temporary):
    src,doc,source_files,before,scene_sets,audio=_project_snapshot(project_path,temporary/'before')
    shot=next((s for s in before.shots if s.id==shot_id),None)
    if shot is None:fail('unknown target shot ID')
    replacement_path=_direct_json(scene_path)
    declared,_=_read(replacement_path.parent,replacement_path.name,MAX_FILE)
    if isinstance(declared,dict) and 'audio' in declared:fail('replacement shot must not contain scene audio; project audio stays unchanged')
    alt,_,raw_alt,staged_alt=_snapshot(replacement_path,temporary/'replacement')
    replacement_files={k:{'bytes':v['size'],'sha256':v['sha256']} for k,v in raw_alt.items()}
    _safe_paths(replacement_files)
    replacement=Scene(staged_alt)
    if replacement.size!=before.size or replacement.fps!=before.fps:
        fail('replacement scene must have the same canvas and FPS')
    if replacement.audio is not None:fail('replacement shot must not contain scene audio; project audio stays unchanged')
    if replacement.frames<shot.end:fail('replacement scene cannot cover the original source trim')
    replacement_frames=replacement.frames
    del replacement;gc.collect()
    wanted=set(audio)
    for row in doc['shots']:
        if row['id']!=shot_id:wanted.update(scene_sets[row['scene']])
    if REPORT.casefold() in {n.casefold() for n in wanted|{src.name}}:
        fail('replacement report filename collides with retained project files')
    namespace=_namespace(wanted|{src.name,REPORT})
    new_ref=namespace+'/'+alt.name
    changed=copy.deepcopy(doc);row=next(r for r in changed['shots'] if r['id']==shot_id)
    row['scene']=new_ref
    # An omitted end in the original manifest means its full source length.
    # Freeze that resolved endpoint if the replacement has another duration.
    if 'end' not in row and replacement_frames!=shot.end:row['end']=shot.end
    expected={k:source_files[k] for k in wanted}
    expected.update({namespace+'/'+k:v for k,v in replacement_files.items()})
    manifest_bytes=_canonical(changed)
    if len(manifest_bytes)>MAX_MANIFEST_BYTES:fail('revised manifest exceeds 1 MiB')
    expected[src.name]={'bytes':len(manifest_bytes),'sha256':hashlib.sha256(manifest_bytes).hexdigest()}
    _safe_paths(set(expected)|{REPORT})
    if len(expected)-1>MAX_DEPENDENCIES or sum(v['bytes'] for k,v in expected.items() if k!=src.name)>MAX_HASH_BYTES:
        fail('revised project dependencies exceed portable project budget')
    # Preflight both scene snapshots; copy only the actual retained original
    # closure and isolated replacement assets, never a whole directory.
    stage=temporary/'project';stage.mkdir(mode=0o700)
    _transfer_files(before.root,wanted,target=stage,expected={k:source_files[k] for k in wanted})
    dest=stage/namespace;dest.mkdir(mode=0o700)
    _transfer_files(staged_alt.parent,replacement_files,target=dest,expected=replacement_files)
    (stage/src.name).write_bytes(manifest_bytes)
    after=Project(stage/src.name)
    actual=_fingerprint(after)
    if actual!={k:v for k,v in expected.items() if k!=src.name}:fail('revised dependency closure differs from planned files')
    if (after.frames!=before.frames or after.size!=before.size or after.fps!=before.fps or
            [_timeline_facts(s) for s in after.shots]!=[_timeline_facts(s) for s in before.shots] or
            after.transition_report()!=before.transition_report()):
        fail('replacement would change the original timeline or transitions')
    new_shot=next(s for s in after.shots if s.id==shot_id)
    if new_shot.scene!=new_ref or any(x.scene!=y.scene for x,y in zip(before.shots,after.shots) if x.id!=shot_id):
        fail('unexpected source path substitution')
    if [c.summary() for c in before.audio_clips]!=[c.summary() for c in after.audio_clips] or bool(before.audio)!=bool(after.audio):
        fail('replacement would change project audio timeline')
    # Exact project-level revision fingerprints use the existing studio/history
    # semantics (canonical manifest and byte hashes of dependency closure).
    before_revision=_digest({'manifest':before.manifest(),'dependencies':{k:v for k,v in source_files.items() if k!=src.name}})
    after_revision=_digest({'manifest':after.manifest(),'dependencies':actual})
    affected=[shot.timeline_start,shot.timeline_end]
    outside=[r for r in ([0,affected[0]],[affected[1],before.frames]) if r[0]<r[1]]
    result={'format':FORMAT,'shot':shot_id,'source':{'manifest':src.name,'files':source_files,'revision':before_revision},
            'replacement':{'scene':alt.name,'files':replacement_files,'frames':replacement_frames,'fingerprint':_digest(replacement_files)},
            'output':{'manifest':src.name,'files':expected,'revision':after_revision,'replacement_scene':new_ref},
            'target_before':shot.summary(),'target_after':new_shot.summary(),
            'before':before.summary(),'after':after.summary(),'affected_project_range':affected,
            'unaffected_project_ranges':outside,'retained_original_dependencies':sorted(wanted),
            'removed_unused_dependencies':sorted(set(source_files)-wanted-{src.name}),
            'audio_dependencies':sorted(audio),
            'timeline_preserved':True,'technical_note':'Source structure and dependency bytes verified; creative motion and final video still require review.'}
    result['sha256']=_digest(result)
    if len(_canonical(result))>MAX_RECORD_BYTES:fail('replacement plan exceeds 2 MiB')
    return result,stage,src,alt


def _source_guard(result,src,alt):
    _transfer_files(src.parent,result['source']['files'],expected=result['source']['files'])
    _transfer_files(alt.parent,result['replacement']['files'],expected=result['replacement']['files'])


def _check_plan(value):
    if not isinstance(value,dict) or value.get('format')!=FORMAT or not isinstance(value.get('sha256'),str):
        fail('invalid replacement plan')
    if value['sha256']!=_digest({k:v for k,v in value.items() if k!='sha256'}):
        fail('replacement plan checksum mismatch')
    return value


def plan(project_path,shot_id,scene_path,target):
    target=_direct_json(target,existing=False)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.shot-replace-plan-') as temp:
        result,_,src,alt=_candidate(project_path,shot_id,scene_path,Path(temp))
        _source_guard(result,src,alt)
        _publish(result,target)
    return result


def apply(project_path,shot_id,scene_path,plan_path,target):
    selected=_direct_json(plan_path);saved,plan_file=_read(selected.parent,selected.name,MAX_RECORD_BYTES);_check_plan(saved)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.shot-replace-apply-') as temp:
        result,stage,src,alt=_candidate(project_path,shot_id,scene_path,Path(temp))
        # All paths are supplied explicitly by the operator. No path from a
        # saved plan is used to access the original or replacement sources.
        if result!=saved:fail('replacement plan no longer matches current source and replacement revisions; replan')
        (stage/REPORT).write_bytes(_canonical(result))
        _source_guard(result,src,alt)
        if _read(selected.parent,selected.name,MAX_RECORD_BYTES)[1]!=plan_file:fail('replacement plan changed during apply')
        _rename_noreplace(stage,target)
    return {'output':str(target),'project':str(target/result['output']['manifest']),'plan_sha256':result['sha256'],
            'revision':result['output']['revision'],'after':result['after'],'affected_project_range':result['affected_project_range']}


def verify(directory):
    root=Path(directory).absolute()
    if root.is_symlink() or not root.is_dir():fail('select an ordinary replacement project directory')
    root=root.resolve(strict=True)
    report,report_file=_read(root,REPORT,MAX_RECORD_BYTES);_check_plan(report)
    manifest=report['output']['manifest']
    if not isinstance(manifest,str) or Path(manifest).name!=manifest or not manifest.lower().endswith('.json'):
        fail('invalid replacement manifest name')
    _path(manifest)
    with tempfile.TemporaryDirectory(prefix='.shot-replace-verify-') as td:
        _,_,actual,project,_,_=_project_snapshot(root/manifest,Path(td)/'project')
        revision=_digest({'manifest':project.manifest(),'dependencies':{k:v for k,v in actual.items() if k!=manifest}})
        if actual!=report['output']['files'] or revision!=report['output']['revision'] or project.summary()!=report['after']:
            fail('replacement project files or timeline differ from recorded plan')
        _transfer_files(root,actual,expected=actual)
        if _read(root,REPORT,MAX_RECORD_BYTES)[1]!=report_file:fail('replacement report changed during verification')
    return {'valid':True,'project':str(root/manifest),'revision':revision,'files':len(actual),'plan_sha256':report['sha256'],
            'note':'Portable dependency integrity and timeline verified; final creative playback still required.'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for name in ('plan','apply'):
        p=sub.add_parser(name);p.add_argument('project');p.add_argument('--shot',required=True);p.add_argument('--scene',required=True);p.add_argument('--out',required=True)
        if name=='apply':p.add_argument('--plan',required=True)
    p=sub.add_parser('verify');p.add_argument('directory');args=parser.parse_args(argv)
    try:
        if args.command=='plan':result=plan(args.project,args.shot,args.scene,args.out)
        elif args.command=='apply':result=apply(args.project,args.shot,args.scene,args.plan,args.out)
        else:result=verify(args.directory)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AttributeError) as exc:
        print(f'animei shot-replace: {exc}',file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
