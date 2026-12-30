"""Bounded local registered artwork inspection and optional editable ORA handoff."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from .core import Scene, fail, integer, inverse, matrix, multiply, number
from .project_bundle import _rename_noreplace, _target
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .registered_ora import ID, _file, _fingerprint, _json, _read, _select, _snapshot, export

FORMAT = "animei-asset-inspector-1"
MAX_LAYERS = 8
MAX_ANCHORS = 32
MAX_ANCHOR_BYTES = 64 * 1024
MAX_SHEET_PIXELS = 4_000_000
BG = "#142236"
CARD = "#20334a"
TEXT = "#e7edf3"
MUTED = "#a9bbcb"
PIVOT = "#f4cc75"
ANCHOR = "#7de2e8"
WARNING = "#ff9d8e"


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _point(m, p):
    a, b, c, d, e, f = m
    x, y = p
    return [a * x + c * y + e, b * x + d * y + f]


def _local_point(m, p):
    a, c, e, b, d, f = inverse(m)
    x, y = p
    return [a * x + c * y + e, b * x + d * y + f]


def _camera(scene, t):
    cam = scene.camera.evaluate(t)
    cam["x"] += scene.width / 2
    cam["y"] += scene.height / 2
    return matrix(cam, (scene.width / 2, scene.height / 2))


def _anchor_rows(path, selected):
    if path is None:
        return [], None
    raw = _file(path, MAX_ANCHOR_BYTES)
    doc = _json(raw)
    if (
        not isinstance(doc, dict) or set(doc) != {"version", "anchors"} or
        type(doc["version"]) is not int or doc["version"] != 1 or
        not isinstance(doc["anchors"], list) or len(doc["anchors"]) > MAX_ANCHORS
    ):
        fail("anchors require version 1 and at most 32 explicit rows")
    rows, used = [], set()
    for row in doc["anchors"]:
        if (
            not isinstance(row, dict) or set(row) != {"id", "layer", "point"} or
            not isinstance(row["id"], str) or not ID.fullmatch(row["id"]) or
            row["id"] in used or not isinstance(row["layer"], str) or row["layer"] not in selected or
            not isinstance(row["point"], list) or len(row["point"]) != 2
        ):
            fail("anchor needs a unique printable ID, selected layer and asset-local [x,y]")
        used.add(row["id"])
        rows.append(row)
    return rows, _hash(raw)


def _active(scene, row, t):
    layer = scene.ids[row["id"]]
    if "asset" in row:
        return row["asset"], ["asset", None]
    if "mouths" in row:
        value = layer["cues"].at(t - layer["offset"])
        return row["mouths"][value], ["mouths", value]
    # Scene validates unique times and sorts cels. Report original slot index,
    # not index in the sorted list (the artist's file may be unsorted).
    idx, item = max(
        ((i, v) for i, v in enumerate(row["cels"]) if v["t"] <= t),
        key=lambda x: x[1]["t"],
    )
    return item["asset"], ["cels", idx]


def _image(scene, asset):
    # All files live in the private temporary snapshot; no user-supplied
    # unvalidated or remote path is opened by the inspector.
    return scene.assets[(scene.root / asset).resolve()]


def _asset_record(scene, row, blobs):
    im = _image(scene, row["asset"])
    bounds = im.getbbox(alpha_only=True)
    return {
        "drawing": row["name"], "asset": row["asset"], "slots": row["slots"],
        "size": list(im.size), "alpha_bounds": list(bounds) if bounds else None,
        "sha256": _hash(blobs[row["asset"]]),
    }


def _control(scene, ident, screen, world):
    layer = scene.ids[ident]
    pivot = layer["pivot"]
    return {
        "id": ident, "parent": layer["parent"], "pivot_local": list(pivot),
        "bind_pivot": _point(scene.bind[ident], pivot),
        "posed_pivot": _point(multiply(screen, world[ident]), pivot),
    }


def _describe(scene, doc, selections, blobs, anchor_rows, frame):
    t = frame / scene.fps
    world, opacity = scene.world_matrices(t)
    camera = _camera(scene, t)
    rows = {row["id"]: row for row in doc["layers"]}
    selected = []
    all_anchors = []
    controls = {}
    for index, ident in enumerate(dict.fromkeys(row["layer"] for row in selections), 1):
        r = rows[ident]
        l = scene.ids[ident]
        asset, slot = _active(scene, r, t)
        im = _image(scene, asset)
        bounds = im.getbbox(alpha_only=True)
        items = [_asset_record(scene, v, blobs) for v in selections if v["layer"] == ident]
        active_drawing = next(v["drawing"] for v in items if slot in v["slots"])
        control = _control(scene, ident, camera, world)
        local_pivots = []
        if "pivot" in r:
            controls[ident] = control
            local_pivots.append({"id": ident, "point": list(l["pivot"]), "screen": control["posed_pivot"]})
        if l["parent"] is not None:
            parent = l["parent"]
            controls[parent] = _control(scene, parent, camera, world)
            local_pivots.append({"id": parent, "point": _local_point(scene.bind[ident], controls[parent]["bind_pivot"]), "screen": controls[parent]["posed_pivot"]})
        # Include mesh weight bones' pivots as genuine controls, but never
        # pretend a rigid transform gives the deformed position of an
        # arbitrary artwork point on a skinned mesh.
        if "mesh" in r:
            for weight in r["mesh"].get("weights", []):
                for bone in weight:
                    controls[bone] = _control(scene, bone, camera, world)
        for a in (a for a in anchor_rows if a["layer"] == ident):
            point = [number(v, "anchor coordinate", 0, b - 1) for v, b in zip(a["point"], im.size)]
            px, py = map(round, point)
            center = im.getpixel((px, py))[3]
            neighborhood = (
                im.getchannel("A").crop((px - 1, py - 1, px + 2, py + 2)).getextrema()[0]
                if 0 < px < im.width - 1 and 0 < py < im.height - 1 else None
            )
            ar = {
                "id": a["id"], "layer": ident, "drawing": active_drawing,
                "point": point, "asset": asset, "center_alpha": center,
                "neighborhood_min_alpha": neighborhood,
                "solid_3x3": neighborhood is not None and neighborhood >= 128,
                "bind_scene_point": _point(scene.bind[ident], point),
                "posed_screen_point": None if "mesh" in r else _point(multiply(camera, world[ident]), point),
                "projection": "bind-only-mesh" if "mesh" in r else "rigid-camera",
                "marker": len(all_anchors) + 1,
            }
            all_anchors.append(ar)
        selected.append({
            "id": ident, "index": index, "parent": r.get("parent"),
            "z": l["z"], "blend_mode": l.get("blend_mode", "normal"),
            "alpha_matte": l.get("alpha_matte"), "matte_only": bool(l.get("matte_only")),
            "mesh": "mesh" in r, "active_asset": asset, "active_drawing": active_drawing,
            "active_slot": slot, "size": list(im.size),
            "alpha_bounds": list(bounds) if bounds else None, "opacity": opacity[ident],
            "pivot_local": list(l["pivot"]), "bind_matrix": list(scene.bind[ident]),
            "posed_world_matrix": list(world[ident]),
            "posed_screen_matrix": list(multiply(camera, world[ident])),
            "posed_pivot": control["posed_pivot"], "pivot_declared": "pivot" in r,
            "review_pivots": local_pivots, "drawings": items,
        })
    return selected, all_anchors, list(controls.values()), list(camera)


def _font(size=16):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Older Pillow exposes only a fixed-size bundled font.
        return ImageFont.load_default()


def _label(draw, pos, text, size=16, fill=TEXT, width=None):
    f = _font(size)
    # Avoid thousands of pixels of drawn labels from source-relative names.
    text = str(text).replace("\n", " ")[:256]
    if width is not None:
        if draw.textlength(text, font=f) > width:
            stem = text
            while stem and draw.textlength(stem + "...", font=f) > width:
                stem = stem[:-1]
            text = stem + "..." if stem else ""
    draw.text(pos, text, fill=fill, font=f)


def _crop_box(im, points):
    b = im.getbbox(alpha_only=True)
    if not b:
        return (0, 0, im.width, im.height)
    x0, y0, x1, y1 = b
    for x, y in points:
        if 0 <= x < im.width and 0 <= y < im.height:
            x0, y0 = min(x0, math.floor(x)), min(y0, math.floor(y))
            x1, y1 = max(x1, math.ceil(x + 1)), max(y1, math.ceil(y + 1))
    pad = max(3, round(max(x1 - x0, y1 - y0) * .04))
    return max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad)


def _thumbnail(sheet, im, rect, markers=(), crop=True):
    """Fit a real RGBA image onto a checkerboard; marker points use input space."""
    x, y, width, height = rect
    b = _crop_box(im, [m[0] for m in markers if m[1].isdigit()]) if crop else (0, 0, im.width, im.height)
    iw, ih = b[2] - b[0], b[3] - b[1]
    scale = min(width / iw, height / ih, 3.0)
    sw, sh = max(1, round(iw * scale)), max(1, round(ih * scale))
    pic = im.crop(b).resize((sw, sh), Image.Resampling.LANCZOS)
    # Checkerboard only in fitted rectangle; surrounding card remains dark.
    checker = Image.new("RGBA", (sw, sh), "#3c4e62")
    dr = ImageDraw.Draw(checker)
    for j in range(0, sh, 12):
        for i in range(0, sw, 12):
            if (i // 12 + j // 12) % 2:
                dr.rectangle((i, j, i + 11, j + 11), fill="#526478")
    checker.alpha_composite(pic)
    ox, oy = x + (width - sw) // 2, y + (height - sh) // 2
    sheet.paste(checker.convert("RGB"), (ox, oy))
    d = ImageDraw.Draw(sheet)
    for point, label, col in markers:
        px, py = point
        if not (b[0] <= px < b[2] and b[1] <= py < b[3]):
            continue
        xx = min(ox + sw - 1, ox + (px - b[0]) * sw / iw)
        yy = min(oy + sh - 1, oy + (py - b[1]) * sh / ih)
        d.ellipse((xx - 4, yy - 4, xx + 4, yy + 4), outline=col, width=2)
        d.line((xx - 7, yy, xx + 7, yy), fill=col, width=1)
        d.line((xx, yy - 7, xx, yy + 7), fill=col, width=1)
        # Keep labels in the panel. Full IDs and exact coordinates in JSON.
        lx = min(max(xx + 6, x), x + width - 26)
        ly = min(max(yy + 5, y), y + height - 16)
        _label(d, (lx, ly), label, 14, col, width=26)


def _posed_pass(scene, report, layer):
    """Actual isolated pass bounds and projected rigid pin alpha, not estimates."""
    ident = layer["id"]
    im = scene.frame(report["frame"], [ident], transparent=True, show_matte_only=layer["matte_only"])
    bounds = im.getbbox(alpha_only=True)
    layer["posed_alpha_bounds"] = list(bounds) if bounds else None
    for a in report["anchors"]:
        if a["layer"] != ident:
            continue
        pt = a["posed_screen_point"]
        a["posed_center_alpha"] = None
        a["posed_pixel_in_canvas"] = None
        if pt is not None:
            x, y = map(round, pt)
            inside = 0 <= x < im.width and 0 <= y < im.height
            a["posed_pixel_in_canvas"] = inside
            if inside:
                a["posed_center_alpha"] = im.getpixel((x, y))[3]
    return im


def _sheet(scene, report):
    layers, anchors = report["layers"], report["anchors"]
    width = 1600
    row_height = 310
    head_height = 680
    height = head_height + math.ceil(len(layers) / 2) * row_height + 18
    if width * height > MAX_SHEET_PIXELS:
        fail("inspector sheet exceeds image budget")
    sheet = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(sheet)
    _label(d, (24, 17), "REGISTERED ASSET INSPECTOR", 27)
    _label(d, (24, 53), f'{report["scene"]}  |  Frame {report["frame"]}/{report["frames"]-1}  |  '
           f'{scene.width} x {scene.height}  |  {scene.fps} fps', 18, MUTED, 1552)
    _label(d, (24, 80), f'Source revision: {report["source_revision_sha256"]}', 16, MUTED)
    d.rounded_rectangle((20, 112, 614, 658), radius=14, fill=CARD)
    _label(d, (38, 124), "ACTUAL SCENE FRAME", 19)
    overview = []
    for n, c in enumerate(report["controls"], 1):
        overview.append((c["posed_pivot"], "P" + str(n), PIVOT))
    for a in anchors:
        if a["posed_screen_point"] is not None:
            overview.append((a["posed_screen_point"], str(a["marker"]), ANCHOR if a["solid_3x3"] else WARNING))
    _thumbnail(sheet, scene.frame(report["frame"]), (38, 156, 560, 480), overview, crop=False)
    d.rounded_rectangle((634, 112, 1580, 658), radius=14, fill=CARD)
    _label(d, (654, 124), "REGISTRATION / ARTWORK", 19)
    _label(d, (654, 155), "Cyan: solid artwork pin   Coral: weak/outside-3x3 pin   Gold: control pivot", 16, MUTED, 900)
    _label(d, (654, 179), "Bind-space anchors are artist-declared; mesh anchors are not projected as rigid points.", 16, MUTED, 900)
    _label(d, (654, 203), "Individual posed passes include actual frame transforms/opacity/mattes; not in-context blending.", 16, MUTED, 900)
    _label(d, (654, 231), f'{len(layers)} selected layers | {sum(len(l["drawings"]) for l in layers)} drawings | {len(anchors)} explicit pins', 17)
    handoff = report["handoff"]
    _label(d, (654, 260), "Editable ORA handoff: " + (", ".join(handoff["layer_ids"]) if handoff else "not requested"), 17, TEXT, 900)
    _label(d, (654, 298), "PIN ID / DRAWING / SOURCE ALPHA", 16, MUTED)
    for i, a in enumerate(anchors[:12]):
        x = 654 if i < 6 else 1115
        y = 330 + (i % 6) * 25
        _label(d, (x, y), f'{a["marker"]}. {a["id"]} | {a["layer"]} | alpha {a["center_alpha"]}',
               16, ANCHOR if a["solid_3x3"] else WARNING, 440)
    if len(anchors) > 12:
        _label(d, (654, 485), f'+{len(anchors)-12} further pins listed in inspector.json', 15, MUTED)
    _label(d, (654, 520), "CONTROL PIVOTS (full exact IDs in JSON)", 16, MUTED)
    controls = report["controls"]
    for i, c in enumerate(controls[:10]):
        x = 654 if i < 5 else 1115
        y = 550 + (i % 5) * 18
        _label(d, (x, y), f'P{i+1} {c["id"]}  {tuple(round(v, 1) for v in c["posed_pivot"])}', 14, PIVOT, 440)
    for i, layer in enumerate(layers):
        x, y = 20 + i % 2 * 790, head_height + i // 2 * row_height
        d.rounded_rectangle((x, y, x + 770, y + 294), radius=12, fill=CARD)
        _label(d, (x + 14, y + 10), f'{layer["index"]}. {layer["id"]}', 20, TEXT, 730)
        _label(d, (x + 14, y + 38), f'{layer["active_asset"]} | {layer["size"][0]}x{layer["size"][1]} | '
               f'{len(layer["drawings"])} drawings | alpha {layer["opacity"]:.2f}', 15, MUTED, 735)
        _label(d, (x + 14, y + 64), "ACTIVE BIND ART (cropped)", 15, MUTED)
        _label(d, (x + 395, y + 64), "POSED ISOLATED PASS", 15, MUTED)
        aa = [a for a in anchors if a["layer"] == layer["id"]]
        am = [(a["point"], str(a["marker"]), ANCHOR if a["solid_3x3"] else WARNING) for a in aa]
        am += [(p["point"], "P", PIVOT) for p in layer["review_pivots"]]
        pm = [(a["posed_screen_point"], str(a["marker"]), ANCHOR if a["solid_3x3"] else WARNING)
              for a in aa if a["posed_screen_point"] is not None]
        pm += [(p["screen"], "P", PIVOT) for p in layer["review_pivots"]]
        _thumbnail(sheet, _image(scene, layer["active_asset"]), (x + 14, y + 86, 365, 188), am)
        actual = _posed_pass(scene, report, layer)
        _thumbnail(sheet, actual, (x + 395, y + 86, 360, 188), pm)
        if not actual.getbbox(alpha_only=True):
            _label(d, (x + 410, y + 165), "No visible pixels at frame", 16, WARNING, 330)
    return sheet


def inspect(scene_path, layer_ids, target, *, frame=0, anchors=None, handoff_layers=()):
    """Inspect a consistent snapshot; optionally export an explicitly selected ORA."""
    if (
        not isinstance(layer_ids, (list, tuple)) or not 1 <= len(layer_ids) <= MAX_LAYERS or
        any(not isinstance(x, str) or not ID.fullmatch(x) for x in layer_ids) or
        len(set(layer_ids)) != len(layer_ids)
    ):
        fail("select 1–8 distinct printable drawable layer IDs")
    if handoff_layers is True:
        handoff_layers = list(layer_ids)
    if (
        not isinstance(handoff_layers, (list, tuple)) or
        any(not isinstance(x, str) or x not in layer_ids for x in handoff_layers) or
        len(set(handoff_layers)) != len(handoff_layers)
    ):
        fail("ORA handoff layers must be a distinct subset of inspected layers")
    target = _target(target, folder=True)
    p, doc, size, blobs = _snapshot(scene_path)
    selected = _select(doc, list(layer_ids))
    pin_rows, pin_sha = _anchor_rows(anchors, set(layer_ids))
    fingerprints = _fingerprint(blobs)
    # Snapshot files never appear in final inspector folder. Render against
    # these exact bytes, avoiding mixed stale assets during an artist's edit.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".asset-inspect-") as td:
        root = Path(td)
        source = root / "source"
        source.mkdir()
        for name, data in blobs.items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        scene = Scene(source / p.name)
        integer(frame, "frame", 0, scene.frames - 1)
        layers, checked, controls, camera = _describe(scene, doc, selected, blobs, pin_rows, frame)
        stage = root / "inspector"
        stage.mkdir()
        handoff = None
        if handoff_layers:
            record = export(scene.path, list(handoff_layers), stage / "handoff")
            if record["source_sha256"] != fingerprints:
                fail("ORA source fingerprint mismatch")
            handoff = {
                "layer_ids": list(handoff_layers), "artwork": "handoff/artwork.ora",
                "registration": "handoff/registration.json", "registration_sha256": record["record_sha256"],
            }
        report = {
            "format": FORMAT, "scene": p.name, "source_sha256": fingerprints,
            "source_revision_sha256": _digest(fingerprints), "frame": frame, "frames": scene.frames,
            "fps": scene.fps, "canvas": list(size), "camera_matrix": camera,
            "layers": layers, "anchors": checked, "controls": controls, "anchor_request_sha256": pin_sha,
            "handoff": handoff,
        }
        image = _sheet(scene, report)
        image.save(stage / "inspector.png", format="PNG")
        payload = (stage / "inspector.png").read_bytes()
        report["image"] = {"path": "inspector.png", "size": list(image.size), "sha256": _hash(payload)}
        report["record_sha256"] = _digest(report)
        encoded = _canonical(report)
        if len(encoded) > MAX_RECORD_BYTES:
            fail("inspector report exceeds 2 MiB")
        (stage / "inspector.json").write_bytes(encoded)
        if any(_read(p.parent, name) != data for name, data in blobs.items()):
            fail("source changed during inspection; no output published")
        if anchors is not None and _hash(_file(anchors, MAX_ANCHOR_BYTES)) != pin_sha:
            fail("anchor request changed during inspection; no output published")
        _rename_noreplace(stage, target)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    i = sub.add_parser("inspect")
    i.add_argument("scene")
    i.add_argument("target")
    i.add_argument("--layer", action="append", required=True)
    i.add_argument("--frame", type=int, default=0)
    i.add_argument("--anchors")
    choices = i.add_mutually_exclusive_group()
    choices.add_argument("--handoff", action="store_true")
    choices.add_argument("--handoff-layer", action="append")
    args = parser.parse_args()
    try:
        report = inspect(
            args.scene, args.layer, args.target, frame=args.frame, anchors=args.anchors,
            handoff_layers=True if args.handoff else (args.handoff_layer or ()),
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"animei asset inspector: {exc}\n")


if __name__ == "__main__":
    main()
