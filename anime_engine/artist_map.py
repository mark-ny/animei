"""Read-only project drawing map: exact shot exposures, shared art and native focus review."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import defaultdict
import gc
import hashlib
import json
from pathlib import Path
import shlex
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .cel_edit import _eligible
from .core import fail, integer
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest
from .scene_revision import _read_document
from .shot_replace import _project_snapshot, _transfer_files, _prefix
from .storyboard import _fit

FORMAT = 'animei-artist-map-1'
MAX_RECORD_BYTES = 12 * 1024 * 1024
MAX_SPANS = 25_000
MAX_DECLARATIONS = 30_000
MAX_LAYER_ID_BYTES = 256
MAX_DYNAMIC_SAMPLES = 2_000_000
MAX_REVIEW_FRAMES = 12
MAX_REVIEW_PIXELS = 32_000_000
MAX_NATIVE_BYTES = 128 * 1024 * 1024


def _path(scene, name):
    return _prefix(Path(scene).parent.as_posix(), name)


def _kind(row):
    if 'cels' in row:
        return 'held-cels'
    if 'mouths' in row:
        return 'mouth-cues'
    if 'asset' in row:
        return 'mesh' if 'mesh' in row else 'static'
    return 'control'


def _bank(row, name):
    kind = _kind(row)
    if kind == 'held-cels':
        return [{'asset': _path(name, e['asset']), 'scene_asset': e['asset'],
                 'time': e['t'], 'event_slot': n}
                for n, e in sorted(enumerate(row['cels']), key=lambda x: x[1]['t'])]
    if kind == 'mouth-cues':
        return [{'asset': _path(name, value), 'scene_asset': value, 'shape': key}
                for key, value in sorted(row['mouths'].items())]
    if kind in ('mesh', 'static'):
        return [{'asset': _path(name, row['asset']), 'scene_asset': row['asset']}]
    return []


def _route(doc, scene, row):
    kind = _kind(row)
    if kind == 'control':
        return {'tools': ['anime_engine.keyframe_edit'], 'notes': 'Control has no drawing; edit its motion separately.'}
    if kind == 'held-cels':
        try:
            _, _, _, size = _eligible(doc, scene, row['id'])
        except (ValueError, OSError) as exc:
            return {'tools': ['anime_engine.asset_inspector'], 'notes': 'Held-cel edit not eligible: ' + str(exc)[:512]}
        return {'tools': ['anime_engine.cel_edit', 'anime_engine.cel_inbetween', 'anime_engine.cel_batch'],
                'local_size': list(size),
                'notes': 'Standalone registered PNG bank; inspect, choose exact scene-local interval and artist pins. New-cel and batch constraints still apply.'}
    if kind == 'mouth-cues':
        return {'tools': ['anime_engine.asset_inspector', 'anime_engine.speech_take', 'anime_engine.lip_review'],
                'notes': 'Speech-cue-driven shapes, not ordinary held cels; inspect cues and artwork at the source frame.'}
    if kind == 'mesh':
        return {'tools': ['anime_engine.asset_inspector', 'anime_engine.geometry_revision'],
                'notes': 'Deforming artwork; bind geometry, weights and registration require explicit review.'}
    return {'tools': ['anime_engine.asset_inspector', 'anime_engine.registered_pose_batch'],
            'notes': 'Static art; registered ORA handoff requires its own full-canvas PNG and pin checks.'}


def _selected(row, layer, frame, fps, bank):
    # Same actual sampling time and right-bisect/shape selection as Scene._layer_patch.
    # An exposure identifies the drawing, NOT its visibility after opacity/mattes/camera.
    if 'cels' in row:
        return bank[bisect_right(layer['times'], frame / fps) - 1]['asset'], None
    if 'mouths' in row:
        shape = layer['cues'].at(frame / fps - layer['offset'])
        return row['mouths'][shape], shape
    return bank[0]['asset'], None


def _spans(name, row, layer, shot, fps, bank):
    if not bank:
        return []
    def span(a, b, asset, shape):
        result = {'source': [a, b], 'timeline': [shot.timeline_start + a - shot.start,
                                                shot.timeline_start + b - shot.start], 'asset': asset}
        if shape is not None:
            result['shape'] = shape
        return result
    if 'cels' not in row and 'mouths' not in row:
        return [span(shot.start, shot.end, bank[0]['asset'], None)]
    result=[]; previous=None; start=shot.start
    for frame in range(shot.start, shot.end):
        asset, shape = _selected(row, layer, frame, fps, bank)
        if shape is not None:
            asset = _path(name, asset)
        token=(asset, shape)
        if previous is not None and token != previous:
            result.append(span(start, frame, *previous));start=frame
        previous=token
    result.append(span(start, shot.end, *previous))
    return result


def _inventory(project, files):
    """Load each validated source once; keep only compact metadata, not decoded scenes."""
    scenes=[];assets={};shots={s.id: {**s.summary(), 'tracks': []} for s in project.shots}
    by_scene=defaultdict(list)
    for shot in project.shots:
        by_scene[shot.scene].append(shot)
    spans=declarations=dynamic=0
    for name, uses in by_scene.items():
        scene=project._load_source(uses[0].scene_path)
        doc,_=_read_document(scene.path)
        layers=[]
        for row in doc['layers']:
            ident=row['id']
            if len(ident.encode('utf-8'))>MAX_LAYER_ID_BYTES or any(ord(ch)<32 or ord(ch)==127 for ch in ident):
                fail('artist map layer ID exceeds printable 256-byte limit')
            layer=scene.ids[ident];bank=_bank(row,name)
            declarations+=len(bank)
            if declarations>MAX_DECLARATIONS:
                fail('drawing declaration budget exceeded; split the project')
            layer_record={'id':ident,'kind':_kind(row),'parent':row.get('parent'),
                          'matte_only':bool(row.get('matte_only')), 'alpha_matte':row.get('alpha_matte'),
                          'matte_for':[r['id'] for r in doc['layers'] if r.get('alpha_matte')==ident],
                          'route':_route(doc,scene,row), 'bank':bank}
            if 'mouths' in row:
                layer_record.update(cues=_path(name,row['cues']),cue_offset=layer['offset'])
            layers.append(layer_record)
            for p in sorted({b['asset'] for b in bank}):
                # Scene validates actual image content; snapshot guarantees a normalized path.
                if p not in assets:
                    local=next(b['scene_asset'] for b in bank if b['asset']==p)
                    im=scene.image(local)
                    bounds=im.getbbox(alpha_only=True)
                    assets[p]={**files[p],'size':list(im.size),'alpha_bounds':list(bounds) if bounds else None,
                               'declared_in':[], 'used_in':[]}
                assets[p]['declared_in'].append({'scene':name,'layer':ident})
            for shot in uses:
                if layer_record['kind'] in ('held-cels','mouth-cues'):
                    dynamic+=shot.frames
                    if dynamic>MAX_DYNAMIC_SAMPLES:
                        fail('dynamic drawing sample budget exceeded; split the project')
                ranges=_spans(name,row,layer,shot,scene.fps,bank)
                spans+=len(ranges)
                if spans>MAX_SPANS:
                    fail('exposure span budget exceeded; split the project')
                track={'layer':ident,'kind':layer_record['kind'],'spans':ranges}
                shots[shot.id]['tracks'].append(track)
                by_asset=defaultdict(list)
                for i,r in enumerate(ranges):
                    by_asset[r['asset']].append(i)
                for p,relevant in sorted(by_asset.items()):
                    # Lightweight reverse index: exact intervals live once in the shot track.
                    assets[p]['used_in'].append({'shot':shot.id,'layer':ident,'span_indices':relevant})
        scenes.append({'scene':name,'frames':scene.frames,'shots':[s.id for s in uses], 'layers':layers})
        del scene;gc.collect()
    copies=defaultdict(list)
    for p,asset in sorted(assets.items()):
        copies[asset['sha256']].append(p)
        asset['shared_across_shots']=len({m['shot'] for m in asset['used_in']})>1
        asset['shared_across_declared_tracks']=len(asset['declared_in'])>1
        asset['unused_in_timeline']=not asset['used_in']
    return {'scenes':scenes,'shots':list(shots.values()),'assets':assets,
            'byte_identical_distinct_paths':[{'sha256':h,'paths':paths} for h,paths in sorted(copies.items()) if len(paths)>1],
            'counts':{'scenes':len(scenes),'shots':len(shots),'assets':len(assets),'declarations':declarations,
                      'exposure_spans':spans,'dynamic_samples':dynamic,'shared_shot_assets':sum(a['shared_across_shots'] for a in assets.values()),
                      'unused_assets':sum(a['unused_in_timeline'] for a in assets.values())}}


def _focus(project, data, shot_id, layer_id, frames, index_only=False):
    if layer_id is not None and shot_id is None:
        fail('choose --shot together with --layer')
    shot=next((s for s in project.shots if s.id==shot_id),None)
    if shot_id is not None and shot is None:
        fail('unknown shot ID')
    track=None
    if layer_id is not None:
        row=next(s for s in data['shots'] if s['id']==shot_id)
        track=next((t for t in row['tracks'] if t['layer']==layer_id),None)
        if track is None or not track['spans']:
            fail('choose a drawable layer in the selected shot')
    if index_only:
        if frames is not None:fail('--index-only cannot be combined with explicit review frames')
        return {'shot':shot_id,'layer':layer_id,'frames':[],'candidate_count':0,
                'sampled':False,'selection':'index-only'},track
    def pure(s):
        n=project.shots.index(s)
        outgoing=project.shots[n+1].dissolve if n+1<len(project.shots) else 0
        return s.timeline_start+s.dissolve,s.timeline_end-outgoing
    if frames is not None:
        if (not isinstance(frames,(list,tuple)) or not 1<=len(frames)<=MAX_REVIEW_FRAMES or
                any(type(f) is not int for f in frames) or len(set(frames))!=len(frames)):
            fail('choose 1–12 distinct project frame numbers')
        for f in frames:
            integer(f,'project frame',0,project.frames-1)
            if shot is not None and not shot.timeline_start<=f<shot.timeline_end:
                fail('focus frame is outside selected shot contribution')
        selected=sorted(frames)
        total_candidates=len(selected)
    else:
        if shot is not None:
            first,stop=pure(shot)
            candidates={shot.timeline_start,first,(first+stop-1)//2,stop-1,shot.timeline_end-1}
            if track is not None:
                for r in track['spans'][1:]:
                    a=r['timeline'][0];candidates.update((a-1,a))
        else:
            candidates={(a+b-1)//2 for a,b in map(pure,project.shots)}
        picks=sorted(candidates)
        total_candidates=len(picks)
        # Evenly spaced picks include endpoints instead of silently preferring early shots.
        limit=min(MAX_REVIEW_FRAMES,MAX_REVIEW_PIXELS//(project.width*project.height))
        if limit<1:
            fail('native canvas exceeds review budget')
        if len(picks)>limit:
            selected=[picks[(i*(len(picks)-1))//(limit-1)] for i in range(limit)] if limit>1 else [picks[len(picks)//2]]
        else:
            selected=picks
    if len(selected)*project.width*project.height>MAX_REVIEW_PIXELS:
        fail('native frame review exceeds 32 million evaluated pixels; choose fewer frames')
    return {'shot':shot_id,'layer':layer_id,'frames':selected,'candidate_count':total_candidates,
            'sampled':len(selected)<total_candidates,'selection':'explicit' if frames is not None else 'automatic'},track


def _thumb(image, size):
    patch=image.convert('RGBA');patch.thumbnail(size,Image.Resampling.LANCZOS)
    # Neutral matte for readable transparent drawings; native PNG remains RGBA.
    plate=Image.new('RGBA',size,'#d2d1c9')
    plate.alpha_composite(patch,((size[0]-patch.width)//2,(size[1]-patch.height)//2))
    return plate.convert('RGB')


def _hash_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return {'sha256':digest.hexdigest(),'bytes':path.stat().st_size}


def _review(project, focus, track, stage):
    frames=focus['frames']; n=len(frames)
    focused=track is not None
    cols=min(3,n);rows=(n+cols-1)//cols
    width=400;height=444 if focused else 366
    sheet=Image.new('RGB',(cols*width+20,rows*height+127),'#17232d');draw=ImageDraw.Draw(sheet)
    title=ImageFont.load_default(size=22);body=ImageFont.load_default(size=14)
    draw.text((14,12),'ANIMEI / PROJECT ARTIST MAP',font=title,fill='#f3f8f9')
    subtitle=('SHOT '+focus['shot'] if focus['shot'] else 'PROJECT OVERVIEW')+(' / '+focus['layer'] if focused else '')
    draw.text((14,45),_fit(draw,subtitle,body,sheet.width-28),font=body,fill='#9fd5d4')
    draw.text((14,65),_fit(draw,'Actual project frames / source exposure, not art approval',body,sheet.width-28),font=body,fill='#cbd6e0')
    output=[];total=0
    for i,frame in enumerate(frames):
        x=10+(i%cols)*width;y=94+(i//cols)*height
        draw.rectangle((x,y,x+width-8,y+height-8),fill='#263646',outline='#456071')
        image=project.frame(frame).convert('RGBA')
        name=f'frame-{frame:05d}.png';path=stage/name;image.save(path,format='PNG')
        info=_hash_file(path);total+=info['bytes']
        if total>MAX_NATIVE_BYTES:
            fail('native PNG review exceeds 128 MiB')
        sources=[{'shot':s.id,'scene':s.scene,'frame':f,'weight':[w.numerator,w.denominator]}
                 for s,f,w in project.frame_sources(frame)]
        record={'frame':frame,'file':name,'raw_rgba_sha256':hashlib.sha256(image.tobytes()).hexdigest(),
                'image':info,'contributors':sources}
        draw.text((x+10,y+8),f'PROJECT F{frame:05d}',font=title,fill='#fcdb9e')
        for j,s in enumerate(sources):
            draw.text((x+10,y+39+j*18),_fit(draw,f"{s['shot']} / source {s['frame']} / {s['weight'][0]}/{s['weight'][1]}",body,width-28),font=body,fill='#eef4f7')
        thumb=_thumb(image,(220,276));sheet.paste(thumb,(x+10,y+82))
        if focused:
            span=next(r for r in track['spans'] if r['timeline'][0]<=frame<r['timeline'][1])
            record['focus_exposure']=span
            # Only the already validated, privately snapshotted asset is opened.
            with Image.open(project.root/span['asset']) as raster:
                cel=_thumb(raster,(146,146))
            sheet.paste(cel,(x+242,y+82))
            draw.text((x+242,y+232),'LOCAL DRAWING',font=body,fill='#c0d9dd')
            draw.text((x+10,y+365),_fit(draw,Path(span['asset']).name,body,width-30),font=body,fill='#f5f9fb')
            draw.text((x+10,y+385),f"Source [{span['source'][0]}, {span['source'][1]})",font=body,fill='#c0d9dd')
        output.append(record)
    draw.text((14,sheet.height-10),_fit(draw,'Native PNGs preserve actual RGBA; local drawing thumbnails are unposed.',body,sheet.width-28),font=body,fill='#c5d6dd',anchor='ls')
    sheet.save(stage/'contact-sheet.png',format='PNG')
    return output


def _write_guide(stage, report):
    c=report['counts'];focus=report['focus'];shots=report['shots'];scene_by_name={s['scene']:s for s in report['scenes']}
    lines=['# Animei artist map','',f"{c['shots']} shots / {c['scenes']} source scenes / {c['assets']} drawings / {c['exposure_spans']} exposure spans.",
           f"{c['shared_shot_assets']} physical project paths selected in multiple shots; {c['unused_assets']} declared but not selected in any trim.",
           '', ('Index-only: no frames were rendered. Re-run without --index-only for native frame review.' if focus['selection']=='index-only' else 'Open contact-sheet.png for real project frames; individual frame PNGs are native RGBA.'),
           'The complete read-only drawing and dependency index is artist-map.json. Exposure means a selected drawing, not guaranteed visible pixels.',
           'All ranges are half-open. Source frame numbers belong to the scene. Project frame numbers include trims and dissolve overlaps.',
           '', '## Shot map']
    for s in shots:
        count=sum(len(t['spans']) for t in s['tracks']);lines.append(f"- {s['id']}: {s['scene']} | source [{s['start']}, {s['end']}) | timeline [{s['timeline_start']}, {s['timeline_end']}) | {count} spans.")
    lines+=['','## Editing route','Run commands from the original project directory, not this review folder. No edits have been made.']
    if focus['shot'] is not None:
        selected=next(s for s in shots if s['id']==focus['shot']);scene=scene_by_name[selected['scene']]
        lines.append(f"Focused shot: {selected['id']}. Source scene is {selected['scene']}.")
        other_shots=[s for s in shots if s['id']!=selected['id'] and s['scene']==selected['scene']]
        if other_shots:
            lines.append('This same source scene also supplies: '+', '.join(f"{s['id']} source [{s['start']}, {s['end']})" for s in other_shots)+'. Review these trims before revising or replacing the source.')
        if focus['layer'] is not None:
            layer=next(l for l in scene['layers'] if l['id']==focus['layer'])
            track=next(t for t in selected['tracks'] if t['layer']==focus['layer'])
            lines+=['',f"Focused layer: {layer['id']} ({layer['kind']}). {layer['route']['notes']}", 'Existing tools: '+', '.join(layer['route']['tools'])]
            if 'anime_engine.cel_edit' in layer['route']['tools']:
                lines.append('Inspect the original scene bank first: python -m anime_engine.cel_edit inspect '+shlex.quote('./'+selected['scene'])+' --layer='+shlex.quote(layer['id']))
            lines+=['','Selected drawing spans in this trim:']
            for r in track['spans'][:100]:
                lines.append(f"- source {r['source']} / project {r['timeline']}: {r['asset']}"+(f" ({r['shape']})" if 'shape' in r else ''))
            if len(track['spans'])>100:lines.append('See JSON for all remaining spans.')
            shared=[]
            for path in sorted({r['asset'] for r in track['spans']}):
                extra=[f"{u['shot']}/{u['layer']}" for u in report['assets'][path]['used_in'] if (u['shot'],u['layer'])!=(selected['id'],layer['id'])]
                if extra:shared.append(f"- {path}: also selected by {', '.join(extra[:12])}"+(' (more in JSON)' if len(extra)>12 else ''))
            if shared:
                lines+=['','Shared drawing files selected elsewhere in the current timeline:',*shared[:30]]
                if len(shared)>30:lines.append('See JSON for all remaining shared files.')
    lines+=['','Review asset paths under assets in the JSON before painting a correction; the reverse index points into every selected shot/layer span.',
           'Byte-identical drawings at separate paths are reported separately: they are copies, not a linked edit target.',
           'Select precise source-local intervals and explicit local registration pins using docs/CEL_INBETWEEN.md, docs/CEL_BATCH.md, docs/HELD_CEL_EDIT.md and related tools.',
           'Do not overwrite original drawings in place. Use independent reviewed revisions; replacing a scene in a project remains explicit (docs/SHOT_REPLACE.md).',
           'No automatic edit, export, GUI, upload, visual acceptance or semantic continuity claim.']
    (stage/'START-HERE.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def export(source,target,*,shot=None,layer=None,frames=None,index_only=False):
    if type(index_only) is not bool:fail("index_only must be boolean")
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.artist-map-') as tmp:
        work=Path(tmp);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        report={'format':FORMAT,'source':{'manifest':src.name,'files':files,'sha256':_digest(files)},
                'canvas':list(project.size),'fps':project.fps,'frames':project.frames,**_inventory(project,files)}
        focus,track=_focus(project,report,shot,layer,frames,index_only);report['focus']=focus
        stage=work/'review';stage.mkdir()
        report['review_frames']=[] if index_only else _review(project,focus,track,stage)
        _write_guide(stage,report)
        report['artifacts']={p.name:_hash_file(p) for p in sorted(stage.iterdir())}
        report['sha256']=_digest(report)
        payload=_canonical(report)
        if len(payload)>MAX_RECORD_BYTES:
            fail('artist map exceeds 12 MiB report budget; split the project')
        (stage/'artist-map.json').write_bytes(payload)
        if _transfer_files(src.parent,files,expected=files)!=files:
            fail('project changed during artist map review')
        _rename_noreplace(stage,target)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project');parser.add_argument('--out',required=True)
    parser.add_argument('--shot');parser.add_argument('--layer');parser.add_argument('--frame',action='append',type=int)
    parser.add_argument('--index-only',action='store_true',help='index complete project without rendering native frames')
    args=parser.parse_args(argv)
    try:
        result=export(args.project,args.out,shot=args.shot,layer=args.layer,frames=args.frame,index_only=args.index_only)
        print(json.dumps({'status':'read_only_artist_map_ready','sha256':result['sha256'],
                          'counts':result['counts'],'focus':result['focus']},indent=2))
        return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError) as exc:
        parser.exit(2,'animei artist map: '+str(exc)+'\n')


if __name__=='__main__':raise SystemExit(main())
