"""Compare existing bounded render presets on actual native project frames."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

from PIL import __version__ as pillow_version

from .audio_edit import _revision
from .core import fail, integer
from .frame_reuse import make_frame_reuse
from .project_history import _direct_json, _publish, _digest, _canonical, MAX_RECORD_BYTES
from .rendering import make_cache, peak_rss_mib
from .raster_bytes import raster_chunks
from .shot_replace import _project_snapshot, _transfer_files
from .timeline import Project

FORMAT='animei-render-compare-1'
from .render_config import FLAGS as FLAG_NAMES
# (use configured cache budget, affine crop, source retention, mesh window, held-frame reuse)
PRESETS={
    'legacy-cache':(1,0,0,0,0),
    'guarded-window':(1,1,1,0,0),
    'guarded-window-mesh':(1,1,1,1,0),
    'guarded-window-mesh-hold':(1,1,1,1,1),
    'uncached':(0,0,0,0,0),
    'uncached-window-mesh':(0,1,0,1,0),
}
MAX_SELECTED=24
MAX_RUN_PIXELS=64_000_000
MAX_TOTAL_PIXELS=256_000_000


def _config(name,cache_mib):
    integer(cache_mib,'comparison cache MiB',1,128)
    if name not in PRESETS:fail('unknown fixed render comparison preset')
    use,*flags=PRESETS[name]
    return {'name':name,'cache_mib':cache_mib if use else 0,
            'flags':{**dict.fromkeys(FLAG_NAMES,'0'),
                     **dict(zip(FLAG_NAMES[:4],map(str,flags),strict=True))}}


def _ranges(project,ranges):
    if not isinstance(ranges,(list,tuple)) or not 1<=len(ranges)<=4:
        fail('choose 1–4 explicit half-open frame ranges')
    indices=[];clean=[];last=0
    for r in ranges:
        if not isinstance(r,(list,tuple)) or len(r)!=2:fail('range requires two frame indices')
        a=integer(r[0],'range start',last,project.frames-1)
        b=integer(r[1],'range end',a+1,project.frames)
        last=b
        if len(indices)+b-a>MAX_SELECTED:fail('comparison exceeds 24 selected frames')
        clean.append([a,b]);indices.extend(range(a,b))
    if project.width*project.height*len(indices)>MAX_RUN_PIXELS:
        fail('comparison exceeds 64 million native input pixels per run')
    return clean,indices


def _worker(source,ranges,name,cache_mib):
    config=_config(name,cache_mib)
    if any(os.environ.get(k,'0')!=v for k,v in config['flags'].items()):
        fail('worker optimization flags do not match selected fixed preset')
    wall0=time.monotonic();cpu0=time.process_time()
    project=Project(source)
    _,indices=_ranges(project,ranges)
    cache=make_cache(config['cache_mib']);reuse=make_frame_reuse(project,cache)
    load_wall=time.monotonic()-wall0;load_cpu=time.process_time()-cpu0
    wall0=time.monotonic();cpu0=time.process_time();hashes=[];digest=hashlib.sha256()
    for index in indices:
        image=reuse.frame(index) if reuse is not None else project.frame(index,patch_cache=cache)
        if image.mode!='RGBA' or image.size!=project.size:fail('expected actual native RGBA frame')
        frame_digest=hashlib.sha256();count=0
        for chunk in raster_chunks(image,'RGBA'):
            digest.update(chunk);frame_digest.update(chunk);count+=len(chunk)
        if count!=project.width*project.height*4:fail('unexpected actual native RGBA frame byte count')
        hashes.append({'project_frame':index,'sha256':frame_digest.hexdigest()})
        del image
    return {'configuration':config,'frames':hashes,'rgba_sha256':digest.hexdigest(),
            'render_and_hash_wall_seconds':round(time.monotonic()-wall0,6),
            'render_and_hash_cpu_seconds':round(time.process_time()-cpu0,6),
            'validation_setup_wall_seconds':round(load_wall,6),
            'validation_setup_cpu_seconds':round(load_cpu,6),
            'python_process_peak_rss_mib':peak_rss_mib(),
            'cache':cache.stats() if cache else None,
            'frame_reuse':reuse.stats() if reuse else None}


def _run(source,ranges,name,cache_mib,timeout):
    config=_config(name,cache_mib)
    env={**os.environ,**config['flags'],'PYTHONDONTWRITEBYTECODE':'1'}
    cmd=[sys.executable,'-m','anime_engine.render_compare','_worker',str(source),
         json.dumps(ranges,separators=(',',':')),name,str(cache_mib)]
    p=subprocess.run(cmd,env=env,check=True,capture_output=True,text=True,timeout=timeout)
    if len(p.stdout.encode('utf-8'))>MAX_RECORD_BYTES:
        fail('comparison subprocess result exceeds report byte cap')
    data=json.loads(p.stdout)
    if not isinstance(data,dict) or data.get('configuration')!=config:
        fail('comparison subprocess returned unexpected preset')
    return data


def _identity(run,indices):
    frames=run['frames']
    if not isinstance(frames,list) or [f['project_frame'] for f in frames]!=indices:
        fail('comparison subprocess returned wrong frame mapping')
    hashes=[f['sha256'] for f in frames]+[run['rgba_sha256']]
    if any(not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h) for h in hashes):
        fail('invalid exact frame comparison digest')
    return frames,run['rgba_sha256']


def compare(source,target,*,ranges,presets=('guarded-window','uncached-window-mesh'),cache_mib=64,repeats=2,timeout=300):
    integer(cache_mib,'comparison cache MiB',1,128)
    integer(repeats,'comparison repeats',1,2)
    integer(timeout,'total comparison timeout seconds',10,600)
    if not isinstance(presets,(list,tuple)) or not 1<=len(presets)<=4:
        fail('choose 1–4 comparison candidates')
    names=['legacy-cache',*presets]
    if len(set(names))!=len(names):fail('comparison candidates must be distinct; legacy-cache is always baseline')
    for name in names:_config(name,cache_mib)
    target=_direct_json(target,existing=False)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.render-compare-') as temp:
        work=Path(temp)
        src,_,files,project,_,_=_project_snapshot(source,work/'source')
        clean,indices=_ranges(project,ranges)
        if project.width*project.height*len(indices)*len(names)*repeats>MAX_TOTAL_PIXELS:
            fail('comparison exceeds 256 million total native input pixels; shorten ranges or reduce candidates/repeats')
        identity=None;runs=[];deadline=time.monotonic()+timeout
        for repeat in range(repeats):
            # Alternate ordering after the first baseline-led round; separate
            # processes eliminate stale patch/scene caches between candidates.
            order=names if repeat%2==0 else list(reversed(names))
            for name in order:
                remaining=deadline-time.monotonic()
                if remaining<=0:fail('comparison total timeout reached')
                row=_run(project.path,clean,name,cache_mib,remaining)
                actual=_identity(row,indices)
                if identity is None:identity=actual
                elif actual!=identity:fail(f'exact native RGBA mismatch for preset {name}; no comparison published')
                runs.append({'round':repeat+1,**row})
        summary=[]
        for name in names:
            selected=[r for r in runs if r['configuration']['name']==name]
            metrics={}
            for metric in ('render_and_hash_wall_seconds','render_and_hash_cpu_seconds','python_process_peak_rss_mib'):
                values=[r[metric] for r in selected]
                metrics[metric]={'values':values,'median':round(statistics.median(values),6) if None not in values else None}
            summary.append({'configuration':_config(name,cache_mib),'observations':metrics})
        result={'format':FORMAT,'source':{'manifest':src.name,'files':files,'revision':_revision(project,files,src.name)},
                'size':list(project.size),'fps':project.fps,'ranges':clean,'selected_frames':indices,
                'baseline':'legacy-cache','repeats':repeats,'same_rgba_for_all_runs':True,
                'rgba_sha256':identity[1],'runs':runs,'summary':summary,
                'runtime':{'python':platform.python_version(),'pillow':pillow_version},
                'notes':['Native RGBA sample render and hash, not video encode or audio benchmark.',
                         'RSS is current worker Python process peak during validation/render; not encoder or aggregate host memory.',
                         'Use actual ranges of your project, compare repeated work counters and timings; no automatic preset selection, hardware or full-project speed guarantee.',
                         'Each worker explicitly sets all eight renderer optimization flags; unselected options are off. Parent process and renderer defaults are unchanged.']}
        result['sha256']=_digest(result)
        if len(_canonical(result))>MAX_RECORD_BYTES:fail('comparison receipt exceeds byte cap')
        _transfer_files(src.parent,files,expected=files)
        _publish(result,target)
    return result


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0]=='_worker':
            if len(argv)!=5:fail('invalid internal comparison worker arguments')
            print(json.dumps(_worker(argv[1],json.loads(argv[2]),argv[3],int(argv[4]))))
            return 0
        p=argparse.ArgumentParser(description=__doc__)
        p.add_argument('project');p.add_argument('--out',required=True)
        p.add_argument('--range',dest='ranges',type=int,nargs=2,action='append',metavar=('START','END'),required=True)
        p.add_argument('--preset',dest='presets',choices=tuple(n for n in PRESETS if n!='legacy-cache'),action='append')
        p.add_argument('--cache-mib',type=int,default=64);p.add_argument('--repeats',type=int,default=2)
        p.add_argument('--timeout',type=int,default=300)
        args=p.parse_args(argv)
        result=compare(args.project,args.out,ranges=args.ranges,presets=args.presets or ('guarded-window','uncached-window-mesh'),
                       cache_mib=args.cache_mib,repeats=args.repeats,timeout=args.timeout)
        print(json.dumps({'output':args.out,'comparison_sha256':result['sha256'],
                          'rgba_sha256':result['rgba_sha256'],'same_rgba_for_all_runs':True,
                          'summary':result['summary']},indent=2))
        return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError) as exc:
        print(f'animei render-compare: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
