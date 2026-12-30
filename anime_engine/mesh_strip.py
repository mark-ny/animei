"""Compile artist-defined cross-section strips into bounded weighted deformation meshes."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageChops
from .core import Scene, IDENTITY, fail, integer, number, matrix, multiply
from .project_history import _direct_json, _canonical
from .rig import cross, point
from .timeline import read_manifest, _stamp, MAX_MANIFEST_BYTES

MAX_SECTIONS=64
MAX_COLUMNS=9
MAX_TEST_POSES=128


def _point(p,size,label):
    if not isinstance(p,list) or len(p)!=2:fail(f"{label} requires [x,y]")
    return [number(v,label,0,bound) for v,bound in zip(p,size)]


def _json_pose(scene,rotations):
    # Same local matrix and parent composition as Scene.world_matrices;
    # evaluate artist test rotations on the neutral bind without altering or
    # duplicating source scene JSON or re-decoding images for each pose.
    local={l['id']:dict(l['track'].base) for l in scene.layers}
    for ident,angle in rotations.items():
        if ident not in local:fail(f"test pose references unknown control {ident}")
        local[ident]['rotation']=number(angle,'test rotation',-360,360)
    world={}
    def resolve(ident):
        if ident in world:return world[ident]
        layer=scene.ids[ident];m=matrix(local[ident],layer['pivot'])
        if layer['parent'] is not None:m=multiply(resolve(layer['parent']),m)
        world[ident]=m;return m
    for ident in local:resolve(ident)
    return world


def strip_mesh(scene,spec):
    if (not isinstance(spec,dict) or not {'version','layer','sections','columns'}<=set(spec)<={'version','layer','sections','columns','anchors','test_poses'} or
            type(spec['version']) is not int or spec['version']!=1):fail('mesh-strip requires version 1, layer, sections and columns')
    ident=spec['layer']
    if not isinstance(ident,str) or ident not in scene.ids:fail('mesh-strip needs an existing scene asset layer')
    if 'asset' not in scene.ids[ident] or 'mesh' in scene.ids[ident]:fail('mesh-strip layer must have one ordinary asset and no existing mesh')
    size=scene.ids[ident]['asset'].size
    if any(abs(x-y)>1e-8 for x,y in zip(scene.bind[ident],IDENTITY)):
        fail('strip artwork must have identity registration in the bind pose')
    controls={l['id'] for l in scene.layers if not any(key in l for key in ('asset','cels','mouths'))}
    cols=integer(spec['columns'],'strip columns',2,MAX_COLUMNS)
    sections=spec['sections']
    if not isinstance(sections,list) or not 2<=len(sections)<=MAX_SECTIONS:fail('mesh-strip requires 2–64 cross-sections')
    verts=[];weights=[];triangles=[]
    for row in sections:
        if not isinstance(row,dict) or set(row)!={'left','right','weights'}:fail('cross-section requires left, right and weights')
        left=_point(row['left'],size,'left');right=_point(row['right'],size,'right')
        if math.dist(left,right)<1:fail('strip section width too small')
        w=row['weights']
        if not isinstance(w,dict) or not 1<=len(w)<=4 or not set(w)<=controls or ident in w:fail('invalid strip bone weights')
        w={key:number(value,'bone weight',0,1) for key,value in w.items()}
        if abs(sum(w.values())-1)>1e-5:fail('strip bone weights must sum to one')
        for i in range(cols):
            t=i/(cols-1);verts.append([left[0]+(right[0]-left[0])*t,left[1]+(right[1]-left[1])*t]);weights.append(dict(w))
    signs=[]
    for r in range(len(sections)-1):
        for c in range(cols-1):
            a=r*cols+c;b=a+1;d=(r+1)*cols+c;e=d+1
            pair=([a,b,e],[a,e,d]) if (r+c)%2==0 else ([a,b,d],[b,e,d])
            for t in pair:
                area=cross(*(verts[v] for v in t))
                if abs(area)<1e-5:fail('degenerate strip triangle')
                signs.append(area>0);triangles.append(t)
    if any(sign!=signs[0] for sign in signs):fail('strip sections cross or reverse winding')
    mesh={'vertices':verts,'triangles':triangles,'weights':weights}
    anchors=spec.get('anchors',[])
    if not isinstance(anchors,list) or len(anchors)>16:fail('strip supports at most 16 joint anchors')
    resolved=[];seen=set()
    for entry in anchors:
        if (not isinstance(entry,dict) or set(entry)!={'id','section','column','control','point'} or
                not isinstance(entry['id'],str) or not entry['id'] or entry['id'] in seen or
                not isinstance(entry['control'],str) or entry['control'] not in controls):fail('invalid strip anchor')
        seen.add(entry['id']);r=integer(entry['section'],'anchor section',0,len(sections)-1);c=integer(entry['column'],'anchor column',0,cols-1)
        v=r*cols+c;p=_point(entry['point'],size,'anchor coordinate')
        if math.dist(verts[v],p)>1e-6 or math.dist(scene.ids[entry['control']]['pivot'],p)>1e-6:
            fail('strip anchor vertex and control pivot must match declared bind position')
        resolved.append({**entry,'vertex':v})
    tests=spec.get('test_poses',[])
    if (not isinstance(tests,list) or len(tests)>MAX_TEST_POSES or
            any(not isinstance(row,dict) or not set(row)<=controls for row in tests)):fail('invalid strip test poses; rotations must name null controls')
    return ident,mesh,resolved,tests


def _verify(scene,ident,anchors,test_poses):
    mesh=scene.ids[ident]['mesh']
    neutral=mesh.deform(0,ident,scene.bind,scene.bind,IDENTITY);mesh.check_pose(neutral)
    # Actual engine rasterization at bind, not approximate bounding box.
    patch=mesh.rasterize(neutral,scene.size)
    if patch is None:fail('strip bind raster is empty')
    actual=Image.new('L',scene.size);actual.paste(patch[0].getchannel('A'),patch[1]);expected=mesh.image.getchannel('A')
    if expected.size!=scene.size:fail('strip artwork must be registered full-canvas')
    diff=ImageChops.difference(actual,expected)
    if diff.getextrema()[1]>2:fail('strip does not completely cover source artwork in bind raster')
    minimum=float('inf');max_gap=0.;checks=0
    for row in [{}]+test_poses:
        pose=_json_pose(scene,row);dest=mesh.deform(0,ident,pose,scene.bind,IDENTITY)
        try:mesh.check_pose(dest)
        except ValueError as exc:raise ValueError(f'{exc} at strip test rotations {row}') from exc
        for tri in mesh.triangles:
            minimum=min(minimum,abs(cross(*(dest[i] for i in tri))/cross(*(mesh.vertices[i] for i in tri))))
        for a in anchors:
            gap=math.dist(dest[a['vertex']],point(pose[a['control']],*a['point']))
            max_gap=max(max_gap,gap)
            if gap>0.001:fail(f'strip joint anchor {a["id"]} drift {gap:.3f}px at test pose {row}')
            checks+=1
    return {'valid':True,'vertices':len(mesh.vertices),'triangles':len(mesh.triangles),'poses_checked':len(test_poses)+1,
            'min_triangle_area_ratio':minimum,'bind_alpha_max_difference':diff.getextrema()[1],
            'joint_anchor_checks':checks,'max_joint_gap_px':max_gap}


def author(scene_path,spec_path,target):
    scene_path=_direct_json(scene_path);spec_path=_direct_json(spec_path)
    target=_direct_json(target,root=scene_path.parent,existing=False)
    scene_stamp,spec_stamp=_stamp(scene_path),_stamp(spec_path)
    document=read_manifest(scene_path)
    scene=Scene(scene_path);spec=read_manifest(spec_path);ident,mesh,anchors,test_poses=strip_mesh(scene,spec)
    asset_stamps={p:_stamp(p) for p in scene.assets}
    # Existing neutral rig remains intact, except the explicitly selected
    # artwork layer receives the new weighted mesh definition.
    for row in document['layers']:
        if row['id']==ident:row['mesh']=mesh
    payload=_canonical(document)
    if len(payload)>MAX_MANIFEST_BYTES:fail('compiled strip scene exceeds 1 MiB')
    with tempfile.NamedTemporaryFile(dir=scene_path.parent,prefix='.mesh-strip-',suffix='.json',delete=False) as stream:
        temporary=Path(stream.name)
        try:
            stream.write(payload);stream.flush();os.fsync(stream.fileno());checked=Scene(temporary)
            report=_verify(checked,ident,anchors,test_poses)
            if (_stamp(scene_path)!=scene_stamp or _stamp(spec_path)!=spec_stamp or
                    any(_stamp(p)!=stamp for p,stamp in asset_stamps.items())):
                fail('source scene, artwork or strip specification changed; retry')
            os.link(temporary,target)
        finally:temporary.unlink(missing_ok=True)
    return {'output':str(target),'layer':ident,**report}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('scene');parser.add_argument('spec');parser.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:
        print(json.dumps(author(args.scene,args.spec,args.out),indent=2,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as exc:
        print(f'animei mesh-strip: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
