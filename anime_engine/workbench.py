"""Build an offline, read-only visual workspace for a selected local project."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

from .core import fail, integer
from .project_bundle import _open_contained, _fdstamp, _transfer, _target, _rename_noreplace
from .project_history import _unique_object, _canonical, _digest
from .studio import _revision, _guard, _unchanged, _check_review, _artifact
from .preview import PreviewRange, render_preview, verify_preview
from .rendering import verify_project_mp4
from .workbench_ui import page

FORMAT='animei-workbench-1'
MAX_VIDEO_BYTES=256*1024*1024
MAX_ASSET_BYTES=8*1024*1024
MAX_IMAGE_PIXELS=4_000_000
MAX_ARTIFACTS=12
MAX_EXPLICIT_ARTIFACTS=8
MAX_BUNDLE_BYTES=320*1024*1024
MAX_MANIFEST_BYTES=2*1024*1024
_ASSET_NAME=re.compile(r'artifact-[0-9]{2}\.(?:png|json)\Z')


def _strict_json(data):
    return json.loads(data.decode('utf-8'),object_pairs_hook=_unique_object,
                      parse_constant=lambda x:fail('invalid JSON scalar'))


def _direct(path):
    p=Path(path).absolute()
    if p.is_symlink() or not p.is_file():
        fail('select an existing ordinary local file, not a symlink')
    return p.parent.resolve(strict=True)/p.name


def _read_contained(root,name,limit):
    with _open_contained(root,name) as f:
        stamp=_fdstamp(f)
        if not 0<stamp[2]<=limit:fail('selected file is empty or exceeds workbench size limit')
        raw=f.read(limit+1)
        if len(raw)!=stamp[2] or _fdstamp(f)!=stamp:fail('selected file changed while reading')
    return raw


def _read(path, limit):
    p=_direct(path)
    return _read_contained(p.parent,p.name,limit)


def _copy_video(path,dest):
    p=_direct(path)
    if p.suffix.lower()!='.mp4':fail('select a local MP4 video')
    with _open_contained(p.parent,p.name) as source:
        stamp=_fdstamp(source)
        if not 0<stamp[2]<=MAX_VIDEO_BYTES:fail('video exceeds 256 MiB workbench limit')
        with dest.open('xb') as sink:
            digest=_transfer(source,sink,stamp[2])
        if _fdstamp(source)!=stamp:fail('video changed while copying')
    return {'sha256':digest,'bytes':stamp[2]}


def _copy_artifact(label,path,stage,index,*,contained_root=None):
    if not isinstance(label,str) or not label.strip() or len(label)>100 or any(ord(c)<32 or ord(c)==127 for c in label):
        fail('artifact label must be 1–100 printable characters')
    raw=_read(path,MAX_ASSET_BYTES) if contained_root is None else _read_contained(contained_root,str(path),MAX_ASSET_BYTES)
    ext=Path(path).suffix.lower()
    if ext in ('.png','.jpg','.jpeg'):
        with Image.open(io.BytesIO(raw)) as source:
            if (source.format not in ('PNG','JPEG') or getattr(source,'n_frames',1)!=1 or
                    source.width*source.height>MAX_IMAGE_PIXELS or min(source.size)<1):
                fail('artifact image must be a static PNG/JPEG up to four million pixels')
            # Copy decoded pixels only, never HTML, arbitrary bytes or metadata.
            image=source.convert('RGBA')
        file=f'artifact-{index:02d}.png';image.save(stage/file,format='PNG');kind='image'
    elif ext=='.json':
        value=_strict_json(raw)
        if not isinstance(value,(dict,list)):fail('artifact JSON must contain an object or array')
        file=f'artifact-{index:02d}.json';(stage/file).write_bytes(_canonical(value));kind='json'
    else:fail('artifact must be static PNG/JPEG or JSON; no HTML or scripts')
    info=_artifact(stage,file)
    if info['bytes']>MAX_ASSET_BYTES:fail('normalized artifact exceeds 8 MiB')
    return {'label':label.strip(),'kind':kind,'file':file,'source_sha256':hashlib.sha256(raw).hexdigest(),**info}


def _inventory(root,names):
    entries={};total=0
    for name in names:
        limit=MAX_VIDEO_BYTES if name=='review.mp4' else MAX_MANIFEST_BYTES if name=='index.html' else MAX_ASSET_BYTES
        with _open_contained(root,name) as source:
            stamp=_fdstamp(source);total+=stamp[2]
            if not 0<stamp[2]<=limit or total>MAX_BUNDLE_BYTES:fail('bundle member or aggregate exceeds workbench size limit')
            digest=_transfer(source,None,stamp[2])
            if _fdstamp(source)!=stamp:fail('workbench member changed during hashing')
        entries[name]={'bytes':stamp[2],'sha256':digest}
    return entries


def build(project_path,target,*,review_dir=None,video=None,frame_range=None,divisor=2,cache_mib=0,artifacts=()):
    if sum(v is not None for v in (review_dir,video,frame_range))>1:fail('choose one video source: studio review, full MP4, or generated range')
    if not isinstance(artifacts,(list,tuple)) or len(artifacts)>MAX_EXPLICIT_ARTIFACTS:fail('select up to eight optional artifacts')
    integer(cache_mib,'cache MiB',0,128)
    target=_target(target,folder=True)
    project,revision,stamp=_revision(project_path)
    selections=[]
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.animei-workbench-') as temp:
        stage=Path(temp)/'workbench';stage.mkdir(mode=0o700);media=stage/'review.mp4'
        if review_dir is not None:
            checked=_check_review(review_dir,revision)
            root=Path(review_dir).resolve(strict=True)
            interval=checked['preview']['source_range'];start,end=interval['start'],interval['end'];divisor=checked['preview']['divisor']
            copied=_copy_video(root/'preview.mp4',media)
            if copied!=checked['artifacts']['preview.mp4']:fail('studio preview changed during copy')
            verified=verify_preview(project.path,media,start=start,end=end,divisor=divisor)
            selections.extend((('Story beats','storyboard/sheet.png'),('Storyboard plan','storyboard/plan.json'),('Resource preflight','preflight.json')))
            provenance='Studio review: revision and original artifact fingerprints matched, copied preview fully decoded and timing verified. The review still requires human creative inspection.'
            source_kind='studio-review'
        elif video is not None:
            start,end=0,project.frames
            _copy_video(video,media)
            verified=verify_project_mp4(project.path,media)
            provenance='Operator-selected full MP4: structural stream/timing and full decode matched this project. Source-pixel identity is not established by this check; watch and confirm the selected video.'
            source_kind='selected-full-mp4'
        else:
            if frame_range is None:frame_range=(0,min(project.frames,300,project.fps*10))
            if not isinstance(frame_range,(list,tuple)) or len(frame_range)!=2:fail('range must be two integer project frame indices')
            start,end=frame_range
            PreviewRange(project,start,end,divisor)  # preflight exact existing preview limits
            render_preview(project.path,media,start=start,end=end,divisor=divisor,cache_mib=cache_mib)
            verified=verify_preview(project.path,media,start=start,end=end,divisor=divisor)
            provenance='Fresh project range rendered locally through Animei and independently decoded/timing-verified. Review still requires human creative inspection.'
            source_kind='rendered-range'
        _guard(project,stamp)
        if media.stat().st_size>MAX_VIDEO_BYTES:fail('rendered preview exceeds 256 MiB workbench limit')
        selections.extend(artifacts)
        if len(selections)>MAX_ARTIFACTS:fail('too many workbench artifacts')
        copied_art=[]
        for index,row in enumerate(selections,1):
            if not isinstance(row,(tuple,list)) or len(row)!=2:fail('artifact requires label and explicit file')
            copied_art.append(_copy_artifact(row[0],row[1],stage,index,contained_root=root if review_dir is not None and index<=3 else None))
        if review_dir is not None:
            if _check_review(review_dir,revision)!=checked:fail('studio review changed during workbench build')
            for row,name in zip(copied_art,('storyboard/sheet.png','storyboard/plan.json','preflight.json')):
                if row['source_sha256']!=checked['artifacts'][name]['sha256']:fail('studio artifact changed during copy')
        _guard(project,stamp)
        data={'format':FORMAT,'project':project.path.name,'revision':revision,'size':list(project.size),
              'fps':project.fps,'frames':project.frames,'range':{'start':start,'end':end},
              'video_size':verified['size'],'audio':verified['audio'],
              'shots':[shot.summary() for shot in project.shots],'artifacts':copied_art,
              'provenance':provenance,'source_kind':source_kind}
        (stage/'index.html').write_text(page(data),encoding='utf-8')
        names=['index.html','review.mp4',*[row['file'] for row in copied_art]]
        report={**data,'verification':verified,'files':_inventory(stage,names),
                'human_visual_review_required':True,'browser_frame_seek':'Timeline-addressed; exact native presentation depends on browser decoder.'}
        report['bundle_sha256']=_digest(report)
        payload=_canonical(report)
        if len(payload)>MAX_MANIFEST_BYTES:fail('workbench manifest exceeds 2 MiB')
        (stage/'workbench.json').write_bytes(payload)
        _guard(project,stamp);_unchanged(project.path,revision)
        _rename_noreplace(stage,target)
    return {'output':str(target),'entry':str(target/'index.html'),'bundle_sha256':report['bundle_sha256'],'range':data['range'],'source_kind':source_kind}


def verify(directory):
    root=Path(directory).absolute()
    if root.is_symlink() or not root.is_dir():fail('select an ordinary local workbench folder')
    root=root.resolve(strict=True)
    report=_strict_json(_read(root/'workbench.json',MAX_MANIFEST_BYTES))
    if not isinstance(report,dict) or report.get('format')!=FORMAT:fail('invalid workbench manifest')
    expected=report.pop('bundle_sha256',None)
    if expected!=_digest(report):fail('workbench manifest fingerprint mismatch')
    artifacts=report.get('artifacts');files=report.get('files')
    if not isinstance(artifacts,list) or len(artifacts)>MAX_ARTIFACTS or not isinstance(files,dict):fail('invalid artifact inventory')
    names=['index.html','review.mp4']
    for row in artifacts:
        if not isinstance(row,dict) or not isinstance(row.get('file'),str) or not _ASSET_NAME.fullmatch(row['file']):fail('invalid local artifact name')
        names.append(row['file'])
    if len(set(names))!=len(names) or set(names)!=set(files):fail('workbench inventory does not match expected local outputs')
    if files!=_inventory(root,names):fail('workbench artifact bytes changed; regenerate review')
    return {'valid':True,'files':len(names),'bundle_sha256':expected,'note':'Integrity only; source may have changed since this offline review was built.'}


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if argv and argv[0]=='verify':
        p=argparse.ArgumentParser(description='Verify a generated workbench bundle');p.add_argument('directory');a=p.parse_args(argv[1:])
        action=lambda:verify(a.directory)
    else:
        p=argparse.ArgumentParser(description=__doc__);p.add_argument('project');p.add_argument('--out',required=True)
        group=p.add_mutually_exclusive_group();group.add_argument('--review-dir');group.add_argument('--video');group.add_argument('--range',dest='frame_range',nargs=2,type=int,metavar=('START','END'))
        p.add_argument('--divisor',type=int,choices=(1,2,4),default=2);p.add_argument('--cache-mib',type=int,default=0)
        p.add_argument('--artifact',nargs=2,action='append',default=[],metavar=('LABEL','FILE'));a=p.parse_args(argv)
        action=lambda:build(a.project,a.out,review_dir=a.review_dir,video=a.video,frame_range=a.frame_range,divisor=a.divisor,cache_mib=a.cache_mib,artifacts=a.artifact)
    try:
        result=action();print(json.dumps(result,indent=2,ensure_ascii=False));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError,Image.DecompressionBombError) as exc:
        print(f'animei workbench: {exc}',file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
