"""Compare artist-declared rigid landmarks across differently framed local shots."""
from __future__ import annotations
import argparse
import gc
import itertools
import json
import math
from pathlib import Path
import re
import sys
import tempfile
from PIL import Image,ImageDraw,ImageFont
from .core import Scene,fail,integer,number,matrix,multiply
from .rig import point
from .registration import _fit,_point
from .project_history import _direct_json
from .project_bundle import _rename_noreplace
from .timeline import read_manifest,_local_scene,_stamp

_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z')
MAX_ANCHORS=16
MAX_REVIEW_PIXELS=24_000_000


def _side(root,definition,anchors,name,*,with_image=False):
    if not isinstance(definition,dict) or set(definition)!={'scene','frame'}:fail(f'{name} requires scene and frame')
    path=_local_scene(root,definition['scene']);stamp=_stamp(path)
    scene=Scene(path)
    frame=integer(definition['frame'],f'{name} frame',0,scene.frames-1)
    world,_=scene.world_matrices(frame/scene.fps)
    camera=scene.camera.evaluate(frame/scene.fps);camera['x']+=scene.width/2;camera['y']+=scene.height/2
    cam=matrix(camera,(scene.width/2,scene.height/2))
    positions={};details={}
    for row in anchors:
        value=row[name]
        if not isinstance(value,dict) or set(value)!={'layer','point'} or not isinstance(value['layer'],str) or value['layer'] not in scene.ids:
            fail(f'{name} anchor requires an existing layer and local point')
        layer=scene.ids[value['layer']]
        if 'mesh' in layer:fail('match-cut anchors on non-affine mesh artwork are unsupported; use a registered rigid control or prop')
        # Full registered canvas local coordinate system. Rigid artwork and
        # null controls both use this coordinate convention.
        p=_point(value['point'],scene.size,f'{name} anchor {row["id"]}')
        q=point(multiply(cam,world[value['layer']]),*p)
        if not (0<=q[0]<scene.width and 0<=q[1]<scene.height):fail(f'{name} anchor {row["id"]} projects outside frame')
        positions[row['id']]=list(q);details[row['id']]={'layer':value['layer'],'local_point':list(p),'screen_point':list(q)}
    image=None
    if with_image:
        if scene.width*scene.height>MAX_REVIEW_PIXELS:fail('match review frame exceeds pixel budget')
        image=scene.frame(frame).convert('RGBA')
        image.thumbnail((440,500),Image.Resampling.LANCZOS)
    if _stamp(path)!=stamp:fail(f'{name} scene changed during review')
    report={'scene':definition['scene'],'frame':frame,'fps':scene.fps,'size':list(scene.size),'anchors':details}
    del scene;gc.collect()
    return report,positions,image


def _noncollinear(pts):
    # Three points along one line cannot disambiguate an accidental alignment.
    # Require a nontrivial triangle in each projected image.
    return any(abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))>=4 for a,b,c in itertools.combinations(pts,3))


def compare(specification,*,with_images=False):
    specification=_direct_json(specification);stamp=_stamp(specification);spec=read_manifest(specification)
    if (not isinstance(spec,dict) or not {'version','outgoing','incoming','anchors'}<=set(spec)<={'version','outgoing','incoming','anchors','max_error_px'} or
            type(spec['version']) is not int or spec['version']!=1):fail('shot match requires version 1, outgoing, incoming, anchors and optional max_error_px')
    anchors=spec['anchors'];tolerance=number(spec.get('max_error_px',1.5),'max_error_px',0,32)
    if not isinstance(anchors,list) or not 3<=len(anchors)<=MAX_ANCHORS:fail('shot match requires 3–16 corresponding rigid landmarks')
    seen=set()
    for row in anchors:
        if (not isinstance(row,dict) or set(row)!={'id','outgoing','incoming'} or not isinstance(row['id'],str) or not _ID.fullmatch(row['id']) or row['id'] in seen):
            fail('match landmark requires unique ID and outgoing/incoming declarations')
        seen.add(row['id'])
    outgoing,op,first=_side(specification.parent,spec['outgoing'],anchors,'outgoing',with_image=with_images)
    incoming,ip,second=_side(specification.parent,spec['incoming'],anchors,'incoming',with_image=with_images)
    if (len({tuple(p) for p in op.values()})!=len(anchors) or len({tuple(p) for p in ip.values()})!=len(anchors) or
            not _noncollinear(list(op.values())) or not _noncollinear(list(ip.values()))):fail('projected landmarks must be distinct and non-collinear in both frames')
    pairs=[{'id':a['id'],'source':op[a['id']],'target':ip[a['id']]} for a in anchors]
    coeff,_,fitted,scale=_fit(pairs,tolerance)
    a,b,tx,ty=coeff
    report={'valid':True,'outgoing':outgoing,'incoming':incoming,'screen_scale':scale,
            'screen_rotation_degrees':math.degrees(math.atan2(b,a)), 'screen_translation':[tx,ty],
            'screen_matrix':[a,-b,tx,b,a,ty],'landmarks':fitted,
            'max_error_px':max(x['error_px'] for x in fitted),
            'rms_error_px':math.sqrt(sum(x['error_px']**2 for x in fitted)/len(fitted)),
            'tolerance_px':tolerance}
    if _stamp(specification)!=stamp:fail('match specification changed during review')
    return report,(first,second)


def _board(report,images):
    width,height=920,590;board=Image.new('RGB',(width,height),'#14202c');draw=ImageDraw.Draw(board)
    title=ImageFont.load_default(size=22);small=ImageFont.load_default(size=15);tiny=ImageFont.load_default(size=12)
    draw.text((12,8),'MATCH CUT / PROJECTED LANDMARKS',font=title,fill='#f1f7f8')
    draw.text((12,39),f"Screen scale {report['screen_scale']:.4f} | Rotation {report['screen_rotation_degrees']:.2f} deg | Max residual {report['max_error_px']:.3f}px",font=small,fill='#c0d7df')
    for i,(name,image) in enumerate(zip(('outgoing','incoming'),images)):
        x=10+i*455;y=68;draw.rectangle((x,y,x+444,y+500),fill='#243342',outline='#597485')
        px=x+(445-image.width)//2;py=y+(500-image.height)//2;board.paste(image,(px,py),image)
        side=report[name];size=side['size']
        for n,row in enumerate(report['landmarks']):
            marker=side['anchors'][row['id']]['screen_point'];mx=px+marker[0]*image.width/size[0];my=py+marker[1]*image.height/size[1]
            draw.ellipse((mx-5,my-5,mx+5,my+5),outline='#76f3ce',width=2)
            draw.text((mx+7,my-12),str(n+1),font=tiny,fill='#e9f6db',stroke_width=1,stroke_fill='#152330')
            if name=='incoming':
                fx=px+row['fitted'][0]*image.width/size[0];fy=py+row['fitted'][1]*image.height/size[1]
                draw.ellipse((fx-2,fy-2,fx+2,fy+2),outline='#ffd179',width=2)
        draw.text((x,573),f"{name.upper()}  /  FRAME {side['frame']}",font=small,fill='#f4f8fb')
    return board


def review(specification,target):
    target=Path(target).absolute();parent=target.parent.resolve(strict=True);target=parent/target.name
    if target.exists() or target.is_symlink() or not parent.is_dir():fail('match review requires a fresh output folder')
    report,images=compare(specification,with_images=True);board=_board(report,images)
    with tempfile.TemporaryDirectory(dir=parent,prefix='.shot-match-') as staging:
        folder=Path(staging)/'review';folder.mkdir(mode=0o700)
        board.save(folder/'match.png',format='PNG');(folder/'match.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
        _rename_noreplace(folder,target)
    return {'output':str(target),'sheet':str(target/'match.png'),'report':str(target/'match.json'),**report}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    inspect=sub.add_parser('inspect');inspect.add_argument('specification')
    check=sub.add_parser('review');check.add_argument('specification');check.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:
        result=compare(args.specification)[0] if args.command=='inspect' else review(args.specification,args.out)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:print(f'animei shot-match: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
