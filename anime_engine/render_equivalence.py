"""Compare two explicit full-project local MP4s by actual decoded RGB/PCM."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .audio_edit import _revision
from .core import fail
from .lossless_master import _decode_args, _read_exact, _hash_exact
from .project_bundle import _open_contained, _fdstamp, _transfer
from .project_history import _direct_json, _publish, _digest, _canonical, MAX_RECORD_BYTES
from .rendering import verify_project_mp4, probe, _stream_times
from .shot_replace import _project_snapshot, _transfer_files

FORMAT='animei-render-equivalence-1'
MAX_FRAMES=360
MAX_SECONDS=15
MAX_PIXELS=768_000_000
MAX_MP4_BYTES=128*1024*1024
DECODE_TIMEOUT=180
IO_TIMEOUT=60


def _bounds(project):
    if (project.frames>min(MAX_FRAMES,MAX_SECONDS*project.fps) or
        project.width*project.height*project.frames>MAX_PIXELS):
        fail('full comparison exceeds 360 frames, 15 seconds or 768 million native pixels')


def _direct_movie(path):
    path=Path(path).absolute()
    if path.suffix.lower()!='.mp4' or path.is_symlink() or path.resolve(strict=True)!=path or not path.is_file():
        fail('choose a canonical ordinary local .mp4 file')
    return path


def _copy_movie(path,target=None):
    # Fixed local contained member and regular-file guard, no external paths
    # from media metadata and no decode of original mutable pathname.
    with _open_contained(path.parent,path.name) as stream:
        stamp=_fdstamp(stream)
        if not 0<stamp[2]<=MAX_MP4_BYTES:
            fail('comparison MP4 exceeds byte cap or is empty')
        if target is None:digest=_transfer(stream,None,stamp[2])
        else:
            with target.open('xb') as out:digest=_transfer(stream,out,stamp[2])
        if _fdstamp(stream)!=stamp:fail('comparison MP4 changed during copy')
    return {'bytes':stamp[2],'sha256':digest},stamp


def _clock(track):
    start,duration=_stream_times(track)
    return {'time_base':track['time_base'],'start':[start.numerator,start.denominator],
            'duration':[duration.numerator,duration.denominator]}


def _remaining(deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0:fail('decoded comparison time budget exceeded')
    return min(IO_TIMEOUT,remaining)


def _decode(path,stream,*,size=None,count=None,presentation=None,channels=None):
    args=_decode_args(path)
    if stream=='video':
        args+=['-map','0:v:0','-vsync','0','-c:v','rawvideo','-threads','1','-pix_fmt','rgb24','-f','rawvideo','-']
        step=size[0]*size[1]*3;expected=step*count
    else:
        args+=['-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-']
        expected=count*channels*2;step=1024*1024
    deadline=time.monotonic()+DECODE_TIMEOUT
    remaining=expected;digest=hashlib.sha256();frames=[]
    presentation_remaining=presentation*channels*2 if stream=='audio' else 0
    prefix=hashlib.sha256()
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=errors,stdin=subprocess.DEVNULL,bufsize=0) as proc:
            pool=ThreadPoolExecutor(max_workers=1)
            try:
                while remaining:
                    n=min(step,remaining)
                    if stream=='video':
                        # Same ordered full native RGB stream digest plus one
                        # exact digest per frame; no full decoded frame buffer.
                        got,frame_hash=pool.submit(_hash_exact,proc.stdout,n,digest).result(timeout=_remaining(deadline))
                        if got!=n:fail('decoded comparison stream is truncated')
                        frames.append(frame_hash)
                    else:
                        raw=pool.submit(_read_exact,proc.stdout,n).result(timeout=_remaining(deadline))
                        if len(raw)!=n:fail('decoded comparison stream is truncated')
                        digest.update(raw)
                        if presentation_remaining:
                            used=min(presentation_remaining,n)
                            prefix.update(memoryview(raw)[:used]);presentation_remaining-=used
                        del raw
                    remaining-=n
                if pool.submit(proc.stdout.read,1).result(timeout=_remaining(deadline)) or proc.wait(timeout=_remaining(deadline))!=0:
                    fail('comparison decoder has extra bytes or an error')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                pool.shutdown(wait=True)
    if presentation_remaining:fail('decoded PCM presentation samples are truncated')
    result={'bytes':expected,'sha256':digest.hexdigest()}
    if stream=='video':
        result['frames']=frames;result['format']='rgb24'
    else:
        result.update(format='pcm_s16le',channels=channels,decoded_samples=count,
                      presentation_samples=presentation,codec_padding_samples=count-presentation,
                      presentation_sha256=prefix.hexdigest())
    return result


def _actual(project, path, metadata):
    # Structural verifier independently decodes all frame PTS and PCM
    # presentation clock. A second bounded raw decode records exact bytes.
    timing=verify_project_mp4(project.path,path)
    streams=probe(path,mp4_only=True)['streams']
    video=[s for s in streams if s['codec_type']=='video'][0]
    sound=[s for s in streams if s['codec_type']=='audio']
    rgb=_decode(path,'video',size=project.size,count=timing['decoded_frames'])
    audio=None
    if sound:
        channels=sound[0]['channels']
        if channels not in (1,2):fail('comparison supports mono/stereo audio only')
        audio=_decode(path,'audio',count=timing['decoded_audio_samples'],
                      presentation=timing['audio_timeline_samples'],channels=channels)
        audio['rate']=timing['audio_sample_rate']
    return {'file':metadata,
            'video_clock':_clock(video),'audio_clock':_clock(sound[0]) if sound else None,
            'frames':timing['decoded_frames'],'fps':timing['fps'],'size':timing['size'],
            'rgb':rgb,'pcm':audio}


def _same_clock(a,b):
    # Timebase representation may differ while the exact rational track
    # timestamps agree. Per-frame timestamps validated against project FPS.
    if a is None or b is None:return a is None and b is None
    return (a['start'],a['duration'])==(b['start'],b['duration'])


def _outcome(base,candidate):
    bad=[i for i,(a,b) in enumerate(zip(base['rgb']['frames'],candidate['rgb']['frames'],strict=True)) if a!=b]
    rgb_exact=not bad and base['rgb']['sha256']==candidate['rgb']['sha256']
    a,b=base['pcm'],candidate['pcm']
    if a is None and b is None:
        pcm_exact=None;presentation_exact=None
    elif a is None or b is None:
        pcm_exact=False;presentation_exact=False
    else:
        presentation_exact=all(a[k]==b[k] for k in ('format','channels','rate','presentation_samples','presentation_sha256'))
        pcm_exact=a==b
    clock_exact=_same_clock(base['video_clock'],candidate['video_clock']) and _same_clock(base['audio_clock'],candidate['audio_clock'])
    return {'equivalent':rgb_exact and pcm_exact is not False and clock_exact,
            'rgb_exact':rgb_exact,'different_video_frames':bad,
            'pcm_exact':pcm_exact,'presentation_pcm_exact':presentation_exact,
            'exact_track_clock':clock_exact,'encoded_bytes_identical':base['file']==candidate['file']}


def compare(source,baseline,candidate,target):
    baseline=_direct_movie(baseline);candidate=_direct_movie(candidate)
    target=_direct_json(target,existing=False)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.render-equivalence-') as tmp:
        work=Path(tmp);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        _bounds(project)
        before=work/'baseline.mp4';after=work/'candidate.mp4'
        bm,bs=_copy_movie(baseline,before);cm,cs=_copy_movie(candidate,after)
        if bs[:2]==cs[:2]:fail('choose two distinct ordinary MP4 files, not the same inode')
        base=_actual(project,before,bm);cand=_actual(project,after,cm)
        result={'format':FORMAT,'source':{'manifest':src.name,'files':files,'revision':_revision(project,files,src.name)},
                'baseline':base,'candidate':cand,'comparison':_outcome(base,cand),
                'notes':['Independent complete native H.264 RGB24 and AAC-to-PCM16 decode and exact project frame clock check.',
                         'Exact decoded presentation PCM and full PCM (including trailing AAC padding) are separate; null denotes silent projects.',
                         'This compares two selected encoded outputs, not original pre-encode RGBA or audio. Matching the validated timeline alone is not proof of their visual provenance.',
                         'No source rendition is generated or changed; file and source receipts are integrity evidence, not authenticity or creative approval.']}
        result['sha256']=_digest(result)
        if len(_canonical(result))>MAX_RECORD_BYTES:fail('render equivalence report exceeds byte cap')
        _transfer_files(src.parent,files,expected=files)
        if _copy_movie(baseline)!=(bm,bs) or _copy_movie(candidate)!=(cm,cs):
            fail('comparison input changed during verification')
        _publish(result,target)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project');p.add_argument('--baseline',required=True);p.add_argument('--candidate',required=True);p.add_argument('--out',required=True)
    args=p.parse_args(argv)
    try:
        result=compare(args.project,args.baseline,args.candidate,args.out)
        print(json.dumps({'output':args.out,'report_sha256':result['sha256'],
                          **result['comparison']},indent=2))
        return 0 if result['comparison']['equivalent'] else 3
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError,TimeoutError) as exc:
        print(f'animei render-equivalence: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
