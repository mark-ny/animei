"""Frame-exact local shot timelines and non-destructive manifest editing.

This module assembles hard cuts and optional bounded two-shot dissolves,
not arbitrary compositing. Each shot refers to an
ordinary, independently editable scene.
A local master recording or a bounded frame-aligned PCM clip mix may accompany the timeline.
"""
from __future__ import annotations

import argparse
import gc
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import wave

from PIL import Image

from .core import MAX_FILE, MAX_FRAMES, MAX_TOTAL_PIXELS, Scene, fail, integer
from .audio_mixer import validate_clips, check_sources
from .compositing import premultiplied_dissolve

MAX_MANIFEST_BYTES = 1024 * 1024
MAX_MASTER_AUDIO_BYTES = 64 * 1024 * 1024
MAX_SHOTS = 100
MAX_PROJECT_SECONDS = 300
# Bound the validation work while permitting several detailed source scenes.
MAX_PROJECT_SOURCE_PIXELS = 256_000_000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_SHOT_KEYS = {"id", "scene", "start", "end", "dissolve", "dissolve_alpha"}


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            fail(f"duplicate project key: {key}")
        result[key] = value
    return result


def read_manifest(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_MANIFEST_BYTES:
        fail("expected a local project JSON of at most 1 MiB")
    # Limit reads too; avoid relying only on an earlier stat.
    with path.open("rb") as stream:
        payload = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(payload) > MAX_MANIFEST_BYTES:
        fail("project JSON exceeds 1 MiB")
    try:
        return json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=lambda value: fail(f"invalid scalar: {value}"))
    except RecursionError as exc:
        raise ValueError("project JSON is nested too deeply") from exc


def _stamp(path):
    stat = path.stat()
    # A write can restore mtime; ctime catches ordinary metadata/content
    # changes even when the inode and byte count remain unchanged.
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

def _local_path(root, name, *, suffix, limit, label):
    # Manifests use portable /-separated relative paths, never URLs, drive
    # names, parent traversal or unnormalised segments (even if they resolve
    # inside root). Resolve symlinks before checking actual containment.
    if (not isinstance(name, str) or not name or len(name) > 1024 or
            "\\" in name or ":" in name or
            any(ord(ch) < 32 or ord(ch) == 127 for ch in name) or
            any(part in ("", ".", "..") for part in name.split("/"))):
        fail(f"{label} must be a normalized local relative {suffix} path")
    try:
        path = (root / name).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"missing or invalid {label} path: {name}") from exc
    if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() != suffix:
        fail(f"missing or out-of-project {label}: {name}")
    if path.stat().st_size > limit:
        fail(f"{label} exceeds source size limit: {name}")
    return path


def _local_scene(root, name):
    return _local_path(root, name, suffix=".json", limit=MAX_FILE, label="shot scene")


def _master_recording(root, name):
    """Accept bounded, ordinary PCM WAV; reject disguised playlists or corrupt media."""
    path = _local_path(root, name, suffix=".wav", limit=MAX_MASTER_AUDIO_BYTES,
                       label="project master audio")
    try:
        with wave.open(str(path), "rb") as stream:
            channels, width, rate, count = (stream.getnchannels(), stream.getsampwidth(),
                                             stream.getframerate(), stream.getnframes())
            if (stream.getcomptype() != "NONE" or channels not in (1, 2) or
                    width not in (1, 2, 3, 4) or not 8000 <= rate <= 96000 or count < 1):
                fail("project master audio requires nonempty mono/stereo PCM WAV at 8–96 kHz")
            # Check the declared PCM payload is actually present without holding
            # a second copy of the recording in memory.
            stream.setpos(count - 1)
            if len(stream.readframes(1)) != channels * width:
                fail("project master WAV data is truncated")
    except (wave.Error, EOFError) as exc:
        raise ValueError("project master audio must be a valid uncompressed PCM WAV") from exc
    return path


@dataclass(frozen=True)
class Shot:
    id: str
    scene_path: Path
    scene: str
    start: int
    end: int
    timeline_start: int
    timeline_end: int
    dissolve: int = 0
    dissolve_alpha: str = "straight"

    @property
    def frames(self):
        return self.end - self.start

    def manifest_row(self):
        row = {"id": self.id, "scene": self.scene, "start": self.start, "end": self.end}
        if self.dissolve:
            row["dissolve"] = self.dissolve
            if self.dissolve_alpha != "straight":
                row["dissolve_alpha"] = self.dissolve_alpha
        return row

    def summary(self):
        return {**self.manifest_row(), "timeline_start": self.timeline_start,
                "timeline_end": self.timeline_end, "frames": self.frames}


class Project:
    """Validated shot timeline; at most two decoded Scenes during a dissolve.

    Frame counts are authoritative, ranges are half-open. Multiple edits of
    one source scene reuse its validation metadata, not its decoded image
    buffers. No source audio is discarded implicitly.
    """
    def __init__(self, path, *, _render_compact=False):
        if type(_render_compact) is not bool:fail("render compact mode must be boolean")
        self._render_compact = _render_compact
        self._source_storage = {}
        self.path = Path(path).resolve()
        self.root = self.path.parent
        self._manifest_stamp = _stamp(self.path)
        data = read_manifest(self.path)
        if _stamp(self.path) != self._manifest_stamp:
            fail("project manifest changed during validation; reopen project")
        if (not isinstance(data, dict) or
                not {"version", "canvas", "shots"} <= set(data) <= {"version", "canvas", "shots", "audio", "audio_clips"}):
            fail("project requires version, canvas and shots, optionally audio or audio_clips")
        if "audio" in data and "audio_clips" in data:
            fail("audio and audio_clips are mutually exclusive")
        integer(data["version"], "project version", 1, 1)
        canvas = data["canvas"]
        if not isinstance(canvas, dict) or set(canvas) != {"width", "height", "fps"}:
            fail("project canvas requires width, height and fps")
        self.width = integer(canvas["width"], "width", 16, 3840)
        self.height = integer(canvas["height"], "height", 16, 3840)
        self.fps = integer(canvas["fps"], "fps", 1, 60)
        self.size = (self.width, self.height)
        self._audio_name = data.get("audio")
        self._audio_path = None
        self._audio_stamp = None
        self._audio_clips = ()
        if "audio" in data:
            # Resolve and check before/after reading the WAV header; recheck
            # the same identity before use by the encoder.
            candidate = _local_path(self.root, self._audio_name, suffix=".wav",
                                    limit=MAX_MASTER_AUDIO_BYTES, label="project master audio")
            before = _stamp(candidate)
            self._audio_path = _master_recording(self.root, self._audio_name)
            if self._audio_path != candidate or _stamp(candidate) != before:
                fail("project master audio changed during validation")
            self._audio_stamp = before
        raw = data["shots"]
        if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_SHOTS:
            fail("project requires 1-100 shots")
        shots = []
        ids = set()
        metadata = {}
        stamps = {}
        aliases = {}
        pixels = {}
        cursor = 0
        total_pixels = 0
        for row in raw:
            if (not isinstance(row, dict) or
                    not {"id", "scene"} <= set(row) <= _SHOT_KEYS):
                fail("shot requires id and scene, optionally start/end/dissolve/dissolve_alpha")
            ident = row["id"]
            if not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in ids:
                fail("shot id must be unique and match [A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
            ids.add(ident)
            scene_path = _local_scene(self.root, row["scene"])
            if scene_path not in metadata:
                before = _stamp(scene_path)
                scene = self._load_checked(scene_path)
                dependencies = self._dependency_stamps(scene)
                if _stamp(scene_path) != before:
                    fail("scene changed during project validation")
                stamps[scene_path] = dependencies
                aliases[scene_path] = dict(scene._source_aliases)
                total_pixels += scene.total_pixels
                if total_pixels > MAX_PROJECT_SOURCE_PIXELS:
                    fail("project source pixel validation budget exceeded")
                metadata[scene_path] = scene.frames
                pixels[scene_path] = scene.total_pixels
                if self._render_compact:
                    self._source_storage[scene_path] = scene._source_storage_report()
                del scene
                # Scene validation builds recursive closures. Collect the
                # now-unreachable cycles before loading the next asset set.
                gc.collect()
            source_frames = metadata[scene_path]
            start = integer(row.get("start", 0), f"shot {ident} start", 0, source_frames - 1)
            end = integer(row.get("end", source_frames), f"shot {ident} end", start + 1, source_frames)
            overlap = integer(row.get("dissolve", 0), f"shot {ident} dissolve",
                              0, min(120, 2 * self.fps))
            alpha_mode = row.get("dissolve_alpha", "straight")
            if alpha_mode not in ("straight", "premultiplied") or not isinstance(alpha_mode, str):
                fail("dissolve_alpha must be straight or premultiplied")
            if "dissolve_alpha" in row and not overlap:
                fail("dissolve_alpha requires a positive dissolve")
            if overlap:
                if not shots:
                    fail("first shot cannot have a dissolve")
                previous = shots[-1]
                if previous.dissolve + overlap >= previous.frames or overlap >= end - start:
                    fail("dissolve must leave at least one pure frame in each shot; no triple overlap")
                if (previous.scene_path != scene_path and
                        pixels[previous.scene_path] + pixels[scene_path] > MAX_TOTAL_PIXELS):
                    fail("dissolve exceeds combined decoded asset pixel budget")
            timeline_start = cursor - overlap
            stop = timeline_start + end - start
            if stop > min(MAX_FRAMES, MAX_PROJECT_SECONDS * self.fps):
                fail("project exceeds 300 seconds or 18000 frames")
            shots.append(Shot(ident, scene_path, row["scene"], start, end, timeline_start, stop, overlap, alpha_mode))
            cursor = stop
        self.shots = tuple(shots)
        self._ends = tuple(shot.timeline_end for shot in shots)
        self._source_frames = metadata
        self._source_stamps = stamps
        self._source_aliases = aliases
        self.frames = cursor
        self.duration = cursor / self.fps
        if "audio_clips" in data:
            self._audio_clips = validate_clips(self.root, data["audio_clips"], self.fps, self.frames)
        self._active_scene = None
        self._active_path = None
        self._overlap_scene = None
        self._overlap_path = None

    audio_input_format = "wav"

    @property
    def audio_clips(self):
        check_sources(self.root, self._audio_clips)
        return self._audio_clips

    @property
    def audio(self):
        """None for silence, a Path for a legacy master, or a tuple of PCM clips."""
        if self._audio_clips:
            return self.audio_clips
        if self._audio_path is None:
            return None
        path = _local_path(self.root, self._audio_name, suffix=".wav",
                           limit=MAX_MASTER_AUDIO_BYTES, label="project master audio")
        if path != self._audio_path or _stamp(path) != self._audio_stamp:
            fail("project master audio changed after validation; reopen project")
        return path

    def audio_dependency_stamps(self):
        if self._audio_clips:
            return {clip.path: clip.stamp for clip in self.audio_clips}
        if self.audio is not None:
            return {self._audio_path: self._audio_stamp}
        return {}

    def _guard_render_sources(self):
        """Check observed source identity at ordinary project render boundaries.

        No image loading, whole-file copies or extra retained buffers. Include
        all validated sources, even when an active decoded scene was reused
        or a preview did not visit a particular shot. This is conservative
        local change detection, not a filesystem lock or content digest.
        """
        if self.path.resolve(strict=True) != self.path or _stamp(self.path) != self._manifest_stamp:
            fail("project manifest changed during render; reopen project")
        for shot in self.shots:
            self._checked_path(shot)
        for scene_path, dependencies in self._source_stamps.items():
            for path, expected in dependencies.items():
                if path.resolve(strict=True) != path or _stamp(path) != expected:
                    fail("project dependency changed during render; reopen project")
            self._guard_scene_aliases(scene_path)
        self.audio_dependency_stamps()

    def _guard_scene_aliases(self, scene_path):
        # The set of resolved files alone is insufficient when an original
        # alias changes to a *different already-captured* source file.
        for alias, expected in self._source_aliases[scene_path].items():
            try:
                unchanged = alias.resolve(strict=True) == expected
            except (OSError, RuntimeError):
                unchanged = False
            if not unchanged:
                fail("project scene dependency path changed; reopen project")

    def _load_checked(self, path):
        try:
            scene = Scene(path, _render_compact=True) if self._render_compact else Scene(path)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(f"invalid shot scene {path.name}: {exc}") from exc
        if scene.size != self.size or scene.fps != self.fps:
            fail(f"shot scene canvas/FPS mismatch: {path.name}")
        if scene.audio is not None:
            fail(f"shot scene has audio; project timelines require silent scenes and may use a master track or explicit clip mix: {path.name}")
        return scene

    def _dependency_stamps(self, scene):
        # Keep the identity captured before reading/decoding. Re-stamping
        # loaded sources would otherwise adopt a newer file than its pixels.
        scene._guard_render_sources()
        return dict(scene._source_stamps)

    def shot_at(self, index):
        """Return the first (outgoing during a dissolve) shot and source frame."""
        integer(index, "project frame", 0, self.frames - 1)
        shot = self.shots[bisect_right(self._ends, index)]
        return shot, shot.start + index - shot.timeline_start

    def frame_sources(self, index):
        """Return (shot, source frame, exact Fraction weight) for every contributor."""
        shot, source_index = self.shot_at(index)
        following = bisect_right(self._ends, index) + 1
        if following < len(self.shots):
            incoming = self.shots[following]
            if incoming.timeline_start <= index:
                offset = index - incoming.timeline_start
                alpha = Fraction(offset + 1, incoming.dissolve + 1)
                return ((shot, source_index, 1 - alpha),
                        (incoming, incoming.start + offset, alpha))
        return ((shot, source_index, Fraction(1)),)

    def _checked_path(self, shot):
        path = _local_scene(self.root, shot.scene)
        if path != shot.scene_path:
            fail("shot path changed after validation; reopen project")
        if _stamp(path) != self._source_stamps[path][path]:
            fail("shot scene changed after validation; reopen project")
        return path

    def _load_source(self, path):
        self._guard_scene_aliases(path)
        for dependency, stamp in self._source_stamps[path].items():
            if _stamp(dependency) != stamp:
                fail("shot asset changed after validation; reopen project")
        scene = self._load_checked(path)
        if (scene.frames != self._source_frames[path] or
                self._dependency_stamps(scene) != self._source_stamps[path] or
                scene._source_aliases != self._source_aliases[path]):
            fail("source dependencies changed after validation; reopen project")
        return scene

    def _prepare_sources(self, paths, patch_cache):
        active, overlap = paths[0], paths[1] if len(paths) == 2 else None
        if (active, overlap) == (self._active_path, self._overlap_path):
            return

        # First discard any no-longer-needed scene, including the cache's
        # ownership, then decode only missing sources. At the end of a
        # dissolve the incoming scene becomes active without another decode.
        wanted = set(paths)
        existing = {path: scene for path, scene in
                    ((self._active_path, self._active_scene),
                     (self._overlap_path, self._overlap_scene))
                    if path in wanted}
        removed = any(path is not None and path not in wanted
                      for path in (self._active_path, self._overlap_path))
        if patch_cache is not None and not any(
                patch_cache.scene is scene for scene in existing.values()):
            patch_cache.bind(None)
        self._active_scene = self._overlap_scene = None
        self._active_path = self._overlap_path = None
        if removed:
            gc.collect()
        for path in paths:
            if path not in existing:
                existing[path] = self._load_source(path)
        self._active_path, self._overlap_path = active, overlap
        self._active_scene = existing[active]
        self._overlap_scene = existing[overlap] if overlap is not None else None

    def frame(self, index, *, patch_cache=None):
        sources = self.frame_sources(index)
        self._prepare_sources([self._checked_path(row[0]) for row in sources], patch_cache)
        first = self._active_scene.frame(sources[0][1], patch_cache=patch_cache)
        if len(sources) == 1:
            return first
        # A single cache budget stays tied to the active (outgoing) scene.
        # For two different scenes render the incoming raster uncached;
        # same-source overlaps can reuse the same bounded cache.
        second = self._overlap_scene.frame(
            sources[1][1], patch_cache=patch_cache
            if self._active_scene is self._overlap_scene else None)
        if sources[1][0].dissolve_alpha == "premultiplied":
            return premultiplied_dissolve(first, second, sources[1][2])
        return Image.blend(first, second, float(sources[1][2]))

    def transition_report(self):
        return [{"outgoing": self.shots[n-1].id, "incoming": shot.id,
                 "timeline_start": shot.timeline_start,
                 "timeline_end": shot.timeline_start + shot.dissolve,
                 "frames": shot.dissolve,
                 **({"alpha_mode": shot.dissolve_alpha} if shot.dissolve_alpha != "straight" else {})}
                for n, shot in enumerate(self.shots) if shot.dissolve]

    def manifest(self):
        data = {"version": 1,
                "canvas": {"width": self.width, "height": self.height, "fps": self.fps},
                "shots": [shot.manifest_row() for shot in self.shots]}
        if self._audio_clips:
            data["audio_clips"] = [clip.manifest_row() for clip in self.audio_clips]
        elif self.audio is not None:
            data["audio"] = self._audio_name
        return data

    def summary(self):
        result = {"valid": True, "size": list(self.size), "fps": self.fps,
                "frames": self.frames, "duration": self.duration, "audio": bool(self.audio),
                "cuts": [shot.timeline_start for shot in self.shots[1:] if not shot.dissolve],
                "shots": [shot.summary() for shot in self.shots]}
        if transitions := self.transition_report():
            result["dissolves"] = transitions
        if self._audio_clips:
            result["audio_clips"] = [clip.summary() for clip in self.audio_clips]
        return result

    def write_edited(self, target, *, trim=None, order=None, dissolve=None, dissolve_alpha=None):
        """Atomically save a new same-directory manifest. Never overwrite.

        trim is (shot_id, start, end) in *source* frames, not global frames.
        order is a permutation of all existing shot IDs. dissolve is
        (incoming shot_id, frames); optional dissolve_alpha selects the alpha
        interpolation mode of a positive dissolve. Removing a dissolve removes
        the mode. Invalid reorders/trim lengths reject
        rather than silently shortening/removing dissolves. This does not modify
        sources or this Project object; reopen the saved manifest to work on it.
        """
        data = self.manifest()
        by_id = {row["id"]: row for row in data["shots"]}
        if trim is not None:
            ident, start, end = trim
            if ident not in by_id:
                fail(f"unknown shot: {ident}")
            by_id[ident].update(start=start, end=end)
        if dissolve_alpha is not None and dissolve is None:
            fail("dissolve alpha mode requires a dissolve edit")
        if dissolve is not None:
            ident, frames = dissolve
            if ident not in by_id:
                fail(f"unknown shot: {ident}")
            by_id[ident]["dissolve"] = integer(frames, "dissolve frames", 0, min(120, 2*self.fps))
            if frames == 0:
                if dissolve_alpha is not None:
                    fail("dissolve alpha mode requires a positive dissolve")
                by_id[ident].pop("dissolve_alpha", None)
            elif dissolve_alpha is not None:
                if dissolve_alpha not in ("straight", "premultiplied"):
                    fail("dissolve alpha mode must be straight or premultiplied")
                if dissolve_alpha == "straight":
                    by_id[ident].pop("dissolve_alpha", None)
                else:
                    by_id[ident]["dissolve_alpha"] = dissolve_alpha
        if order is not None:
            if len(order) != len(by_id) or set(order) != set(by_id):
                fail("order must contain every existing shot id exactly once")
            data["shots"] = [by_id[i] for i in order]
        target = Path(target)
        if (target.is_symlink() or target.suffix.lower() != ".json" or
                target.resolve().parent != self.root):
            fail("new project manifest must be a JSON file in the original project directory")
        if target.exists():
            fail("output exists; choose a new project manifest")
        with tempfile.NamedTemporaryFile(dir=self.root, prefix=".timeline-", suffix=".json",
                                         mode="w", encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            try:
                json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
                checked = Project(temporary)
                # Atomic no-overwrite publication (same filesystem).
                os.link(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
        return {"output": str(target.resolve()), **checked.summary()}


def preview(project, index, target):
    target = Path(target)
    if target.is_symlink() or target.exists() or target.suffix.lower() != ".png":
        fail("preview output must be a new PNG file")
    picture = project.frame(index)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".png", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            picture.save(stream, format="PNG")
            stream.flush()
            os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    shot, source_index = project.shot_at(index)
    result = {"output": str(target.resolve()), "frame": index, "shot_id": shot.id, "source_frame": source_index}
    sources = project.frame_sources(index)
    if len(sources) == 2:
        result["sources"] = [{"shot_id": source.id, "source_frame": frame,
                              "weight": str(weight)}
                             for source, frame, weight in sources]
        if sources[1][0].dissolve_alpha != "straight":
            result["dissolve_alpha"] = sources[1][0].dissolve_alpha
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "preview", "save", "trim", "reorder", "dissolve"):
        command = commands.add_parser(name)
        command.add_argument("project")
        if name != "validate":
            command.add_argument("--out", required=True)
        if name == "preview":
            command.add_argument("--frame", type=int, required=True)
        elif name == "trim":
            command.add_argument("--shot", required=True)
            command.add_argument("--start", type=int, required=True)
            command.add_argument("--end", type=int, required=True)
        elif name == "reorder":
            command.add_argument("--order", nargs="+", required=True)
        elif name == "dissolve":
            command.add_argument("--shot", required=True)
            command.add_argument("--frames", type=int, required=True)
            command.add_argument("--alpha-mode", choices=("straight", "premultiplied"))
    args = parser.parse_args(argv)
    try:
        project = Project(args.project)
        if args.command == "validate":
            result = project.summary()
        elif args.command == "preview":
            result = preview(project, args.frame, args.out)
        else:
            result = project.write_edited(args.out,
                trim=(args.shot, args.start, args.end) if args.command == "trim" else None,
                order=args.order if args.command == "reorder" else None,
                dissolve=(args.shot, args.frames) if args.command == "dissolve" else None,
                dissolve_alpha=args.alpha_mode if args.command == "dissolve" else None)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        print(f"animei timeline: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
