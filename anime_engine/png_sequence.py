"""Lossless, bounded local RGBA frame-range interchange for compositors."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image

from .core import Scene, fail, integer, read_json, local_file
from .timeline import Project, _stamp
from .project_bundle import _rename_noreplace, _open_contained
from .project_history import _canonical, _unique_object
from .rendering import make_cache
from .raster_bytes import update_rgba_digest

FORMAT = "animei-rgba-sequence-1"
MANIFEST = "sequence.json"
MAX_FRAMES = 300
MAX_PIXELS = 256_000_000
MAX_BYTES = 256 * 1024 * 1024
MAX_INDEX_BYTES = 1024 * 1024
CHUNK = 1024 * 1024


def _canonical_existing(path, *, directory=False):
    path = Path(path).absolute()
    if path != path.resolve(strict=True) or path.is_symlink():
        fail("sequence requires a canonical local path with no symlink aliases or traversal")
    if directory:
        if not path.is_dir():
            fail("sequence requires an existing directory")
    elif not path.is_file() or path.suffix.lower() != ".json":
        fail("sequence requires an existing local source JSON")
    return path


def _new_directory(path):
    path = Path(path).absolute()
    parent = _canonical_existing(path.parent, directory=True)
    target = parent / path.name
    if path.name in ("", ".", "..") or target.exists() or target.is_symlink():
        fail("sequence requires a fresh output directory")
    return target


def _frame_file(index):
    return f"frame_{index:06d}.png"


class _CappedWriter:
    """Pillow file-like sink that refuses writes before exceeding the cap."""
    def __init__(self, stream, limit):
        self.stream = stream
        self.limit = limit
        self.count = 0

    def write(self, data):
        if self.count + len(data) > self.limit:
            fail("PNG sequence exceeds output byte budget")
        n = self.stream.write(data)
        if n != len(data):
            fail("PNG sequence could not write complete frame")
        self.count += n
        return n

    def flush(self):
        self.stream.flush()

    def tell(self):
        return self.count


def _rgba_hash(frame):
    if frame.mode != "RGBA":
        fail("sequence source must render actual RGBA pixels")
    digest = hashlib.sha256()
    update_rgba_digest(digest, frame)
    return digest.hexdigest()


def _png_stamp(stream):
    st = os.fstat(stream.fileno())
    # mtime can be explicitly restored after an in-place write. Include
    # metadata change time as a supplemental race check, not a pixel proof.
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _decoded_png_image(root, name, size, remaining, *, expected=None):
    """Return a verified receipt and the fully loaded, privately owned raster.

    Large encoded frames are snapshotted into a temporary stream rather than
    retained as whole Python bytes. Prepared exports also supply their
    preflight receipt: verify the encoded bytes before Pillow opens them,
    then verify the actual decoded pixels. No live-file decoding or full
    image copy is needed. The caller owns and must release the returned image.
    """
    changed = ("cached PNG changed during export" if expected is not None
               else "sequence PNG changed during verification")
    image = None
    try:
        with _open_contained(root, name) as stream:
            before = _png_stamp(stream)
            count = before[2]
            if expected is not None and count != expected["bytes"]:
                fail(changed)
            if not 0 < count <= remaining:
                fail("PNG sequence exceeds output byte budget or has an empty frame")

            # Decode exactly the encoded byte snapshot hashed below. Decoding
            # the live file and then seeking back to hash it can bind pixels
            # from one revision to the encoded digest of another. A private
            # temporary stream bounds extra RAM for large encoded PNGs and
            # avoids writing new members into the cache/sequence being checked.
            with (io.BytesIO() if count <= CHUNK else tempfile.TemporaryFile()) as payload:
                digest = hashlib.sha256()
                remaining_bytes = count
                while remaining_bytes:
                    data = stream.read(min(CHUNK, remaining_bytes))
                    if not data:
                        fail(changed if expected is not None else "sequence PNG shrank during verification")
                    if payload.write(data) != len(data):
                        fail("sequence PNG could not snapshot complete frame")
                    digest.update(data)
                    remaining_bytes -= len(data)
                del data
                if stream.read(1):
                    fail(changed if expected is not None else "sequence PNG grew during verification")
                if _png_stamp(stream) != before:
                    fail(changed)
                encoded_hash = digest.hexdigest()
                if expected is not None and encoded_hash != expected["png_sha256"]:
                    fail(changed)
                payload.seek(0)

                # Validate dimensions before decoding arbitrary local input.
                with Image.open(payload) as image:
                    if (image.format != "PNG" or image.mode != "RGBA" or image.size != size or
                            getattr(image, "n_frames", 1) != 1):
                        fail("cached PNG format changed during export" if expected is not None
                             else "expected one exact-size RGBA PNG frame")
                    image.load()
                    pixel_hash = _rgba_hash(image)
                    # Only alpha extrema are part of the receipt. RGB is still
                    # fully covered by the independent RGBA digest above.
                    alpha = list(image.getchannel("A").getextrema())
                    if expected is not None and (pixel_hash != expected["rgba_sha256"] or
                                                  alpha != expected["alpha_extrema"]):
                        fail("cached PNG pixels changed during export")

            # Check the original open object and re-open the canonical relative
            # path, so a replaced leaf cannot silently stand in for the snapshot.
            # This is not a filesystem transaction; other guarded job scans and
            # independent source comparisons still remain necessary.
            if _png_stamp(stream) != before:
                fail(changed)
            with _open_contained(root, name) as current:
                if _png_stamp(current) != before:
                    fail(changed)
        # Image.load plus leaving Pillow's context closes the image's file,
        # not its loaded core. Each call owns a new independent raster.
        # The private snapshot and original descriptors are already closed.
        return {"bytes": count, "png_sha256": encoded_hash,
                "rgba_sha256": pixel_hash, "alpha_extrema": alpha}, image
    except BaseException:
        if image is not None:
            image.close()
        raise


def _decoded_png(root, name, size, remaining):
    receipt, image = _decoded_png_image(root, name, size, remaining)
    image.close()
    return receipt


class SequenceSource:
    """Read-only source view carrying an explicit half-open frame range."""
    def __init__(self, source, scope, start, end, transparent_canvas=False, layers=None, matte_layer=None):
        self.path = _canonical_existing(source)
        before = _stamp(self.path)
        if scope not in ("scene", "project"):
            fail("sequence scope must be scene or project")
        if type(transparent_canvas) is not bool:
            fail("transparent-canvas must be a boolean")
        if transparent_canvas and scope != "scene":
            fail("transparent-canvas is scene-only; project export preserves authored RGBA")
        if layers is not None and matte_layer is not None:
            fail("choose either selected visible layers or one hidden matte pass")
        if scope != "scene" and (layers is not None or matte_layer is not None):
            fail("layer passes require scene scope")
        self.scope = scope
        self.transparent_canvas = bool(transparent_canvas or matte_layer is not None)
        self.source = Scene(self.path) if scope == "scene" else Project(self.path)
        self.layer_ids = None
        self.matte_layer = matte_layer
        if layers is not None:
            if (not isinstance(layers, (list,tuple)) or not 1 <= len(layers) <= 100 or
                    not all(isinstance(i,str) and i for i in layers) or len(set(layers)) != len(layers)):
                fail("layer selection requires unique drawable scene layer ids")
            for ident in layers:
                row = self.source.ids.get(ident)
                if row is None or not any(key in row for key in ("asset","mouths","cels")):
                    fail("layer selection requires existing drawable layer ids")
                if row.get("matte_only"):
                    fail("hidden matte-only layer requires an explicit matte pass")
            wanted = set(layers)
            # Canonical visible z/list order, not the command's argument order.
            self.layer_ids = tuple(row["id"] for row in self.source.layers if row["id"] in wanted)
        elif matte_layer is not None:
            if (not isinstance(matte_layer,str) or
                    not self.source.ids.get(matte_layer,{}).get("matte_only")):
                fail("matte pass requires one existing hidden matte-only layer")
            self.layer_ids = (matte_layer,)
        if _stamp(self.path) != before:
            fail("sequence source changed during validation")
        self.stamps = {self.path: before}
        if scope == "scene":
            # Scene assets are already decoded; remember the validated local
            # files/cues without loading another raster set.
            dependencies = set(self.source.assets)
            for layer in read_json(self.path)["layers"]:
                if "mouths" in layer:
                    dependencies.add(local_file(self.source.root, layer["cues"]))
            self.stamps.update({path: _stamp(path) for path in dependencies})
            if self.source.audio is not None:
                self.stamps[self.source.audio] = _stamp(self.source.audio)
        else:
            for dependencies in self.source._source_stamps.values():
                for path, stamp in dependencies.items():
                    if path in self.stamps and self.stamps[path] != stamp:
                        fail("sequence source changed during validation")
                    self.stamps[path] = stamp
            self.stamps.update(self.source.audio_dependency_stamps())
        self.start = integer(start, "sequence start", 0, self.source.frames - 1)
        self.end = integer(end, "sequence end", self.start + 1, self.source.frames)
        self.frames = self.end - self.start
        self.size = self.source.size
        self.fps = self.source.fps
        if self.frames > MAX_FRAMES or self.frames * self.size[0] * self.size[1] > MAX_PIXELS:
            fail("PNG sequence exceeds 300 frames or 256-million rendered pixel budget")

    def check_unchanged(self):
        if any(_stamp(path) != stamp for path, stamp in self.stamps.items()):
            fail("sequence source changed during export; reopen project")

    def header(self):
        result = {"format": FORMAT, "source_scope": self.scope, "source": self.path.name,
                "size": list(self.size), "fps": self.fps,
                "range": {"start": self.start, "end": self.end},
                "frame_count": self.frames, "duration": self.frames / self.fps,
                "pixel_format": "RGBA8", "alpha_mode": "straight",
                "background_mode": "transparent_canvas" if self.transparent_canvas else "authored",
                "audio_exported": False, "source_audio_present": bool(self.source.audio)}
        if self.layer_ids is not None:
            result["layer_selection"] = {"mode": "hidden_matte" if self.matte_layer is not None else "visible_layers",
                                         "ids": list(self.layer_ids)}
        return result

    def frame(self, index, cache):
        absolute = self.start + index
        if self.scope == "scene":
            return self.source.frame(absolute, layer_ids=self.layer_ids,
                                     transparent=self.transparent_canvas, patch_cache=cache,
                                     show_matte_only=self.matte_layer is not None)
        return self.source.frame(absolute, patch_cache=cache)

    def mapping(self, index):
        absolute = self.start + index
        mode = {}
        if self.scope == "scene":
            sources = [{"scene": self.path.name, "source_frame": absolute, "weight": "1"}]
        else:
            contributors = self.source.frame_sources(absolute)
            sources = [{"shot_id": shot.id, "scene": shot.scene,
                        "source_frame": frame, "weight": str(weight)}
                       for shot, frame, weight in contributors]
            if len(contributors) == 2 and contributors[1][0].dissolve_alpha != "straight":
                mode = {"dissolve_alpha": contributors[1][0].dissolve_alpha}
        return {"file": _frame_file(index), "index": index,
                "timeline_frame": absolute, "time": {"numerator": index, "denominator": self.fps},
                "sources": sources, **mode}


def _write_png(frame, path, remaining):
    with path.open("xb") as stream:
        writer = _CappedWriter(stream, remaining)
        frame.save(writer, format="PNG", compress_level=3)
        stream.flush()
        os.fsync(stream.fileno())
    return writer.count


def export_sequence(source, output, *, scope, start, end, transparent_canvas=False, cache_mib=0, layers=None, matte_layer=None):
    target = _new_directory(output)
    view = SequenceSource(source, scope, start, end, transparent_canvas, layers, matte_layer)
    cache = make_cache(cache_mib)
    rows = []
    total = 0
    parent_id = (target.parent.stat().st_dev, target.parent.stat().st_ino)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".pngseq-") as staging:
        stage = Path(staging) / "sequence"
        stage.mkdir(mode=0o700)
        for index in range(view.frames):
            frame = view.frame(index, cache)
            expected_hash = _rgba_hash(frame)
            expected_alpha = list(frame.getchannel("A").getextrema())
            row = view.mapping(index)
            count = _write_png(frame, stage / row["file"], MAX_BYTES - total)
            del frame
            decoded = _decoded_png(stage, row["file"], view.size, MAX_BYTES-total)
            if (decoded["rgba_sha256"] != expected_hash or
                    decoded["alpha_extrema"] != expected_alpha or decoded["bytes"] != count):
                fail("decoded PNG differs from source RGBA frame")
            rows.append({**row, **decoded})
            total += count
        manifest = {**view.header(), "frames": rows, "png_bytes": total}
        payload = _canonical(manifest)
        if len(payload) > MAX_INDEX_BYTES or total + len(payload) > MAX_BYTES:
            fail("PNG sequence index exceeds output byte budget")
        with (stage / MANIFEST).open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        view.check_unchanged()
        parent = target.parent.stat()
        if (parent.st_dev, parent.st_ino) != parent_id or target.parent.resolve() != target.parent:
            fail("sequence output parent changed; retry")
        _rename_noreplace(stage, target)
    return {"output": str(target), "manifest": str(target / MANIFEST),
            **view.header(), "decoded_frames": view.frames,
            "png_bytes": total, "sequence_bytes": total + len(payload),
            "transparent_frames": sum(row["alpha_extrema"][0] < 255 for row in rows)}


def _read_index(root):
    with _open_contained(root, MANIFEST) as stream:
        payload = stream.read(MAX_INDEX_BYTES + 1)
        if len(payload) > MAX_INDEX_BYTES:
            fail("PNG sequence index exceeds 1 MiB")
    try:
        manifest = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                              parse_constant=lambda value: fail("invalid sequence index scalar"))
    except RecursionError as exc:
        raise ValueError("PNG sequence index nested too deeply") from exc
    return manifest, len(payload)


def verify_sequence(source, output, *, scope, start, end, transparent_canvas=False, cache_mib=0, layers=None, matte_layer=None):
    root = _canonical_existing(output, directory=True)
    view = SequenceSource(source, scope, start, end, transparent_canvas, layers, matte_layer)
    stored, index_size = _read_index(root)
    header = view.header()
    if (not isinstance(stored, dict) or set(stored) != set(header) | {"frames", "png_bytes"} or
            _canonical({key: stored[key] for key in header}) != _canonical(header) or
            not isinstance(stored["frames"], list) or len(stored["frames"]) != view.frames):
        fail("sequence index does not match the requested source/range")
    expected = {MANIFEST} | {_frame_file(i) for i in range(view.frames)}
    for member in root.iterdir():
        if member.name not in expected:
            fail("sequence directory has unexpected or missing members")
        expected.remove(member.name)
    if expected:
        fail("sequence directory has unexpected or missing members")
    cache = make_cache(cache_mib)
    total = 0
    transparent = 0
    for index in range(view.frames):
        row = view.mapping(index)
        decoded = _decoded_png(root, row["file"], view.size, MAX_BYTES-index_size-total)
        fresh = view.frame(index, cache)
        if (_rgba_hash(fresh) != decoded["rgba_sha256"] or
                list(fresh.getchannel("A").getextrema()) != decoded["alpha_extrema"]):
            fail("sequence PNG differs from source RGBA frame")
        del fresh
        if _canonical(stored["frames"][index]) != _canonical({**row, **decoded}):
            fail("sequence frame record differs from decoded PNG/source mapping")
        total += decoded["bytes"]
        transparent += decoded["alpha_extrema"][0] < 255
    if type(stored["png_bytes"]) is not int or total != stored["png_bytes"]:
        fail("sequence byte count mismatch")
    view.check_unchanged()
    return {"valid": True, "output": str(root), **header, "decoded_frames": view.frames,
            "png_bytes": total, "sequence_bytes": total+index_size,
            "transparent_frames": transparent}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("export","verify"):
        p = commands.add_parser(name)
        p.add_argument("source")
        p.add_argument("--scope", choices=("scene","project"), required=True)
        p.add_argument("--start", type=int, required=True)
        p.add_argument("--end", type=int, required=True)
        p.add_argument("--out", required=True)
        p.add_argument("--transparent-canvas", action="store_true")
        selection = p.add_mutually_exclusive_group()
        selection.add_argument("--layer", action="append", dest="layers", help="select drawable scene layer id (repeatable)")
        selection.add_argument("--matte-layer", help="export exactly one hidden matte-only layer over transparency")
        p.add_argument("--cache-mib", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        action = export_sequence if args.command == "export" else verify_sequence
        result = action(args.source,args.out,scope=args.scope,start=args.start,end=args.end,
                        transparent_canvas=args.transparent_canvas,cache_mib=args.cache_mib,
                        layers=args.layers,matte_layer=args.matte_layer)
        print(json.dumps(result,indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, EOFError) as exc:
        print(f"animei png-sequence: {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
