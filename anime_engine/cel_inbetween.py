"""Prepare an artist onion-skin drawing and safely insert one new held cel."""
from __future__ import annotations

import argparse
import copy
import gc
import hashlib
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .cel_edit import _eligible, _held, _pins, _spans, MAX_CELS
from .core import Scene, fail, integer, MAX_FILE
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest, _direct_json, MAX_RECORD_BYTES
from .registered_ora import _file, _read, _json, _png, _png_bytes
from .scene_revision import (_snapshot, _copy_and_fingerprint, review,
                             MAX_WORK_PIXELS, MAX_REPORT_BYTES)

HANDOFF = "animei-new-cel-handoff-1"
PLAN = "animei-new-cel-insert-1"
MAX_INTERVAL = 6  # review every changed frame and both surrounding frames
MAX_LOCAL_PIXELS = 4_000_000
ARTIFACTS = ("onion-skin.ora", "guide.png")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _folder(path):
    p = Path(path).absolute()
    if p.is_symlink() or not p.is_dir():
        fail("choose a direct local handoff or review directory")
    return p.parent.resolve(strict=True) / p.name


def _request(doc, scene, request):
    if (not isinstance(request, dict) or set(request) != {"version", "layer", "start", "end", "pins"}
            or type(request["version"]) is not int or request["version"] != 1):
        fail("request requires version 1, layer, start, end and pins")
    row, events, assets, size = _eligible(doc, scene, request["layer"])
    if scene.frames < 3:
        fail("inbetween requires the preceding and following frames")
    start = integer(request["start"], "first new cel frame", 1, scene.frames - 2)
    end = integer(request["end"], "first restored frame", start + 1, min(start + MAX_INTERVAL, scene.frames - 1))
    frames = list(range(start - 1, end + 1))
    if 2 * scene.width * scene.height * len(frames) > MAX_WORK_PIXELS:
        fail("native review exceeds 64 million evaluated pixels; select a shorter hold")
    if size[0] * size[1] > MAX_LOCAL_PIXELS:
        fail("local drawing exceeds four million pixels")
    prev, following = _held(events, start - 1), _held(events, end)
    if prev == following or assets[prev].tobytes() == assets[following].tobytes():
        fail("select an interval between distinct local drawings for onion guides")
    covered = {_held(events, f) for f in frames}
    pin_report = _pins(request["pins"], size, {n: assets[n] for n in covered})
    facts = {"layer": row["id"], "local_size": list(size), "canvas": list(scene.size),
             "fps": scene.fps, "frames": scene.frames, "start": start, "end": end,
             "previous": {"frame": start - 1, "asset": prev},
             "following": {"frame": end, "asset": following},
             "replaced": [{"frame": f, "asset": _held(events, f)} for f in range(start, end)],
             "preview_frames": frames, "pins": pin_report,
             "exposures": _spans(events, scene.frames)}
    return row, events, assets, size, facts


def _tint(image, dark, light):
    gray = ImageOps.grayscale(image.convert("RGB"))
    tinted = ImageOps.colorize(gray, dark, light).convert("RGBA")
    tinted.putalpha(image.getchannel("A").point(lambda a: (a * 122 + 127) // 255))
    return tinted


def _marks(size, pins):
    image = Image.new("RGBA", size)
    d = ImageDraw.Draw(image)
    for pin in pins:
        x, y = pin["point"]
        radius = max(4, min(12, min(size) // 70))
        d.ellipse((x-radius, y-radius, x+radius, y+radius), outline="#293237", width=2)
        d.line((x-radius-2, y, x+radius+2, y), fill="#f9e16b", width=2)
        d.line((x, y-radius-2, x, y+radius+2), fill="#f9e16b", width=2)
    return image


def _entry(z, name, data):
    # Deterministic standard OpenRaster member metadata. Mimetype is uncompressed first.
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.external_attr = 0o600 << 16
    z.writestr(info, data)


def _write_guide(root, size, assets, facts):
    a = assets[facts["previous"]["asset"]]
    b = assets[facts["following"]["asset"]]
    previous = _tint(a, "#12546a", "#5ccdf2")
    following = _tint(b, "#a52b5e", "#ffa5bd")
    blank = Image.new("RGBA", size)
    marks = _marks(size, facts["pins"])
    # Ordered topmost first. References are hidden exact unmodified art; artists
    # export only new transparent artwork, never flatten the visible guides.
    layers = [("DRAW HERE - new transparent cel", blank, True),
              ("Registration pins - hide for export", marks, True),
              ("Next onion - pink - hide for export", following, True),
              ("Previous onion - blue - hide for export", previous, True),
              ("Next original - reference only", b, False),
              ("Previous original - reference only", a, False)]
    visible = Image.new("RGBA", size)
    for _, image, shown in reversed(layers):
        if shown:
            visible.alpha_composite(image)
    xml = ET.Element("image", {"w": str(size[0]), "h": str(size[1]), "name": "Animei registered inbetween guide", "version": "0.0.3"})
    stack = ET.SubElement(xml, "stack")
    path = root / ARTIFACTS[0]
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        _entry(z, "mimetype", b"image/openraster")
        for index, (name, image, shown) in enumerate(layers):
            src = f"data/layer-{index:02d}.png"
            ET.SubElement(stack, "layer", {"name": name, "src": src, "x": "0", "y": "0", "opacity": "1",
                                           "visibility": "visible" if shown else "hidden", "composite-op": "svg:src-over"})
            _entry(z, src, _png_bytes(image))
        _entry(z, "stack.xml", ET.tostring(xml, encoding="utf-8", xml_declaration=True))
        _entry(z, "mergedimage.png", _png_bytes(visible))
        thumb = visible.copy(); thumb.thumbnail((256, 256), Image.Resampling.LANCZOS)
        _entry(z, "Thumbnails/thumbnail.png", _png_bytes(thumb))
    if path.stat().st_size > 48 * 1024 * 1024:
        fail("onion ORA exceeds 48 MiB")
    # Readable independent visual handoff; source pixels in ORA remain native.
    panels = []
    for im in (a, visible, b):
        p = im.copy(); p.thumbnail((360, 390), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", p.size, "#e6e0d3"); canvas.alpha_composite(p)
        panels.append(canvas.convert("RGB"))
    w = max(p.width for p in panels); h = max(p.height for p in panels)
    spacing = max(w + 12, 260)
    card = Image.new("RGB", (3 * spacing + 16, h + 120), "#18272e")
    d = ImageDraw.Draw(card); font = ImageFont.load_default(size=14)
    d.text((10, 8), "REGISTERED CEL / ARTIST HANDOFF", font=ImageFont.load_default(size=20), fill="white")
    d.text((10, 37), f"New frames [{facts['start']}, {facts['end']}) | Local canvas: {size[0]} x {size[1]}", font=font, fill="#c7dedc")
    labels = (f"BEFORE  F{facts['previous']['frame']}", "ONION / blue + pink", f"AFTER  F{facts['following']['frame']}")
    for i, (label, p) in enumerate(zip(labels, panels)):
        x = 8 + i * spacing
        d.text((x, 60), label, fill="white", font=font)
        card.paste(p, (x + (spacing-p.width)//2, 82))
    d.text((10, h+98), "Separate guide layers. Hide all references and pins before exporting the new PNG.", font=font, fill="#fdcf88")
    card.save(root / ARTIFACTS[1], format="PNG")
    return {n: {"sha256": _sha((root / n).read_bytes()), "size": (root / n).stat().st_size} for n in ARTIFACTS}


def _handoff(doc, scene, files, source_name, request, guide_dir):
    _, _, assets, size, facts = _request(doc, scene, request)
    record = {"format": HANDOFF, "source": source_name, "files": files,
              "request": request, "exposure": facts,
              "artifacts": _write_guide(guide_dir, size, assets, facts)}
    record["sha256"] = _digest(record)
    if len(_canonical(record)) > MAX_RECORD_BYTES:
        fail("handoff exceeds metadata budget")
    return record


def prepare(scene_path, request_path, target):
    target = _target(target, folder=True)
    request_path = _direct_json(request_path)
    raw = _file(request_path, 64 * 1024); request = _json(raw)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".cel-onion-") as td:
        temp = Path(td); stage = temp / "handoff"; stage.mkdir()
        p, doc, files, staged = _snapshot(scene_path, temp / "source")
        scene = Scene(staged)
        record = _handoff(doc, scene, files, p.name, request, stage)
        (stage / "handoff.json").write_bytes(_canonical(record))
        if _copy_and_fingerprint(p.parent, files) != files or _file(request_path, 64 * 1024) != raw:
            fail("source or request changed during handoff")
        _rename_noreplace(stage, target)
    return record


def _check_handoff(folder, doc, scene, files, source_name, guide_dir):
    raw = _read(folder, "handoff.json", MAX_RECORD_BYTES)
    record = _json(raw)
    if not isinstance(record, dict) or record.get("format") != HANDOFF:
        fail("expected generated registered cel handoff")
    expected = _handoff(doc, scene, files, source_name, record.get("request"), guide_dir)
    if _canonical(expected) != _canonical(record):
        fail("handoff differs from current source/guide; regenerate")
    _check_artifacts(folder, raw, record)
    return record, raw


def _check_artifacts(folder, raw, record):
    if _read(folder, "handoff.json", MAX_RECORD_BYTES) != raw:
        fail("handoff metadata changed")
    for n, expected in record["artifacts"].items():
        data = _read(folder, n, 48 * 1024 * 1024)
        if {"size": len(data), "sha256": _sha(data)} != expected:
            fail("preserved artist guide changed; export a separate drawing PNG")


def _revision(doc, scene, staged, files, request, candidate):
    row, events, assets, size, facts = _request(doc, scene, request)
    new = _png(candidate, size)
    alpha = new.getchannel("A")
    amin, amax = alpha.getextrema()
    if amin != 0 or amax < 128:
        fail("new cel must contain transparent background and solid authored pixels")
    # Compare actual pixels; use cel_edit for reusing an existing drawing.
    pixels = new.tobytes()
    if any(pixels == im.tobytes() for im in assets.values()):
        fail("new drawing duplicates a declared cel; use the held-cel editor instead")
    digest = _sha(candidate)
    name = "animei-new-cel-" + digest[:32] + ".png"
    if name in files or (staged.parent / name).exists():
        fail("new cel name conflicts with existing scene closure")
    pins = _pins(request["pins"], size, {name: new})
    start, end = facts["start"], facts["end"]
    before = [_held(events, f) for f in range(scene.frames + 1)]
    result = {f: asset for f, asset in events.items() if not start <= f < end}
    result[start] = name
    if end not in result:
        result[end] = before[end]
    result = dict(sorted(result.items()))
    desired = before.copy(); desired[start:end] = [name] * (end - start)
    if len(result) > MAX_CELS or [_held(result, f) for f in range(scene.frames + 1)] != desired:
        fail("new drawing would modify an unselected frame or exceed event limit")
    out = copy.deepcopy(doc)
    next(r for r in out["layers"] if r["id"] == row["id"])["cels"] = [{"t": f/scene.fps, "asset": asset} for f, asset in result.items()]
    facts.update({"candidate": {"asset": name, "sha256": digest, "size": len(candidate),
                                "rgba_sha256": _sha(pixels), "alpha_bounds": list(alpha.getbbox()),
                                "pins": pins}, "after": _spans(result, scene.frames), "terminal_asset": before[-1]})
    with (staged.parent / name).open("xb") as f:
        f.write(candidate)
    staged.write_bytes(_canonical(out))
    return facts


def _verify_review(visual, source_name, files, facts):
    structure = visual["structure"]
    if (structure["added_layers"] or structure["removed_layers"] or structure["layer_order_changed"]
            or structure["scene_fields_changed"] or [(r["layer"], r["changed_fields"]) for r in structure["changed_layers"]] != [(facts["layer"], ["cels"])]):
        fail("unexpected native revision structure")
    if (visual["before"]["files"] != files or visual["dependencies"]["added"] != [facts["candidate"]["asset"]]
            or visual["dependencies"]["changed"] != [source_name]):
        fail("unexpected native dependency revision")
    for r in visual["frames"]:
        edited = facts["start"] <= r["frame"] < facts["end"]
        if r["pose"]["changed_controls"]:
            fail("new cel changed evaluated rig or camera")
        if not edited and r["before_rgba_sha256"] != r["after_rgba_sha256"]:
            fail("adjacent unedited native frame differs")
    if not any(r["pixel_difference"]["visible_either_matte"]["pixels"] for r in visual["frames"] if facts["start"] <= r["frame"] < facts["end"]):
        fail("new cel has no visible effect in the chosen native interval")


def _check_review_files(plan_path, supplied):
    # The exact images an artist reviewed are part of the approval. Do not
    # trust arbitrary paths from a JSON record; only the fixed output names.
    root = plan_path.parent
    review_raw = _read(root, "before-after/review.json", MAX_REPORT_BYTES)
    saved = _json(review_raw)
    if (not isinstance(saved, dict) or saved.get("review_sha256") != supplied.get("review_sha256")
            or _digest({k: v for k, v in saved.items() if k != "review_sha256"}) != saved.get("review_sha256")
            or saved.get("comparison_sha256") != supplied.get("comparison_sha256")):
        fail("review report changed; regenerate the native review")
    if _sha(_read(root, "before-after/comparison.png", MAX_FILE)) != supplied["comparison_sha256"]:
        fail("the reviewed comparison image changed")
    frames = saved.get("frames")
    if not isinstance(frames, list) or not 3 <= len(frames) <= MAX_INTERVAL + 2:
        fail("invalid saved native review frames")
    for frame in frames:
        if not isinstance(frame, dict) or type(frame.get("frame")) is not int:
            fail("invalid saved native review frame")
        region = frame.get("region_detail")
        if region:
            name = f"region-{frame['frame']:05d}.png"
            if region.get("file") != name or _sha(_read(root, "before-after/" + name, MAX_FILE)) != region.get("sha256"):
                fail("a reviewed region image changed")


def _run(scene_path, folder, drawing_path, target, supplied=None, approval=None, plan_input=None):
    folder = _folder(folder); target = _target(target, folder=True)
    drawing_path = Path(drawing_path).absolute()
    if drawing_path.suffix.lower() != ".png":
        fail("export only the new registered drawing as a local PNG")
    candidate = _file(drawing_path, MAX_FILE)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".cel-inbetween-") as td:
        temp = Path(td); stage = temp / "result"
        # Review keeps the prospective scene private; apply produces a fresh
        # portable scene with the same frozen source closure.
        p, doc, files, staged = _snapshot(scene_path, stage if supplied is not None else temp / "candidate")
        scene = Scene(staged)
        guide = temp / "guide"; guide.mkdir()
        handoff, raw = _check_handoff(folder, doc, scene, files, p.name, guide)
        if supplied is not None and (supplied.get("handoff_sha256") != handoff["sha256"]
                or not isinstance(supplied.get("exposure"), dict)
                or not isinstance(supplied["exposure"].get("candidate"), dict)
                or supplied["exposure"]["candidate"].get("sha256") != _sha(candidate)):
            fail("review approval refers to a different handoff or drawing")
        if supplied is None:
            stage.mkdir()
        elif any((stage / n).exists() for n in ("before-after", "insert-plan.json")):
            fail("source dependency conflicts with revision output")
        facts = _revision(doc, scene, staged, files, handoff["request"], candidate)
        del scene; gc.collect()
        validated = Scene(staged); del validated; gc.collect()
        visual = review(p, staged, facts["preview_frames"], stage / "before-after")
        _verify_review(visual, p.name, files, facts)
        report = {"format": PLAN, "source": p.name, "handoff_sha256": handoff["sha256"],
                  "exposure": facts, "review_sha256": visual["review_sha256"],
                  "comparison_sha256": visual["comparison_sha256"]}
        report["sha256"] = _digest(report)
        if len(_canonical(report)) > MAX_RECORD_BYTES:
            fail("new cel plan exceeds record budget")
        if supplied is not None and (_canonical(supplied) != _canonical(report) or report["sha256"] != approval):
            fail("review approval differs from source, candidate or native review; prepare a fresh review")
        old = {n: f for n, f in files.items() if n != p.name}
        if _copy_and_fingerprint(staged.parent, old) != old or _copy_and_fingerprint(p.parent, files) != files:
            fail("old scene closure changed")
        if _file(drawing_path, MAX_FILE) != candidate:
            fail("artist drawing changed during review")
        if plan_input is not None:
            if _file(plan_input[0], MAX_RECORD_BYTES) != plan_input[1]:
                fail("review plan changed during publication")
            _check_review_files(plan_input[0], supplied)
        _check_artifacts(folder, raw, handoff)
        (stage / "insert-plan.json").write_bytes(_canonical(report))
        _rename_noreplace(stage, target)
    return report


def plan(scene_path, handoff, drawing, target):
    return _run(scene_path, handoff, drawing, target)


def apply(scene_path, handoff, drawing, reviewed_plan, target, accept):
    reviewed = _direct_json(reviewed_plan)
    raw = _file(reviewed, MAX_RECORD_BYTES); supplied = _json(raw)
    if (not isinstance(supplied, dict) or supplied.get("format") != PLAN or supplied.get("sha256") != accept
            or accept != _digest({k: v for k, v in supplied.items() if k != "sha256"})):
        fail("explicit exact reviewed plan SHA-256 required")
    _check_review_files(reviewed, supplied)
    return _run(scene_path, handoff, drawing, target, supplied, accept, (reviewed, raw))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("prepare"); p.add_argument("scene"); p.add_argument("request"); p.add_argument("--out", required=True)
    p = subs.add_parser("plan"); p.add_argument("scene"); p.add_argument("handoff"); p.add_argument("drawing"); p.add_argument("--out", required=True)
    p = subs.add_parser("apply"); p.add_argument("scene"); p.add_argument("handoff"); p.add_argument("drawing"); p.add_argument("reviewed_plan"); p.add_argument("--out", required=True); p.add_argument("--accept", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare": result = prepare(args.scene, args.request, args.out)
        elif args.command == "plan": result = plan(args.scene, args.handoff, args.drawing, args.out)
        else: result = apply(args.scene, args.handoff, args.drawing, args.reviewed_plan, args.out, args.accept)
        print(json.dumps(result, indent=2)); return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError, AttributeError) as exc:
        print("animei cel-inbetween: " + str(exc)); return 2


if __name__ == "__main__":
    raise SystemExit(main())
