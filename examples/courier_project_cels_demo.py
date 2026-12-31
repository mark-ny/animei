"""Exercise project-time cel authoring on the original seven-shot courier story."""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
from pathlib import Path
import tempfile

from anime_engine import shot_replace
from anime_engine.core import fail
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.timeline import Project

TRACKS=(('eyes-art','eyes-near-check.png',[123,75]),
        ('brows-art','brows-near-check.png',[123,71]))


def withhold(project_path,target):
    """Withhold separately authored cels in a fresh portable project copy."""
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-project-cels-demo-') as td:
        stage=Path(td)/'exercise';stage.mkdir()
        source, _, files, project, _, _ = shot_replace._project_snapshot(project_path,stage/'baseline')
        if (project.size,project.fps,project.frames)!=((1080,1920),24,300):
            fail('select the original native 300-frame beacon finale project')
        shot=next((s for s in project.shots if s.id=='close-check'),None)
        if shot is None or (shot.start,shot.end,shot.timeline_start)!=(0,36,126):
            fail('select the original close-check placement in the seven-shot story')
        reused=next((s for s in project.shots if s.id=='close-relief'),None)
        if reused is None or reused.scene!=shot.scene or reused.start!=36:
            fail('original shared close-relief source required')
        path=shot.scene_path
        doc=json.loads(path.read_text())
        drawings=stage/'drawings';drawings.mkdir()
        req={'version':1,'shot':shot.id,'start':138,'end':144,'layers':[]}
        originals={}
        for i,(layer,asset,pin) in enumerate(TRACKS,1):
            row=next(r for r in doc['layers'] if r['id']==layer)
            event={'asset':asset,'t':12/24}
            if event not in row['cels'] or not any(v['t']==18/24 for v in row['cels']):
                fail('independently authored checking-glance near angle required')
            row['cels'].remove(event)
            # Snapshot already verified all portable files; only the two
            # source assets specific to the withheld cels leave the baseline.
            old=path.parent/asset
            name=f'{i:02d}.png'
            originals[name]=hashlib.sha256(old.read_bytes()).hexdigest()
            old.rename(drawings/name)
            req['layers'].append({'layer':layer,'pins':[{'id':'original-overlap','point':pin}]})
        path.write_bytes(_canonical(doc))
        base=Project(stage/'baseline'/source.name)
        if (base.frames,base.transition_report())!=(project.frames,project.transition_report()):
            fail('incomplete fixture changed original timeline')
        (stage/'request.json').write_bytes(_canonical(req))
        shot_replace._transfer_files(source.parent,files,expected=files)
        _rename_noreplace(stage,target)
    return {'original_project':source.name,'native_frames':300,'withheld_project_interval':[138,144],
            'original_candidate_sha256':originals,'shared_scene':shot.scene,'other_shot':reused.id,
            'source_closure_files':len(files)}


def _sample(project_path, exhaustive):
    p=Project(project_path)
    if (p.size,p.fps,p.frames)!=((1080,1920),24,300):
        fail('expected native original 300-frame beacon story timeline')
    # Full edit+neighbors and both sides of every shot boundary, plus a
    # representative frame in each shot. Exhaustive mode is available
    # separately for slower local verification.
    frames=set(range(137,145))
    for shot in p.shots:
        frames.update((shot.timeline_start,shot.timeline_end-1,
                       (shot.timeline_start+shot.timeline_end-1)//2))
    if exhaustive:frames=set(range(p.frames))
    result={}
    for frame in sorted(frames):
        result[frame]=hashlib.sha256(p.frame(frame).tobytes()).hexdigest()
    facts=[(s.id,s.start,s.end,s.timeline_start,s.timeline_end,s.dissolve,s.dissolve_alpha) for s in p.shots]
    transitions=p.transition_report()
    del p;gc.collect()
    return result,facts,transitions


def proof(original,baseline,revised,*,exhaustive=False):
    a,af,at=_sample(original,exhaustive)
    b,bf,bt=_sample(baseline,exhaustive)
    c,cf,ct=_sample(revised,exhaustive)
    if af!=bf or af!=cf or at!=bt or at!=ct:
        fail('original project timeline or transitions changed')
    if a!=c:
        fail('restored native project frames differ from original')
    changed=[f for f in a if b[f]!=c[f]]
    if changed!=list(range(138,144)):
        fail('unexpected native project pixel differences outside intended interval')
    shot_replace.verify(Path(revised).parent)
    return {'canvas':[1080,1920],'fps':24,'project_frames':300,
            'reviewed_frames':len(a),'exhaustive':bool(exhaustive),
            'restored_exact_original_frames':len(a),'changed_project_frames':changed,
            'frames':[{'frame':f,'original_rgba_sha256':a[f],
                       'baseline_rgba_sha256':b[f],'restored_rgba_sha256':c[f]} for f in a]}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('withhold');a.add_argument('project');a.add_argument('output')
    b=s.add_parser('proof');b.add_argument('original');b.add_argument('baseline');b.add_argument('revised');b.add_argument('--exhaustive',action='store_true')
    args=p.parse_args(argv)
    try:
        result=withhold(args.project,args.output) if args.command=='withhold' else proof(args.original,args.baseline,args.revised,exhaustive=args.exhaustive)
        print(json.dumps(result,indent=2));return 0
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,IndexError) as exc:
        print('animei courier project cel exercise: '+str(exc));return 2


if __name__=='__main__':raise SystemExit(main())
