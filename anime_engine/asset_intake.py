"""Register explicitly selected local trimmed PNG/flat OpenRaster art into a fresh rig."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import stat
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from .authoring import make_rig
from .core import Scene, fail, integer, number, rgba, MAX_FILE, MAX_TOTAL_PIXELS, MAX_ASSET_PIXELS
from .ora import LIMIT, parse_offset, parse_opacity
from .project_bundle import _rename_noreplace, _target
from .project_history import _canonical, _digest, _direct_json, _relative, MAX_RECORD_BYTES
from .registered_ora import ID, _file, _json, _read

FORMAT = "animei-asset-intake-1"
MAX_DRAWINGS = 32
MAX_LAYERS = 24
MAX_PINS = 32
MAX_INPUT_BYTES = 128 * 1024 * 1024
MAX_SPEC_BYTES = 512 * 1024
MAX_REVIEW_PIXELS = 48_000_000
MAX_REVIEW_FRAMES = 6
INTERNAL = "__intake-"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _id(value, label):
    if not isinstance(value, str) or not ID.fullmatch(value) or value.startswith(INTERNAL):
        fail(f"{label} requires a printable local ID (reserved internal prefix is unavailable)")
    return value


def _keys(value, needed, allowed, message):
    if not isinstance(value, dict) or not needed <= set(value) <= allowed:
        fail(message)


def _pair(value, label, lo, hi, integral=False):
    if not isinstance(value, list) or len(value) != 2:
        fail(f"{label} requires [x,y]")
    fn = integer if integral else number
    return [fn(v, label, a, b) for v, a, b in zip(value, lo, hi)]


def _png(raw, limit):
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != "PNG" or getattr(im, "n_frames", 1) != 1:
                fail("intake requires single-frame PNG art")
            if not (1 <= im.width <= 3840 and 1 <= im.height <= 3840) or im.width * im.height > min(limit, MAX_ASSET_PIXELS):
                fail("intake source PNG exceeds decoded pixel budget")
            return im.convert("RGBA")
    except Image.DecompressionBombError as exc:
        raise ValueError("intake PNG exceeds safe image dimensions") from exc


class _FlatOra:
    """Inspect only explicitly requested flat normal-alpha layer members.

    No extraction. Existing general import-ora can flatten supported groups;
    intake intentionally admits only exact named flat layers so the artist
    explicitly controls placement/registration rather than hidden flattening.
    """
    def __init__(self, raw):
        if len(raw) > LIMIT:
            fail("ORA input exceeds byte limit")
        self.raw = raw
        self.rows = {}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info = z.infolist()
            if len(info) > 256 or sum(v.file_size for v in info) > LIMIT or len({v.filename for v in info}) != len(info):
                fail("ORA unpacked size/entry budget exceeded or duplicate member")
            for item in info:
                name = item.filename.rstrip("/") if item.is_dir() else item.filename
                _relative(name)
                mode = stat.S_IFMT(item.external_attr >> 16)
                if item.flag_bits & 1 or mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                    fail("ORA encrypted or nonordinary member rejected")
            if z.read("mimetype") != b"image/openraster":
                fail("not an OpenRaster document")
            if z.getinfo("stack.xml").file_size > MAX_SPEC_BYTES:
                fail("ORA stack XML exceeds limit")
            xml = z.read("stack.xml")
            # This narrow intake accepts UTF-8 XML only, preventing DTD/entity
            # checks from being bypassed using UTF-16 or embedded NULs.
            try:
                xml = xml.decode("utf-8-sig")
            except UnicodeError as exc:
                raise ValueError("ORA stack XML must be UTF-8") from exc
            if "\x00" in xml or "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
                fail("unsafe ORA XML")
            try:
                root = ET.fromstring(xml)
            except ET.ParseError as exc:
                raise ValueError("invalid ORA stack XML") from exc
            stacks = root.findall("stack")
            if root.tag != "image" or len(stacks) != 1 or len(root) != 1:
                fail("intake requires a single flat ORA image stack")
            self.size = [integer(int(root.attrib[k]), "ORA canvas dimension", 1, 4096) for k in ("w", "h")]
            if math.prod(self.size) > MAX_ASSET_PIXELS:
                fail("ORA canvas exceeds limit")
            stack = stacks[0]
            # No group transforms to preserve silently.
            if (
                parse_offset(stack.get("x", "0")) or parse_offset(stack.get("y", "0")) or
                parse_opacity(stack.get("opacity", "1")) != 1 or
                stack.get("composite-op", "svg:src-over") not in ("svg:src-over", "src-over") or
                stack.get("visibility", "visible") != "visible"
            ):
                fail("ORA stack has unsupported group state; export explicitly flattened layers")
            if not 1 <= len(stack) <= 64:
                fail("ORA must have 1–64 flat layers")
            for row in stack:
                name = row.get("name")
                if (
                    row.tag != "layer" or len(row) or not isinstance(name, str) or not name or len(name) > 256 or
                    any(ord(v) < 32 for v in name) or name in self.rows
                ):
                    fail("intake requires uniquely named flat ORA layers (no groups)")
                if row.get("composite-op", "svg:src-over") not in ("svg:src-over", "src-over"):
                    fail("intake supports only standard alpha-over ORA layers")
                member = _relative(row.get("src"))
                if not member.lower().endswith(".png") or z.getinfo(member).is_dir():
                    fail("ORA layer must point to an ordinary local PNG member")
                visible = row.get("visibility", "visible")
                if visible not in ("visible", "hidden"):
                    fail("invalid ORA layer visibility")
                self.rows[name] = {
                    "member": member, "source_offset": [parse_offset(row.get("x", "0")), parse_offset(row.get("y", "0"))],
                    "source_opacity": parse_opacity(row.get("opacity", "1")), "source_visible": visible == "visible",
                    "source_canvas": self.size,
                }

    def selected(self, name, remaining):
        if not isinstance(name, str) or name not in self.rows:
            fail("unknown explicit ORA layer name")
        row = dict(self.rows[name])
        with zipfile.ZipFile(io.BytesIO(self.raw)) as z:
            raw = z.read(row["member"])
        row["member_sha256"] = _sha(raw)
        return _png(raw, remaining), row


def _read_spec(path):
    p = _direct_json(path)
    raw = _file(p, MAX_SPEC_BYTES)
    doc = _json(raw)
    _keys(doc, {"version", "canvas", "drawings", "layers"}, {"version", "canvas", "drawings", "layers", "controls", "anchors", "review_frames"},
          "intake spec requires version, canvas, drawings and layers")
    if type(doc["version"]) is not int or doc["version"] != 1:
        fail("intake specification version must be 1")
    c = doc["canvas"]
    _keys(c, {"width", "height", "fps", "duration"}, {"width", "height", "fps", "duration", "background"},
          "canvas requires width, height, fps and duration")
    w, h = integer(c["width"], "width", 16, 3840), integer(c["height"], "height", 16, 3840)
    fps = integer(c["fps"], "fps", 1, 60)
    duration = number(c["duration"], "duration", 1 / fps, 300)
    frames = round(duration * fps)
    background = c.get("background", "#00000000")
    rgba(background)
    canvas = {"width": w, "height": h, "fps": fps, "duration": frames / fps, "background": background}
    return p, raw, doc, canvas, frames


def _controls(doc, size):
    raw = doc.get("controls", [])
    if not isinstance(raw, list) or len(raw) > 48:
        fail("intake controls must be a bounded array")
    out, ids = [], set()
    for r in raw:
        _keys(r, {"id", "pivot"}, {"id", "pivot", "parent"}, "control requires id, pivot and optional parent")
        ident = _id(r["id"], "control ID")
        if ident in ids:
            fail("duplicate control ID")
        ids.add(ident)
        row = {"id": ident, "pivot": _pair(r["pivot"], "control pivot", [0, 0], [v - 1 for v in size])}
        if "parent" in r:
            row["parent"] = _id(r["parent"], "control parent")
        out.append(row)
    parents = {r["id"]: r.get("parent") for r in out}
    for ident in ids:
        seen = set()
        node = ident
        while node is not None:
            if node not in ids or node in seen:
                fail("missing or cyclic control parent")
            seen.add(node)
            node = parents[node]
    return out, ids


def _bindings(doc, draw_ids, ctrl_ids, frames, size):
    rows = doc["layers"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_LAYERS:
        fail("intake requires 1–24 logical layer bindings")
    used, ids, bound = set(), set(ctrl_ids), []
    for r in rows:
        _keys(r, {"id"}, {"id", "control", "opacity", "drawing", "cels"}, "layer requires id, optional control/opacity and drawing or cels")
        ident = _id(r["id"], "logical layer ID")
        if ident in ids or sum(k in r for k in ("drawing", "cels")) != 1:
            fail("duplicate logical layer/control or choose exactly one drawing/cels")
        ids.add(ident)
        row = {"id": ident, "opacity": number(r.get("opacity", 1), "layer opacity", 0, 1)}
        if "control" in r:
            row["control"] = _id(r["control"], "attachment control")
            if row["control"] not in ctrl_ids:
                fail("logical attachment refers to missing control")
        if "drawing" in r:
            d = _id(r["drawing"], "drawing binding")
            row["drawings"] = [d]
            row["drawing"] = d
        else:
            track = r["cels"]
            if not isinstance(track, list) or not 1 <= len(track) <= 1000:
                fail("cel track requires 1–1000 held frame slots")
            cels, previous = [], -1
            for v in track:
                _keys(v, {"frame", "drawing"}, {"frame", "drawing"}, "cel slot requires frame and drawing")
                f = integer(v["frame"], "cel frame", 0, frames - 1)
                if f <= previous or (previous == -1 and f != 0):
                    fail("cel frames must start at zero and increase")
                previous = f
                cels.append({"frame": f, "drawing": _id(v["drawing"], "cel drawing")})
            row["cels"] = cels
            row["drawings"] = list(dict.fromkeys(v["drawing"] for v in cels))
        if not set(row["drawings"]) <= draw_ids:
            fail("logical layer refers to missing drawing")
        used.update(row["drawings"])
        bound.append(row)
    if used != draw_ids:
        fail("every declared drawing must have an explicit logical binding/slot")
    raw = doc.get("anchors", [])
    if not isinstance(raw, list) or len(raw) > MAX_PINS:
        fail("intake anchors must be a bounded array")
    anchors, by_id = [], {r["id"]: r for r in bound}
    for a in raw:
        _keys(a, {"id", "layer", "point"}, {"id", "layer", "point", "min_alpha"}, "anchor requires id, logical layer, canvas point and optional min_alpha")
        ident = _id(a["id"], "anchor ID")
        layer = _id(a["layer"], "anchor layer")
        if ident in ids or layer not in by_id:
            fail("duplicate anchor or unknown logical layer")
        ids.add(ident)
        # These are explicit registration acceptance pins: require full 3x3
        # opaque support on every distinct drawing bound to selected layer.
        pt = _pair(a["point"], "anchor pixel", [1, 1], [v - 2 for v in size], True)
        level = integer(a.get("min_alpha", 128), "minimum anchor alpha", 1, 255)
        anchors.append({"id": ident, "layer": layer, "point": pt, "min_alpha": level,
                        "drawings": by_id[layer]["drawings"], "control": by_id[layer].get("control")})
    if len(ctrl_ids) + len(bound) + len(anchors) > 100:
        fail("compiled scene layer/control budget exceeded")
    return bound, anchors


def _drawings(doc, canvas_size):
    raw = doc["drawings"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_DRAWINGS or len(raw) * math.prod(canvas_size) > MAX_TOTAL_PIXELS:
        fail("intake drawing count or full-canvas pixel budget exceeded")
    out, ids = [], set()
    for r in raw:
        _keys(r, {"id", "source", "offset"}, {"id", "source", "offset", "allow_blank"}, "drawing requires id, source and explicit offset")
        ident = _id(r["id"], "drawing ID")
        if ident in ids:
            fail("duplicate drawing ID")
        ids.add(ident)
        src = r["source"]
        _keys(src, {"path"}, {"path", "layer"}, "source requires relative path and optional exact ORA layer")
        name = _relative(src["path"])
        suffix = Path(name).suffix.lower()
        if suffix not in (".png", ".ora") or (suffix == ".ora") != ("layer" in src):
            fail("choose local PNG or ORA with an exact flat layer name")
        if "layer" in src and (not isinstance(src["layer"], str) or not src["layer"] or len(src["layer"]) > 256):
            fail("ORA selector requires an exact layer name")
        blank = r.get("allow_blank", False)
        if type(blank) is not bool:
            fail("allow_blank must be boolean")
        out.append({"id": ident, "source": dict(src), "offset": _pair(r["offset"], "drawing offset", [-8192, -8192], [8192, 8192], True),
                    "allow_blank": blank})
    return out, ids


def _place(im, size, offset, allow_blank):
    alpha = im.getbbox(alpha_only=True)
    if alpha is None and not allow_blank:
        fail("drawing is fully transparent; use allow_blank only for intentional empty artwork")
    ox, oy = offset
    placed = [alpha[0] + ox, alpha[1] + oy, alpha[2] + ox, alpha[3] + oy] if alpha else None
    if placed and (placed[0] < 0 or placed[1] < 0 or placed[2] > size[0] or placed[3] > size[1]):
        fail("drawing would clip nontransparent pixels; revise explicit offset")
    # Copy integer pixels with no resizing, blending or gamma conversion.
    # Only transparent margins may extend beyond the canvas.
    result = Image.new("RGBA", size)
    left, top = max(0, -ox), max(0, -oy)
    right, bottom = min(im.width, size[0] - ox), min(im.height, size[1] - oy)
    if left < right and top < bottom:
        part = im.crop((left, top, right, bottom))
        result.paste(part, (ox + left, oy + top))
        if result.crop((ox + left, oy + top, ox + right, oy + bottom)).tobytes() != part.tobytes():
            fail("registered artwork pixel preservation failed")
    elif alpha:
        fail("drawing falls outside canvas")
    actual = result.getbbox(alpha_only=True)
    if (list(actual) if actual else None) != placed:
        fail("registered alpha bounds changed")
    return result, list(alpha) if alpha else None, placed


def _source_read(root, drawings):
    sources = {}
    total = 0
    for d in drawings:
        name = d["source"]["path"]
        if name in sources:
            continue
        limit = LIMIT if name.lower().endswith(".ora") else MAX_FILE
        raw = _read(root, name, limit)
        total += len(raw)
        if total > MAX_INPUT_BYTES:
            fail("selected source byte budget exceeded")
        sources[name] = raw
    return sources


def _normalize(stage, size, drawings, sources, anchors):
    assets = stage / "assets"
    assets.mkdir()
    loaded_ora = {}
    rows, checks, total = [], [], 0
    for r in drawings:
        src = r["source"]
        raw = sources[src["path"]]
        if "layer" in src:
            if src["path"] not in loaded_ora:
                loaded_ora[src["path"]] = _FlatOra(raw)
            im, meta = loaded_ora[src["path"]].selected(src["layer"], MAX_TOTAL_PIXELS - total)
        else:
            im = _png(raw, MAX_TOTAL_PIXELS - total)
            meta = {"source_offset": [0, 0], "source_opacity": 1, "source_visible": True,
                    "member_sha256": _sha(raw)}
        total += im.width * im.height
        offset = [a + b for a, b in zip(r["offset"], meta["source_offset"])]
        actual, bounds, placed = _place(im, size, offset, r["allow_blank"])
        for a in anchors:
            if r["id"] not in a["drawings"]:
                continue
            x, y = a["point"]
            level = actual.getchannel("A").crop((x - 1, y - 1, x + 2, y + 2)).getextrema()[0]
            if level < a["min_alpha"]:
                fail(f"registration anchor {a['id']} lacks 3x3 alpha support in drawing {r['id']}")
            checks.append({"anchor": a["id"], "layer": a["layer"], "drawing": r["id"], "point": a["point"],
                           "center_alpha": actual.getpixel((x, y))[3], "min_3x3_alpha": level,
                           "required_alpha": a["min_alpha"]})
        name = "assets/" + r["id"] + ".png"
        actual.save(stage / name, format="PNG")
        rows.append({"id": r["id"], "asset": name, "source": src, "source_sha256": _sha(raw),
                     "source_size": list(im.size), **meta, "requested_offset": r["offset"], "effective_offset": offset,
                     "source_alpha_bounds": bounds, "registered_alpha_bounds": placed,
                     "registered_rgba_sha256": _sha(actual.tobytes()), "asset_sha256": _sha((stage / name).read_bytes()),
                     "integer_pixel_copy": True})
    return rows, checks


def _rig_manifest(stage, size, controls, layers, anchors):
    """Compile intake placement into the existing full-canvas authoring handoff."""
    artwork = []
    hidden = []
    rig = {"controls": controls, "attachments": {}, "landmarks": [], "draw_order": [], "cel_tracks": {}}
    for i, layer in enumerate(layers):
        primary = layer["drawings"][0]
        ident = layer["id"]
        artwork.append({"name": ident, "asset": f"assets/{primary}.png", "visible": True, "opacity": layer["opacity"]})
        if "control" in layer:
            rig["attachments"][ident] = layer["control"]
        if "cels" in layer:
            aliases = {primary: ident}
            for j, drawing in enumerate(layer["drawings"][1:], 1):
                alias = f"{INTERNAL}alt-{i:02d}-{j:02d}"
                aliases[drawing] = alias
                hidden.append({"name": alias, "asset": f"assets/{drawing}.png", "visible": False, "opacity": layer["opacity"]})
            rig["cel_tracks"][ident] = [{"frame": v["frame"], "layer": aliases[v["drawing"]]} for v in layer["cels"]]
    rows = artwork + hidden
    if len(rows) > 64 or len(rows) * math.prod(size) > MAX_TOTAL_PIXELS:
        fail("held variant manifest exceeds authoring layer/pixel budget")
    if len(rows) + len(controls) + sum(a["control"] is not None for a in anchors) > 100:
        fail("held variant manifest exceeds authoring combined layer budget")
    for a in anchors:
        if a["control"] is not None:
            rig["landmarks"].append({"id": a["id"], "point": a["point"], "parent": a["control"]})
    rig["draw_order"] = [r["name"] for r in rows]
    manifest = {"width": size[0], "height": size[1], "layers": rows}
    (stage / "layers.json").write_bytes(_canonical(manifest))
    (stage / "rig.json").write_bytes(_canonical(rig))
    return manifest, rig


def _review_frames(doc, layers, frames, size):
    raw = doc.get("review_frames")
    if raw is None:
        choices = sorted({0, frames - 1, *(v["frame"] for r in layers for v in r.get("cels", []))})
        limit = min(MAX_REVIEW_FRAMES, MAX_REVIEW_PIXELS // math.prod(size))
        if len(choices) > limit:
            picks = [round(i * (len(choices) - 1) / (limit - 1)) for i in range(limit)] if limit > 1 else [0]
            choices = [choices[i] for i in picks]
        raw = choices
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_REVIEW_FRAMES:
        fail("choose 1–6 review frames")
    values = [integer(v, "review frame", 0, frames - 1) for v in raw]
    if values != sorted(set(values)) or len(values) * math.prod(size) > MAX_REVIEW_PIXELS:
        fail("review frames must be distinct, ordered and within pixel budget")
    return values


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _preview(scene, report, frames):
    # Actual evaluated scene frames, not source mock-ups. A static overlay
    # shows artist-declared bind pivots and acceptance landmarks.
    width = 1600
    columns = min(len(frames), 4 if scene.height >= scene.width * 1.3 else 2)
    tile_w, tile_h = width // columns - 10, 560
    header = 120
    height = header + math.ceil(len(frames) / columns) * tile_h + 16
    sheet = Image.new("RGB", (width, height), "#152437")
    d = ImageDraw.Draw(sheet)
    d.text((20, 14), "REGISTERED ARTWORK INTAKE", fill="#f2e3cc", font=_font(27))
    d.text((20, 51), f'{scene.width} x {scene.height} | {scene.fps} fps | {len(report["drawings"])} drawings | '
           f'{len(report["layers"])} logical layers | {len(report["anchor_checks"])} checked pin/drawing pairs',
           fill="#bfd0db", font=_font(17))
    d.text((20, 82), "Cyan: explicit attachment pin   Gold: control pivot   Every image is an evaluated scene frame",
           fill="#bfd0db", font=_font(16))
    results = []
    for i, frame in enumerate(frames):
        im = scene.frame(frame)
        active = {}
        for layer in report["layers"]:
            active[layer["id"]] = layer["drawing"] if "drawing" in layer else max(
                (v for v in layer["cels"] if v["frame"] <= frame), key=lambda v: v["frame"])["drawing"]
        results.append({"frame": frame, "rgba_sha256": _sha(im.tobytes()), "active_drawings": active})
        x, y = 5 + (i % columns) * (width // columns), header + (i // columns) * tile_h
        d.rounded_rectangle((x, y, x + tile_w, y + tile_h - 10), radius=12, fill="#23364c")
        d.text((x + 16, y + 12), f"FRAME {frame}", fill="#e9e2d0", font=_font(18))
        variants = " | ".join(active[l["id"]] for l in report["layers"] if "cels" in l)
        font = _font(14)
        while variants and d.textlength(variants, font=font) > tile_w - 32:
            variants = variants[:-1]
        if variants:
            d.text((x + 16, y + 36), variants, fill="#bfd0db", font=font)
        im.thumbnail((tile_w - 32, tile_h - 94), Image.Resampling.LANCZOS)
        iw, ih = im.size
        ox, oy = x + (tile_w - iw) // 2, y + 60
        bg = Image.new("RGBA", im.size, "#40576c")
        bg.alpha_composite(im)
        sheet.paste(bg.convert("RGB"), (ox, oy))
        # All controls in intake are bind-identity by design; no animation
        # or camera moves authored. Exact bind coordinates are visible.
        for p, col in [(r["pivot"], "#f4cc75") for r in report["controls"]] + [(a["point"], "#7de2e8") for a in report["anchors"]]:
            px, py = ox + p[0] * iw / scene.width, oy + p[1] * ih / scene.height
            d.line((px - 4, py, px + 4, py), fill=col, width=1)
            d.line((px, py - 4, px, py + 4), fill=col, width=1)
    return sheet, results


def intake(specification, target):
    """Normalize selected source drawings, validate explicit bindings, publish atomically."""
    target = _target(target, folder=True)
    p, raw, doc, canvas, frames = _read_spec(specification)
    size = [canvas["width"], canvas["height"]]
    drawings, draw_ids = _drawings(doc, size)
    controls, ctrl_ids = _controls(doc, size)
    layers, anchors = _bindings(doc, draw_ids, ctrl_ids, frames, size)
    review = _review_frames(doc, layers, frames, size)
    sources = _source_read(p.parent, drawings)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".asset-intake-") as td:
        stage = Path(td) / "intake"
        stage.mkdir()
        normalized, checks = _normalize(stage, size, drawings, sources, anchors)
        _rig_manifest(stage, size, controls, layers, anchors)
        path = make_rig(stage / "layers.json", stage / "rig.json", "scene.json", canvas["fps"], canvas["duration"])
        # The existing authoring compiler emits transparent background; the
        # intake spec may explicitly choose another scene background.
        generated = _json(path.read_bytes())
        generated["canvas"]["background"] = canvas["background"]
        path.write_bytes(_canonical(generated))
        scene = Scene(path)
        report = {"format": FORMAT, "source_specification": p.name, "specification_sha256": _sha(raw),
                  "source_sha256": {n: _sha(data) for n, data in sorted(sources.items())}, "canvas": canvas,
                  "source_revision_sha256": _digest({"specification": _sha(raw), "sources": {n: _sha(data) for n, data in sorted(sources.items())}}),
                  "scene": "scene.json", "scene_sha256": _sha(path.read_bytes()), "layers_manifest": "layers.json", "rig_spec": "rig.json",
                  "controls": controls, "layers": layers, "anchors": anchors, "anchor_checks": checks, "drawings": normalized}
        image, evaluated = _preview(scene, report, review)
        image.save(stage / "intake-preview.png", format="PNG")
        report["evaluated_frames"] = evaluated
        report["preview"] = {"path": "intake-preview.png", "size": list(image.size), "sha256": _sha((stage / "intake-preview.png").read_bytes())}
        report["record_sha256"] = _digest(report)
        encoded = _canonical(report)
        if len(encoded) > MAX_RECORD_BYTES:
            fail("asset intake report exceeds 2 MiB")
        (stage / "asset-intake.json").write_bytes(encoded)
        if _file(p, MAX_SPEC_BYTES) != raw or any(_read(p.parent, n, LIMIT if n.lower().endswith(".ora") else MAX_FILE) != data for n, data in sources.items()):
            fail("source changed during intake; no output published")
        _rename_noreplace(stage, target)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("intake")
    p.add_argument("specification")
    p.add_argument("target")
    args = parser.parse_args()
    try:
        print(json.dumps(intake(args.specification, args.target), indent=2, ensure_ascii=False))
    except (OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(2, f"animei asset intake: {exc}\n")


if __name__ == "__main__":
    main()
