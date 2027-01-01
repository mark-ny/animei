"""Verify contiguous native checkpoint jobs and deliver one full-project MP4."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from . import frame_job as job
from .audio_edit import _revision
from .core import fail, integer
from .png_sequence import _canonical_existing
from .preview import PreviewRange
from .project_history import MAX_RECORD_BYTES, _canonical, _digest
from .rendering import make_cache, render, _project_shot_report
from .shot_replace import _project_snapshot, _read

# Aggregate bounds are separate from the unchanged individual job caps.
MAX_JOBS = 6
MAX_FRAMES = 900
MAX_SECONDS = 45
MAX_NATIVE_PIXELS = 2_000_000_000
MAX_DECLARED_BYTES = 3 * 1024**3


def _bound(project):
    if (project.frames > min(MAX_FRAMES, MAX_SECONDS * project.fps)
            or project.width * project.height * project.frames > MAX_NATIVE_PIXELS):
        fail("delivery exceeds 900 frames, 45 seconds or two billion native pixels")
    if project.width % 2 or project.height % 2:
        fail("native checkpoint delivery requires even dimensions")


def _roots(paths):
    if not isinstance(paths, (tuple, list)) or not 2 <= len(paths) <= MAX_JOBS:
        fail("choose 2–6 explicitly ordered, complete native frame jobs")
    roots = [_canonical_existing(p, directory=True) for p in paths]
    if len(set(roots)) != len(roots) or len({job._identity(p) for p in roots}) != len(roots):
        fail("duplicate frame job")
    if any(a.is_relative_to(b) for a in roots for b in roots if a != b):
        fail("frame job directories must not be nested")
    return roots


def plan(source, *, frames_per_job=150):
    """Describe exact half-open native frame intervals without creating caches."""
    integer(frames_per_job, "requested frames per job", 1, 300)
    source = Path(source).absolute()
    with tempfile.TemporaryDirectory(dir=source.parent, prefix=".frame-delivery-plan-") as td:
        context = job._context()
        src, _, files, project, _, _ = _project_snapshot(source, Path(td)/"source")
        _bound(project)
        max_chunk = min(frames_per_job, 300, project.fps*15,
                        job.MAX_JOB_PIXELS // (project.width * project.height))
        if max_chunk < 1:
            fail("native canvas exceeds individual checkpoint job capacity")
        # A small project may legitimately need only one job; direct the
        # operator to the existing single-job export path in that case.
        ranges = [[a, min(a+max_chunk, project.frames)]
                  for a in range(0, project.frames, max_chunk)]
        if len(ranges) > MAX_JOBS:
            fail("plan requires more than six jobs; choose a larger frames-per-job")
        result = {"frames": project.frames, "fps": project.fps, "size": list(project.size),
                  "source_revision": _revision(project, files, src.name),
                  "ranges": ranges, "divisor": 1, "single_job": len(ranges)==1,
                  "aggregate_declared_max_mib": MAX_DECLARED_BYTES//1024**2}
        # Avoid claiming a disk prediction. A suggested equal budget bounds
        # the aggregate, but may not suffice for dense artwork.
        result["suggested_max_mib_per_job"] = min(1024, result["aggregate_declared_max_mib"]//len(ranges))
        job._guard_source(src, files, {"context": context})
        return result


def _expected_headers(src, files, project, roots):
    """Rebuild every expected header from trusted project + validated settings."""
    rows = []
    next_frame = declared = 0
    for root in roots:
        stored, _ = _read(root, job.HEADER, MAX_RECORD_BYTES)
        job._check_header(stored)
        if stored.get("divisor") != 1:
            fail("delivery requires full native-size jobs (divisor 1)")
        values = stored.get("range")
        if not isinstance(values, list) or len(values) != 2:
            fail("invalid frame job range")
        view = PreviewRange(project, *values, divisor=1)
        if view.start != next_frame:
            fail("ordered job ranges must be contiguous without gaps or overlaps, from frame zero")
        maximum = integer(stored.get("job_max_bytes"), "job byte budget", 1024**2, job.MAX_JOB_BYTES)
        if maximum % 1024**2:
            fail("invalid frame job disk budget")
        declared += maximum
        if declared > MAX_DECLARED_BYTES:
            fail("sum of declared job budgets exceeds 3072 MiB")
        header = job._header(src, files, view, stored.get("cache_mib"), maximum//1024**2)
        if stored != header:
            fail("stale frame job source, range or engine context; create a new job")
        rows.append((root, header, view))
        next_frame = view.end
    if next_frame != project.frames:
        fail("ordered job ranges must cover the entire project timeline")
    return rows, declared


class PreparedProject:
    """Serve exact cached RGBA in absolute order; retain whole-project PCM."""
    audio_input_format = "wav"

    def __init__(self, project, ranges):
        self.source_project = project
        self.root = project.root
        self.size = project.size
        self.width, self.height = self.size
        self.frames, self.fps, self.duration = project.frames, project.fps, project.duration
        self.ranges = tuple(ranges)
        self.ends = tuple(r.end for r in ranges)
        self._decoded_frames = 0

    @property
    def audio(self):
        return self.source_project.audio

    @property
    def audio_clips(self):
        return self.source_project.audio_clips

    def frame(self, index, *, patch_cache=None):
        integer(index, "prepared project frame", 0, self.frames-1)
        if index != self._decoded_frames:
            fail('export must decode bound cached frames exactly once in order')
        view = self.ranges[bisect_right(self.ends, index)]
        image = view.frame(index-view.start)
        self._decoded_frames += 1
        return image

    def require_full_decode(self):
        if self._decoded_frames != self.frames:
            fail('export did not decode every bound cached frame')
        for view in self.ranges:
            view.require_full_decode()


def _collect(expected, *, validated=None, export_preflight=False):
    results = []
    total = 0
    for i,(root, header, view) in enumerate(expected):
        records, size = job._scan(root, header, view,
                                  validated=None if validated is None else validated[i][0],
                                  export_preflight=export_preflight)
        if len(records) != view.frames:
            fail("frame job is incomplete; resume preparation first")
        total += size
        if total > MAX_DECLARED_BYTES:
            fail("aggregate checkpoint byte budget exceeded")
        results.append((records, size))
    return results, total


@contextmanager
def _validated(source, roots, scratch_parent, *, export_preflight=False):
    """Collect and hold all job locks through verification or final export."""
    with ExitStack() as stack:
        identities = {root: stack.enter_context(job._lock(root)) for root in roots}
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory(
            dir=scratch_parent, prefix=".frame-delivery-")))
        src, _, files, project, _, _ = _project_snapshot(source, temp/"source")
        _bound(project)
        expected, declared = _expected_headers(src, files, project, roots)
        collected, total = _collect(expected,export_preflight=export_preflight)
        ranges = [job.PreparedRange(view, root, header, records)
                  for (root, header, view), (records, _) in zip(expected, collected, strict=True)]
        report = {"format": "animei-frame-delivery-1",
                  "source_revision": expected[0][1]["source"]["revision"],
                  "frames": project.frames, "fps": project.fps, "size": list(project.size),
                  "verified_frames": project.frames, "job_bytes": total,
                  "job_max_bytes": declared,
                  "jobs": [{"range": header["range"], "job_sha256": header["sha256"],
                            "verified_frames": len(records), "job_bytes": size,
                            "receipts_sha256": _digest(records)}
                           for (_, header, _), (records, size)
                           in zip(expected, collected, strict=True)]}

        prepared = PreparedProject(project, ranges)
        def recheck():
            if export_preflight:
                prepared.require_full_decode()
            job._guard_source(src, files, expected[0][1])
            for root, token in identities.items():
                job._guard_job(root, token)
            if _collect(expected,validated=collected) != (collected, total):
                fail("checkpoint jobs changed during delivery")
            # Detect changes during the second complete scan too, before
            # publication. As with frame_job, trusted/cooperative local cache
            # only; simultaneous malicious modifications are not authenticated.
            job._guard_source(src, files, expected[0][1])
            for root, token in identities.items():
                job._guard_job(root, token)

        yield temp, project, prepared, expected, report, recheck


def verify(source, jobs, *, recompute=False):
    if type(recompute) is not bool:
        fail("recompute must be boolean")
    roots = _roots(jobs)
    with _validated(source, roots, roots[0].parent) as (_, project, prepared, expected, result, recheck):
        if recompute:
            for view, (_, header, _) in zip(prepared.ranges, expected, strict=True):
                cache = make_cache(header["cache_mib"])
                for i, receipt in enumerate(view.records):
                    actual = project.frame(view.start+i, patch_cache=cache)
                    if job._rgba_hash(actual) != receipt["png"]["rgba_sha256"]:
                        fail("cached frame differs from independent source evaluation")
        recheck()
        return {**result, "valid": True, "recomputed_frames": project.frames if recompute else 0}


def _export_roots(source, roots, output, *, before_encode=None, before_publish=None):
    """Internal full-project encoder; callers validate roots and optional outer plan.

    Both callbacks execute with all frame-job locks held. A batch coordinator
    may bind an additional immutable plan before encoding and recheck its
    own lock and metadata immediately before the final no-replace link.
    """
    target = Path(output).absolute()
    parent = _canonical_existing(target.parent, directory=True)
    target = parent / target.name
    if (target.suffix.lower() != ".mp4" or target.exists() or target.is_symlink()
            or any(target.is_relative_to(root) for root in roots)):
        fail("choose a fresh MP4 outside all frame job directories")
    parent_identity = job._identity(parent)
    with _validated(source, roots, parent,export_preflight=True) as (temp, project, prepared, expected, report, recheck):
        if before_encode is not None:
            before_encode(project, expected, report)
        movie = temp/"out.mp4"
        result = render(prepared, movie, cache_mib=0)
        prepared.require_full_decode()
        if not 0 < movie.stat().st_size <= job.MAX_EXPORT_BYTES:
            fail("verified MP4 exceeds final export byte cap")
        # Full independent stream decode and timing validation in render().
        # Bind the actual single final output to the cache verification report.
        with movie.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else None
            if digest is None:  # Python 3.10 supports streaming fallback.
                h = hashlib.sha256()
                for block in iter(lambda: stream.read(1024**2), b""):
                    h.update(block)
                digest = h.hexdigest()
            os.fsync(stream.fileno())
        result = {**result, **report, "output": str(target), "output_sha256": digest,
                  "output_bytes": movie.stat().st_size, "prepared_frames_used": project.frames,
                  "shots": _project_shot_report(project), "dissolves": project.transition_report()}
        if project.audio_clips:
            result["audio_clips"] = [clip.summary() for clip in project.audio_clips]
        # Report is entirely derived before the committed MP4 is linked.
        if len(_canonical(result)) > MAX_RECORD_BYTES:
            fail("delivery report exceeds byte limit")
        recheck()
        if before_publish is not None:
            before_publish()
        job._guard_directory(parent, parent_identity)
        os.link(movie, target)
        job._sync_dir(parent)
        return result


def export(source, jobs, output):
    return _export_roots(source, _roots(jobs), output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("project")
    p.add_argument("--frames-per-job", type=int, default=150)
    p = sub.add_parser("verify")
    p.add_argument("project")
    p.add_argument("jobs", nargs="+")
    p.add_argument("--recompute", action="store_true")
    p = sub.add_parser("export")
    p.add_argument("project")
    p.add_argument("jobs", nargs="+")
    p.add_argument("--out", required=True)
    a = parser.parse_args(argv)
    try:
        if a.command == "plan":
            value = plan(a.project, frames_per_job=a.frames_per_job)
        elif a.command == "verify":
            value = verify(a.project, a.jobs, recompute=a.recompute)
        else:
            value = export(a.project, a.jobs, a.out)
        print(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, IndexError,
            AttributeError, EOFError, subprocess.SubprocessError) as exc:
        print(f"animei frame-delivery: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
