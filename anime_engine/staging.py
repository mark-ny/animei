"""Non-destructive local staging: layer depth groups, props and camera framing."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from .core import Scene,fail,number,MAX_TOTAL_PIXELS
from .registration import _png
from .project_history import _direct_json,_canonical
from .timeline import read_manifest,_stamp,MAX_MANIFEST_BYTES

_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z')


def _id(value,label):
    if not isinstance(value,str) or not _ID.fullmatch(value):fail(f'{label} must be a local ID')
    return value


def stage_scene(source,stage,target):
    source,stage=_direct_json(source),_direct_json(stage)
    source_stamp,stage_stamp=_stamp(source),_stamp(stage)
    target=_direct_json(target,root=source.parent,existing=False)
    base=read_manifest(source);original=Scene(source);config=read_manifest(stage)
    if (not isinstance(config,dict) or not {'version','groups','layers'}<=set(config)<={'version','groups','layers','remove','camera'} or
            type(config['version']) is not int or config['version']!=1):fail('stage requires version 1, groups, layers, optional remove and camera')
    remove=config.get('remove',[])
    if not isinstance(remove,list) or any(not isinstance(i,str) for i in remove) or len(set(remove))!=len(remove):fail('invalid stage removal list')
    ids=set(original.ids)
    for name in remove:
        if (name not in ids or 'asset' not in original.ids[name] or 'mesh' in original.ids[name] or
                any(row.get('parent')==name or row.get('alpha_matte')==name for row in base['layers']) or
                any(name in weights for l in original.layers if 'mesh' in l for weights in (l['mesh'].weights or []))):
            fail('stage can remove only an explicitly named independent artwork layer')
    groups=config['groups'];layers=config['layers']
    if not isinstance(groups,list) or not 1<=len(groups)<=16 or not isinstance(layers,list) or not 1<=len(layers)<=32:
        fail('stage requires 1–16 depth groups and 1–32 artwork layers')
    result=[row for row in base['layers'] if row['id'] not in remove]
    declared=set();group_ids=set()
    for row in groups:
        if not isinstance(row,dict) or not {'id'}<=set(row)<={'id','transform','keyframes'}:fail('invalid stage depth group')
        name=_id(row['id'],'depth group')
        if name in ids or name in declared:fail('duplicate stage or rig ID')
        declared.add(name);group_ids.add(name);group={'id':name}
        if 'transform' in row:group['transform']=row['transform']
        if 'keyframes' in row:group['keyframes']=row['keyframes']
        result.append(group)
    if len(result)+len(layers)>100:fail('staged scene exceeds 100 nodes')
    stamps={p:_stamp(p) for p in original.assets};drawings=set()
    for row in layers:
        if not isinstance(row,dict) or not {'id','asset','group','z'}<=set(row)<={'id','asset','group','z','transform','keyframes'}:
            fail('stage layer requires id, asset, depth group and z')
        name=_id(row['id'],'stage layer')
        if name in ids or name in declared:fail('duplicate stage or rig ID')
        group=_id(row['group'],'stage group')
        if group not in group_ids:fail('unknown stage depth group')
        if not isinstance(row['asset'],str):fail('stage artwork must be a local PNG path')
        drawings.add(row['asset'])
        if len(drawings)*original.width*original.height>MAX_TOTAL_PIXELS:fail('stage exceeds source pixel validation budget')
        image,path,stamp=_png(source.parent,row['asset'])
        if image.size!=original.size:fail('stage artwork must match scene canvas registration')
        del image;stamps[path]=stamp;declared.add(name)
        layer={'id':name,'asset':row['asset'],'parent':group,'z':number(row['z'],'stage depth',-10000,10000)}
        if 'transform' in row:layer['transform']=row['transform']
        if 'keyframes' in row:layer['keyframes']=row['keyframes']
        result.append(layer)
    base['layers']=result
    if 'camera' in config:
        camera=config['camera']
        if not isinstance(camera,dict) or not set(camera)<={'transform','keyframes'}:fail('camera supports transform and keyframes')
        base['camera']=camera
    payload=_canonical(base)
    if len(payload)>MAX_MANIFEST_BYTES:fail('staged scene exceeds 1 MiB')
    with tempfile.NamedTemporaryFile(dir=source.parent,prefix='.stage-',suffix='.json',delete=False) as stream:
        temp=Path(stream.name)
        try:
            stream.write(payload);stream.flush();os.fsync(stream.fileno());checked=Scene(temp)
            if checked.size!=original.size or checked.frames!=original.frames or checked.fps!=original.fps:fail('stage changed source scene timing/canvas')
            if _stamp(source)!=source_stamp or _stamp(stage)!=stage_stamp or any(_stamp(p)!=v for p,v in stamps.items()):
                fail('stage input changed during compilation')
            os.link(temp,target)
        finally:temp.unlink(missing_ok=True)
    return {'output':str(target),'valid':True,'frames':checked.frames,'fps':checked.fps,'size':list(checked.size),'layers':len(checked.layers),
            'stage_groups':[g['id'] for g in groups],'stage_layers':[l['id'] for l in layers],'removed':remove,
            'retained_rig_nodes':len(original.layers)-len(remove)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('scene');parser.add_argument('stage');parser.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:print(json.dumps(stage_scene(args.scene,args.stage,args.out),indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:print(f'animei staging: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
