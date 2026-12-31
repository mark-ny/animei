"""Measure an actual bounded local preview render and its Linux encoder processes."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

from .core import fail, integer
from .project_bundle import _index, _rename_noreplace, _target
from .project_history import _digest, _direct_json
from .timeline import _stamp

FORMAT = 'animei-render-diagnostic-1'
MAX_FRAMES = 120
MAX_PIXELS = 250_000_000
MAX_SECONDS = 300
MAX_VIDEO_BYTES = 128 * 1024 * 1024
MAX_RESULT_BYTES = 2 * 1024 * 1024
MAX_SAMPLES = 3000
MAX_PROC_ENTRIES = 32768
SAMPLE_INTERVAL = 0.2
FLAGS = ('ANIMEI_FRAME_REUSE', 'ANIMEI_AFFINE_WINDOW',
         'ANIMEI_MESH_TEXTURE_WINDOW', 'ANIMEI_CACHE_SCAN_RESISTANT')


def _stat_values(raw):
    """Read Linux /proc/PID/stat; comm may itself contain spaces/parentheses."""
    first, last = raw.find('('), raw.rfind(')')
    if first < 1 or last <= first:
        raise ValueError('malformed process stat')
    pid = int(raw[:first].strip())
    tail = raw[last+1:].split()
    if len(tail) < 22:
        raise ValueError('short process stat')
    return pid, int(tail[2]), int(tail[3]), max(0, int(tail[21]))


def _sample_group(pid):
    """Only count own worker's isolated session/process group, never host totals."""
    size = os.sysconf('SC_PAGE_SIZE')
    worker = descendants = processes = descendant_count = 0
    # A process can exit between directory enumeration and stat read.
    # Failure to read the /proc directory itself is a monitoring failure.
    with os.scandir('/proc') as entries:
        for n,item in enumerate(entries):
            if n>=MAX_PROC_ENTRIES:
                raise ValueError('process table exceeds diagnostic scan limit')
            if not item.name.isdecimal():
                continue
            try:
                with open(f'/proc/{item.name}/stat', encoding='ascii', errors='replace') as stream:
                    member, group, session, pages = _stat_values(stream.read(8192))
            except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
                continue
            if group != pid or session != pid:
                continue
            processes += 1
            if member == pid:
                worker += pages * size
            else:
                descendants += pages * size
                descendant_count += 1
    return {'worker_rss_bytes':worker, 'descendant_rss_bytes':descendants,
            'aggregate_rss_bytes':worker+descendants, 'processes_observed':processes,
            'descendant_processes_observed':descendant_count}


def _hash_file(path):
    if path.is_symlink() or not path.is_file():
        fail('expected regular diagnostic output')
    stamp=_stamp(path)
    if not 1 <= stamp[2] <= MAX_VIDEO_BYTES:
        fail('preview exceeds bounded output size')
    digest=hashlib.sha256()
    with path.open('rb') as inp:
        for chunk in iter(lambda:inp.read(1024*1024),b''):
            digest.update(chunk)
    if _stamp(path)!=stamp:
        fail('diagnostic preview changed while fingerprinting')
    return {'bytes':stamp[2], 'sha256':digest.hexdigest()}


def _usage():
    own=resource.getrusage(resource.RUSAGE_SELF)
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'worker_user_seconds':own.ru_utime,'worker_system_seconds':own.ru_stime,
            'waited_children_user_seconds':children.ru_utime,'waited_children_system_seconds':children.ru_stime,
            'worker_kernel_peak_rss_bytes':own.ru_maxrss*1024,
            'largest_waited_child_peak_rss_bytes':children.ru_maxrss*1024,
            'aggregate_cpu_seconds':own.ru_utime+own.ru_stime+children.ru_utime+children.ru_stime}


def _worker(source, stage, start, end, divisor, cache_mib):
    """This private entry point runs a fixed local project operation only."""
    stage=Path(stage)
    result=stage/'worker.json'
    try:
        from .preview import PreviewRange
        from .rendering import render
        from .timeline import Project
        # Also bound any single temporary output file in worker/subprocess.
        soft,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
        cap=min([MAX_VIDEO_BYTES]+[v for v in (soft,hard) if v!=resource.RLIM_INFINITY])
        resource.setrlimit(resource.RLIMIT_FSIZE,(cap,hard))
        manifest=_direct_json(source)
        identity=_stamp(manifest)
        project=Project(manifest)
        index=_index(project)
        if _stamp(manifest)!=identity:
            fail('project manifest changed during validation')
        preview=PreviewRange(project,start,end,divisor)
        if project.width*project.height*preview.frames>MAX_PIXELS:
            fail('diagnostic exceeds 250 million native source pixels; shorten range')
        # render() already independently decodes every output frame and PCM
        # audio sample interval before publishing its MP4. No second encode.
        movie=stage/'preview.mp4'
        rendered=render(preview,movie,cache_mib)
        video=_hash_file(movie)
        if _index(project)!=index or _stamp(manifest)!=identity:
            fail('project source changed during diagnostic')
        # Paths in render() are private temp names; publish relative names only.
        rendered['output']='preview.mp4'
        report={'status':'verified','source_revision_sha256':index['sha256'],
                'source_manifest':manifest.name,'source_files':index['files'],
                'preview':{**rendered,**preview.report()},'preview_file':video,
                'cpu_accounting':_usage()}
    except Exception as exc:
        report={'status':'blocked','reason':f'{type(exc).__name__}: {str(exc)[:500]}'}
    payload=json.dumps(report,ensure_ascii=False,allow_nan=False)+'\n'
    if len(payload.encode('utf-8'))>MAX_RESULT_BYTES:
        payload=json.dumps({'status':'blocked','reason':'worker result exceeds report limit'})
    with result.open('x',encoding='utf-8') as stream:
        stream.write(payload)


def _stop(child):
    # Group kill covers a blocked write, verification decoder or FFmpeg.
    try:
        os.killpg(child.pid,signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait()


def _monitor(child, timeout, rss_limit):
    start=time.monotonic()
    samples=[]
    reason=None
    completed=False
    try:
        while True:
            elapsed=time.monotonic()-start
            if elapsed>=timeout:
                reason='wall_timeout'
                break
            if len(samples)>=MAX_SAMPLES:
                reason='sample_limit'
                break
            row=_sample_group(child.pid)
            row['elapsed_seconds']=round(time.monotonic()-start,6)
            if row['processes_observed']:
                samples.append(row)
                if rss_limit is not None and row['aggregate_rss_bytes']>rss_limit:
                    reason='sampled_rss_exceeded'
                    break
            if time.monotonic()-start>=timeout:
                reason='wall_timeout'
                break
            # Observe worker exit without reaping its PID. Until wait(),
            # that PID is reserved and cannot identify an unrelated new
            # session during the final process-group cleanup.
            status=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            if status is not None:
                completed=True
                if _sample_group(child.pid)['descendant_processes_observed']:
                    reason='remaining_worker_processes'
                break
            time.sleep(min(SAMPLE_INTERVAL,max(0,timeout-(time.monotonic()-start))))
    except (OSError,ValueError):
        reason='sampling_failed'
    finally:
        if reason is not None or not completed:
            _stop(child)
        else:
            child.wait()
    # A successful worker must have at least one live process observation.
    if reason is None and not samples:
        reason='no_process_samples'
    summary={'elapsed_seconds':round(time.monotonic()-start,6),
             'sample_interval_seconds':SAMPLE_INTERVAL,'sample_count':len(samples),
             'peak_sampled_aggregate_rss_bytes':max((s['aggregate_rss_bytes'] for s in samples),default=None),
             'peak_sampled_worker_rss_bytes':max((s['worker_rss_bytes'] for s in samples),default=None),
             'peak_sampled_descendant_rss_bytes':max((s['descendant_rss_bytes'] for s in samples),default=None),
             'max_observed_processes':max((s['processes_observed'] for s in samples),default=0),
             'samples':samples}
    return reason,summary


def diagnostic(source,target,*,start,end,divisor=2,cache_mib=0,timeout=120,max_sampled_mib=None):
    if (not sys.platform.startswith('linux') or not Path('/proc/self/stat').is_file() or
            not hasattr(os,'waitid') or not hasattr(os,'WNOWAIT')):
        fail('render diagnostic requires Linux with readable /proc')
    integer(start,'start frame',0,17999);integer(end,'end frame',start+1,18000)
    if end-start>MAX_FRAMES:
        fail('diagnostic range exceeds 120 frames')
    if type(divisor) is not int or divisor not in (1,2,4):
        fail('preview divisor must be 1, 2 or 4')
    integer(cache_mib,'cache MiB',0,128)
    integer(timeout,'timeout seconds',1,MAX_SECONDS)
    if max_sampled_mib is not None:
        integer(max_sampled_mib,'sampled RSS advisory limit MiB',1,32768)
    rss_limit=None if max_sampled_mib is None else max_sampled_mib*1024**2
    source=_direct_json(source);target=_target(target,folder=True)
    flags={name:os.environ.get(name,'0') for name in FLAGS}
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.render-diagnostic-') as td:
        temp=Path(td);stage=temp/'artifact';stage.mkdir(mode=0o700)
        # Only this known interpreter and engine function, never an executable,
        # command or Python source read from the user's project.
        env=os.environ.copy()
        env['PYTHONPATH']=str(Path(__file__).resolve().parent.parent)
        command=[sys.executable,'-c',
                 'import sys;from anime_engine.render_diagnostic import _worker;_worker(sys.argv[1],sys.argv[2],*map(int,sys.argv[3:]))',
                 str(source),str(stage),str(start),str(end),str(divisor),str(cache_mib)]
        child=subprocess.Popen(command,cwd=temp,env=env,stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        reason,measured=_monitor(child,timeout,rss_limit)
        data=None
        if reason is None and child.returncode==0:
            path=stage/'worker.json'
            if path.is_file() and not path.is_symlink() and path.stat().st_size<=MAX_RESULT_BYTES:
                try:
                    data=json.loads(path.read_text(encoding='utf-8'))
                except (OSError,ValueError):
                    pass
            if not isinstance(data,dict) or data.get('status') not in ('verified','blocked'):
                reason='invalid_worker_result'
            elif data.get('status')=='blocked':
                reason=data.get('reason','worker blocked')
        elif reason is None:
            reason='worker_failed'
        report={'format':FORMAT,'status':'blocked' if reason is not None else 'verified',
                'reason':reason,'request':{'range':[start,end],'divisor':divisor,'cache_mib':cache_mib,
                                          'timeout_seconds':timeout,'max_sampled_rss_bytes':rss_limit},
                'engine_flags':flags,'worker_returncode':child.returncode,'observed':measured,
                'limitations':[
                    'Observed RSS = sampled sum of Linux process-group RSS, including worker and visible encoder/decoder descendants; shared pages may be counted twice, races and brief peaks may be missed.',
                    'Sampled RSS limit and wall timeout are stop conditions, not an OS memory limit or protection from OOM.',
                    'Worker and waited-child CPU seconds are OS cumulative usage on successful runs; largest waited-child kernel RSS is not an aggregate simultaneous child peak and may include inherited fork/exec pages.',
                    'Scope includes project loading, source hashing, native composition, scaling, encoding, independent decode and final hashing; parent monitor, cache outside process RSS, and other jobs are excluded.',
                    'No performance, memory, or quality guarantee for another device; divisor reduces encoded dimensions, not native scene source composition.',
                ]}
        if reason is not None:
            return report
        if _hash_file(stage/'preview.mp4')!=data['preview_file']:
            fail('verified preview changed after worker exit')
        if data['preview']['decoded_frames']!=end-start:
            fail('worker preview frame count mismatch')
        report.update({k:v for k,v in data.items() if k!='status'})
        report['diagnostic_sha256']=_digest(report)
        payload=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
        if len(payload.encode('utf-8'))>MAX_RESULT_BYTES:
            fail('diagnostic report exceeds 2 MiB')
        (stage/'worker.json').unlink()
        (stage/'diagnostic.json').write_text(payload,encoding='utf-8')
        _rename_noreplace(stage,target)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project');parser.add_argument('--out',required=True)
    parser.add_argument('--range',nargs=2,type=int,required=True,metavar=('START','END'))
    parser.add_argument('--divisor',type=int,choices=(1,2,4),default=2)
    parser.add_argument('--cache-mib',type=int,default=0)
    parser.add_argument('--timeout',type=int,default=120)
    parser.add_argument('--max-sampled-mib',type=int)
    args=parser.parse_args(argv)
    try:
        report=diagnostic(args.project,args.out,start=args.range[0],end=args.range[1],
                          divisor=args.divisor,cache_mib=args.cache_mib,timeout=args.timeout,
                          max_sampled_mib=args.max_sampled_mib)
        # Detailed samples are in the successful report file; blocked runs
        # return all metrics in JSON stdout but publish no partial artifact.
        if report['status']=='verified':
            print(json.dumps({'output':args.out,'diagnostic_sha256':report['diagnostic_sha256'],
                              'preview':report['preview'],'cpu_accounting':report['cpu_accounting'],
                              'observed':{k:v for k,v in report['observed'].items() if k!='samples'}}))
            return 0
        print(json.dumps(report))
        return 2
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,IndexError,AttributeError,subprocess.SubprocessError) as exc:
        print(f'animei render-diagnostic: {exc}',file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())
