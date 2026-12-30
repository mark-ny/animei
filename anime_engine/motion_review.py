"""Bounded local motion diagnostics for consecutive, actual evaluated scene frames."""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .asset_inspector import _active, _camera
from .core import Scene, fail, integer, number, multiply
from .project_bundle import _target, _rename_noreplace
from .project_history import _digest
from .rig import point
from .scene_revision import _snapshot, _copy_and_fingerprint, _flatten, pixel_difference

FORMAT = 'animei-motion-review-1'
MAX_FRAMES = 96
MAX_PIXELS = 200_000_000
MAX_CONTROLS = 12
MAX_DRAWINGS = 12
MAX_REPORT_BYTES = 4 * 1024 * 1024
MAX_SHEET_FRAMES = 12


def _select(scene, ids, cap, label):
    if not isinstance(ids, (tuple, list)) or len(ids) > cap or any(
            not isinstance(i, str) or i not in scene.ids for i in ids) or len(set(ids)) != len(ids):
        fail(f'{label} must contain at most {cap} distinct existing layer IDs')
    return list(ids)


def _motion(scene, frame, controls, drawings, rows, previous):
    t = frame / scene.fps
    world, opacity = scene.world_matrices(t)
    camera = _camera(scene, t)
    projected = {}
    for ident in controls:
        q = list(point(multiply(camera, world[ident]), *scene.ids[ident]['pivot']))
        if not all(math.isfinite(v) for v in q):
            fail('nonfinite projected control pivot')
        last = previous['controls'][ident] if previous else None
        delta = [v-w for v,w in zip(q,last['screen_px'])] if last else None
        velocity = [v*scene.fps for v in delta] if delta is not None else None
        acceleration = [(v-w)*scene.fps for v,w in zip(velocity,last['velocity_px_s'])] if last and last['velocity_px_s'] is not None else None
        projected[ident] = {
            'screen_px': q, 'in_canvas': 0 <= q[0] < scene.width and 0 <= q[1] < scene.height,
            'displacement_px': delta, 'velocity_px_s': velocity,
            'speed_px_s': math.hypot(*velocity) if velocity is not None else None,
            'acceleration_px_s2': acceleration,
            'acceleration_magnitude_px_s2': math.hypot(*acceleration) if acceleration is not None else None,
        }
    exposures = {}
    for ident in drawings:
        asset, slot = _active(scene, rows[ident], t)
        last = previous['drawings'][ident] if previous else None
        exposures[ident] = {
            'asset': asset, 'slot': slot, 'inherited_opacity': opacity[ident],
            'asset_changed': None if last is None else last['asset'] != asset,
            'slot_changed': None if last is None else last['slot'] != slot,
        }
    return projected, exposures


def _rank(rows, field, limit):
    # Sort descending then prefer earlier frames on ties; ignore zero motion.
    return [r['frame'] for r in sorted(rows, key=lambda row: (-(field(row) or 0), row['frame']))
            if (field(r) or 0) > 0][:limit]


def _sheet(rows, thumbs, controls, size, selected):
    board = Image.new('RGB', (4*248+20, 75+((len(selected)+3)//4)*270), '#101a25')
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=14)
    draw.text((10,8),'MOTION REVIEW / SELECTED ACTUAL FRAMES',font=ImageFont.load_default(size=22),fill='white')
    draw.text((10,40),'Cyan = projected control; amber = prior-to-current visible change bounds.',font=font,fill='#a0bdc8')
    byframe={r['frame']:r for r in rows}
    for i,f in enumerate(selected):
        row=byframe[f];im=thumbs[f]
        x=10+i%4*248;y=70+i//4*270
        diff=row['adjacent']
        label='start (no prior)' if diff is None else f"{diff['visible_either_matte']['pixels']:,} changed px"
        draw.text((x,y),f'F{f} | {label}',font=font,fill='white')
        px=x+(236-im.width)//2;py=y+24+(210-im.height)//2
        board.paste(im,(px,py))
        sx,sy=im.width/size[0],im.height/size[1]
        if diff is not None and diff['visible_either_matte']['bounds']:
            a,b,c,d=diff['visible_either_matte']['bounds']
            draw.rectangle((px+a*sx,py+b*sy,px+(c-1)*sx,py+(d-1)*sy),outline='#ffb86a',width=1)
        for ident in controls:
            q=row['controls'][ident]
            if q['in_canvas']:
                u,v=q['screen_px'];u,v=px+u*sx,py+v*sy
                draw.ellipse((u-3,v-3,u+3,v+3),outline='#7de2e8',width=2)
        draw.text((x,y+244),f"flags: {len(row['advisories'])} | cel changes: {sum(v['slot_changed'] is True for v in row['drawings'].values())}",font=font,fill='#a0bdc8')
    return board


def review(source, target, start, end, *, controls=(), drawings=(),
           speed_px_s=None, acceleration_px_s2=None, visible_fraction=None):
    if type(start) is not int or type(end) is not int or not 0 <= start < end or not 2 <= end-start <= MAX_FRAMES:
        fail('select a consecutive half-open range of 2–96 integer scene frames')
    thresholds={
        'speed_px_s': None if speed_px_s is None else number(speed_px_s,'speed advisory',0,1e9),
        'acceleration_px_s2': None if acceleration_px_s2 is None else number(acceleration_px_s2,'acceleration advisory',0,1e12),
        'visible_fraction': None if visible_fraction is None else number(visible_fraction,'visible fraction advisory',0,1),
    }
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.motion-review-') as td:
        temp=Path(td);stage=temp/'report';stage.mkdir(mode=0o700)
        path,doc,files,frozen=_snapshot(source,temp/'scene')
        scene=Scene(frozen)
        integer(end,'end frame (exclusive)',start+2,scene.frames)
        if scene.width*scene.height*(end-start)>MAX_PIXELS:
            fail('native review exceeds 200 million evaluated pixels; select a shorter range')
        controls=_select(scene,controls,MAX_CONTROLS,'controls')
        drawings=_select(scene,drawings,MAX_DRAWINGS,'drawings')
        if any('mesh' in scene.ids[i] for i in controls):
            fail('mesh artwork pivot does not track deformed vertices; select a rigid rig control')
        rows={r['id']:r for r in doc['layers']}
        if any(not any(k in rows[i] for k in ('asset','mouths','cels')) for i in drawings):
            fail('selected drawing layer has no artwork')
        records=[];thumbs={};previous_image=None
        for frame in range(start,end):
            image=scene.frame(frame)
            prior=records[-1] if records else None
            delta=None
            if previous_image is not None:
                delta,_mask=pixel_difference(previous_image,image)
                del _mask
            landmark,exposures=_motion(scene,frame,controls,drawings,rows,prior)
            advisories=[]
            for ident,m in landmark.items():
                for key,field in [('speed_px_s','speed_px_s'),('acceleration_px_s2','acceleration_magnitude_px_s2')]:
                    threshold=thresholds[key]
                    if threshold is not None and m[field] is not None and m[field]>threshold:
                        advisories.append({'kind':key,'control':ident,'observed':m[field],'threshold':threshold})
            fraction=delta['visible_either_matte']['pixels']/(scene.width*scene.height) if delta is not None else None
            if thresholds['visible_fraction'] is not None and fraction is not None and fraction>thresholds['visible_fraction']:
                advisories.append({'kind':'visible_fraction','observed':fraction,'threshold':thresholds['visible_fraction']})
            records.append({'frame':frame,'time_seconds':frame/scene.fps,
                'rgba_sha256':hashlib.sha256(image.tobytes()).hexdigest(),'adjacent':delta,
                'visible_fraction':fraction,'controls':landmark,'drawings':exposures,'advisories':advisories})
            thumb=_flatten(image,48);thumb.thumbnail((236,210),Image.Resampling.LANCZOS);thumbs[frame]=thumb
            previous_image=image
        size,fps=scene.size,scene.fps
        del previous_image,image,scene
        gc.collect()
        if _copy_and_fingerprint(path.parent,list(files))!=files:
            fail('source changed during motion review; retry against frozen revision')
        # Opening/end plus highest visible changes, maximum accelerations,
        # then drawing changes; all full-rate measurements stay in JSON.
        changes=_rank(records,lambda r:r['visible_fraction'],4)
        acceleration=_rank(records,lambda r:max((v['acceleration_magnitude_px_s2'] or 0 for v in r['controls'].values()),default=0),4)
        swaps=_rank(records,lambda r:sum(v['slot_changed'] is True for v in r['drawings'].values()),2)
        featured=sorted(set([start,end-1]+changes+acceleration+swaps))
        assert len(featured)<=MAX_SHEET_FRAMES
        _sheet(records,thumbs,controls,size,featured).save(stage/'motion.png')
        report={
            'format':FORMAT,'scene':path.name,'source_files':files,'source_revision_sha256':_digest(files),
            'canvas':list(size),'fps':fps,'range':[start,end],'controls':controls,'drawings':drawings,
            'thresholds':thresholds,'frames':records,'sheet_frames':featured,
            'sheet_sha256':hashlib.sha256((stage/'motion.png').read_bytes()).hexdigest(),
            'summary':{'evaluated_frames':len(records),'adjacent_pairs':len(records)-1,
                'exact_rgba_holds':sum(r['adjacent'] is not None and r['adjacent']['rgba']['pixels']==0 for r in records),
                'visible_holds':sum(r['adjacent'] is not None and r['adjacent']['visible_either_matte']['pixels']==0 for r in records),
                'advisory_frames':sum(bool(r['advisories']) for r in records)},
            'definitions':{'adjacent':'Exact native RGBA/alpha and visible union of black/white matte RGB; first frame has no preceding sample.',
                'motion':'Projected rigid control pivot; camera included, finite differences of consecutive frame samples; velocity belongs to ending sample and acceleration uses two successive intervals. Not visible feature or deformed vertex tracking.',
                'drawings':'Selected source slot/asset and inherited opacity, not evidence of visibility or pixel identity.',
                'review':'Advisories are user thresholds, not artistic pass/fail; intentional rapid motion, edits or holds may register. Continuous playback and human review remain necessary.'}}
        report['review_sha256']=_digest(report)
        payload=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
        if len(payload.encode('utf-8'))>MAX_REPORT_BYTES:fail('motion report exceeds 4 MiB')
        (stage/'motion.json').write_text(payload,encoding='utf-8')
        _rename_noreplace(stage,target)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene');parser.add_argument('--out',required=True)
    parser.add_argument('--range',nargs=2,type=int,required=True,metavar=('START','END'))
    parser.add_argument('--control',action='append',default=[])
    parser.add_argument('--drawing',action='append',default=[])
    parser.add_argument('--speed-px-s',type=float);parser.add_argument('--acceleration-px-s2',type=float)
    parser.add_argument('--visible-fraction',type=float)
    args=parser.parse_args(argv)
    try:
        result=review(args.scene,args.out,*args.range,controls=args.control,drawings=args.drawing,
                      speed_px_s=args.speed_px_s,acceleration_px_s2=args.acceleration_px_s2,visible_fraction=args.visible_fraction)
        print(json.dumps({'output':args.out,'review_sha256':result['review_sha256'],**result['summary']}));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError) as exc:
        print(f'animei motion-review: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
