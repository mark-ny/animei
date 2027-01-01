"""Bounded opt-in resumable project preview preparation and verified MP4 export."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import tempfile

import PIL
from PIL import Image

from .audio_edit import _revision
from .core import fail,integer
from .png_sequence import (_canonical_existing,_new_directory,_write_png,_decoded_png,_rgba_hash,
                           MAX_FRAMES)
from .preview import PreviewRange
from .project_bundle import _rename_noreplace,_open_contained,_fdstamp,_transfer
from .project_history import _canonical,_digest,MAX_RECORD_BYTES
from .render_config import environment_flags
from .rendering import make_cache,render
from .shot_replace import _project_snapshot,_read,_transfer_files

FORMAT='animei-frame-job-1'
RECEIPT_FORMAT='animei-frame-job-receipt-1'
HEADER='job.json'
LOCK='job.lock'
PNG='pixels.png'
RECORD='record.json'
MAX_FRAME_BYTES=32*1024*1024
# 300 native vertical HD frames = 622,080,000 pixels. The default disk
# cap remains 256 MiB; larger explicitly requested jobs are bounded.
MAX_JOB_PIXELS=650_000_000
MAX_JOB_BYTES=1024*1024*1024
MAX_RECEIPT_BYTES=32*1024
MAX_EXPORT_BYTES=128*1024*1024
NAME=re.compile(r'frame_(\d{6})\Z')
HASH=re.compile(r'[0-9a-f]{64}\Z')


def _frame_dir(index):return f'frame_{index:06d}'


def _sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def _identity(path):
    s=path.stat();return s.st_dev,s.st_ino


def _guard_directory(path,identity):
    if path.is_symlink() or path.resolve(strict=True)!=path or _identity(path)!=identity:
        fail('frame job directory identity changed')


def _guard_job(root,token):
    identity,lock_identity=token
    _guard_directory(root,identity)
    st=(root/LOCK).lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size!=0 or (st.st_dev,st.st_ino)!=lock_identity:
        fail('frame job lock identity changed')


@contextmanager
def _lock(root):
    identity=_identity(root)
    directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd=os.open(LOCK,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size!=0:
                fail('invalid frame job lock')
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:fail('frame job already in use')
            token=(identity,(info.st_dev,info.st_ino))
            _guard_job(root,token)
            yield token
        finally:os.close(fd)
    finally:os.close(directory)


def _write_json(path,value,limit):
    data=_canonical(value)
    if len(data)>limit:fail('frame job record exceeds limit')
    with path.open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    return len(data)


def _context():
    # Conservative toolchain binding. Any shipped Python module change,
    # relevant flag or recorded runtime version requires a new job.
    root=Path(__file__).resolve().parent
    paths=sorted(root.glob('*.py'))
    if len(paths)>512:fail('engine source inventory exceeds limit')
    total=0;modules={}
    for path in paths:
        n=path.stat().st_size;total+=n
        if n>1024*1024 or total>16*1024*1024:fail('engine source inventory exceeds byte limit')
        modules[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    try:numpy=importlib.metadata.version('numpy')
    except importlib.metadata.PackageNotFoundError:numpy=None
    flags=environment_flags()
    return {'engine_sha256':_digest(modules),'python':sys.version,'pillow':PIL.__version__,
            'numpy_distribution':numpy,'machine':platform.machine(),'system':platform.system(),
            'byteorder':sys.byteorder,'flags':flags}


def _header(src,files,view,cache_mib,max_mib):
    integer(cache_mib,'cache MiB',0,128);integer(max_mib,'job MiB budget',1,MAX_JOB_BYTES//1024**2)
    if view.frames>MAX_FRAMES or view.frames*view.source_project.width*view.source_project.height>MAX_JOB_PIXELS:
        fail('frame job exceeds 300 frames or 650 million native evaluated pixels')
    value={'format':FORMAT,'source':{'manifest':src.name,'files':files,
                                     'revision':_revision(view.source_project,files,src.name)},
           'context':_context(),'range':[view.start,view.end],'divisor':view.divisor,
           'size':list(view.size),'fps':view.fps,'frames':view.frames,'cache_mib':cache_mib,
           'job_max_bytes':max_mib*1024**2,'frame_max_bytes':MAX_FRAME_BYTES}
    value['sha256']=_digest(value)
    if len(_canonical(value))>MAX_RECORD_BYTES:fail('frame job header exceeds byte limit')
    return value


def _check_header(value):
    if (not isinstance(value,dict) or value.get('format')!=FORMAT or
        not isinstance(value.get('sha256'),str) or value['sha256']!=_digest({k:v for k,v in value.items() if k!='sha256'})):
        fail('invalid frame job header checksum')
    return value


def _receipt(header,view,index,decoded):
    absolute=view.start+index
    sources=view.source_project.frame_sources(absolute)
    value={'format':RECEIPT_FORMAT,'job_sha256':header['sha256'],'index':index,
           'timeline_frame':absolute,'sources':[{'shot':s.id,'scene':s.scene,'source_frame':f,
                                                  'weight':[w.numerator,w.denominator]} for s,f,w in sources],
           'dissolve_alpha':sources[-1][0].dissolve_alpha if len(sources)==2 else None,
           'png':decoded}
    value['sha256']=_digest(value)
    return value


def _png_receipt(row):
    # Export preflight has not decoded the raster yet. Treat every asserted
    # value as untrusted, strictly bound the future payload and require an
    # actual decode of the same bytes before anything can be published.
    png=row.get('png') if isinstance(row,dict) else None
    if (not isinstance(png,dict) or set(png)!={'bytes','png_sha256','rgba_sha256','alpha_extrema'} or
        type(png['bytes']) is not int or not 0<png['bytes']<=MAX_FRAME_BYTES or
        any(not isinstance(png[k],str) or HASH.fullmatch(png[k]) is None
            for k in ('png_sha256','rgba_sha256'))):
        fail('invalid cached PNG receipt')
    alpha=png['alpha_extrema']
    if (not isinstance(alpha,list) or len(alpha)!=2 or
        any(type(v) is not int or not 0<=v<=255 for v in alpha) or alpha[0]>alpha[1]):
        fail('invalid cached PNG receipt alpha extrema')
    return png


def _same_encoded_png(root,name,validated,remaining):
    """Read all bounded encoded bytes and compare against a captured receipt.

    The receipt is either already validated by an actual decode in this
    operation, or strictly shaped and snapshotted for export preflight only.
    The latter MUST be independently decoded from the exact bound bytes when
    passed to the encoder before the export may be published. Same-length
    and same-timestamp modifications still change the digest.
    """
    with _open_contained(root,name) as stream:
        before=_fdstamp(stream)
        if not 0<before[2]<=remaining or before[2]!=validated['bytes']:
            fail('cached PNG byte count changed during operation')
        digest=_transfer(stream,None,before[2])
        if _fdstamp(stream)!=before or digest!=validated['png_sha256']:
            fail('cached PNG byte hash changed during operation')
    return validated


def _scan(root,header,view,*,validated=None,export_preflight=False):
    """Validate cache layout, source binding, receipt and bounded PNG bytes.

    Ordinary prepare/verify fully decode on the first scan. Export preflight
    validates the exact encoded bytes and snapshots strict receipt claims;
    the export-only PreparedRange must then decode every bound raster in
    order before the final guard. `validated` is internal only: receipts
    from successful decode/commit in this operation, under the same locks.
    """
    if validated is not None and export_preflight:
        fail('export preflight cannot be used for final cache verification')
    stored,info=_read(root,HEADER,MAX_RECORD_BYTES)
    _check_header(stored)
    if stored!=header:fail('stale frame job source, range or engine context; create a new job')
    total=info['bytes'];indices=[]
    for p in root.iterdir():
        if p.name in (HEADER,LOCK):
            if p.is_symlink() or not p.is_file():fail('invalid frame job metadata member')
            if p.name==LOCK and p.stat().st_size!=0:fail('invalid frame job lock')
            continue
        match=NAME.fullmatch(p.name)
        if match is None or p.is_symlink() or not p.is_dir():fail('unexpected or unsafe frame job member')
        indices.append(int(match.group(1)))
    indices.sort()
    if indices!=list(range(len(indices))) or len(indices)>view.frames:
        fail('frame job has missing middle or out-of-range frame; create a new job')
    if validated is not None and len(indices)!=len(validated):
        fail('cached frame count changed during operation')
    records=[]
    for index in indices:
        name=_frame_dir(index)
        if {p.name for p in (root/name).iterdir()}!={PNG,RECORD}:
            fail('incomplete or unexpected frame record; create a new job')
        row,meta=_read(root,name+'/'+RECORD,MAX_RECEIPT_BYTES)
        total+=meta['bytes']
        remaining=min(MAX_FRAME_BYTES,header['job_max_bytes']-total)
        if export_preflight:
            decoded=_same_encoded_png(root,name+'/'+PNG,_png_receipt(row),remaining)
        elif validated is None:
            decoded=_decoded_png(root,name+'/'+PNG,view.size,remaining)
        else:
            if row!=validated[index]:
                fail('cached frame receipt changed during operation')
            decoded=_same_encoded_png(root,name+'/'+PNG,validated[index]['png'],remaining)
        if row!=_receipt(header,view,index,decoded):
            fail('cached frame receipt or pixel hash mismatch; create a new job')
        total+=decoded['bytes'];records.append(row)
    if total>header['job_max_bytes']:fail('frame job byte budget exceeded')
    return records,total


def _guard_source(src,files,header):
    _transfer_files(src.parent,files,expected=files)
    if _context()!=header['context']:fail('engine context changed during frame job')


def _commit_frame(root,identity,header,view,index,cache,remaining,work):
    # Interrupted writes stay in private sibling work, not the job. Publish
    # PNG and its receipt as a single new directory or not at all.
    stage=work/'frame-stage';stage.mkdir(mode=0o700)
    image=view.frame(index,patch_cache=cache)
    raw=_rgba_hash(image);alpha=list(image.getchannel("A").getextrema())
    count=_write_png(image,stage/PNG,min(MAX_FRAME_BYTES,remaining))
    del image
    decoded=_decoded_png(stage,PNG,view.size,min(MAX_FRAME_BYTES,remaining))
    if (decoded['rgba_sha256'],decoded['alpha_extrema'],decoded['bytes'])!=(raw,alpha,count):
        fail('prepared PNG differs from evaluated RGBA')
    receipt=_receipt(header,view,index,decoded)
    record_bytes=len(_canonical(receipt));added=count+record_bytes
    if added>remaining:fail('frame job exceeds total disk budget; choose a new job with a larger cap or shorter range')
    _write_json(stage/RECORD,receipt,MAX_RECEIPT_BYTES)
    _sync_dir(stage);_guard_job(root,identity)
    _rename_noreplace(stage,root/_frame_dir(index));_sync_dir(root)
    return receipt,added


def _report(header,records,total,new=0):
    return {'job_sha256':header['sha256'],'source_revision':header['source']['revision'],
            'range':header['range'],'size':header['size'],'fps':header['fps'],
            'frames':header['frames'],'verified_frames':len(records),'new_frames':new,
            'complete':len(records)==header['frames'],'job_bytes':total,'job_max_bytes':header['job_max_bytes']}


def _prepare(root,identity,src,files,header,view,work,max_new):
    records,total=_scan(root,header,view)
    initial=len(records);cache=make_cache(header['cache_mib'])
    for index in range(initial,min(header['frames'],initial+max_new)):
        receipt,added=_commit_frame(root,identity,header,view,index,cache,header['job_max_bytes']-total,work)
        records.append(receipt);total+=added
    # Detect a concurrent source change or cache mutation before reporting.
    _guard_source(src,files,header);_guard_job(root,identity)
    verified,actual=_scan(root,header,view,validated=records)
    if verified!=records or total!=actual:fail('frame job changed during preparation')
    return _report(header,verified,actual,len(verified)-initial)


def start(source,job,*,start_frame,end_frame,divisor=2,cache_mib=0,max_mib=256,max_new=MAX_FRAMES):
    integer(max_new,'maximum new frames',1,MAX_FRAMES)
    root=_new_directory(job);parent_identity=_identity(root.parent)
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='.frame-job-work-') as td:
        work=Path(td);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        view=PreviewRange(project,start_frame,end_frame,divisor)
        header=_header(src,files,view,cache_mib,max_mib)
        stage=work/'job';stage.mkdir(mode=0o700)
        n=_write_json(stage/HEADER,header,MAX_RECORD_BYTES)
        if n>header['job_max_bytes']:fail('frame job header exceeds disk budget')
        with (stage/LOCK).open('xb') as stream:stream.flush();os.fsync(stream.fileno())
        _sync_dir(stage)
        _guard_source(src,files,header);_guard_directory(root.parent,parent_identity)
        _rename_noreplace(stage,root);_sync_dir(root.parent)
        with _lock(root) as identity:
            return _prepare(root,identity,src,files,header,view,work,max_new)


def _open_current(source,root,work):
    stored,_=_read(root,HEADER,MAX_RECORD_BYTES);_check_header(stored)
    # Every parameter from the local header is revalidated against existing
    # frame/project/preview bounds before constructing the expected identity.
    a,b=stored['range']
    src,_,files,project,_,_=_project_snapshot(source,work/'source')
    view=PreviewRange(project,a,b,stored['divisor'])
    maximum=integer(stored['job_max_bytes'],'job byte budget',1024**2,MAX_JOB_BYTES)
    if maximum%(1024**2):fail('invalid frame job disk budget')
    header=_header(src,files,view,stored['cache_mib'],maximum//1024**2)
    if stored!=header:fail('stale frame job source, range or engine context; create a new job')
    return src,files,header,view


def resume(source,job,*,max_new=MAX_FRAMES):
    integer(max_new,'maximum new frames',1,MAX_FRAMES)
    root=_canonical_existing(job,directory=True)
    with _lock(root) as identity,tempfile.TemporaryDirectory(dir=root.parent,prefix='.frame-job-work-') as td:
        work=Path(td);src,files,header,view=_open_current(source,root,work)
        return _prepare(root,identity,src,files,header,view,work,max_new)


def verify(source,job,*,recompute=False):
    if type(recompute) is not bool:fail('recompute must be boolean')
    root=_canonical_existing(job,directory=True)
    with _lock(root) as identity,tempfile.TemporaryDirectory(dir=root.parent,prefix='.frame-job-work-') as td:
        src,files,header,view=_open_current(source,root,Path(td))
        records,total=_scan(root,header,view)
        if recompute:
            cache=make_cache(header['cache_mib'])
            for i,row in enumerate(records):
                frame=view.frame(i,patch_cache=cache)
                if _rgba_hash(frame)!=row['png']['rgba_sha256']:
                    fail('cached frame differs from independent source evaluation')
        _guard_source(src,files,header);_guard_job(root,identity)
        if _scan(root,header,view,validated=records)!=(records,total):fail('frame job changed during verification')
        return {**_report(header,records,total),'valid':True,'recomputed_frames':len(records) if recompute else 0}


class PreparedRange(PreviewRange):
    """Read the bound validated RGBA cache, retain exact PreviewRange audio."""
    def __init__(self,view,root,header,records):
        super().__init__(view.source_project,view.start,view.end,view.divisor)
        self.root=root;self.header=header;self.records=records
        self._decoded_frames=0
    def require_full_decode(self):
        if self._decoded_frames!=self.frames:
            fail('export did not decode every bound cached frame')
    def frame(self,index,*,patch_cache=None):
        integer(index,'prepared frame',0,self.frames-1)
        if index!=self._decoded_frames:
            fail('export must decode bound cached frames exactly once in order')
        row=self.records[index];name=_frame_dir(index);meta=row['png']
        current,_=_read(self.root,name+'/'+RECORD,MAX_RECEIPT_BYTES)
        if current!=row:fail('cached frame receipt changed during export')
        # Decode the same bounded bytes whose encoded checksum is checked,
        # then independently verify their exact RGBA before returning.
        with _open_contained(self.root,name+'/'+PNG) as stream:
            before=_fdstamp(stream)
            if before[2]!=meta['bytes']:
                fail('cached PNG changed during export')
            payload=stream.read(meta['bytes']+1)
            if _fdstamp(stream)!=before:
                fail('cached PNG changed during export')
        if len(payload)!=meta['bytes'] or hashlib.sha256(payload).hexdigest()!=meta['png_sha256']:
            fail('cached PNG changed during export')
        with Image.open(io.BytesIO(payload)) as image:
            if image.format!='PNG' or image.mode!='RGBA' or image.size!=self.size or getattr(image,'n_frames',1)!=1:
                fail('cached PNG format changed during export')
            image.load()
            if (_rgba_hash(image)!=meta['rgba_sha256'] or
                    list(image.getchannel("A").getextrema())!=meta['alpha_extrema']):
                fail('cached PNG pixels changed during export')
            result=image.copy()
        self._decoded_frames+=1
        return result


def export(source,job,output):
    root=_canonical_existing(job,directory=True)
    target=Path(output).absolute();parent=_canonical_existing(target.parent,directory=True);target=parent/target.name
    if target.suffix.lower()!='.mp4' or target.exists() or target.is_symlink() or target.is_relative_to(root):
        fail('choose a fresh MP4 outside the frame job directory')
    parent_identity=_identity(parent)
    with _lock(root) as identity,tempfile.TemporaryDirectory(dir=parent,prefix='.frame-job-export-') as td:
        work=Path(td);src,files,header,view=_open_current(source,root,work)
        records,total=_scan(root,header,view,export_preflight=True)
        if len(records)!=view.frames:fail('frame job is incomplete; resume preparation first')
        prepared=PreparedRange(view,root,header,records)
        movie=work/'out.mp4';result=render(prepared,movie,cache_mib=0)
        prepared.require_full_decode()
        if not 0<movie.stat().st_size<=MAX_EXPORT_BYTES:fail('verified MP4 exceeds final export byte cap')
        _guard_source(src,files,header);_guard_job(root,identity)
        if _scan(root,header,view,validated=records)!=(records,total):fail('frame job changed during export')
        # Derive the report while the private validated source snapshot
        # still exists. Nothing after publishing depends on temporary paths.
        report={**result,**prepared.report(),'output':str(target),'job_sha256':header['sha256'],
                'prepared_frames_used':len(records)}
        _guard_directory(parent,parent_identity)
        os.link(movie,target);_sync_dir(parent)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('start');p.add_argument('project');p.add_argument('--job',required=True)
    p.add_argument('--start',type=int,required=True);p.add_argument('--end',type=int,required=True)
    p.add_argument('--divisor',type=int,choices=(1,2,4),default=2);p.add_argument('--cache-mib',type=int,default=0)
    p.add_argument('--max-mib',type=int,default=256);p.add_argument('--max-new',type=int,default=MAX_FRAMES)
    p=sub.add_parser('resume');p.add_argument('project');p.add_argument('job');p.add_argument('--max-new',type=int,default=MAX_FRAMES)
    p=sub.add_parser('verify');p.add_argument('project');p.add_argument('job');p.add_argument('--recompute',action='store_true')
    p=sub.add_parser('export');p.add_argument('project');p.add_argument('job');p.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='start':result=start(args.project,args.job,start_frame=args.start,end_frame=args.end,
                    divisor=args.divisor,cache_mib=args.cache_mib,max_mib=args.max_mib,max_new=args.max_new)
        elif args.command=='resume':result=resume(args.project,args.job,max_new=args.max_new)
        elif args.command=='verify':result=verify(args.project,args.job,recompute=args.recompute)
        else:result=export(args.project,args.job,args.out)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AttributeError,EOFError) as exc:
        print(f'animei frame-job: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
