"""Plan, prepare/resume and deliver a bounded native project from one local batch."""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import frame_delivery as delivery, frame_job as job
from .audio_edit import _revision
from .core import fail, integer
from .png_sequence import _canonical_existing, _new_directory
from .preview import PreviewRange
from .project_bundle import _rename_noreplace
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .rendering import make_cache
from .shot_replace import _project_snapshot, _read

FORMAT = "animei-render-batch-1"
MANIFEST = "batch.json"
MIB = 1024**2


def _settings(frames_per_job, cache_mib, total_mib):
    return {"frames_per_job": integer(frames_per_job, "maximum frames per job", 1, 300),
            "cache_mib": integer(cache_mib, "patch cache MiB", 0, 128),
            "total_mib": integer(total_mib, "aggregate logical MiB budget", 1,
                                 delivery.MAX_DECLARED_BYTES//MIB)}


def _name(index):
    return f"job-{index+1:02d}"


def _plan(src, files, project, settings):
    """Derive all names, ranges, budgets and exact headers from the source."""
    settings = _settings(**settings)
    delivery._bound(project)
    largest = min(settings["frames_per_job"], 300, 15*project.fps,
                  job.MAX_JOB_PIXELS//(project.width*project.height))
    if largest < 1:
        fail("native canvas exceeds individual checkpoint job capacity")
    count = (project.frames+largest-1)//largest
    if not 1 <= count <= delivery.MAX_JOBS:
        fail("batch requires more than six jobs; choose a larger frames-per-job")
    # Balanced half-open intervals avoid a tiny last range. Native rendering
    # remains on absolute project time; a boundary may bisect a dissolve.
    # A suggested budget is a cap, not a promise about image density or disk.
    allocated = min(settings["total_mib"], count*(job.MAX_JOB_BYTES//MIB))
    base, extra = divmod(allocated, count)
    if base < 1:
        fail("aggregate budget requires at least one MiB per job")
    context = job._context()
    rows, headers = [], []
    for i in range(count):
        a = i*project.frames//count
        b = (i+1)*project.frames//count
        view = PreviewRange(project, a, b, divisor=1)
        header = job._header(src, files, view, settings["cache_mib"], base+(i<extra))
        if header["context"] != context:
            fail("engine context changed while planning native jobs")
        if len(_canonical(header)) > header["job_max_bytes"]:
            fail("frame job header exceeds disk budget")
        rows.append({"name": _name(i), "range": [a,b], "job_sha256": header["sha256"],
                     "job_max_bytes": header["job_max_bytes"]})
        headers.append((header, view))
    value = {"format": FORMAT, "source": {"manifest": src.name,
                    "revision": _revision(project, files, src.name),
                    "closure_sha256": _digest(files),
                    "source_bytes": sum(r["bytes"] for r in files.values())},
             "context": context, "settings": settings, "frames": project.frames,
             "fps": project.fps, "size": list(project.size), "divisor": 1,
             "job_max_bytes": sum(r["job_max_bytes"] for r in rows), "jobs": rows}
    value["sha256"] = _digest(value)
    if len(_canonical(value)) > MAX_RECORD_BYTES:
        fail("batch manifest exceeds byte limit")
    return value, headers


def _read_plan(root):
    saved, info = _read(root, MANIFEST, MAX_RECORD_BYTES)
    if (not isinstance(saved, dict) or saved.get("format") != FORMAT or
            saved.get("sha256") != _digest({k:v for k,v in saved.items() if k!="sha256"}) or
            info["sha256"] != hashlib.sha256(_canonical(saved)).hexdigest() or
            not isinstance(saved.get("settings"), dict) or
            not isinstance(saved.get("jobs"), list) or
            not 1 <= len(saved["jobs"]) <= delivery.MAX_JOBS):
        fail("invalid batch manifest or checksum")
    _settings(**saved["settings"])
    return saved, info


def _layout(root, count):
    # Never use a stored string to select arbitrary directories. Every name
    # is derived from the bounded number of ranges in the local manifest.
    names = [_name(i) for i in range(count)]
    if {p.name for p in root.iterdir()} != {MANIFEST, job.LOCK, *names}:
        fail("unexpected or missing render batch member")
    roots = [_canonical_existing(root/name, directory=True) for name in names]
    if len({job._identity(p) for p in roots}) != count:
        fail("duplicate render batch job identity")
    if any(p.is_symlink() or not p.is_file() for p in (root/MANIFEST, root/job.LOCK)):
        fail("unsafe render batch metadata member")
    return roots


def _guard(root, token, saved, info, roots):
    job._guard_job(root, token)
    if _read_plan(root) != (saved, info):
        fail("batch manifest changed during operation")
    if _layout(root, len(roots)) != roots:
        fail("render batch layout changed during operation")


def _source_not_internal(source, root):
    if _canonical_existing(source).is_relative_to(root):
        fail("project source must be outside the render batch")


def _status(root, saved, scanned, *, new_frames=0, recomputed=0):
    rows = []
    for wanted, (records,size) in zip(saved["jobs"], scanned, strict=True):
        n = len(records)
        rows.append({**wanted, "verified_frames": n, "complete": n == wanted["range"][1]-wanted["range"][0],
                     "job_bytes": size, "receipts_sha256": _digest(records)})
    count = sum(r["verified_frames"] for r in rows)
    total = sum(r["job_bytes"] for r in rows)
    return {"format": FORMAT, "directory": str(root), "batch_sha256": saved["sha256"],
            "source_revision": saved["source"]["revision"], "source_closure_sha256": saved["source"]["closure_sha256"],
            "frames": saved["frames"], "fps": saved["fps"], "size": saved["size"], "native": True,
            "verified_frames": count, "new_frames": new_frames, "recomputed_frames": recomputed,
            "remaining_frames": saved["frames"]-count,
            "next_frame": count if count < saved["frames"] else None,
            "complete": count == saved["frames"], "job_bytes": total,
            "job_max_bytes": saved["job_max_bytes"], "requested_total_mib": saved["settings"]["total_mib"],
            "free_disk_bytes_observed": shutil.disk_usage(root).free,
            "jobs": rows}


def create(source, directory, *, frames_per_job=150, cache_mib=0, total_mib=512):
    """Atomically publish all empty jobs + immutable manifest; render nothing yet."""
    settings = _settings(frames_per_job,cache_mib,total_mib)
    source = _canonical_existing(source)
    root = _new_directory(directory)
    parent_identity = job._identity(root.parent)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".render-batch-create-") as td:
        work = Path(td)
        src, _, files, project, _, _ = _project_snapshot(source, work/"source")
        saved, headers = _plan(src, files, project, settings)
        stage = work/"batch";stage.mkdir(mode=0o700)
        job._write_json(stage/MANIFEST,saved,MAX_RECORD_BYTES)
        with (stage/job.LOCK).open("xb") as f:
            f.flush();os.fsync(f.fileno())
        scanned = []
        for row, (header, _) in zip(saved["jobs"], headers, strict=True):
            child = stage/row["name"];child.mkdir(mode=0o700)
            n = job._write_json(child/job.HEADER,header,MAX_RECORD_BYTES)
            with (child/job.LOCK).open("xb") as f:
                f.flush();os.fsync(f.fileno())
            job._sync_dir(child)
            scanned.append(([],n))
        job._sync_dir(stage)
        job._guard_source(src,files,headers[0][0])
        job._guard_directory(root.parent,parent_identity)
        _rename_noreplace(stage,root);job._sync_dir(root.parent)
        return _status(root,saved,scanned)


@contextmanager
def _open_batch(source, directory):
    root = _canonical_existing(directory,directory=True)
    _source_not_internal(source,root)
    with ExitStack() as stack:
        token = stack.enter_context(job._lock(root))
        saved,info = _read_plan(root)
        roots = _layout(root,len(saved["jobs"]))
        tokens = [stack.enter_context(job._lock(p)) for p in roots]
        work = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=root.parent,prefix=".render-batch-work-")))
        src,_,files,project,_,_ = _project_snapshot(source,work/"source")
        current,headers = _plan(src,files,project,saved["settings"])
        if current != saved:
            fail("stale render batch source, settings or engine context; create a new batch")
        def guard():
            _guard(root,token,saved,info,roots)
            for p, child_token in zip(roots,tokens,strict=True):
                job._guard_job(p,child_token)
            job._guard_source(src,files,headers[0][0])
        guard()
        yield root,saved,roots,tokens,headers,work,guard


def _scan_all(saved, roots, headers, *, validated=None):
    values = []
    total = 0
    incomplete = False
    for i,(root,(header,view)) in enumerate(zip(roots,headers,strict=True)):
        records,size = job._scan(root,header,view,validated=None if validated is None else validated[i][0])
        if incomplete and records:
            fail("out-of-order batch records; prepare ranges in order or create a new batch")
        incomplete |= len(records) != view.frames
        total += size
        if total > saved["job_max_bytes"]:
            fail("aggregate render batch byte cap exceeded")
        values.append((records,size))
    return values


def status(source,directory,*,recompute=False):
    if type(recompute) is not bool:
        fail("recompute must be boolean")
    with _open_batch(source,directory) as (root,saved,roots,_,headers,_,guard):
        scanned = _scan_all(saved,roots,headers)
        if recompute:
            for (header,view),(records,_) in zip(headers,scanned,strict=True):
                cache = make_cache(header["cache_mib"])
                for i,row in enumerate(records):
                    if job._rgba_hash(view.frame(i,patch_cache=cache)) != row["png"]["rgba_sha256"]:
                        fail("cached frame differs from independent source evaluation")
        guard()
        if _scan_all(saved,roots,headers,validated=scanned) != scanned:
            fail("render batch changed during verification")
        guard()
        return _status(root,saved,scanned,recomputed=sum(len(r) for r,_ in scanned) if recompute else 0)


def prepare(source,directory,*,max_new=300):
    """Prepare at most max_new new frames globally, crossing range boundaries."""
    integer(max_new,"maximum new frames across batch",1,delivery.MAX_FRAMES)
    with _open_batch(source,directory) as (root,saved,roots,tokens,headers,work,guard):
        scanned = _scan_all(saved,roots,headers)
        completed=0
        for i,(child,token,(header,view),(records,size)) in enumerate(zip(roots,tokens,headers,scanned,strict=True)):
            if len(records)==view.frames:
                continue
            guard()
            cache=make_cache(header["cache_mib"])
            for k in range(len(records),min(view.frames,len(records)+max_new-completed)):
                record,added=job._commit_frame(child,token,header,view,k,cache,header["job_max_bytes"]-size,work)
                records.append(record);size+=added;completed+=1
            del cache
            scanned[i]=(records,size)
            if completed==max_new:
                break
        guard()
        if _scan_all(saved,roots,headers,validated=scanned)!=scanned:
            fail("render batch changed during preparation")
        guard()
        return _status(root,saved,scanned,new_frames=completed)


def export(source,directory,output):
    root = _canonical_existing(directory,directory=True)
    _source_not_internal(source,root)
    destination = Path(output).absolute()
    parent = _canonical_existing(destination.parent,directory=True)
    if (parent/destination.name).is_relative_to(root):
        fail("choose an MP4 outside the render batch")
    with job._lock(root) as token:
        saved,info = _read_plan(root)
        roots = _layout(root,len(saved["jobs"]))
        def guard():
            _guard(root,token,saved,info,roots)
        def bind(project,expected,report):
            # Called with every range lock and the delivery snapshot held.
            # Do not load a second Project or trust cached names or settings.
            files=expected[0][1]["source"]["files"]
            actual,headers=_plan(project.path,files,project,saved["settings"])
            if actual!=saved or [h for h,_ in headers]!=[h for _,h,_ in expected]:
                fail("stale render batch plan or frame job header")
            if report["verified_frames"]!=saved["frames"]:
                fail("render batch is incomplete")
            guard()
        # The private full-project encoder accepts 1–6 already validated
        # roots here. The public hand-specified frame_delivery API stays 2–6.
        value=delivery._export_roots(source,roots,output,before_encode=bind,before_publish=guard)
        return {**value,"batch_sha256":saved["sha256"],"source_closure_sha256":saved["source"]["closure_sha256"]}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("create");p.add_argument("project");p.add_argument("directory")
    p.add_argument("--frames-per-job",type=int,default=150)
    p.add_argument("--cache-mib",type=int,default=0)
    p.add_argument("--total-mib",type=int,default=512)
    p=sub.add_parser("status");p.add_argument("project");p.add_argument("directory")
    p.add_argument("--recompute",action="store_true")
    p=sub.add_parser("prepare");p.add_argument("project");p.add_argument("directory")
    p.add_argument("--max-new",type=int,default=300)
    p=sub.add_parser("export");p.add_argument("project");p.add_argument("directory")
    p.add_argument("--out",required=True)
    a=parser.parse_args(argv)
    try:
        if a.command=="create":
            result=create(a.project,a.directory,frames_per_job=a.frames_per_job,cache_mib=a.cache_mib,total_mib=a.total_mib)
        elif a.command=="status":
            result=status(a.project,a.directory,recompute=a.recompute)
        elif a.command=="prepare":
            result=prepare(a.project,a.directory,max_new=a.max_new)
        else:
            result=export(a.project,a.directory,a.out)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,RuntimeError,EOFError,
            subprocess.SubprocessError) as exc:
        print(f"animei render-batch: {exc}",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
