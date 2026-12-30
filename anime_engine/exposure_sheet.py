"""Integer-frame exposure sheets for registered, independently held cel drawings."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image, ImageColor

from .core import (Scene, fail, integer, MAX_FILE, MAX_ASSET_PIXELS,
                   MAX_TOTAL_PIXELS, MAX_FRAMES)
from .project_history import _direct_json, _relative, _canonical
from .project_bundle import _open_contained, _fdstamp
from .timeline import read_manifest, MAX_MANIFEST_BYTES, _stamp

MAX_TRACKS = 64
MAX_EXPOSURES = 1000  # core per-layer cel limit
MAX_TOTAL_EXPOSURES = 10000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _note(value):
    if not isinstance(value, str) or len(value) > 1000:
        fail("animator note must be text of at most 1000 characters")
    return value


def _asset(root, name, size):
    _relative(name)
    if len(name.encode("utf-8")) > 1024 or not name.lower().endswith(".png"):
        fail("cel must be a normalized local PNG path")
    lexical = root / name
    path = lexical.resolve(strict=True)
    if path != lexical or not path.is_relative_to(root) or not path.is_file():
        fail("cel must be an ordinary local PNG, without symlink aliases")
    if path.stat().st_size > MAX_FILE:
        fail("cel PNG exceeds file size limit")
    stamp = _stamp(path)
    with _open_contained(root, name) as source:
        if _fdstamp(source) != stamp:
            fail("cel changed before validation; retry")
        try:
            with Image.open(source) as image:
                if image.format != "PNG" or getattr(image, "n_frames", 1) != 1:
                    fail("cel must be an ordinary single-frame PNG")
                if image.size != size:
                    fail(f"cel canvas mismatch: {name}; preserve full-canvas registration")
                image.load()  # actual decode, not only header inspection
        except Image.DecompressionBombError as exc:
            raise ValueError("cel PNG exceeds safe image dimensions") from exc
        if _fdstamp(source) != stamp:
            fail("cel changed during validation; retry")
    if _stamp(path) != stamp:
        fail("cel changed during validation; retry")
    return path, stamp


class ExposureSheet:
    """A validated local exposure document; source drawings are never edited."""
    def __init__(self, path):
        self.path = _direct_json(path)
        self.root = self.path.parent
        self._sheet_stamp = _stamp(self.path)
        data = read_manifest(self.path)  # bounded and duplicate-key rejecting
        if (not isinstance(data, dict) or set(data) != {"version", "canvas", "tracks"} or
                type(data["version"]) is not int or data["version"] != 1):
            fail("exposure sheet requires version 1, canvas and tracks")
        canvas = data["canvas"]
        if (not isinstance(canvas, dict) or not {"width", "height", "fps", "frames"} <= set(canvas) <=
                {"width", "height", "fps", "frames", "background"}):
            fail("exposure canvas requires width, height, fps, frames, optionally background")
        self.width = integer(canvas["width"], "width", 16, 3840)
        self.height = integer(canvas["height"], "height", 16, 3840)
        self.fps = integer(canvas["fps"], "fps", 1, 60)
        self.frames = integer(canvas["frames"], "frames", 1, min(MAX_FRAMES, 300*self.fps))
        self.size = self.width, self.height
        background = canvas.get("background", "#10131c")
        if not isinstance(background, str) or len(background) > 100:
            fail("background must be a color string")
        ImageColor.getcolor(background, "RGBA")
        if self.width*self.height > MAX_ASSET_PIXELS:
            fail("cel canvas exceeds asset pixel budget")
        rows = data["tracks"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_TRACKS:
            fail("exposure sheet requires 1-64 tracks")
        seen, sources = set(), {}
        total = 0
        for track in rows:
            if (not isinstance(track, dict) or not {"id", "exposures"} <= set(track) <= {"id", "exposures", "note"} or
                    not isinstance(track["id"], str) or not _ID.fullmatch(track["id"]) or track["id"] in seen):
                fail("track requires a unique local ID, exposures and optional note")
            seen.add(track["id"])
            _note(track.get("note", ""))
            exposures = track["exposures"]
            if not isinstance(exposures, list) or not 1 <= len(exposures) <= MAX_EXPOSURES:
                fail("track requires 1-1000 exposures")
            total += len(exposures)
            if total > MAX_TOTAL_EXPOSURES:
                fail("exposure sheet exceeds total exposure budget")
            cursor = 0
            for row in exposures:
                if (not isinstance(row, dict) or not {"drawing", "hold"} <= set(row) <= {"drawing", "hold", "note"}):
                    fail("exposure requires drawing and hold, optionally note")
                cursor += integer(row["hold"], "hold frames", 1, self.frames)
                if cursor > self.frames:
                    fail(f"track {track['id']} extends beyond canvas frames")
                _note(row.get("note", ""))
                name = row["drawing"]
                if not isinstance(name, str):
                    fail("drawing must be a relative PNG path")
                if name not in sources:
                    if (len(sources)+1)*self.width*self.height > MAX_TOTAL_PIXELS:
                        fail("exposure sheet exceeds decoded asset pixel budget")
                    sources[name] = _asset(self.root, name, self.size)
            if cursor != self.frames:
                fail(f"track {track['id']} must cover exactly {self.frames} frames, got {cursor}")
        if _stamp(self.path) != self._sheet_stamp:
            fail("exposure sheet changed during validation; retry")
        self._sources, self.data = sources, data

    def _check_revision(self):
        if _stamp(self.path) != self._sheet_stamp:
            fail("exposure sheet changed after validation; reopen it")
        for name, (path, stamp) in self._sources.items():
            if (self.root/name).resolve(strict=True) != path or _stamp(path) != stamp:
                fail("drawing changed after validation; reopen exposure sheet")

    def summary(self):
        tracks = []
        for track in self.data["tracks"]:
            rows, cursor = [], 0
            for i, row in enumerate(track["exposures"]):
                rows.append({"index": i+1, **row, "start": cursor, "end": cursor+row["hold"]})
                cursor += row["hold"]
            tracks.append({"id": track["id"], "note": track.get("note", ""), "exposures": rows})
        return {"valid": True, "size": list(self.size), "fps": self.fps, "frames": self.frames,
                "unique_drawings": len(self._sources), "tracks": tracks}

    def scene_document(self):
        self._check_revision()
        canvas = {"width": self.width, "height": self.height, "fps": self.fps,
                  "duration": self.frames/self.fps, "background": self.data["canvas"].get("background", "#10131c")}
        layers = []
        for track in self.data["tracks"]:
            cels, cursor = [], 0
            for row in track["exposures"]:
                # Same integer-frame division as Scene.frame uses for lookup.
                cels.append({"t": cursor/self.fps, "asset": row["drawing"]})
                cursor += row["hold"]
            layers.append({"id": track["id"], "cels": cels})
        return {"version": 1, "canvas": canvas, "layers": layers}

    def _track(self, data, track_id):
        for track in data["tracks"]:
            if track["id"] == track_id:
                return track["exposures"]
        fail(f"unknown exposure track: {track_id}")

    def retime(self, track_id, index, new_hold):
        """Shift one boundary; the immediately following exposure compensates."""
        self._check_revision()
        data = copy.deepcopy(self.data)
        rows = self._track(data, track_id)
        integer(index, "exposure index (not final exposure)", 1, len(rows)-1)
        left, right = rows[index-1:index+1]
        new_hold = integer(new_hold, "new hold frames", 1, left["hold"]+right["hold"]-1)
        right["hold"] += left["hold"] - new_hold
        left["hold"] = new_hold
        return data

    def insert(self, track_id, start, end, drawing, note=""):
        """Replace the half-open range, splitting holds at the two boundaries."""
        self._check_revision()
        start = integer(start, "insert start", 0, self.frames-1)
        end = integer(end, "insert end (exclusive)", start+1, self.frames)
        _note(note)
        # Validate only the actual explicit source drawing; no discovery scan.
        if not isinstance(drawing, str):
            fail("drawing must be a relative PNG path")
        if drawing not in self._sources:
            _asset(self.root, drawing, self.size)
        data = copy.deepcopy(self.data)
        rows = self._track(data, track_id)
        before, after, cursor = [], [], 0
        for row in rows:
            stop = cursor+row["hold"]
            if cursor < start:
                before.append({**row, "hold": min(stop, start)-cursor})
            if stop > end:
                after.append({**row, "hold": stop-max(cursor, end)})
            cursor = stop
        rows[:] = before + [{"drawing": drawing, "hold": end-start, "note": note}] + after
        return data

    def duplicate(self, track_id, index, start, end, note=None):
        """Reuse a drawing already exposed in the track at a different range."""
        rows = self._track(self.data, track_id)
        integer(index, "source exposure index", 1, len(rows))
        row = rows[index-1]
        return self.insert(track_id, start, end, row["drawing"], row.get("note", "") if note is None else note)


def _write_checked(sheet, data, target, *, compile_scene=False):
    target = _direct_json(target, root=sheet.root, existing=False)
    payload = _canonical(data)
    if len(payload) > MAX_MANIFEST_BYTES:
        fail("output exposure/scene document exceeds 1 MiB")
    with tempfile.NamedTemporaryFile(dir=sheet.root, prefix=".exposure-", suffix=".json", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            if compile_scene:
                checked = Scene(temporary)
                if checked.size != sheet.size or checked.frames != sheet.frames or checked.fps != sheet.fps:
                    fail("compiled scene timing mismatch")
                # Check every held-drawing boundary against the actual cel
                # selector's exact serialized times, not rounded milliseconds.
                for layer, track in zip(checked.layers, sheet.data["tracks"]):
                    cursor = 0
                    for (time, _), row in zip(layer["cels"], track["exposures"]):
                        if time != cursor/sheet.fps:
                            fail("compiled cel boundary mismatch")
                        cursor += row["hold"]
                result = {"valid": True, "frames": checked.frames, "fps": checked.fps,
                          "size": list(checked.size), "layers": len(checked.layers)}
            else:
                checked = ExposureSheet(temporary)
                result = checked.summary()
            sheet._check_revision()
            os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    return {"output": str(target), **result}


def compile_scene(sheet, target):
    return _write_checked(sheet, sheet.scene_document(), target, compile_scene=True)


def save_edit(sheet, data, target):
    return _write_checked(sheet, data, target)


def preview(sheet, index, target):
    index = integer(index, "preview frame", 0, sheet.frames-1)
    target = Path(target).absolute()
    target = target.parent.resolve(strict=True)/target.name
    if target.is_symlink() or target.exists() or target.suffix.lower() != ".png":
        fail("preview requires a new PNG output")
    with tempfile.NamedTemporaryFile(dir=sheet.root, prefix=".exposure-", suffix=".json", delete=False) as stream:
        temp = Path(stream.name)
        try:
            payload = _canonical(sheet.scene_document())
            if len(payload) > MAX_MANIFEST_BYTES:
                fail("preview scene document exceeds 1 MiB")
            stream.write(payload)
            stream.flush()
            image = Scene(temp).frame(index)
            sheet._check_revision()
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".cel-preview-", suffix=".png", delete=False) as png:
                path = Path(png.name)
                try:
                    image.save(png, format="PNG")
                    png.flush()
                    os.link(path, target)
                finally:
                    path.unlink(missing_ok=True)
        finally:
            temp.unlink(missing_ok=True)
    return {"output": str(target), "frame": index, "fps": sheet.fps}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "compile", "preview", "retime", "insert", "duplicate"):
        p = sub.add_parser(name)
        p.add_argument("sheet")
        if name != "validate":
            p.add_argument("--out", required=True)
        if name == "preview":
            p.add_argument("--frame", type=int, required=True)
        if name in ("retime", "insert", "duplicate"):
            p.add_argument("--track", required=True)
        if name in ("retime", "duplicate"):
            p.add_argument("--exposure", type=int, required=True)
        if name == "retime":
            p.add_argument("--hold", type=int, required=True)
        if name in ("insert", "duplicate"):
            p.add_argument("--start", type=int, required=True)
            p.add_argument("--end", type=int, required=True)
            p.add_argument("--note")
        if name == "insert":
            p.add_argument("--drawing", required=True)
    args = parser.parse_args(argv)
    try:
        sheet = ExposureSheet(args.sheet)
        if args.command == "validate":
            result = sheet.summary()
        elif args.command == "compile":
            result = compile_scene(sheet, args.out)
        elif args.command == "preview":
            result = preview(sheet, args.frame, args.out)
        else:
            if args.command == "retime":
                edit = sheet.retime(args.track, args.exposure, args.hold)
            elif args.command == "insert":
                edit = sheet.insert(args.track, args.start, args.end, args.drawing, args.note or "")
            else:
                edit = sheet.duplicate(args.track, args.exposure, args.start, args.end, args.note)
            result = save_edit(sheet, edit, args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        print(f"animei exposure sheet: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
