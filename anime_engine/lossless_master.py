"""Bounded native lossless RGB/RGBA QuickTime intermediate with exact PCM."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

from .audio_edit import _revision
from .audio_mixer import RATE,sample_at,write_mix
from .audio_review import _master_window
from .core import fail,integer
from .project_bundle import _open_contained,_fdstamp,_transfer,_target,_rename_noreplace
from .project_history import _canonical,_digest,MAX_RECORD_BYTES
from .raster_bytes import raster_chunks
from .rendering import _write_all,probe,_stream_times,make_cache
from .shot_replace import _project_snapshot,_read,_transfer_files

FORMAT='animei-lossless-master-1'
MOVIE='master.mov'
REPORT='master.json'
MAX_FRAMES=120
MAX_SECONDS=15
MAX_PIXELS=64_000_000
MAX_MOVIE_BYTES=256*1024*1024
IO_TIMEOUT=60
DECODE_CHUNK=1024*1024


def _range(project,start,end,pixel_format):
    start=integer(start,'master start',0,project.frames-1)
    end=integer(end,'master end',start+1,project.frames)
    if end-start>min(MAX_FRAMES,MAX_SECONDS*project.fps) or project.width*project.height*(end-start)>MAX_PIXELS:
        fail('lossless master exceeds 120 frames, 15 seconds or 64 million native pixels; shorten range')
    if pixel_format not in ('rgb','rgba'):fail('pixel format must be rgb or rgba')
    return start,end


def _audio(project,start,end,work):
    if project.audio is None:return None,None
    left,right=sample_at(start,project.fps),sample_at(end,project.fps)
    expected=sample_at(end-start,project.fps)
    initial=work/'absolute.wav'
    if project.audio_clips:
        write_mix(project,initial,start_sample=left,end_sample=right)
    else:_master_window(project,initial,left,right)
    with wave.open(str(initial),'rb') as w:
        channels=w.getnchannels()
        if (channels not in (1,2) or w.getsampwidth()!=2 or w.getframerate()!=RATE or
            w.getcomptype()!='NONE' or w.getnframes()!=right-left):
            fail('normalized PCM does not match absolute sample interval')
        raw=w.readframes(right-left)
    stride=2*channels
    if len(raw)!=(right-left)*stride:fail('normalized PCM truncated')
    # Absolute frame boundaries and relative range duration may round
    # one sample differently; match existing relative PreviewRange clock.
    if abs(expected-(right-left))>1:fail('unexpected PCM range rounding')
    raw=raw[:expected*stride].ljust(expected*stride,b'\0')
    target=work/'normalized.wav'
    with wave.open(str(target),'wb') as w:
        w.setparams((channels,2,RATE,0,'NONE',''));w.writeframes(raw)
    return target,{'kind':'clips' if project.audio_clips else 'master',
                   'rate':RATE,'channels':channels,'sample_width':2,'samples':expected,
                   'source_window':[left,right],'absolute_window_samples':right-left,
                   'relative_tail_adjustment_samples':expected-(right-left),
                   'pcm_sha256':hashlib.sha256(raw).hexdigest()}


def _raster(project,frame,pixel_format,cache):
    image=project.frame(frame,patch_cache=cache)
    if image.mode!='RGBA' or image.size!=project.size:fail('expected true native RGBA source')
    extrema=list(image.getchannel("A").getextrema())
    if pixel_format=='rgb' and extrema!=[255,255]:
        fail('RGB master refuses nonopaque source; use explicit rgba to preserve authored alpha')
    return image,{'project_frame':frame,'alpha_extrema':extrema}


def _raster_digest(image,pixel_format,stream=None):
    # Same packed source bytes for encoding and verification; pack only a
    # bounded row band at a time. The full evaluated native Image still
    # exists. One caller-level future/deadline owns a complete frame.
    mode='RGBA' if pixel_format=='rgba' else 'RGB'
    digest=hashlib.sha256()
    total=0
    for data in raster_chunks(image,mode):
        digest.update(data)
        if stream is not None:_write_all(stream,data)
        total+=len(data)
        del data
    if total!=image.width*image.height*len(mode):
        fail('lossless raster transport byte count mismatch')
    return digest.hexdigest()


def _codec_args(project,pixel_format,audio,movie):
    timescale=math.lcm(project.fps,RATE)
    args=['ffmpeg','-v','error','-xerror','-nostdin','-n',
          '-protocol_whitelist','pipe,file','-f','rawvideo','-pixel_format','rgba' if pixel_format=='rgba' else 'rgb24',
          '-video_size',f'{project.width}x{project.height}','-framerate',str(project.fps),'-i','pipe:0']
    if audio is not None:
        args+=['-protocol_whitelist','file','-f','wav','-i',str(audio)]
    args+=['-map','0:v:0']
    if audio is not None:args+=['-map','1:a:0','-c:a','pcm_s16le']
    return args+['-map_metadata','-1','-vsync','0','-c:v','qtrle','-threads','1',
                 '-pix_fmt','argb' if pixel_format=='rgba' else 'rgb24',
                 '-video_track_timescale',str(timescale),'-movie_timescale',str(timescale),
                 '-fs',str(MAX_MOVIE_BYTES),'-f','mov',str(movie)]


def _encode(project,start,end,pixel_format,audio,movie,cache_mib):
    records=[];cache=make_cache(cache_mib)
    args=_codec_args(project,pixel_format,audio,movie)
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args,stdin=subprocess.PIPE,stderr=errors,stdout=subprocess.DEVNULL,bufsize=0) as proc:
            pool=ThreadPoolExecutor(max_workers=1)
            try:
                for frame in range(start,end):
                    image,row=_raster(project,frame,pixel_format,cache)
                    row['sha256']=pool.submit(_raster_digest,image,pixel_format,proc.stdin).result(timeout=IO_TIMEOUT)
                    del image
                    records.append(row)
                proc.stdin.close()
                if proc.wait(timeout=IO_TIMEOUT)!=0:fail('lossless MOV encoder failed or hit output cap')
            except (BrokenPipeError,ValueError,subprocess.SubprocessError,TimeoutError) as exc:
                if proc.poll() is None:proc.kill()
                proc.wait()
                errors.seek(max(0,errors.seek(0,os.SEEK_END)-1024));detail=errors.read(1024).decode('utf-8','replace').strip()
                raise ValueError(str(exc)+(f': {detail}' if detail else '')) from exc
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                pool.shutdown(wait=True)
    return records


def _decode_args(movie):
    return ['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(movie)]


def _read_exact(stream,count):
    result=bytearray()
    while len(result)<count:
        part=stream.read(count-len(result))
        if not part:break
        result.extend(part)
    return result


def _hash_exact(stream,count,aggregate=None):
    """Hash up to one declared frame in bounded reads, without buffering it."""
    digest=hashlib.sha256()
    read_count=0
    while read_count<count:
        requested=min(DECODE_CHUNK,count-read_count)
        data=stream.read(requested)
        if not data:break
        if len(data)>requested:fail('decoded stream exceeded requested byte count')
        digest.update(data)
        if aggregate is not None:aggregate.update(data)
        read_count+=len(data)
        del data
    return read_count,digest.hexdigest()


def _decode_pixels(movie,records,size,pixel_format):
    args=_decode_args(movie)+['-map','0:v:0','-vsync','0','-c:v','rawvideo','-threads','1',
                              '-pix_fmt','rgba' if pixel_format=='rgba' else 'rgb24','-f','rawvideo','-']
    n=size[0]*size[1]*(4 if pixel_format=='rgba' else 3)
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=errors,stdin=subprocess.DEVNULL,bufsize=0) as proc:
            pool=ThreadPoolExecutor(max_workers=1)
            try:
                for row in records:
                    count,decoded=pool.submit(_hash_exact,proc.stdout,n).result(timeout=IO_TIMEOUT)
                    if count!=n or decoded!=row['sha256']:
                        fail('decoded lossless MOV pixel bytes differ from actual source')
                if pool.submit(proc.stdout.read,1).result(timeout=IO_TIMEOUT) or proc.wait(timeout=IO_TIMEOUT)!=0:
                    fail('decoded lossless MOV has extra frames or decoder error')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                pool.shutdown(wait=True)
    return len(records)


def _decode_pcm(movie,audio):
    args=_decode_args(movie)+['-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-']
    remaining=audio['samples']*audio['channels']*2
    digest=hashlib.sha256()
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=errors,stdin=subprocess.DEVNULL,bufsize=0) as proc:
            pool=ThreadPoolExecutor(max_workers=1)
            try:
                while remaining:
                    length=min(1024*1024,remaining)
                    data=pool.submit(_read_exact,proc.stdout,length).result(timeout=IO_TIMEOUT)
                    if len(data)!=length:fail('decoded PCM truncated')
                    digest.update(data);remaining-=length
                if pool.submit(proc.stdout.read,1).result(timeout=IO_TIMEOUT) or proc.wait(timeout=IO_TIMEOUT)!=0:
                    fail('decoded PCM contains extra samples or decoder error')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                pool.shutdown(wait=True)
    if digest.hexdigest()!=audio['pcm_sha256']:fail('decoded PCM bytes differ from normalized timeline PCM')
    return audio['samples']


def _clock(movie,expect,video,base,unit,step):
    # Decoded framecrc text retains authoritative PTS, separately from raw
    # byte verification. Expected video length is bounded; audio block count
    # is bounded by <=15 seconds of PCM decoded above.
    args=_decode_args(movie)
    if video:
        args+=['-copyts','-map','0:v:0','-vsync','0','-enc_time_base',str(base),
               '-c:v','wrapped_avframe','-frames:v',str(expect+1)]
    else:args+=['-map','0:a:0','-c:a','pcm_s16le']
    out=subprocess.run(args+['-f','framecrc','-'],check=True,capture_output=True,text=True,timeout=IO_TIMEOUT)
    count=0;tb=None
    for line in out.stdout.splitlines():
        if line.startswith('#tb 0: '):tb=Fraction(line.split(': ',1)[1])
        if not line or line.startswith('#'):continue
        fields=line.split(',')
        if len(fields)<6 or tb!=base:fail('invalid lossless master decoded clock report')
        stream,dts,pts,duration=map(int,fields[:4])
        if stream!=0 or dts!=pts or pts*tb!=count*unit:fail('lossless master decoded timeline gap or overlap')
        if video:
            if duration*tb!=step:fail('lossless master video frame duration mismatch')
            count+=1
        else:
            if duration<=0 or duration*tb!=duration*unit:fail('lossless PCM packet duration mismatch')
            count+=duration
        if count>expect:fail('lossless master decoded clock exceeds expected length')
    if tb!=base or count!=expect:fail('lossless master decoded clock count mismatch')


def _verify(movie,project,start,end,pixel_format,records,audio):
    info=probe(movie,mp4_only=True)
    streams=info['streams']
    video=[s for s in streams if s['codec_type']=='video'];sound=[s for s in streams if s['codec_type']=='audio']
    count=end-start
    if len(streams)!=1+bool(audio) or len(video)!=1 or len(sound)!=bool(audio):fail('lossless master stream count mismatch')
    v=video[0];base=Fraction(v['time_base'])
    if ((v['codec_name'],v['width'],v['height'],v['pix_fmt'],int(v.get('nb_frames',-1)))!=
        ('qtrle',project.width,project.height,'argb' if pixel_format=='rgba' else 'rgb24',count) or
        Fraction(v['avg_frame_rate'])!=project.fps or _stream_times(v)!=(Fraction(0),Fraction(count,project.fps))):
        fail('lossless master codec, dimensions or exact frame clock mismatch')
    _decode_pixels(movie,records,project.size,pixel_format)
    _clock(movie,count,True,base,Fraction(1,project.fps),Fraction(1,project.fps))
    if audio:
        track=sound[0];ab=Fraction(track['time_base'])
        if ((track['codec_name'],int(track['sample_rate']),track['channels'])!=('pcm_s16le',RATE,audio['channels']) or
            _stream_times(track)!=(Fraction(0),Fraction(audio['samples'],RATE)) or ab!=Fraction(1,RATE)):
            fail('lossless master exact PCM track clock mismatch')
        _decode_pcm(movie,audio)
        _clock(movie,audio['samples'],False,ab,Fraction(1,RATE),None)
    return {'video_codec':'qtrle','container':'mov','video_time_base':str(base),
            'decoded_frames':count,'audio_codec':'pcm_s16le' if audio else None,
            'decoded_audio_samples':audio['samples'] if audio else None}


def _movie_file(root,target=None):
    with _open_contained(root,MOVIE) as stream:
        stamp=_fdstamp(stream)
        if not 0<stamp[2]<=MAX_MOVIE_BYTES:fail('lossless master exceeds movie byte cap or is empty')
        if target is None:
            digest=_transfer(stream,None,stamp[2])
        else:
            with target.open('xb') as out:
                digest=_transfer(stream,out,stamp[2])
        if _fdstamp(stream)!=stamp:fail('lossless movie changed during hashing')
    return {'bytes':stamp[2],'sha256':digest}


def _report(src,files,project,start,end,pixel_format,records,audio,decoded,movie):
    r={'format':FORMAT,'source':{'manifest':src.name,'files':files,'revision':_revision(project,files,src.name)},
       'range':[start,end],'size':list(project.size),'fps':project.fps,'frames':records,
       'pixel_format':'RGBA8' if pixel_format=='rgba' else 'RGB8',
       'authored_nonopaque_frames':sum(row['alpha_extrema'][0]<255 for row in records),
       'alpha_mode':'straight_authored' if pixel_format=='rgba' else 'opaque_only',
       'audio':audio,'verified':decoded,'movie':movie}
    r['sha256']=_digest(r)
    if len(_canonical(r))>MAX_RECORD_BYTES:fail('lossless master report exceeds byte cap')
    return r


def export(source,target,*,start,end,pixel_format='rgb',cache_mib=0):
    integer(cache_mib,'cache MiB',0,128)
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.lossless-master-') as td:
        work=Path(td);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        start,end=_range(project,start,end,pixel_format)
        audio_file,audio=_audio(project,start,end,work)
        stage=work/'master';stage.mkdir(mode=0o700)
        movie=stage/MOVIE
        records=_encode(project,start,end,pixel_format,audio_file,movie,cache_mib)
        meta=_movie_file(stage)
        decoded=_verify(movie,project,start,end,pixel_format,records,audio)
        if _movie_file(stage)!=meta:fail('lossless movie changed during verification')
        result=_report(src,files,project,start,end,pixel_format,records,audio,decoded,meta)
        (stage/REPORT).write_bytes(_canonical(result))
        _transfer_files(src.parent,files,expected=files)
        _rename_noreplace(stage,target)
    return result


def verify(source,directory,*,cache_mib=0):
    integer(cache_mib,'cache MiB',0,128)
    root=Path(directory).absolute()
    if root.is_symlink() or root.resolve(strict=True)!=root or not root.is_dir():fail('choose a canonical local master directory')
    if {p.name for p in root.iterdir()}!={MOVIE,REPORT}:fail('unexpected lossless master directory members')
    stored,report_file=_read(root,REPORT,MAX_RECORD_BYTES)
    if (not isinstance(stored,dict) or stored.get('format')!=FORMAT or
        stored.get('sha256')!=_digest({k:v for k,v in stored.items() if k!='sha256'})):
        fail('invalid lossless master report checksum')
    with tempfile.TemporaryDirectory(prefix='.lossless-master-verify-') as td:
        work=Path(td);src,_,files,project,_,_=_project_snapshot(source,work/'source')
        if stored['source']!={'manifest':src.name,'files':files,'revision':_revision(project,files,src.name)}:
            fail('lossless master source revision changed')
        a,b=stored['range']
        pixel={'RGB8':'rgb','RGBA8':'rgba'}.get(stored['pixel_format'])
        start,end=_range(project,a,b,pixel)
        # Decode a contained private byte-identical copy, never reopen an
        # untrusted review directory pathname directly in FFmpeg.
        private_movie=work/'verified.mov'
        meta=_movie_file(root,private_movie)
        if meta!=stored['movie']:fail('lossless movie file hash changed')
        _,audio=_audio(project,start,end,work)
        records=[];cache=make_cache(cache_mib)
        for frame in range(start,end):
            image,row=_raster(project,frame,pixel,cache)
            row['sha256']=_raster_digest(image,pixel);records.append(row);del image
        decoded=_verify(private_movie,project,start,end,pixel,records,audio)
        result=_report(src,files,project,start,end,pixel,records,audio,decoded,meta)
        if result!=stored:fail('lossless master actual pixels, audio or clock differ from recorded report')
        _transfer_files(src.parent,files,expected=files)
        if _movie_file(root)!=meta or _read(root,REPORT,MAX_RECORD_BYTES)[1]!=report_file:fail('lossless master changed during verification')
    return {'valid':True,'report_sha256':result['sha256'],'movie':result['movie'],**result['verified']}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('export');p.add_argument('project');p.add_argument('--range',nargs=2,type=int,required=True,metavar=('START','END'))
    p.add_argument('--pixel-format',choices=('rgb','rgba'),default='rgb');p.add_argument('--out',required=True);p.add_argument('--cache-mib',type=int,default=0)
    p=sub.add_parser('verify');p.add_argument('project');p.add_argument('directory');p.add_argument('--cache-mib',type=int,default=0)
    args=parser.parse_args(argv)
    try:
        if args.command=='export':
            result=export(args.project,args.out,start=args.range[0],end=args.range[1],pixel_format=args.pixel_format,cache_mib=args.cache_mib)
            print(json.dumps({'output':args.out,'report_sha256':result['sha256'],'movie':result['movie'],
                              'authored_nonopaque_frames':result['authored_nonopaque_frames'],**result['verified']},indent=2))
        else:print(json.dumps(verify(args.project,args.directory,cache_mib=args.cache_mib),indent=2))
        return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError,TimeoutError,wave.Error) as exc:
        print(f'animei lossless-master: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
