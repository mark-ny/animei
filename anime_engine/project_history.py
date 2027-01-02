"""Immutable, local timeline checkpoints. Never overwrite manifests or copy assets."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from contextlib import contextmanager

from .core import fail
from .timeline import Project, read_manifest, _stamp

MAX_RECORD_BYTES = 2 * 1024 * 1024
MAX_DEPENDENCIES = 4096
MAX_HASH_BYTES = 256 * 1024 * 1024
# Scene files keep their core limit; optional validated project master WAVs
# may be larger. The strict Project validator controls which files are read.
MAX_DEPENDENCY_BYTES = 64 * 1024 * 1024
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def _relative(name):
    if (not isinstance(name, str) or not name or len(name) > 4096 or
            "\\" in name or ":" in name or
            any(ord(ch) < 32 or ord(ch) == 127 for ch in name) or
            any(part in ("", ".", "..") for part in name.split("/"))):
        fail("checkpoint requires normalized local relative paths")
    return name


def _canonical(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def _digest(data):
    return hashlib.sha256(_canonical(data)).hexdigest()


def _direct_json(path, *, root=None, existing=True):
    path = Path(path).absolute()
    parent = path.parent.resolve(strict=True)
    if (root is not None and parent != root or path.suffix.lower() != ".json" or
            path.is_symlink() or path.name in (".", "..")):
        fail("choose a JSON file beside the project manifest, not a symlink")
    path = parent / path.name
    if existing and not path.is_file():
        fail("expected an existing local JSON file")
    if not existing and path.exists():
        fail("output exists; choose a new JSON file")
    return path


def _publish(data, path):
    payload = _canonical(data)
    if len(payload) > MAX_RECORD_BYTES:
        fail("checkpoint record exceeds 2 MiB")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".history-", suffix=".json",
                                     delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            os.link(temporary, path)  # atomic publication; existing targets never replaced
        finally:
            temporary.unlink(missing_ok=True)


def _fingerprint(project):
    """Only hash files discovered by a successfully validated Project.

    Never follow a path from untrusted checkpoint metadata. Check the file
    identity against the timeline's validation stamps before opening and after
    streaming, and verify the file is still inside the project directory.
    """
    paths = {}
    for source in project._source_stamps.values():
        for path, stamp in source.items():
            if path in paths and paths[path] != stamp:
                fail("scene dependency changed during validation; retry")
            paths[path] = stamp
    for path, stamp in project.audio_dependency_stamps().items():
        if path in paths and paths[path] != stamp:
            fail("audio dependency changed during validation; retry")
        paths[path] = stamp
    if len(paths) > MAX_DEPENDENCIES:
        fail("checkpoint dependency count exceeds limit")
    result = {}
    total = 0
    for path, expected in sorted(paths.items()):
        if (not path.is_relative_to(project.root) or path.resolve(strict=True) != path or
                not path.is_file() or expected[2] > MAX_DEPENDENCY_BYTES):
            fail("checkpoint dependency outside project or size limit")
        name = _relative(path.relative_to(project.root).as_posix())
        total += expected[2]
        if total > MAX_HASH_BYTES:
            fail("checkpoint hashing budget exceeds 256 MiB")
        digest = hashlib.sha256()
        # O_NOFOLLOW prevents replacing the final component with a symlink;
        # fstat also refuses an unrelated replacement, including a parent swap.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            stat = os.fstat(stream.fileno())
            if (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns) != expected:
                fail("scene dependency changed during checkpoint; retry")
            remaining = expected[2]
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    fail("scene dependency shrank during checkpoint; retry")
                digest.update(chunk)
                remaining -= len(chunk)
            if stream.read(1):
                fail("scene dependency grew during checkpoint; retry")
            stat = os.fstat(stream.fileno())
            if (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns) != expected:
                fail("scene dependency changed during checkpoint; retry")
        if _stamp(path) != expected or path.resolve(strict=True) != path:
            fail("scene dependency changed during checkpoint; retry")
        result[name] = {"sha256": digest.hexdigest(), "bytes": expected[2]}
    return result


def _unique_object(items):
    data = {}
    for key, value in items:
        if key in data:
            fail(f"duplicate checkpoint key: {key}")
        data[key] = value
    return data


def _read_record(path):
    path = _direct_json(path)
    with path.open("rb") as stream:
        payload = stream.read(MAX_RECORD_BYTES + 1)
    if len(payload) > MAX_RECORD_BYTES:
        fail("checkpoint record exceeds 2 MiB")
    try:
        record = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                            parse_constant=lambda value: fail(f"invalid scalar: {value}"))
        if not isinstance(record, dict) or set(record) != {"format", "manifest", "dependencies", "sha256"}:
            fail("invalid checkpoint record fields")
        if record["format"] != "animei-project-checkpoint-1":
            fail("unsupported checkpoint format")
        if (not isinstance(record["sha256"], str) or not _HASH.fullmatch(record["sha256"]) or
                _digest({k: v for k, v in record.items() if k != "sha256"}) != record["sha256"]):
            fail("checkpoint checksum mismatch")
        manifest, dependencies = record["manifest"], record["dependencies"]
        if (not isinstance(manifest, dict) or not isinstance(manifest.get("shots"), list) or
                not 1 <= len(manifest["shots"]) <= 100 or not isinstance(manifest.get("canvas"), dict) or
                not isinstance(dependencies, dict) or not 1 <= len(dependencies) <= MAX_DEPENDENCIES):
            fail("invalid checkpoint manifest or dependencies")
        fps = manifest["canvas"].get("fps")
        if type(fps) is not int or not 1 <= fps <= 60:
            fail("invalid checkpoint FPS")
        seen = set()
        previous = None
        for shot in manifest["shots"]:
            if (not isinstance(shot, dict) or not isinstance(shot.get("id"), str) or
                    shot["id"] in seen or type(shot.get("start")) is not int or
                    type(shot.get("end")) is not int or not 0 <= shot["start"] < shot["end"] or
                    type(shot.get("dissolve", 0)) is not int or not 0 <= shot.get("dissolve", 0) <= min(120, 2 * fps)):
                fail("invalid checkpoint shot")
            overlap = shot.get("dissolve", 0)
            mode = shot.get("dissolve_alpha", "straight")
            if (not isinstance(mode, str) or mode not in ("straight", "premultiplied") or
                    "dissolve_alpha" in shot and not overlap):
                fail("invalid checkpoint dissolve alpha mode")
            if (previous is None and overlap or overlap >= shot["end"] - shot["start"] or
                    previous is not None and previous.get("dissolve", 0) + overlap >= previous["end"] - previous["start"]):
                fail("invalid checkpoint dissolve overlap")
            _relative(shot["scene"])
            seen.add(shot["id"])
            previous = shot
        if "audio_clips" in manifest:
            if "audio" in manifest:
                fail("checkpoint audio and audio_clips are mutually exclusive")
            from .audio_mixer import normalize_rows
            frame_count = sum(row["end"] - row["start"] - row.get("dissolve", 0)
                              for row in manifest["shots"])
            for clip in normalize_rows(manifest["audio_clips"], fps, frame_count):
                _relative(clip["file"])
        total = 0
        for name, item in dependencies.items():
            _relative(name)
            if (not isinstance(item, dict) or set(item) != {"sha256", "bytes"} or
                    not isinstance(item["sha256"], str) or not _HASH.fullmatch(item["sha256"]) or
                    type(item["bytes"]) is not int or not 0 <= item["bytes"] <= MAX_DEPENDENCY_BYTES):
                fail("invalid checkpoint dependency")
            total += item["bytes"]
        if total > MAX_HASH_BYTES:
            fail("checkpoint hashing budget exceeds 256 MiB")
    except RecursionError as exc:
        raise ValueError("checkpoint JSON is nested too deeply") from exc
    return path, record


def snapshot(project_path, target):
    project_path = _direct_json(project_path)
    target = _direct_json(target, root=project_path.parent, existing=False)
    stamp = _stamp(project_path)
    project = Project(project_path)
    # Preserve the actual manifest, including newer validated optional fields;
    # normalize only shot defaults to explicit source ranges.
    manifest = read_manifest(project_path)
    manifest["shots"] = [shot.manifest_row() for shot in project.shots]
    record = {"format": "animei-project-checkpoint-1", "manifest": manifest,
              "dependencies": _fingerprint(project)}
    if _stamp(project_path) != stamp:
        fail("project manifest changed during checkpoint; retry")
    record["sha256"] = _digest(record)
    _publish(record, target)
    return {"output": str(target), "sha256": record["sha256"],
            "shots": len(project.shots), "dependencies": len(record["dependencies"]),
            "frames": project.frames}


def inspect(path):
    _, record = _read_record(path)
    return record


def compare(before, after):
    _, left = _read_record(before)
    _, right = _read_record(after)
    lm, rm = left["manifest"], right["manifest"]
    ls = {row["id"]: row for row in lm["shots"]}
    rs = {row["id"]: row for row in rm["shots"]}
    shared = [i for i in ls if i in rs]
    ld, rd = left["dependencies"], right["dependencies"]
    fields = sorted((set(lm) | set(rm)) - {"shots"})
    return {"same_revision": left["sha256"] == right["sha256"],
            "before_frames": sum(s["end"] - s["start"] - s.get("dissolve", 0) for s in ls.values()),
            "after_frames": sum(s["end"] - s["start"] - s.get("dissolve", 0) for s in rs.values()),
            "before_order": list(ls), "after_order": list(rs),
            "added_shots": [i for i in rs if i not in ls],
            "removed_shots": [i for i in ls if i not in rs],
            "changed_shots": [{"id": i, "before": ls[i], "after": rs[i]} for i in shared if ls[i] != rs[i]],
            "changed_project_fields": [key for key in fields if lm.get(key) != rm.get(key)],
            "added_dependencies": sorted(set(rd) - set(ld)),
            "removed_dependencies": sorted(set(ld) - set(rd)),
            "changed_dependencies": sorted(k for k in set(ld) & set(rd) if ld[k] != rd[k])}


@contextmanager
def _temporary_manifest(root, manifest):
    with tempfile.NamedTemporaryFile(dir=root, prefix=".recovery-", suffix=".json",
                                     delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(_canonical(manifest))
            stream.flush()
            yield temporary
        finally:
            temporary.unlink(missing_ok=True)


def restore(path, target):
    path, record = _read_record(path)
    target = _direct_json(target, root=path.parent, existing=False)
    with _temporary_manifest(path.parent, record["manifest"]) as temporary:
        project = Project(temporary)  # ordinary strict scene & timeline validator
        actual = _fingerprint(project)
        expected = record["dependencies"]
        if actual != expected:
            names = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
            fail("checkpoint source revisions differ; restore the original scene/assets first: " + ", ".join(names[:8]))
        os.link(temporary, target)  # only a new manifest, never any source file
    return {"output": str(target), "sha256": record["sha256"], **project.summary()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    snap = commands.add_parser("snapshot")
    snap.add_argument("project")
    snap.add_argument("--out", required=True)
    read = commands.add_parser("inspect")
    read.add_argument("checkpoint")
    diff = commands.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    recover = commands.add_parser("restore")
    recover.add_argument("checkpoint")
    recover.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            result = snapshot(args.project, args.out)
        elif args.command == "inspect":
            result = inspect(args.checkpoint)
        elif args.command == "compare":
            result = compare(args.before, args.after)
        else:
            result = restore(args.checkpoint, args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        print(f"animei history: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
