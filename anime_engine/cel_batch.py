"""Review and atomically insert a coordinated set of registered artist cels."""
from __future__ import annotations

import argparse
import gc
import json
import math
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw, ImageFont
from .cel_inbetween import (_request as _single_request, _folder, _sha, _write_guide,
                            _revision, MAX_INTERVAL, MAX_LOCAL_PIXELS)
from .cel_edit import _held
from .core import Scene, fail, MAX_FILE
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest, _direct_json, MAX_RECORD_BYTES
from .registered_ora import _file, _read, _json
from .scene_revision import (_snapshot, _copy_and_fingerprint, review, _pose,
                             MAX_REPORT_BYTES)
from .rig import point

HANDOFF = "animei-coordinated-cel-handoff-1"
PLAN = "animei-coordinated-cel-insert-1"
HANDOFF_NAME = "batch-handoff.json"
PLAN_NAME = "batch-plan.json"
MAX_LAYERS = 4
MAX_GUIDE_BYTES = 128 * 1024 * 1024
MAX_CANDIDATE_BYTES = 48 * 1024 * 1024


def _requests(doc, scene, request):
    if (not isinstance(request, dict) or set(request) != {"version", "start", "end", "layers"}
            or type(request["version"]) is not int or request["version"] != 1):
        fail("request requires version 1, shared start/end and layers")
    rows = request["layers"]
    if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_LAYERS:
        fail("select two to four coordinated held-cel tracks")
    parsed = []
    ids = set()
    selected_pixels = 0
    for i, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or set(row) != {"layer", "pins"}
                or not isinstance(row["layer"], str) or row["layer"] in ids):
            fail("each layer requires a distinct existing layer ID and pins")
        ids.add(row["layer"])
        req = {"version": 1, "start": request["start"], "end": request["end"], **row}
        _, events, assets, size, facts = _single_request(doc, scene, req)
        selected_pixels += size[0] * size[1]
        parsed.append((f"{i:02d}", req, events, assets, size, facts))
    # Keep the combined artist work no larger than the established single
    # local-canvas limit; native shot review has its own separate budget.
    if selected_pixels > MAX_LOCAL_PIXELS:
        fail("combined local drawing canvases exceed four million pixels")
    return parsed


def _artifact(root, name, limit):
    data = _read(root, name, limit)
    return {"size": len(data), "sha256": _sha(data)}


def _context(stage, scene, selected):
    """Actual native surrounding frames, plus a readable projected art detail."""
    start = selected[0][-1]["start"]
    end = selected[0][-1]["end"]
    frames = (start - 1, start, end)
    board = Image.new("RGB", (1080, 690), "#1b252e")
    d = ImageDraw.Draw(board)
    d.text((12, 8), "COORDINATED CEL / SHOT CONTEXT", font=ImageFont.load_default(size=22), fill="white")
    d.text((12, 37), f"Native {scene.width} x {scene.height} | [{start}, {end}) | {scene.fps}fps",
           font=ImageFont.load_default(size=15), fill="#b9dce2")
    records = []
    for idx, frame in enumerate(frames):
        im = scene.frame(frame)
        pose = _pose(scene, frame)
        corners = []
        for _, req, events, assets, _, _ in selected:
            a = assets[_held(events, frame)].getchannel("A").getbbox()
            if a:
                m = pose[req["layer"]]["affine"]
                corners.extend(point(m, x, y) for x in (a[0], a[2]) for y in (a[1], a[3]))
        if corners:
            margin = 24
            box = (max(0, math.floor(min(p[0] for p in corners)) - margin),
                   max(0, math.floor(min(p[1] for p in corners)) - margin),
                   min(scene.width, math.ceil(max(p[0] for p in corners)) + margin),
                   min(scene.height, math.ceil(max(p[1] for p in corners)) + margin))
        else:
            box = None
        if box and (box[2] <= box[0] or box[3] <= box[1]):
            box = None
        name = f"context-{frame:05d}.png"
        im.save(stage / name, format="PNG")
        rec = {"frame": frame, "file": name, "native_rgba_sha256": _sha(im.tobytes()),
               "detail_bounds": list(box) if box else None}
        records.append(rec)
        x = idx * 356 + 12
        d.text((x, 64), f"F{frame} / " + ("PREVIOUS" if idx == 0 else "CURRENT" if idx == 1 else "FOLLOWING"),
               font=ImageFont.load_default(size=15), fill="white")
        # Both scaled guide panels come from the exact same composited image.
        full = im.copy()
        full.thumbnail((345, 305), Image.Resampling.LANCZOS)
        bg = Image.new("RGBA", full.size, "#111b22")
        bg.alpha_composite(full)
        board.paste(bg.convert("RGB"), (x + (345-full.width)//2, 85))
        d.text((x, 399), "SELECTED INK REGION" if box else "NO PROJECTED INK IN FRAME",
               font=ImageFont.load_default(size=14), fill="#b9dce2")
        if box:
            detail = im.crop(box)
            detail.thumbnail((345, 240), Image.Resampling.LANCZOS)
            backdrop = Image.new("RGBA", detail.size, "#111b22")
            backdrop.alpha_composite(detail)
            board.paste(backdrop.convert("RGB"), (x + (345-detail.width)//2, 425))
        del im, full, bg
    board.save(stage / "shot-context.png", format="PNG")
    return records


def _handoff(doc, scene, files, name, request, stage):
    selected = _requests(doc, scene, request)
    tracks = []
    artifacts = {}
    for slot, req, events, assets, size, facts in selected:
        folder = stage / slot
        folder.mkdir()
        guides = _write_guide(folder, size, assets, facts)
        artifacts.update({f"{slot}/{n}": v for n, v in guides.items()})
        tracks.append({"slot": slot, "candidate_file": slot + ".png", "exposure": facts})
    context = _context(stage, scene, selected)
    for n in ["shot-context.png"] + [r["file"] for r in context]:
        artifacts[n] = _artifact(stage, n, MAX_FILE)
    if sum(v["size"] for v in artifacts.values()) > MAX_GUIDE_BYTES:
        fail("coordinated artist handoff exceeds 128 MiB")
    record = {"format": HANDOFF, "source": name, "files": files, "request": request,
              "tracks": tracks, "context": context, "artifacts": artifacts}
    record["sha256"] = _digest(record)
    if len(_canonical(record)) > MAX_RECORD_BYTES:
        fail("handoff exceeds metadata budget")
    return record


def _check_artifacts(folder, raw, record):
    if _read(folder, HANDOFF_NAME, MAX_RECORD_BYTES) != raw:
        fail("artist batch handoff changed")
    for n, expected in record["artifacts"].items():
        limit = 48 * 1024 * 1024 if n.endswith(".ora") else MAX_FILE
        if _artifact(folder, n, limit) != expected:
            fail("preserved artist guide or native shot context changed")


def prepare(scene_path, request_path, target):
    target = _target(target, folder=True)
    request_path = _direct_json(request_path)
    raw = _file(request_path, 64 * 1024)
    request = _json(raw)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".cel-batch-guide-") as td:
        temp = Path(td)
        stage = temp / "handoff"; stage.mkdir()
        p, doc, files, staged = _snapshot(scene_path, temp / "source")
        scene = Scene(staged)
        record = _handoff(doc, scene, files, p.name, request, stage)
        (stage / HANDOFF_NAME).write_bytes(_canonical(record))
        if _copy_and_fingerprint(p.parent, files) != files or _file(request_path, 64 * 1024) != raw:
            fail("source or request changed during coordinated handoff")
        _rename_noreplace(stage, target)
    return record


def _check_handoff(folder, doc, scene, files, name, stage):
    raw = _read(folder, HANDOFF_NAME, MAX_RECORD_BYTES)
    record = _json(raw)
    if not isinstance(record, dict) or record.get("format") != HANDOFF:
        fail("expected a generated coordinated cel handoff")
    expected = _handoff(doc, scene, files, name, record.get("request"), stage)
    if _canonical(record) != _canonical(expected):
        fail("handoff differs from source or generated context")
    _check_artifacts(folder, raw, record)
    return record, raw


def _candidates(folder, selected):
    result = {}
    remaining = MAX_CANDIDATE_BYTES
    for slot, *_ in selected:
        data = _read(folder, slot + ".png", min(MAX_FILE, remaining))
        remaining -= len(data)
        result[slot] = data
    return result


def _verify_review(visual, source_name, files, facts):
    structure = visual["structure"]
    expected = sorted((r["layer"], ["cels"]) for r in facts)
    if (structure["added_layers"] or structure["removed_layers"] or structure["layer_order_changed"]
            or structure["scene_fields_changed"]
            or [(r["layer"], r["changed_fields"]) for r in structure["changed_layers"]] != expected):
        fail("unexpected coordinated revision structure")
    names = sorted(r["candidate"]["asset"] for r in facts)
    if (visual["before"]["files"] != files or visual["dependencies"]["added"] != names
            or visual["dependencies"]["changed"] != [source_name]):
        fail("unexpected coordinated dependency revision")
    start, end = facts[0]["start"], facts[0]["end"]
    for r in visual["frames"]:
        if r["pose"]["changed_controls"]:
            fail("coordinated cels changed evaluated rig or camera")
        if not start <= r["frame"] < end and r["before_rgba_sha256"] != r["after_rgba_sha256"]:
            fail("adjacent unedited native frame differs")
    if not any(r["pixel_difference"]["visible_either_matte"]["pixels"] for r in visual["frames"]
               if start <= r["frame"] < end):
        fail("coordinated cels have no visible effect in the native interval")


def _check_review_files(path, supplied):
    # Fixed names and deterministic exact report, not arbitrary metadata paths.
    root = path.parent
    report = _json(_read(root, "before-after/review.json", MAX_REPORT_BYTES))
    if (not isinstance(report, dict) or report.get("review_sha256") != supplied.get("review_sha256")
            or _digest({k: v for k, v in report.items() if k != "review_sha256"}) != report.get("review_sha256")
            or report.get("comparison_sha256") != supplied.get("comparison_sha256")):
        fail("native batch review report changed")
    if _sha(_read(root, "before-after/comparison.png", MAX_FILE)) != supplied["comparison_sha256"]:
        fail("coordinated comparison image changed")
    frames = report.get("frames")
    if not isinstance(frames, list) or not 3 <= len(frames) <= MAX_INTERVAL + 2:
        fail("invalid native batch review frames")
    for frame in frames:
        if not isinstance(frame, dict) or type(frame.get("frame")) is not int:
            fail("invalid native batch review frame")
        region = frame.get("region_detail")
        if region:
            name = f"region-{frame['frame']:05d}.png"
            if region.get("file") != name or _sha(_read(root, "before-after/" + name, MAX_FILE)) != region.get("sha256"):
                fail("a reviewed native region changed")


def _run(scene_path, handoff_dir, candidate_dir, target, supplied=None, accept=None, plan_input=None):
    handoff_dir = _folder(handoff_dir)
    candidate_dir = _folder(candidate_dir)
    target = _target(target, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".cel-batch-insert-") as td:
        temp = Path(td); stage = temp / "result"
        p, doc, files, staged = _snapshot(scene_path, stage if supplied is not None else temp / "candidate")
        scene = Scene(staged)
        guide = temp / "guide"; guide.mkdir()
        handoff, raw = _check_handoff(handoff_dir, doc, scene, files, p.name, guide)
        selected = _requests(doc, scene, handoff["request"])
        candidates = _candidates(candidate_dir, selected)
        if supplied is not None:
            if supplied.get("handoff_sha256") != handoff["sha256"]:
                fail("approval refers to another coordinated handoff")
            approved = supplied.get("tracks")
            if (not isinstance(approved, list) or len(approved) != len(selected)
                    or any(not isinstance(r, dict) or r.get("slot") != slot
                           or r.get("exposure", {}).get("candidate", {}).get("sha256") != _sha(candidates[slot])
                           for r, (slot, *_) in zip(approved, selected))):
                fail("approval refers to different artist drawings")
        if supplied is None:
            stage.mkdir()
        elif any((stage / n).exists() for n in ("before-after", PLAN_NAME)):
            fail("source dependency conflicts with revision output")
        # Each distinct requested layer is edited against its original renderer
        # image pool. The running JSON contains only previous selected changes.
        # _revision validates the whole track, including terminal exposure.
        facts = []
        for slot, req, *_ in selected:
            fact = _revision(doc, scene, staged, files, req, candidates[slot])
            facts.append({"slot": slot, "exposure": fact})
            doc = _json(_read(staged.parent, staged.name, MAX_FILE))
        del selected, scene
        gc.collect()
        validated = Scene(staged); del validated; gc.collect()
        visual = review(p, staged, facts[0]["exposure"]["preview_frames"], stage / "before-after")
        _verify_review(visual, p.name, files, [r["exposure"] for r in facts])
        report = {"format": PLAN, "source": p.name, "handoff_sha256": handoff["sha256"],
                  "tracks": facts, "review_sha256": visual["review_sha256"],
                  "comparison_sha256": visual["comparison_sha256"]}
        report["sha256"] = _digest(report)
        if len(_canonical(report)) > MAX_RECORD_BYTES:
            fail("coordinated plan exceeds record budget")
        if supplied is not None and (_canonical(supplied) != _canonical(report) or report["sha256"] != accept):
            fail("approval differs from current coordinated revision; regenerate review")
        old = {n: f for n, f in files.items() if n != p.name}
        if _copy_and_fingerprint(staged.parent, old) != old or _copy_and_fingerprint(p.parent, files) != files:
            fail("original scene closure changed")
        for slot, data in candidates.items():
            if _read(candidate_dir, slot + ".png", MAX_FILE) != data:
                fail("artist drawing changed during coordinated review")
        if plan_input is not None:
            if _file(plan_input[0], MAX_RECORD_BYTES) != plan_input[1]:
                fail("batch plan changed during publication")
            _check_review_files(plan_input[0], supplied)
        _check_artifacts(handoff_dir, raw, handoff)
        (stage / PLAN_NAME).write_bytes(_canonical(report))
        _rename_noreplace(stage, target)
    return report


def plan(scene_path, handoff_dir, candidate_dir, target):
    return _run(scene_path, handoff_dir, candidate_dir, target)


def apply(scene_path, handoff_dir, candidate_dir, reviewed_plan, target, accept):
    path = _direct_json(reviewed_plan)
    raw = _file(path, MAX_RECORD_BYTES)
    supplied = _json(raw)
    if (not isinstance(supplied, dict) or supplied.get("format") != PLAN or supplied.get("sha256") != accept
            or accept != _digest({k: v for k, v in supplied.items() if k != "sha256"})):
        fail("explicit exact reviewed coordinated plan SHA-256 required")
    _check_review_files(path, supplied)
    return _run(scene_path, handoff_dir, candidate_dir, target, supplied, accept, (path, raw))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("prepare"); p.add_argument("scene"); p.add_argument("request"); p.add_argument("--out", required=True)
    p = subs.add_parser("plan"); p.add_argument("scene"); p.add_argument("handoff"); p.add_argument("drawings"); p.add_argument("--out", required=True)
    p = subs.add_parser("apply"); p.add_argument("scene"); p.add_argument("handoff"); p.add_argument("drawings")
    p.add_argument("reviewed_plan"); p.add_argument("--out", required=True); p.add_argument("--accept", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare": result = prepare(args.scene, args.request, args.out)
        elif args.command == "plan": result = plan(args.scene, args.handoff, args.drawings, args.out)
        else: result = apply(args.scene, args.handoff, args.drawings, args.reviewed_plan, args.out, args.accept)
        print(json.dumps(result, indent=2)); return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError, AttributeError) as exc:
        print("animei cel-batch: " + str(exc)); return 2


if __name__ == "__main__":
    raise SystemExit(main())
