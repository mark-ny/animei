"""Review real evaluated frames of two local revisions of one scene."""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFont

from .core import Scene, fail, integer, matrix, multiply, MAX_FILE
from .project_bundle import _open_contained, _fdstamp, _transfer, _target, _rename_noreplace
from .project_history import _relative, _unique_object, _digest
from .rig import point

FORMAT = 'animei-scene-revision-review-1'
MAX_SOURCE_BYTES = 256 * 1024 * 1024  # each immutable staged source
MAX_SOURCE_FILES = 1024
MAX_FRAMES = 8
MAX_WORK_PIXELS = 64_000_000  # combined two revisions; both are evaluated at native size
MAX_REPORT_BYTES = 4 * 1024 * 1024


def _read_document(path):
    with _open_contained(path.parent, path.name) as stream:
        stamp = _fdstamp(stream)
        if stamp[2] > MAX_FILE:
            fail('scene JSON exceeds source limit')
        data = stream.read(MAX_FILE + 1)
        if len(data) != stamp[2] or _fdstamp(stream) != stamp:
            fail('scene JSON changed while reading')
    return json.loads(data, object_pairs_hook=_unique_object,
                      parse_constant=lambda x: fail('invalid JSON constant')), hashlib.sha256(data).hexdigest()


def _dependencies(doc, name):
    if not isinstance(doc, dict) or not isinstance(doc.get('layers'), list) or not 1 <= len(doc['layers']) <= 100:
        fail('expected valid scene layer list')
    names = {name}
    art = set()
    for row in doc['layers']:
        if 'asset' in row:
            art.add(_relative(row['asset']))
        if 'mouths' in row:
            art.update(_relative(v) for v in row['mouths'].values())
            names.add(_relative(row['cues']))
        if 'cels' in row:
            art.update(_relative(cel['asset']) for cel in row['cels'])
    if 'audio' in doc:
        names.add(_relative(doc['audio']))
    if name in art or len(names | art) > MAX_SOURCE_FILES:
        fail('invalid or excessive scene dependencies')
    return sorted(names | art)


def _copy_and_fingerprint(source, names, stage=None):
    result = {}
    total = 0
    for name in names:
        with _open_contained(source, name) as stream:
            stamp = _fdstamp(stream)
            total += stamp[2]
            if stamp[2] > MAX_FILE or total > MAX_SOURCE_BYTES:
                fail('scene dependency bytes exceed review budget')
            if stage is not None:
                output = stage / name
                output.parent.mkdir(exist_ok=True, parents=True)
                with output.open('xb') as sink:
                    digest = _transfer(stream, sink, stamp[2])
            else:
                digest = _transfer(stream, None, stamp[2])
            if _fdstamp(stream) != stamp:
                fail('source dependency changed while reading')
            result[name] = {'size': stamp[2], 'sha256': digest}
    return result


def _snapshot(source, stage):
    p = Path(source).absolute()
    if p.is_symlink() or p.suffix.lower() != '.json':
        fail('each input must be a direct local scene JSON, not a symlink')
    p = p.parent.resolve(strict=True) / p.name
    doc, digest = _read_document(p)
    names = _dependencies(doc, p.name)
    stage.mkdir(mode=0o700)
    files = _copy_and_fingerprint(p.parent, names, stage)
    if files[p.name]['sha256'] != digest:
        fail('scene changed before snapshot')
    return p, doc, files, stage / p.name


def _metrics(mask):
    box = mask.getbbox()
    return {'pixels': sum(mask.histogram()[1:]), 'bounds': list(box) if box else None,
            'max_channel_delta': mask.getextrema()[1]}


def _max_channels(diff):
    bands = diff.split()
    out = bands[0]
    for band in bands[1:]:
        out = ImageChops.lighter(out, band)
    return out


def _flatten(im, v):
    bg = Image.new('RGBA', im.size, (v, v, v, 255))
    bg.alpha_composite(im)
    return bg.convert('RGB')


def pixel_difference(before, after):
    """Exact per-pixel raw RGBA and alpha delta, plus rendered RGB over black/white."""
    if before.mode != 'RGBA' or after.mode != 'RGBA' or before.size != after.size:
        fail('pixel review requires equal-size RGBA frames')
    raw = ImageChops.difference(before, after)
    alpha = _metrics(raw.getchannel('A'))
    rgba = _metrics(_max_channels(raw))
    del raw
    dark = _max_channels(ImageChops.difference(_flatten(before, 0), _flatten(after, 0)))
    light = _max_channels(ImageChops.difference(_flatten(before, 255), _flatten(after, 255)))
    visible = ImageChops.lighter(dark, light)
    stats = {'rgba': rgba, 'alpha': alpha, 'visible_over_black': _metrics(dark),
             'visible_over_white': _metrics(light), 'visible_either_matte': _metrics(visible)}
    stats['raw_only_pixels'] = rgba['pixels'] - stats['visible_either_matte']['pixels']
    return stats, visible


def _pose(scene, frame):
    t = frame / scene.fps
    world, opacities = scene.world_matrices(t)
    cam = scene.camera.evaluate(t)
    cam['x'] += scene.width / 2
    cam['y'] += scene.height / 2
    transform = matrix(cam, (scene.width / 2, scene.height / 2))
    result = {}
    for ident, layer in scene.ids.items():
        # This is projected affine RIG control registration, not a deformed mesh vertex.
        m = multiply(transform, world[ident])
        result[ident] = {'pivot': list(point(m, *layer['pivot'])), 'affine': list(m),
                         'opacity': opacities[ident], 'mesh': 'mesh' in layer}
    return result


def _pose_delta(a, b):
    out = []
    for ident in sorted(set(a) & set(b)):
        x, y = a[ident], b[ident]
        pivot = math.dist(x['pivot'], y['pivot'])
        affine = max(abs(v-w) for v, w in zip(x['affine'], y['affine']))
        opacity = abs(x['opacity']-y['opacity'])
        if pivot or affine or opacity:
            out.append({'layer': ident, 'pivot_shift_px': pivot, 'affine_coefficient_max_delta': affine,
                        'opacity_delta': opacity, 'before': x, 'after': y})
    return {'common_layers': len(set(a) & set(b)), 'changed_controls': out,
            'max_projected_pivot_shift_px': max((r['pivot_shift_px'] for r in out), default=0)}


def _structure(a, b):
    first, second = ({r['id']: r for r in d['layers']} for d in (a,b))
    changes = []
    for ident in sorted(set(first) & set(second)):
        x, y = first[ident], second[ident]
        fields = sorted(k for k in set(x)|set(y) if (k in x)!=(k in y) or x.get(k)!=y.get(k))
        if fields:
            changes.append({'layer': ident, 'changed_fields': fields, 'before_sha256': _digest(x), 'after_sha256': _digest(y)})
    return {'added_layers': sorted(set(second)-set(first)), 'removed_layers': sorted(set(first)-set(second)),
            'changed_layers': changes, 'layer_order_changed': list(first)!=list(second),
            'scene_fields_changed': sorted(k for k in (set(a)|set(b))-{'layers'} if (k in a)!=(k in b) or a.get(k)!=b.get(k))}


def _region(stage, before, after, box, frame):
    if box is None:
        return None
    x0,y0,x1,y1=box
    region=(max(0,x0-16),max(0,y0-16),min(before.width,x1+16),min(before.height,y1+16))
    a,b=(_flatten(im.crop(region),48) for im in (before,after))
    original_size=a.size
    for im in (a,b):
        im.thumbnail((512,512),Image.Resampling.LANCZOS)
    panel=max(a.width,160)
    board=Image.new("RGB",(2*panel+36,a.height+86),"#101a25");draw=ImageDraw.Draw(board)
    font=ImageFont.load_default(size=12)
    draw.text((8,8),f"F{frame} | visible region + margin",font=font,fill="white")
    draw.text((8,28),f"x{region[0]} y{region[1]} | {original_size[0]} x {original_size[1]}",font=font,fill="#93d6d3")
    draw.text((8,48),"BEFORE",font=font,fill="white");draw.text((panel+26,48),"AFTER",font=font,fill="white")
    board.paste(a,(8+(panel-a.width)//2,68));board.paste(b,(panel+26+(panel-b.width)//2,68))
    name=f"region-{frame:05d}.png";board.save(stage/name,format="PNG")
    return {"file":name,"sha256":hashlib.sha256((stage/name).read_bytes()).hexdigest(),"source_bounds":list(region),"panel_size":list(a.size),"native_scale":a.size==original_size}


def _row(board, row, before, after, diff, stats, frame):
    draw = ImageDraw.Draw(board)
    y = 75 + row*355
    draw.text((14,y), f'FRAME {frame}   |   RGBA changed: {stats["rgba"]["pixels"]:,}   |   Alpha: {stats["alpha"]["pixels"]:,}   |   Visible: {stats["visible_either_matte"]["pixels"]:,}',font=ImageFont.load_default(size=16),fill='#dceaf4')
    # Change image shows exact nonzero visible mask, not resized native counts.
    hit = diff.point(lambda v: 255 if v else 0)
    heat = Image.new('RGB', diff.size, '#15283b')
    heat.paste('#ffad66',(0,0,heat.width,heat.height),hit)
    for i,(label,img) in enumerate((('BEFORE',_flatten(before,48)),('AFTER',_flatten(after,48)),('VISIBLE CHANGE',heat))):
        x=14+i*346
        draw.text((x,y+26),label,font=ImageFont.load_default(size=13),fill='#93d6d3')
        img.thumbnail((334,300),Image.Resampling.LANCZOS if i!=2 else Image.Resampling.NEAREST)
        draw.rectangle((x,y+46,x+333,y+345),fill='#17222e')
        px,py=x+(334-img.width)//2,y+46+(300-img.height)//2
        board.paste(img,(px,py))
        if i==2 and stats["visible_either_matte"]["bounds"]:
            x0,y0,x1,y1=stats["visible_either_matte"]["bounds"]
            draw.rectangle((px+x0*img.width/diff.width,py+y0*img.height/diff.height,
                            px+(x1-1)*img.width/diff.width,py+(y1-1)*img.height/diff.height),outline="#ffad66",width=2)


def review(before, after, frames, target):
    if not isinstance(frames,(list,tuple)) or not 1<=len(frames)<=MAX_FRAMES or any(type(i) is not int for i in frames) or len(set(frames))!=len(frames):
        fail('select 1–8 distinct integer scene frame indices')
    target = _target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.scene-revision-') as td:
        temp=Path(td);stage=temp/'review';stage.mkdir(mode=0o700)
        a,ad,af,astaged=_snapshot(before,temp/'before')
        b,bd,bf,bstaged=_snapshot(after,temp/'after')
        s=Scene(astaged)
        size,fps,frames_a=s.size,s.fps,s.frames
        if 2*size[0]*size[1]*len(frames)>MAX_WORK_PIXELS:fail('native review exceeds 64 million source pixels; select fewer frames')
        for i in frames:integer(i,'frame',0,s.frames-1)
        poses={};first_hash={}
        # Only one scene and one full rendered frame resident. Raw files, not PNG,
        # preserve hidden transparent RGB and avoid extra encode/decode work.
        for i in frames:
            image=s.frame(i);data=image.tobytes();(temp/f'before-{i}.rgba').write_bytes(data)
            first_hash[i]=hashlib.sha256(data).hexdigest();poses[i]=_pose(s,i)
            del image,data
        del s
        # Scene world-matrix evaluation uses a self-referential local resolver.
        # Collect its closures before loading another native artwork pool.
        gc.collect()
        s=Scene(bstaged)
        if s.size!=size or s.fps!=fps:fail('revisions must have equal native canvas and fps')
        for i in frames:integer(i,'frame',0,s.frames-1)
        report={'format':FORMAT,'canvas':list(size),'fps':fps,'before':{'scene':a.name,'frames':frames_a,'files':af},
                'after':{'scene':b.name,'frames':s.frames,'files':bf},'structure':_structure(ad,bd),
                'dependencies':{'added':sorted(set(bf)-set(af)),'removed':sorted(set(af)-set(bf)),
                                'changed':sorted(k for k in set(af)&set(bf) if af[k]!=bf[k])},
                'frames':[],'visual_matte_definition':'RGB composited over opaque black and white; visible_either_matte is union of those changes',
                'pose_definition':'Projected affine rig pivots/coefficients and inherited opacity; not mesh vertices or visible landmark tracking',
                'review_limit':'Technical evidence only; human visual review and continuous playback required.'}
        board=Image.new('RGB',(1052,85+355*len(frames)),'#101a25');draw=ImageDraw.Draw(board)
        draw.text((14,8),'SCENE REVISION / EVALUATED FRAME REVIEW',font=ImageFont.load_default(size=23),fill='white')
        draw.text((14,40),f'{size[0]} x {size[1]}   |   {fps} fps   |   exact native metrics; scaled panels',font=ImageFont.load_default(size=16),fill='#abbdc8')
        for row,i in enumerate(frames):
            old=Image.frombytes('RGBA',size,(temp/f'before-{i}.rgba').read_bytes());new=s.frame(i)
            stats,mask=pixel_difference(old,new)
            report['frames'].append({'frame':i,'before_rgba_sha256':first_hash[i],
                 'after_rgba_sha256':hashlib.sha256(new.tobytes()).hexdigest(),'pixel_difference':stats,'pose':_pose_delta(poses[i],_pose(s,i)),
                 'region_detail':_region(stage,old,new,stats['visible_either_matte']['bounds'],i)})
            _row(board,row,old,new,mask,stats,i)
            del old,new,mask
        del s
        gc.collect()
        if _copy_and_fingerprint(a.parent,list(af))!=af or _copy_and_fingerprint(b.parent,list(bf))!=bf:
            fail('source changed during review; retry against frozen revisions')
        board.save(stage/'comparison.png',format='PNG')
        report['comparison_sha256']=hashlib.sha256((stage/'comparison.png').read_bytes()).hexdigest()
        report['review_sha256']=_digest(report)
        payload=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
        if len(payload.encode('utf-8'))>MAX_REPORT_BYTES:fail('review report exceeds 4 MiB')
        (stage/'review.json').write_text(payload,encoding='utf-8')
        _rename_noreplace(stage,target)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before');parser.add_argument('after');parser.add_argument('--frames',nargs='+',type=int,required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:
        result=review(args.before,args.after,args.frames,args.out)
        print(json.dumps({'output':str(args.out),'review_sha256':result['review_sha256'],'frames':len(result['frames'])}));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError) as exc:
        print(f'animei scene-revision: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
