"""Guided, local-only project workflow built on the existing Animei tools."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .core import Scene, fail
from .timeline import Project, _local_scene, _stamp
from .project_history import (_direct_json, _fingerprint, _digest, _temporary_manifest,
                              snapshot, compare, restore as restore_checkpoint)
from .project_bundle import (_target, _rename_noreplace, _open_contained, _fdstamp,
                             pack, restore as restore_bundle)
from .preflight import inspect_resources
from .storyboard import export as storyboard_export
from .preview import render_preview, verify_preview
from .rendering import render_project, verify_project_mp4

REVIEW_FILES = ("preflight.json", "storyboard/sheet.png", "storyboard/plan.json", "preview.mp4")
MAX_REPORT_BYTES = 16 * 1024 * 1024
MAX_ARTIFACT_BYTES = 512 * 1024 * 1024


def _write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def _revision(path):
    path = _direct_json(path)
    stamp = _stamp(path)
    project = Project(path)
    result = {"manifest": project.manifest(), "dependencies": _fingerprint(project)}
    _guard(project, stamp)
    return project, _digest(result), stamp


def _guard(project, stamp):
    # Refuse ordinary concurrent changes between stages; the final digest
    # recheck also catches byte changes in a stable later revision.
    if project.path.resolve(strict=True) != project.path or _stamp(project.path) != stamp:
        fail("project manifest changed during workflow; reopen and review again")
    for dependencies in (*project._source_stamps.values(), project.audio_dependency_stamps()):
        for path, expected in dependencies.items():
            if path.resolve(strict=True) != path or _stamp(path) != expected:
                fail("project dependency changed during workflow; reopen and review again")


def _unchanged(path, revision):
    _, current, _ = _revision(path)
    if current != revision:
        fail("project revision changed during workflow; reopen and review again")


def _artifact(root, name):
    path = root / name
    if path.resolve(strict=True) != path or not path.is_file() or path.is_symlink():
        fail("review artifacts must be ordinary contained local files")
    digest = hashlib.sha256()
    with _open_contained(root, name) as stream:
        before = _fdstamp(stream)
        length = before[2]
        if not 0 < length <= MAX_ARTIFACT_BYTES:
            fail("review artifact size exceeds limit or is empty")
        remaining = length
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            if not block:
                fail("review artifact changed during read")
            digest.update(block)
            remaining -= len(block)
        if stream.read(1) or _fdstamp(stream) != before:
            fail("review artifact changed during read")
    if path.resolve(strict=True) != path or _stamp(path) != before:
        fail("review artifact changed during read")
    return {"sha256": digest.hexdigest(), "bytes": length}


def create(target, shots, *, audio=None):
    """Create a new manifest next to the existing local source scenes."""
    target = _direct_json(target, existing=False)
    if not isinstance(shots, list) or not shots or len(shots) > 100:
        fail("create requires 1-100 shot rows")
    first = _local_scene(target.parent, shots[0]["scene"])
    scene = Scene(first)
    data = {"version": 1, "canvas": {"width": scene.width, "height": scene.height,
                                    "fps": scene.fps}, "shots": shots}
    del scene
    if audio is not None:
        data["audio"] = audio
    with _temporary_manifest(target.parent, data) as temp:
        checked = Project(temp)
        os.link(temp, target)
    return {"status": "created", "project": str(target), **checked.summary()}


def open_project(path, *, cache_mib=0, max_tracked_mib=None):
    project, revision, stamp = _revision(path)
    resources = inspect_resources(path, scope="project", cache_mib=cache_mib,
                                  max_tracked_mib=max_tracked_mib)
    _guard(project, stamp)
    _unchanged(path, revision)
    return {"status": "opened", "revision": revision, "project": project.summary(),
            "resources": resources, "next": "review a representative range before export"}


def review(path, target, *, start, end, divisor=2, cache_mib=0, max_tracked_mib=None,
           page=1, page_size=12, mode="beats"):
    target = _target(target, folder=True)
    project, revision, stamp = _revision(path)
    resources = inspect_resources(path, scope="project", cache_mib=cache_mib,
                                  max_tracked_mib=max_tracked_mib)
    if resources["within_tracked_budget"] is False:
        fail("preflight tracked-byte budget exceeded; open project for the ledger")
    _guard(project, stamp)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".studio-review-") as temp:
        stage = Path(temp) / "review"
        stage.mkdir(mode=0o700)
        _write_json(stage/"preflight.json", resources)
        storyboard = storyboard_export(path, stage/"storyboard", mode=mode,
                                      page=page, page_size=page_size)
        _guard(project, stamp)
        rendered = render_preview(path, stage/"preview.mp4", start=start, end=end,
                                  divisor=divisor, cache_mib=cache_mib)
        _guard(project, stamp)
        verified = verify_preview(path, stage/"preview.mp4", start=start, end=end, divisor=divisor)
        _guard(project, stamp)
        _unchanged(path, revision)
        result = {"format": "animei-studio-review-1", "status": "technical_review_ready",
                  "project": project.summary(), "revision": revision,
                  "storyboard": {"page": storyboard["page"], "pages": storyboard["pages"],
                                 "cards": storyboard["cards"]},
                  "preview": verified, "render_seconds": rendered["seconds"],
                  "artifacts": {name: _artifact(stage, name) for name in REVIEW_FILES},
                  "human_visual_review_required": True,
                  "next": "review motion, story beats, captions, audio and all storyboard pages; revise or export"}
        _write_json(stage/"review.json", result)
        _rename_noreplace(stage, target)
    return {"output": str(target), **result}


def _check_review(directory, revision):
    root = Path(directory).absolute()
    if root.is_symlink() or not root.is_dir():
        fail("review must be an existing ordinary local directory")
    root = root.resolve(strict=True)
    path = root/"review.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_REPORT_BYTES:
        fail("invalid or oversized studio review report")
    with path.open("rb") as stream:
        raw = stream.read(MAX_REPORT_BYTES + 1)
    if len(raw) > MAX_REPORT_BYTES:
        fail("review report too large")
    report = json.loads(raw)
    if (not isinstance(report, dict) or report.get("format") != "animei-studio-review-1" or
            report.get("status") != "technical_review_ready" or report.get("revision") != revision):
        fail("review is not for the current project revision; review again")
    if report.get("artifacts") != {name: _artifact(root, name) for name in REVIEW_FILES}:
        fail("review artifact bytes changed; review again")
    return report


def export(path, target, *, review_dir, cache_mib=0, max_tracked_mib=None):
    target = _target(target, folder=True)
    project, revision, stamp = _revision(path)
    reviewed = _check_review(review_dir, revision)
    resources = inspect_resources(path, scope="project", cache_mib=cache_mib,
                                  max_tracked_mib=max_tracked_mib)
    if resources["within_tracked_budget"] is False:
        fail("preflight tracked-byte budget exceeded; open project for the ledger")
    _guard(project, stamp)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".studio-export-") as temp:
        stage = Path(temp) / "export"
        stage.mkdir(mode=0o700)
        rendered = render_project(path, stage/"final.mp4", cache_mib=cache_mib)
        _guard(project, stamp)
        verified = verify_project_mp4(path, stage/"final.mp4")
        _guard(project, stamp)
        _unchanged(path, revision)
        _check_review(review_dir, revision)
        result = {"format": "animei-studio-export-1", "status": "technical_export_verified",
                  "revision": revision, "project": project.summary(),
                  "review_preview": reviewed["preview"], "verification": verified,
                  "render_seconds": rendered["seconds"],
                  "artifacts": {"final.mp4": _artifact(stage, "final.mp4")},
                  "human_final_visual_review_required": True,
                  "next": "watch full final video and listen to audio before delivery; verification is not creative approval"}
        _write_json(stage/"export.json", result)
        _rename_noreplace(stage, target)
    return {"output": str(target), **result}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    q = sub.add_parser("create", help="create a new project from existing local scenes")
    q.add_argument("--out", required=True)
    q.add_argument("--shot", action="append", nargs=4, required=True,
                   metavar=("ID", "SCENE", "START", "END"))
    q.add_argument("--audio", help="optional local project master WAV")
    for name in ("open", "review", "export"):
        q = sub.add_parser(name)
        q.add_argument("project")
        q.add_argument("--cache-mib", type=int, default=0)
        q.add_argument("--max-tracked-mib", type=int)
        if name != "open":
            q.add_argument("--out", required=True)
        if name == "review":
            q.add_argument("--start", type=int, required=True)
            q.add_argument("--end", type=int, required=True)
            q.add_argument("--divisor", type=int, choices=(1,2,4), default=2)
            q.add_argument("--page", type=int, default=1)
            q.add_argument("--page-size", type=int, default=12)
            q.add_argument("--mode", choices=("overview","beats"), default="beats")
        if name == "export":
            q.add_argument("--review-dir", required=True)
    q = sub.add_parser("revise", help="save a new same-directory manifest")
    q.add_argument("project");q.add_argument("--out", required=True)
    q.add_argument("--trim", nargs=3, metavar=("ID","START","END"))
    q.add_argument("--order", nargs="+")
    q.add_argument("--dissolve", nargs=2, metavar=("ID","FRAMES"))
    q.add_argument("--dissolve-alpha", choices=("straight","premultiplied"))
    for name in ("checkpoint", "backup", "recover", "restore"):
        q = sub.add_parser(name);q.add_argument("source");q.add_argument("--out", required=True)
    q = sub.add_parser("compare");q.add_argument("before");q.add_argument("after")
    a = p.parse_args(argv)
    try:
        if a.command == "create":
            result = create(a.out, [{"id": i, "scene": s, "start": int(start), "end": int(end)}
                                    for i,s,start,end in a.shot], audio=a.audio)
        elif a.command == "revise":
            trim = (a.trim[0], int(a.trim[1]), int(a.trim[2])) if a.trim else None
            dissolve = (a.dissolve[0], int(a.dissolve[1])) if a.dissolve else None
            if trim is None and a.order is None and dissolve is None:
                fail("revise needs a trim, order or dissolve edit")
            result = {"status": "new_revision_requires_review", **Project(a.project).write_edited(
                a.out, trim=trim, order=a.order, dissolve=dissolve, dissolve_alpha=a.dissolve_alpha)}
        elif a.command == "compare":
            result = compare(a.before, a.after)
        elif a.command in ("checkpoint","backup","recover","restore"):
            fn = {"checkpoint":snapshot,"backup":pack,"recover":restore_checkpoint,"restore":restore_bundle}[a.command]
            result = {"status": a.command+"_verified", **fn(a.source, a.out)}
        else:
            settings = {"cache_mib":a.cache_mib, "max_tracked_mib":a.max_tracked_mib}
            if a.command == "open":
                result = open_project(a.project, **settings)
            elif a.command == "review":
                result = review(a.project, a.out, start=a.start, end=a.end, divisor=a.divisor,
                                mode=a.mode, page=a.page, page_size=a.page_size, **settings)
            else:
                result = export(a.project, a.out, review_dir=a.review_dir, **settings)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, AttributeError,
            subprocess.SubprocessError) as exc:
        print(f"animei studio: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
