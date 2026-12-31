"""Original observatory story ending: the capsule wakes the arch's carved beacon."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageChops

from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.registered_ora import _snapshot, _png
from examples import courier_signal_cutaway as signal
from examples import courier_placement_reaction_story as story
from examples import courier_reaction_portrait as portrait

FPS=24
SIZE=(1080,1920)
ENDING=54
FRAMES=signal.FRAMES+ENDING
CUTS=signal.CUTS+[signal.FRAMES]
DIAMOND_YS=(1095,1025,955,885,815,745)
FACE_NAMES=('finale-relief.png','finale-lift.png')
FACE_IDS={'head','head-art','face-art'}
REVIEW=(245,246,250,255,259,264,268,273,278,284,290,299)


def sha(b):return hashlib.sha256(b).hexdigest()


def freeze_pose(doc, scene, close):
    """Freeze evaluated terminal stance without changing bind/rest transforms."""
    result=copy.deepcopy(doc)
    if scene.frames!=126 or scene.ik or close.frames!=96:
        raise ValueError("expected original grounded reaction stage")
    result['canvas']['duration']=ENDING/FPS
    last=(scene.frames-1)/FPS
    for r in result['layers']:
        # Preserve base local transforms: skin bind matrices must stay intact.
        if r.get('keyframes'):
            r['keyframes']=[{'t':0,**scene.ids[r['id']]['track'].evaluate(last)}]
        if r.get('cels'):
            selected=[c for c in r['cels'] if c['t']<=last]
            r['cels']=[{'t':0,'asset':selected[-1]['asset']}]
    rows=signal.rows(result)
    terminal=close.world_matrices((close.frames-1)/FPS)[0]['head']
    angle=math.degrees(math.atan2(terminal[1],terminal[0]))
    # First face matches the original last close smile and roll. The eyes
    # lift before the crest wakes, instead of snapping to a new body pose.
    head=rows['head'];head['keyframes'][0]['rotation']=angle
    head['keyframes'] += [
        {'t':10/FPS,'rotation':angle,'ease':'smooth'},
        {'t':24/FPS,'rotation':2.0,'ease':'smooth'},
        {'t':38/FPS,'rotation':1.3,'ease':'smooth'},
        {'t':ENDING/FPS,'rotation':1.3,'ease':'smooth'}]
    rows['face-art']['cels']=[
        {'t':0,'asset':FACE_NAMES[0]},{'t':13/FPS,'asset':FACE_NAMES[1]}]
    # Capsule was visibly lit in the previous edit; keep it glowing.
    light=rows['stage-seated-light']
    light['keyframes']=[{'t':0,'opacity':.88},
        signal.key(8,.99),signal.key(22,.80),signal.key(40,.88),signal.key(ENDING,.88)]
    # The final shot widens slightly to frame the whole arch. Every layer
    # shares one virtual camera; no independent picture zoom or morph.
    result['camera']={'transform':{'scale':1.015},'keyframes':[
        {'t':0,'scale':1.015},{'t':ENDING/FPS,'scale':1,'ease':'smooth'}]}
    return result


def arch_point(x,y):
    """Existing authored native arch registration (local crop y=131)."""
    return (1.27*x-90,1.27*y-190-131)


def glow_texture(source, polygons, *,width=4,solid=False,radius=10):
    """Draw original inlay emission, keep actual stone/plant occlusion.

    A low-amplitude amber halo is clipped to stone, while narrow path cores
    are confined to the authored surface. This remains editable 2D ink.
    """
    source=source.convert('RGBA')
    mask=Image.new('L',source.size)
    draw=ImageDraw.Draw(mask)
    for p in polygons:
        if solid:draw.polygon(p,fill=225)
        else:draw.line(p+[p[0]],fill=236,width=width,joint='curve')
    # Green foreground leaves must not acquire glowing marks.
    rgb=source.load()
    def stone(x,y):
        r,g,b,a=rgb[x,y]
        return a if r>=g-14 and b<=g+4 and r>=70 else 0
    rect=mask.getbbox()
    if not rect:raise ValueError("empty inlay geometry")
    l,t,r,b=rect
    support=Image.new('L',source.size)
    s=support.load()
    pad=radius*4
    for y in range(max(0,t-pad),min(source.height,b+pad)):
        for x in range(max(0,l-pad),min(source.width,r+pad)):
            s[x,y]=stone(x,y)
    core=ImageChops.multiply(mask,support)
    blur=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(radius)),support)
    # A dim halo preserves ink grain and keeps the glow on the actual stone.
    warm=Image.new('RGBA',source.size,(241,175,92,0))
    warm.putalpha(blur.point(lambda a:min(96,round(a*.85))))
    hot=Image.new('RGBA',source.size,(255,222,151,0));hot.putalpha(core)
    warm.alpha_composite(hot)
    if not warm.getbbox():raise ValueError("no registered stone emission")
    return warm


def pillar_light(arch,y):
    if arch.size!=(1080,1361) or y not in DIAMOND_YS:
        raise ValueError("wrong arch dimensions or engraved row")
    polygons=[]
    # These are the exact incised band diamonds in the original stage path
    # recipe, not floating projected shapes. Occluded leaves stay intact.
    for x in (215,751):
        polygons.append([arch_point(a,b) for a,b in ((x,y-9),(x+8,y),(x,y+9),(x-8,y))])
    return glow_texture(arch,polygons,width=3,radius=8)


def crest_light(arch):
    if arch.size!=(1080,1361) or arch.getpixel((545,160))!=(146,153,120,255):
        raise ValueError("unexpected original crest registration")
    star=[(500,345),(507,369),(525,378),(507,383),(500,413),(493,383),(475,378),(493,369)]
    # Slight inward inset retains the original dark border on the plaque.
    p=[arch_point(500+(x-500)*.85,378+(y-378)*.85) for x,y in star]
    return glow_texture(arch,[p],solid=True,radius=18)


def sprite_row(out,name,picture,z,keys,offset=(0,0),parent=None):
    bounds=picture.getchannel('A').getbbox()
    if not bounds:raise ValueError("empty finale asset")
    # Preserve authored coordinates while bounding transparent backing.
    bounds=(max(0,bounds[0]-2),max(0,bounds[1]-2),
            min(picture.width,bounds[2]+2),min(picture.height,bounds[3]+2))
    picture.crop(bounds).save(out/(name+'.png'))
    row={'id':name,'asset':name+'.png','z':z,
         'transform':{'x':bounds[0]+offset[0],'y':bounds[1]+offset[1],'opacity':keys[0][1]},
         'keyframes':[signal.key(f,o) for f,o in keys]}
    if parent:row['parent']=parent
    return row


def actor_faces(close,wide,directory):
    close_rows={r['id']:r for r in json.loads(close.path.read_text())['layers']}
    end=(close.frames-1)/FPS
    original={k+'-art':[c for c in close_rows[k+'-art']['cels'] if c['t']<=end][-1]['asset']
            for k in ('eyes','brows','mouth')}
    wide_head=_png((directory/'head-upright.png').read_bytes(),SIZE)
    story.registered_face(close.root,original,portrait.CROPS,wide_head).save(directory/FACE_NAMES[0])
    # Author an upper gaze using the existing original eye geometry and
    # separate lifted brow drawing. Keep the exact signed-off relief mouth.
    a=portrait.Art(2)
    with tempfile.TemporaryDirectory(dir=directory.parent,prefix=".finale-face-") as td:
        td=Path(td)
        for k,img in [('eyes',portrait.eyes(a,'front','rise')),('brows',portrait.brows(a,'front','lift'))]:
            a.finish(img).crop(portrait.CROPS[k]).save(td/(k+'.png'))
        (td/'mouth.png').write_bytes((close.root/original['mouth-art']).read_bytes())
        story.registered_face(td,{'eyes-art':'eyes.png','brows-art':'brows.png','mouth-art':'mouth.png'},
                              portrait.CROPS,wide_head).save(directory/FACE_NAMES[1])
    if (directory/FACE_NAMES[0]).read_bytes()==(directory/FACE_NAMES[1]).read_bytes():
        raise ValueError("expected a visibly distinct lifted gaze")


def add_beacon(doc,directory):
    arch=Image.open(directory/'stage-arch.png').convert('RGBA')
    # A rising relay: six existing pairs of carved diamonds illuminate
    # from the bases toward the top, then the keystone settles.
    for i,y in enumerate(DIAMOND_YS):
        start=3+i*3
        keys=[(0,0),(start,0),(start+7,.90),(start+13,.58),(ENDING,.58)]
        doc['layers'].append(sprite_row(directory,f'beacon-pillar-{i+1}',pillar_light(arch,y),-14.8,keys,(0,131)))
    doc['layers'].append(sprite_row(directory,'beacon-crest',crest_light(arch),-14.7,
        [(0,0),(23,0),(33,1),(42,.84),(ENDING,.84)],(0,131)))
    # The small actual capsule glyph shares the same source palette and
    # sits at the existing pin. Retain its high-contrast engraved outline.
    capsule=Image.open(directory/'capsule-art.png').convert('RGBA')
    if capsule.size!=SIZE:raise ValueError("unexpected capsule registration")
    shape=[(800,1304),(810,1314),(800,1324),(790,1314)]
    doc['layers'].append(sprite_row(directory,'beacon-capsule',glow_texture(capsule,[shape],
        solid=True,radius=4),11.1,[(0,.62),(8,.92),(20,.75),(ENDING,.62)],parent='capsule-control'))


def revised_project(doc,path):
    result=copy.deepcopy(doc)
    if [s['id'] for s in result['shots']]!=['wide-setup','close-seat-release','wide-settle',
        'close-check','capsule-signal','close-relief']:
        raise ValueError("unexpected preceding signal story")
    result['shots'].append({'id':'observatory-beacon','scene':path,'start':0,'end':ENDING})
    return result


def assemble(source,output):
    target=_target(output,folder=True);source=Path(source).resolve();p=Project(source)
    if (p.frames,p.fps,p.size)!=(signal.FRAMES,FPS,SIZE) or p.summary()['cuts']!=signal.CUTS or p.audio or p.audio_clips:
        raise ValueError("expected original v0.45 signal story")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-beacon-') as td:
        out=Path(td)/'story';out.mkdir()
        snapshots={}
        for shot in p.shots:
            if shot.scene_path in snapshots:continue
            path,doc,size,blobs=_snapshot(shot.scene_path)
            dest=out/path.parent.relative_to(source.parent);dest.mkdir(parents=True,exist_ok=True)
            for name,data in blobs.items():
                dst=dest/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
            snapshots[path]=blobs
        wide=Scene(p.shots[2].scene_path);close=Scene(p.shots[-1].scene_path)
        directory=out/wide.path.parent.relative_to(source.parent)
        new=freeze_pose(json.loads(wide.path.read_text()),wide,close)
        actor_faces(close,wide,directory);add_beacon(new,directory)
        final_scene=directory/'observatory-beacon-finale.json';story.write_json(final_scene,new)
        path=out/'project.json'
        story.write_json(path,revised_project(json.loads(source.read_text()),final_scene.relative_to(out).as_posix()))
        revised=Project(path);stage=Scene(final_scene)
        if revised.frames!=FRAMES or revised.summary()['cuts']!=CUTS:raise ValueError("finale frame clock differs")
        old_m,old_op=wide.world_matrices((wide.frames-1)/FPS)
        checked=0
        for f in range(ENDING):
            m,op=stage.world_matrices(f/FPS)
            for k in old_m:
                if k in FACE_IDS or k=='stage-seated-light':continue
                if old_m[k]!=m[k] or old_op[k]!=op[k]:
                    raise ValueError(f"planted pose/seat drift: {k} at {f}")
                checked+=1
        if stage.bind!= {**wide.bind,**{k:v for k,v in stage.bind.items() if k not in wide.bind}}:
            raise ValueError("original mesh rest matrices changed")
        unchanged=[]
        for f in (0,43,44,71,72,125,126,161,162,185,186,245):
            if p.frame(f).tobytes()!=revised.frame(f).tobytes():
                raise ValueError(f"earlier native frame changed at {f}")
            unchanged.append(f)
        # Actual native crest contribution, and exact stable physical pose.
        crest=stage.ids['beacon-crest']['track']
        if crest.evaluate(22/FPS)['opacity'] or crest.evaluate(33/FPS)['opacity']!=1:
            raise ValueError('incorrect authored crest timing')
        a=stage.frame(22);b=stage.frame(33)
        # Compare crop at physical crest location (world y=291, camera weak).
        box=(500,250,590,340)
        if a.crop(box).tobytes()==b.crop(box).tobytes():
            raise ValueError("expected native visible light response")
        for path0,blobs in snapshots.items():
            if any((path0.parent/name).read_bytes()!=data for name,data in blobs.items()):
                raise ValueError("original source changed")
        report={'frames':FRAMES,'cuts':CUTS,'unchanged_actual_native_samples':unchanged,
            'planted_rig_and_prop_layer_checks':checked,'mesh_bind_preserved':True,
            'authored_crest_visible':True,'finale_frames':ENDING,
            'source_note':'Original editable limited 2D sequence. Artistic judgment remains necessary.'}
        story.write_json(out/'beacon-report.json',report);_rename_noreplace(out,target)
    return target/'project.json'


def rebuild(output):
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-beacon-source-') as td:
        return assemble(signal.rebuild(Path(td)/'previous'),target)


def decoded_sheet(video,target):
    target=_target(target,folder=True)
    if target.suffix.lower()!='.png':raise ValueError("choose a fresh PNG")
    frames=REVIEW; sheet=Image.new('RGB',(4*270,3*504),'#192229');d=ImageDraw.Draw(sheet)
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
                       '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    count=0;hashes={}
    try:
        while True:
            data=p.stdout.read(SIZE[0]*SIZE[1]*3)
            if not data:break
            if len(data)!=SIZE[0]*SIZE[1]*3 or count>=FRAMES:
                raise ValueError("unexpected decoded frame count or geometry")
            if count in frames:
                i=frames.index(count);x=(i%4)*270;y=(i//4)*504
                tile=Image.frombytes('RGB',SIZE,data);tile.thumbnail((270,480),Image.Resampling.LANCZOS)
                sheet.paste(tile,(x,y));d.text((x+5,y+484),f'Frame {count:03d}',fill='white')
                hashes[str(count)]=sha(data)
            count+=1
        p.stdout.close()
        if p.wait(timeout=30) or count!=FRAMES:raise ValueError("incomplete native decode")
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-beacon-sheet-') as td:
        path=Path(td)/'sheet.png';sheet.save(path);_rename_noreplace(path,target)
    return {'decoded_frames':count,'native_rgb24_sample_sha256':hashes,'sheet_sha256':sha(target.read_bytes())}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('build');b.add_argument('out')
    a=sub.add_parser('assemble');a.add_argument('project');a.add_argument('out')
    s=sub.add_parser('sheet');s.add_argument('video');s.add_argument('out')
    args=p.parse_args(argv)
    if args.cmd=='sheet':print(json.dumps(decoded_sheet(args.video,args.out),indent=2))
    else:print(rebuild(args.out) if args.cmd=='build' else assemble(args.project,args.out))


if __name__=='__main__':main()
