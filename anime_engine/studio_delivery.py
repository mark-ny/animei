"""Build one local range review, native editor handoff and optional source backup."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave
import zipfile

from . import editor_handoff, lossless_master, project_bundle
from .audio_edit import _revision
from .core import fail, integer
from .preview import PreviewRange, render_preview, verify_preview
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .shot_replace import _project_snapshot, _read, _transfer_files
from .rendering import probe

FORMAT='animei-studio-delivery-1'
REPORT='delivery.json'
PREVIEW='preview.mp4'
HANDOFF='editor'
BACKUP='source.zip'
MAX_PREVIEW_BYTES=64*1024*1024
DECODE_TIMEOUT=60
EDITOR_LIMITS={
    'cue-sheet.json':MAX_RECORD_BYTES,
    'frame-map.csv':MAX_RECORD_BYTES,
    'markers.csv':MAX_RECORD_BYTES,
    'master/master.json':MAX_RECORD_BYTES,
    'master/master.mov':lossless_master.MAX_MOVIE_BYTES,
}


def _limits(include_source):
    if type(include_source) is not bool:fail('include_source must be boolean')
    result={PREVIEW:MAX_PREVIEW_BYTES,**{f'{HANDOFF}/{n}':v for n,v in EDITOR_LIMITS.items()}}
    if include_source:result[BACKUP]=project_bundle.MAX_ARCHIVE_BYTES
    return result


def _layout(root, include_source):
    expected={REPORT,PREVIEW,HANDOFF}
    if include_source:expected.add(BACKUP)
    editor_handoff._root(root,expected)
    editor_handoff._root(root/HANDOFF,('cue-sheet.json','frame-map.csv','markers.csv','master'))
    editor_handoff._root(root/HANDOFF/'master',('master.json','master.mov'))


def _inventory(root, include_source, copy=None):
    files={}
    for name,limit in _limits(include_source).items():
        dest=None
        if copy is not None:
            dest=copy/name;dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        files[name]=editor_handoff._member(root,name,limit,dest)
    return files


def _decoded_digest(path,stream,expected_bytes):
    # Limit output to the expected decoded size derived from an independently
    # validated bounded preview. Stream in 1 MiB chunks, never capture a movie.
    args=lossless_master._decode_args(path)
    if stream=='video':
        args+=['-map','0:v:0','-vsync','0','-c:v','rawvideo','-threads','1','-pix_fmt','rgb24','-f','rawvideo','-']
    else:args+=['-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-']
    digest=hashlib.sha256();remaining=expected_bytes
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=errors,stdin=subprocess.DEVNULL,bufsize=0) as proc:
            pool=ThreadPoolExecutor(max_workers=1)
            try:
                while remaining:
                    n=min(1024*1024,remaining)
                    data=pool.submit(lossless_master._read_exact,proc.stdout,n).result(timeout=DECODE_TIMEOUT)
                    if len(data)!=n:fail('preview decoded byte count is too short')
                    digest.update(data);remaining-=n
                if pool.submit(proc.stdout.read,1).result(timeout=DECODE_TIMEOUT) or proc.wait(timeout=DECODE_TIMEOUT)!=0:
                    fail('preview has extra decoded bytes or decoder error')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                pool.shutdown(wait=True)
    return {'bytes':expected_bytes,'sha256':digest.hexdigest()}


def _preview(project,path,start,end,divisor):
    # The existing verifier validates actual H.264/AAC frame/sample clocks
    # and independently decodes the complete interval.
    validation=verify_preview(project,path,start=start,end=end,divisor=divisor)
    w,h=validation['size'];n=validation['decoded_frames']
    rgb=_decoded_digest(path,'video',w*h*3*n)
    audio=None
    if validation['audio']:
        sounds=[s for s in probe(path,mp4_only=True)['streams'] if s['codec_type']=='audio']
        if len(sounds)!=1 or sounds[0]['channels'] not in (1,2):fail('unsupported preview audio channel count')
        channels=sounds[0]['channels']
        audio={'channels':channels,**_decoded_digest(path,'audio',validation['decoded_audio_samples']*channels*2)}
    return {'verification':validation,'decoded_rgb24':rgb,'decoded_pcm16':audio}


def _backup_index(archive,work,expected):
    stage=work/'restored';stage.mkdir(mode=0o700)
    record,_=project_bundle._stage(archive,stage)
    if record['manifest']!=expected['manifest'] or record['files']!=expected['files']:
        fail('source backup closure differs from reviewed source')
    return {'bundle_sha256':record['sha256'],'files':len(record['files'])},stage/record['manifest']


def _report(cue,preview,backup,include_source,files,divisor):
    evidence=preview['verification']; native=cue['media']['verified']
    if evidence['decoded_frames']!=native['decoded_frames'] or evidence['audio_timeline_samples']!=native['decoded_audio_samples']:
        fail('preview/native master frame or PCM presentation lengths disagree')
    result={'format':FORMAT,'status':'technical_delivery_verified',
            'source':cue['source'],'range':cue['range'],'preview_divisor':divisor,
            'pixel_format':cue['media']['pixel_format'],'preview':preview,
            'editor':{'cue_sheet_sha256':cue['sha256'],'master_report_sha256':cue['master_report_sha256'],
                      'verified':native,'alpha_mode':cue['media']['alpha_mode']},
            'include_source':include_source,'backup':backup,'files':files,
            'human_visual_audio_review_required':True,
            'notes':['Preview is lossy H.264/AAC, cannot represent authored alpha; use native RGBA master for alpha.',
                     'Editor master contains exact baked RGB/RGBA and normalized PCM, not separate editable shot/audio tracks.',
                     'Source backup includes the complete referenced project, only when explicitly selected.',
                     'Verification compares freshly rendered preview decoded bytes; differing FFmpeg/Pillow builds can require regeneration.',
                     'No editor import, color management or creative approval is implied.']}
    result['sha256']=_digest(result)
    if len(_canonical(result))>MAX_RECORD_BYTES:fail('studio delivery report exceeds byte cap')
    return result


def _source_identity(src,project,files):
    return {'manifest':src.name,'files':files,'revision':_revision(project,files,src.name)}


def _parameters(project,start,end,divisor,pixel_format,cache_mib):
    integer(cache_mib,'cache MiB',0,128)
    start,end=lossless_master._range(project,start,end,pixel_format)
    PreviewRange(project,start,end,divisor)
    return start,end


def export(source,target,*,start,end,divisor=4,pixel_format='rgb',cache_mib=0,include_source=False):
    _limits(include_source)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.studio-delivery-') as tmp:
        work=Path(tmp);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        start,end=_parameters(project,start,end,divisor,pixel_format,cache_mib)
        stage=work/'delivery';stage.mkdir(mode=0o700)
        # Every artifact originates from one immutable copied source closure.
        lossless_master.export(project.path,work/'master',start=start,end=end,pixel_format=pixel_format,cache_mib=cache_mib)
        cue=editor_handoff.export(project.path,work/'master',stage/HANDOFF,cache_mib=cache_mib)
        if cue['source']!=_source_identity(src,project,files):fail('verified handoff source differs from selected revision')
        render_preview(project.path,stage/PREVIEW,start=start,end=end,divisor=divisor,cache_mib=cache_mib)
        editor_handoff._member(stage,PREVIEW,MAX_PREVIEW_BYTES)
        preview=_preview(project.path,stage/PREVIEW,start,end,divisor)
        backup=None
        if include_source:
            project_bundle.pack(project.path,stage/BACKUP)
            restore=work/'backup-check';restore.mkdir(mode=0o700)
            backup,_=_backup_index(stage/BACKUP,restore,cue['source'])
        inventory=_inventory(stage,include_source)
        result=_report(cue,preview,backup,include_source,inventory,divisor)
        (stage/REPORT).write_bytes(_canonical(result))
        _layout(stage,include_source)
        _transfer_files(src.parent,files,expected=files)
        _rename_noreplace(stage,target)
    return result


def verify(directory,*,source=None,cache_mib=0):
    integer(cache_mib,'cache MiB',0,128)
    root=Path(directory).absolute()
    if root.is_symlink() or root.resolve(strict=True)!=root or not root.is_dir():
        fail('choose a canonical local studio delivery directory')
    stored,record=_read(root,REPORT,MAX_RECORD_BYTES)
    if (not isinstance(stored,dict) or stored.get('format')!=FORMAT or
        stored.get('sha256')!=_digest({k:v for k,v in stored.items() if k!='sha256'})):
        fail('invalid studio delivery checksum')
    include_source=stored['include_source'];_limits(include_source);_layout(root,include_source)
    if source is None and not include_source:fail('explicit project is required when no source backup was included')
    with tempfile.TemporaryDirectory(prefix='.studio-delivery-verify-') as tmp:
        work=Path(tmp);private=work/'delivery';private.mkdir(mode=0o700)
        inventory=_inventory(root,include_source,copy=private)
        if inventory!=stored['files']:fail('studio delivery artifact bytes changed')
        backup=None
        if include_source:
            restore=work/'backup';restore.mkdir(mode=0o700)
            backup,restored=_backup_index(private/BACKUP,restore,stored['source'])
        src,_,files,project,_,_=_project_snapshot(source if source is not None else restored,work/'source')
        if _source_identity(src,project,files)!=stored['source']:fail('studio delivery source revision changed')
        cue,info=_read(private/HANDOFF,editor_handoff.REPORT,MAX_RECORD_BYTES)
        verdict=editor_handoff.verify(project.path,private/HANDOFF,cache_mib=cache_mib)
        if verdict['cue_sheet_sha256']!=cue['sha256'] or cue['source']!=stored['source']:
            fail('native handoff/source identity mismatch')
        start,end=cue['range']['project_frames'];divisor=stored['preview_divisor']
        pixel={'RGB8':'rgb','RGBA8':'rgba'}.get(cue['media']['pixel_format'])
        start,end=_parameters(project,start,end,divisor,pixel,cache_mib)
        preview=_preview(project.path,private/PREVIEW,start,end,divisor)
        # A coherently rehashed but substituted same-length preview is NOT
        # enough. Independently render source with existing lossy codec and
        # compare all decoded video and audio bytes. Compressed bytes may
        # differ due to container metadata; decoder/codec versions may differ.
        reproduced=work/'reproduced.mp4'
        render_preview(project.path,reproduced,start=start,end=end,divisor=divisor,cache_mib=cache_mib)
        editor_handoff._member(work,'reproduced.mp4',MAX_PREVIEW_BYTES)
        if _preview(project.path,reproduced,start,end,divisor)!=preview:
            fail('preview decoded content differs from freshly rendered source; regenerate using compatible local encoder')
        result=_report(cue,preview,backup,include_source,inventory,divisor)
        if result!=stored:fail('studio delivery metadata differs from actual verified artifacts')
        _transfer_files(src.parent,files,expected=files)
        if _inventory(root,include_source)!=inventory or _read(root,REPORT,MAX_RECORD_BYTES)[1]!=record:
            fail('studio delivery changed during verification')
        _layout(root,include_source)
    return {'valid':True,'delivery_sha256':result['sha256'],'source_revision':result['source']['revision'],
            'native':result['editor']['verified'],'preview':result['preview']['verification'],
            'backup':result['backup'],'preview_reproduced_decoded_bytes':True}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('export');a.add_argument('project');a.add_argument('--out',required=True)
    a.add_argument('--range',nargs=2,type=int,required=True,metavar=('START','END'))
    a.add_argument('--divisor',choices=(1,2,4),type=int,default=4)
    a.add_argument('--pixel-format',choices=('rgb','rgba'),default='rgb')
    a.add_argument('--cache-mib',type=int,default=0);a.add_argument('--include-source',action='store_true')
    a=sub.add_parser('verify');a.add_argument('directory');a.add_argument('--project');a.add_argument('--cache-mib',type=int,default=0)
    args=p.parse_args(argv)
    try:
        if args.command=='export':
            result=export(args.project,args.out,start=args.range[0],end=args.range[1],
                          divisor=args.divisor,pixel_format=args.pixel_format,cache_mib=args.cache_mib,
                          include_source=args.include_source)
            print(json.dumps({'output':args.out,'delivery_sha256':result['sha256'],
                              'native':result['editor']['verified'],'preview':result['preview']['verification'],
                              'backup':result['backup']},indent=2))
        else:print(json.dumps(verify(args.directory,source=args.project,cache_mib=args.cache_mib),indent=2))
        return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError,TimeoutError,wave.Error,zipfile.BadZipFile,EOFError) as exc:
        print(f'animei studio-delivery: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
