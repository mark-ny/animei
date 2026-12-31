"""Offline project artist workspace: discover drawings, prepare a cel pass and inspect reviewed frames."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import tempfile

from PIL import Image

from . import artist_map, project_cels
from .artist_workspace_ui import page
from .cel_inbetween import MAX_INTERVAL, MAX_LOCAL_PIXELS, _folder
from .core import MAX_FILE, fail
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest
from .registered_ora import _file, _json, _png, _png_bytes, _read
from .scene_revision import MAX_WORK_PIXELS
from .shot_replace import _project_snapshot, _transfer_files

FORMAT = "animei-artist-workspace-1"
REQUEST = "animei-artist-workspace-request-1"
MAX_HTML = 20 * 1024 * 1024
MAX_LOCAL_THUMBNAILS = 192
MAX_EMBEDDED_IMAGES = 12 * 1024 * 1024
HASH = re.compile(r"[0-9a-f]{64}\Z")


def _thumbnail(image, limit):
    copy = image.convert("RGBA")
    copy.thumbnail(limit, Image.Resampling.LANCZOS)
    return "data:image/png;base64," + base64.b64encode(_png_bytes(copy)).decode("ascii")


def _write_page(stage, data):
    html = page(data).encode("utf-8")
    if len(html) > MAX_HTML:
        fail("workspace exceeds 20 MiB HTML budget")
    (stage / "index.html").write_bytes(html)
    return artist_map._hash_file(stage / "index.html")


def build(project_path, target, *, frames=None):
    """Fresh read-only local workspace, bound to original validated source closure."""
    target = _target(target, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".artist-workspace-") as td:
        work = Path(td)
        src, _, files, project, _, _ = _project_snapshot(project_path, work / "source")
        inv = artist_map._inventory(project, files)
        source = {"manifest": src.name, "sha256": _digest(files)}
        focus, track = artist_map._focus(project, inv, None, None, frames)
        stage = work / "workspace"
        stage.mkdir()
        samples = artist_map._review(project, focus, track, stage)
        previews = []
        budget = 0
        for row in samples:
            with Image.open(stage / row["file"]) as im:
                thumb = _thumbnail(im, (480, 600))
            budget += len(thumb)
            previews.append({**row, "preview": thumb})
        # Only standalone integer-frame held banks can author new cels.
        # Include entire source bank (even if source frames are outside a trim).
        paths = set()
        scenes = []
        for scene in inv["scenes"]:
            layers = []
            for layer in scene["layers"]:
                route = layer["route"]
                size = route.get("local_size", [])
                eligible = (
                    "anime_engine.cel_edit" in route["tools"] and len(size) == 2
                    and size[0] * size[1] <= MAX_LOCAL_PIXELS
                    and min(size) >= 3
                )
                bank = layer["bank"]
                if eligible:
                    bank = [{"frame": round(b["time"] * project.fps), "asset": b["asset"]}
                            for b in bank]
                    paths.update(b["asset"] for b in bank)
                layers.append({"id": layer["id"], "kind": layer["kind"],
                               "eligible": eligible, "size": size, "route": route["notes"],
                               "bank": bank if eligible else []})
            scenes.append({**scene, "layers": layers})
        thumbnails = {}
        for path in sorted(paths)[:MAX_LOCAL_THUMBNAILS]:
            with Image.open(project.root / path) as image:
                thumb = _thumbnail(image, (240, 240))
            if budget + len(thumb) > MAX_EMBEDDED_IMAGES:
                break
            thumbnails[path] = thumb
            budget += len(thumb)
        if budget > MAX_EMBEDDED_IMAGES:
            fail("workspace sample previews exceed image budget; select fewer frames")
        assets = [{"path": p, "size": a["size"], "sha256": a["sha256"],
                   "uses": [{"shot": u["shot"], "layer": u["layer"]} for u in a["used_in"]],
                   "preview": thumbnails.get(p)} for p, a in inv["assets"].items()]
        data = {"format": FORMAT, "mode": "select", "source": source,
                "canvas": list(project.size), "fps": project.fps, "frames": project.frames,
                "shots": inv["shots"], "scenes": scenes, "assets": assets,
                "samples": previews, "focus": focus,
                "limits": {"interval": MAX_INTERVAL, "pixels": MAX_WORK_PIXELS},
                "thumbnail_count": len(thumbnails), "thumbnail_candidates": len(paths)}
        html = _write_page(stage, data)
        # Retain exact native samples (full-resolution PNGs) alongside the
        # embedded lower-resolution review UI. No executable input included.
        report = {"format": FORMAT, "source": source, "focus": focus, "samples": samples,
                  "counts": inv["counts"], "local_thumbnails": len(thumbnails),
                  "thumbnail_candidates": len(paths), "html": html,
                  "artifacts": {p.name: artist_map._hash_file(p) for p in sorted(stage.iterdir())}}
        report["sha256"] = _digest(report)
        (stage / "workspace.json").write_bytes(_canonical(report))
        _transfer_files(src.parent, files, expected=files)
        _rename_noreplace(stage, target)
    return report


def prepare(project_path, request_path, target):
    """Turn an explicitly exported source-bound request into the guarded ORA handoff."""
    target = _target(target, folder=True)
    raw = _file(request_path, 64 * 1024)
    envelope = _json(raw)
    if (not isinstance(envelope, dict) or set(envelope) != {"format", "source", "request"}
            or envelope["format"] != REQUEST or not isinstance(envelope["source"], dict)
            or set(envelope["source"]) != {"manifest", "sha256"}
            or not isinstance(envelope["source"]["sha256"], str)
            or not HASH.fullmatch(envelope["source"]["sha256"])
            or not isinstance(envelope["source"]["manifest"], str)):
        fail("choose a valid source-bound artist workspace request")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".artist-workspace-prepare-") as td:
        stage = Path(td) / "pass"
        stage.mkdir()
        request = stage / "request.json"
        request.write_bytes(_canonical(envelope["request"]))
        handoff = project_cels.prepare(project_path, request, stage / "handoff")
        source = handoff["source"]
        if envelope["source"] != {"manifest": source["manifest"], "sha256": source["sha256"]}:
            fail("project differs from workspace source; rebuild the workspace before preparing")
        if _file(request_path, 64 * 1024) != raw:
            fail("workspace request changed during preparation")
        _transfer_files(Path(project_path).absolute().parent.resolve(strict=True),
                        source["files"], expected=source["files"])
        # Source/request are rechecked by the existing handoff workflow; only
        # matched output is published. No reviewed edit applied here.
        _rename_noreplace(stage, target)
    return {"format": REQUEST, "source": envelope["source"], "request": envelope["request"],
            "handoff_sha256": handoff["sha256"]}


def review(review_dir, target):
    """Portable visual inspection of archived project-plan frames, not approval."""
    target = _target(target, folder=True)
    root = _folder(review_dir)
    plan, raw = project_cels._record(root, project_cels.PLAN_NAME, project_cels.PLAN)
    facts = plan["selection"]
    frames = facts["review_frames"]
    if (not isinstance(frames, list) or not 1 <= len(frames) <= 10
            or any(type(f) is not int or not 0 <= f <= 100000 for f in frames)
            or frames != sorted(set(frames))):
        fail("invalid project review frame list")
    rows = plan["review_frames"]
    if not isinstance(rows, list) or [r["frame"] for r in rows] != frames:
        fail("review frame numbers differ from selection")
    names, expected = project_cels._review_items(facts, plan["artifacts"])
    project_cels._check_items(root, names, expected)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".artist-workspace-review-") as td:
        stage = Path(td) / "review"
        stage.mkdir()
        output = []
        native_pixels = budget = total_bytes = 0
        size = None
        for row in rows:
            frame = row["frame"]
            display = {"frame": frame}
            for side in ("before", "after"):
                record = row[side]
                name = f"{side}-{frame:05d}.png"
                if record["frame"] != frame or record["file"] != name:
                    fail("invalid native review frame name")
                blob = _read(root, "project-review/" + name, min(MAX_FILE, project_cels.MAX_PNG_BYTES-total_bytes))
                total_bytes += len(blob)
                if record["image"] != expected["project-review/" + name] or record["image"] != {
                        "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}:
                    fail("native review frame differs from recorded bytes")
                im = _png(blob, size)
                size = im.size
                native_pixels += im.width * im.height
                if native_pixels > MAX_WORK_PIXELS:
                    fail("review exceeds native pixel budget")
                digest = hashlib.sha256(im.tobytes()).hexdigest()
                if digest != record["raw_rgba_sha256"]:
                    fail("native review pixels differ from recorded digest")
                thumb = _thumbnail(im, (520, 650))
                budget += len(thumb)
                if budget > MAX_EMBEDDED_IMAGES:
                    fail("review thumbnails exceed image budget")
                display[side] = {**record, "preview": thumb}
                (stage / name).write_bytes(blob)
            changed = display["before"]["raw_rgba_sha256"] != display["after"]["raw_rgba_sha256"]
            if type(row["changed"]) is not bool or row["changed"] != changed:
                fail("invalid review change flag")
            if row["before"]["contributors"] != row["after"]["contributors"]:
                fail("review contributor mapping differs")
            display["changed"] = changed
            output.append(display)
        if [r["frame"] for r in output if r["changed"]] != plan["changed_project_frames"]:
            fail("review change summary differs from native frames")
        if not plan["changed_project_frames"] or any(not facts["project_interval"][0] <= f < facts["project_interval"][1]
                    for f in plan["changed_project_frames"]):
            fail("review change outside requested interval or no visible change")
        data = {"format": FORMAT, "mode": "review", "plan_sha256": plan["sha256"],
                "request": plan["request"], "selection": facts,
                "samples": output, "canvas": list(size)}
        html = _write_page(stage, data)
        # Detect changed original artifacts during export. This viewer checks
        # archived bytes, not the independent re-render required at apply.
        project_cels._check_items(root, names, expected)
        if _read(root, project_cels.PLAN_NAME, project_cels.MAX_RECORD_BYTES) != raw:
            fail("project plan changed during viewer export")
        receipt = {"format": FORMAT, "mode": "review", "plan_sha256": plan["sha256"],
                   "frames": frames, "changed": plan["changed_project_frames"], "html": html,
                   "artifacts": {p.name: artist_map._hash_file(p) for p in sorted(stage.iterdir())}}
        receipt["sha256"] = _digest(receipt)
        (stage / "workspace.json").write_bytes(_canonical(receipt))
        _rename_noreplace(stage, target)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    p = subs.add_parser("build"); p.add_argument("project")
    p.add_argument("--frame", action="append", type=int)
    p.add_argument("--out", required=True)
    p = subs.add_parser("prepare"); p.add_argument("project"); p.add_argument("request")
    p.add_argument("--out", required=True)
    p = subs.add_parser("review"); p.add_argument("directory"); p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "build":
            result = build(args.project, args.out, frames=args.frame)
        elif args.action == "prepare":
            result = prepare(args.project, args.request, args.out)
        else:
            result = review(args.directory, args.out)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
        parser.exit(2, "animei artist workspace: " + str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
