"""Frame-exact local shot timelines and non-destructive manifest editing.

This module is deliberately a hard-cut assembly tool, not a compositor or
audio mixer. Each shot refers to an ordinary, independently editable scene.
An optional local master recording remains anchored to project time zero.
"""
from __future__ import annotations

import argparse
import gc
from bisect import bisect_right
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import wave

from .core import MAX_FILE, MAX_FRAMES, Scene, fail, integer, read_json, local_file

MAX_MANIFEST_BYTES = 1024 * 1024
MAX_MASTER_AUDIO_BYTES = 64 * 1024 * 1024
MAX_SHOTS = 100
MAX_PROJECT_SECONDS = 300
# Bound the validation work while permitting several detailed source scenes.
MAX_PROJECT_SOURCE_PIXELS = 256_000_000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_SHOT_KEYS = {"id", "scene", "start", "end"}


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
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)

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

    @property
    def frames(self):
        return self.end - self.start

    def manifest_row(self):
        return {"id": self.id, "scene": self.scene, "start": self.start, "end": self.end}

    def summary(self):
        return {**self.manifest_row(), "timeline_start": self.timeline_start,
                "timeline_end": self.timeline_end, "frames": self.frames}


class Project:
    """Validated hard-cut timeline; at most one decoded Scene retained.

    Frame counts are authoritative, ranges are half-open. Multiple edits of
    one source scene reuse its validation metadata, not its decoded image
    buffers. No source audio is discarded implicitly.
    """
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.root = self.path.parent
        data = read_manifest(self.path)
        if (not isinstance(data, dict) or
                not {"version", "canvas", "shots"} <= set(data) <= {"version", "canvas", "shots", "audio"}):
            fail("project requires version, canvas and shots, optionally audio")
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
        cursor = 0
        total_pixels = 0
        for row in raw:
            if (not isinstance(row, dict) or
                    not {"id", "scene"} <= set(row) <= _SHOT_KEYS):
                fail("shot requires id and scene, optionally start/end")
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
                total_pixels += scene.total_pixels
                if total_pixels > MAX_PROJECT_SOURCE_PIXELS:
                    fail("project source pixel validation budget exceeded")
                metadata[scene_path] = scene.frames
                del scene
                # Scene validation builds recursive closures. Collect the
                # now-unreachable cycles before loading the next asset set.
                gc.collect()
            source_frames = metadata[scene_path]
            start = integer(row.get("start", 0), f"shot {ident} start", 0, source_frames - 1)
            end = integer(row.get("end", source_frames), f"shot {ident} end", start + 1, source_frames)
            stop = cursor + end - start
            if stop > min(MAX_FRAMES, MAX_PROJECT_SECONDS * self.fps):
                fail("project exceeds 300 seconds or 18000 frames")
            shots.append(Shot(ident, scene_path, row["scene"], start, end, cursor, stop))
            cursor = stop
        self.shots = tuple(shots)
        self._ends = tuple(shot.timeline_end for shot in shots)
        self._source_frames = metadata
        self._source_stamps = stamps
        self.frames = cursor
        self.duration = cursor / self.fps
        self._active_scene = None
        self._active_path = None

    audio_input_format = "wav"

    @property
    def audio(self):
        if self._audio_path is None:
            return None
        path = _local_path(self.root, self._audio_name, suffix=".wav",
                           limit=MAX_MASTER_AUDIO_BYTES, label="project master audio")
        if path != self._audio_path or _stamp(path) != self._audio_stamp:
            fail("project master audio changed after validation; reopen project")
        return path

    def _load_checked(self, path):
        try:
            scene = Scene(path)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(f"invalid shot scene {path.name}: {exc}") from exc
        if scene.size != self.size or scene.fps != self.fps:
            fail(f"shot scene canvas/FPS mismatch: {path.name}")
        if scene.audio is not None:
            fail(f"shot scene has audio; project timelines require silent scenes and may use a single master track: {path.name}")
        return scene

    def _dependency_stamps(self, scene):
        # The Scene loader has already validated all these local files.
        # Retain only file identity/mtime metadata, never decoded images.
        document = read_json(scene.path)
        paths = set(scene.assets) | {scene.path}
        for row in document["layers"]:
            if "mouths" in row:
                paths.add(local_file(scene.root, row["cues"]))
        return {path: _stamp(path) for path in paths}

    def shot_at(self, index):
        """Return the containing immutable Shot and its original source frame."""
        integer(index, "project frame", 0, self.frames - 1)
        shot = self.shots[bisect_right(self._ends, index)]
        return shot, shot.start + index - shot.timeline_start

    def frame(self, index, *, patch_cache=None):
        shot, source_index = self.shot_at(index)
        # Recheck the path identity at load time. The source itself may be
        # edited intentionally between Project instances; never let a swapped
        # symlink redirect an already validated project outside its directory.
        path = _local_scene(self.root, shot.scene)
        if path != shot.scene_path:
            fail("shot path changed after validation; reopen project")
        if _stamp(path) != self._source_stamps[path][path]:
            fail("shot scene changed after validation; reopen project")
        if path != self._active_path:
            for dependency, stamp in self._source_stamps[path].items():
                if _stamp(dependency) != stamp:
                    fail("shot asset changed after validation; reopen project")
            # A PatchCache also owns a reference to the previous scene.
            # Clear it first to avoid retaining two decoded asset sets.
            if patch_cache is not None:
                patch_cache.bind(None)
            self._active_scene = None
            self._active_path = None
            gc.collect()
            scene = self._load_checked(path)
            if (scene.frames != self._source_frames[path] or
                    self._dependency_stamps(scene) != self._source_stamps[path]):
                fail("source dependencies changed after validation; reopen project")
            self._active_scene = scene
            self._active_path = path
        return self._active_scene.frame(source_index, patch_cache=patch_cache)

    def manifest(self):
        data = {"version": 1,
                "canvas": {"width": self.width, "height": self.height, "fps": self.fps},
                "shots": [shot.manifest_row() for shot in self.shots]}
        if self.audio is not None:
            data["audio"] = self._audio_name
        return data

    def summary(self):
        return {"valid": True, "size": list(self.size), "fps": self.fps,
                "frames": self.frames, "duration": self.duration, "audio": bool(self.audio),
                "cuts": [shot.timeline_start for shot in self.shots[1:]],
                "shots": [shot.summary() for shot in self.shots]}

    def write_edited(self, target, *, trim=None, order=None):
        """Atomically save a new same-directory manifest. Never overwrite.

        trim is (shot_id, start, end) in *source* frames, not global frames.
        order is a permutation of all existing shot IDs. This does not modify
        sources or this Project object; reopen the saved manifest to work on it.
        """
        data = self.manifest()
        by_id = {row["id"]: row for row in data["shots"]}
        if trim is not None:
            ident, start, end = trim
            if ident not in by_id:
                fail(f"unknown shot: {ident}")
            by_id[ident].update(start=start, end=end)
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
    return {"output": str(target.resolve()), "frame": index, "shot_id": shot.id, "source_frame": source_index}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "preview", "save", "trim", "reorder"):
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
                order=args.order if args.command == "reorder" else None)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        print(f"animei timeline: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
