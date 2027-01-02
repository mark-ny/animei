"""Pack a validated project and its referenced assets; recover into a new folder."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import zipfile
from contextlib import contextmanager

from .core import fail
from .project_history import (MAX_DEPENDENCIES, MAX_HASH_BYTES, MAX_DEPENDENCY_BYTES,
                              MAX_RECORD_BYTES, _relative, _canonical, _digest,
                              _unique_object, _fingerprint, _direct_json, _HASH)
from .timeline import Project, MAX_MANIFEST_BYTES, _stamp

FORMAT = "animei-project-bundle-1"
INDEX = "bundle.json"
PREFIX = "files/"
CHUNK = 1024 * 1024
MAX_CENTRAL_BYTES = 8 * 1024 * 1024
MAX_ARCHIVE_BYTES = MAX_HASH_BYTES + MAX_MANIFEST_BYTES + MAX_RECORD_BYTES + 2 * MAX_CENTRAL_BYTES
MAX_MEMBERS = MAX_DEPENDENCIES + 2  # index, manifest, dependencies


def _path(name):
    _relative(name)
    if len(name.encode("utf-8")) > 1024:
        fail("bundle path exceeds 1024 UTF-8 bytes")
    return name


def _target(path, *, folder=False):
    path = Path(path).absolute()
    parent = path.parent.resolve(strict=True)
    if not parent.is_dir() or path.name in ("", ".", ".."):
        fail("choose a new target in an existing directory")
    path = parent / path.name
    if path.is_symlink() or path.exists():
        fail("output exists; choose a new target")
    if not folder and path.suffix.lower() != ".zip":
        fail("bundle output must be a ZIP filename")
    return path


def _rename_noreplace(source, target):
    # Linux's atomic exclusive rename: ordinary os.rename can silently
    # replace an existing *empty directory*, even following a precheck.
    if not sys.platform.startswith("linux"):
        fail("atomic project-folder restore requires Linux")
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        rename = libc.renameat2
    except AttributeError as exc:
        raise ValueError("atomic no-replace directory rename unavailable") from exc
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(source), -100, os.fsencode(target), 1) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(target))


@contextmanager
def _open_contained(root, name):
    """Open each component relative to a verified directory FD, no symlinks."""
    parts = _path(name).split("/")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for component in parts[:-1]:
            child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        leaf = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(leaf, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                fail("bundle source must be an ordinary file")
            yield stream
    finally:
        os.close(fd)


def _fdstamp(stream):
    s = os.fstat(stream.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def _transfer(source, sink, expected_size):
    digest = hashlib.sha256()
    remaining = expected_size
    while remaining:
        chunk = source.read(min(CHUNK, remaining))
        if not chunk:
            fail("bundle member truncated")
        digest.update(chunk)
        if sink is not None:
            sink.write(chunk)
        remaining -= len(chunk)
    if source.read(1):
        fail("bundle member exceeds its declared byte count")
    return digest.hexdigest()


def _info(name):
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o600) << 16
    return info


def _index(project):
    dependencies = _fingerprint(project)
    name = _path(project.path.name)
    if name in dependencies:
        fail("project manifest must not also be a scene dependency")
    with _open_contained(project.root, name) as stream:
        stamp = _fdstamp(stream)
        if stamp[2] > MAX_MANIFEST_BYTES:
            fail("project manifest exceeds 1 MiB")
        digest = _transfer(stream, None, stamp[2])
        if _fdstamp(stream) != stamp:
            fail("project manifest changed while packaging")
    index = {"format": FORMAT, "manifest": name,
             "files": {**dependencies, name: {"bytes": stamp[2], "sha256": digest}}}
    index["sha256"] = _digest(index)
    return index


def _check_index(payload):
    if len(payload) > MAX_RECORD_BYTES:
        fail("bundle index exceeds 2 MiB")
    try:
        result = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                            parse_constant=lambda v: fail(f"invalid scalar: {v}"))
        if (not isinstance(result, dict) or set(result) != {"format", "manifest", "files", "sha256"} or
                result["format"] != FORMAT or not isinstance(result["sha256"], str) or
                not _HASH.fullmatch(result["sha256"]) or
                _digest({k: v for k, v in result.items() if k != "sha256"}) != result["sha256"]):
            fail("invalid bundle index or checksum")
        manifest = _path(result["manifest"])
        files = result["files"]
        if ("/" in manifest or not manifest.lower().endswith(".json") or not isinstance(files, dict) or
                not 2 <= len(files) <= MAX_DEPENDENCIES + 1 or manifest not in files):
            fail("invalid bundle manifest or file count")
        total = 0
        folded = set()
        for name, item in files.items():
            _path(name)
            # Reject case-insensitive file collisions to keep names portable.
            if name.casefold() in folded:
                fail("bundle has ambiguous case-insensitive paths")
            folded.add(name.casefold())
            if (not isinstance(item, dict) or set(item) != {"sha256", "bytes"} or
                    not isinstance(item["sha256"], str) or not _HASH.fullmatch(item["sha256"]) or
                    type(item["bytes"]) is not int or not 0 <= item["bytes"] <= MAX_DEPENDENCY_BYTES):
                fail("invalid bundle file metadata")
            total += item["bytes"]
        for name in files:
            parent = Path(name).parent
            while parent != Path("."):
                if parent.as_posix().casefold() in folded:
                    fail("bundle file also used as parent directory")
                parent = parent.parent
        if files[manifest]["bytes"] > MAX_MANIFEST_BYTES or total-files[manifest]["bytes"] > MAX_HASH_BYTES:
            fail("bundle content exceeds permitted byte budget")
    except RecursionError as exc:
        raise ValueError("bundle index is nested too deeply") from exc
    return result


def _preflight(stream):
    # Bound the number and total size of central-directory records *before*
    # zipfile opens them. Only this tool's simple, single-disk, non-ZIP64
    # archive format is supported; no appended comments or prefixed data.
    size = os.fstat(stream.fileno()).st_size
    if not 22 <= size <= MAX_ARCHIVE_BYTES:
        fail("bundle archive exceeds size limit or is incomplete")
    stream.seek(-22, os.SEEK_END)
    sig, disk, cd_disk, disk_count, count, cd_size, cd_offset, comment = struct.unpack("<4s4H2LH", stream.read(22))
    if (sig != b"PK\x05\x06" or disk or cd_disk or disk_count != count or comment or
            not 3 <= count <= MAX_MEMBERS or cd_size > MAX_CENTRAL_BYTES or cd_offset + cd_size != size - 22):
        fail("unsupported or oversized bundle ZIP directory")
    stream.seek(0)
    if stream.read(4) != b"PK\x03\x04":
        fail("bundle ZIP must begin with a local file record")
    stream.seek(0)
    return count


def _archive_index(archive, count):
    infos = archive.infolist()
    by_name = {}
    if len(infos) != count:
        fail("bundle ZIP entry count mismatch")
    for info in infos:
        if (info.filename != info.orig_filename or info.filename in by_name or
                info.compress_type != zipfile.ZIP_STORED or info.file_size != info.compress_size or
                info.create_system != 3 or not stat.S_ISREG(info.external_attr >> 16) or
                info.flag_bits & ~0x800 or info.is_dir() or info.extra or info.comment):
            fail("bundle ZIP contains duplicate, compressed or unsupported member")
        by_name[info.filename] = info
    if INDEX not in by_name or by_name[INDEX].file_size > MAX_RECORD_BYTES:
        fail("missing or oversized bundle index")
    with archive.open(by_name[INDEX]) as stream:
        record = _check_index(stream.read(MAX_RECORD_BYTES + 1))
    if set(by_name) != {INDEX} | {PREFIX + name for name in record["files"]}:
        fail("bundle ZIP does not contain exactly its indexed files")
    for name, item in record["files"].items():
        if by_name[PREFIX + name].file_size != item["bytes"]:
            fail("bundle ZIP member size differs from index")
    return record, by_name


def _stage(archive_path, directory):
    """Copy only explicitly indexed regular members into a fresh private stage."""
    with _open_contained(archive_path.parent, archive_path.name) as stream:
        stamp = _fdstamp(stream)
        count = _preflight(stream)
        with zipfile.ZipFile(stream, "r", allowZip64=False) as archive:
            record, members = _archive_index(archive, count)
            for name, item in record["files"].items():
                path = directory / name
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with archive.open(members[PREFIX+name]) as source, path.open("xb") as sink:
                    os.fchmod(sink.fileno(), 0o600)
                    actual = _transfer(source, sink, item["bytes"])
                    if actual != item["sha256"]:
                        fail(f"bundle member checksum mismatch: {name}")
        if _fdstamp(stream) != stamp:
            fail("bundle changed while reading")
    project = Project(directory / record["manifest"])
    # Exact validated dependency closure: extra indexed files cannot be hidden
    # in the bundle, and an omitted/dangling link cannot be restored.
    actual = _fingerprint(project)
    expected = {k: v for k, v in record["files"].items() if k != record["manifest"]}
    if actual != expected:
        fail("bundle content differs from the actual validated project dependency closure")
    return record, project.summary()


def pack(project_path, target):
    project_path = _direct_json(project_path)
    target = _target(target)
    stamp = _stamp(project_path)
    project = Project(project_path)
    index = _index(project)
    payload = _canonical(index)
    _check_index(payload)
    if _stamp(project_path) != stamp:
        fail("project manifest changed while packaging")
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".bundle-", suffix=".zip", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                archive.writestr(_info(INDEX), payload)
                for name, item in sorted(index["files"].items()):
                    with _open_contained(project.root, name) as source:
                        before = _fdstamp(source)
                        if before[2] != item["bytes"]:
                            fail("source changed while packaging")
                        with archive.open(_info(PREFIX+name), "w") as sink:
                            digest = _transfer(source, sink, item["bytes"])
                        if digest != item["sha256"] or _fdstamp(source) != before:
                            fail("source revision changed while packaging")
            stream.flush()
            os.fsync(stream.fileno())
            # Prove the ZIP is independently valid before publishing it.
            with tempfile.TemporaryDirectory(dir=target.parent, prefix=".bundle-stage-") as stage:
                restored_index, summary = _stage(temporary, Path(stage))
                if restored_index != index:
                    fail("bundle index changed during packaging")
            os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    return {"output": str(target), "sha256": index["sha256"], "files": len(index["files"]),
            "archive_bytes": target.stat().st_size, **summary}


def restore(archive_path, target):
    archive_path = Path(archive_path).absolute()
    if archive_path.is_symlink() or not archive_path.is_file() or archive_path.suffix.lower() != ".zip":
        fail("expected an ordinary local project bundle ZIP")
    archive_path = archive_path.parent.resolve(strict=True) / archive_path.name
    target = _target(target, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".bundle-restore-") as staging:
        stage = Path(staging) / "project"
        stage.mkdir(mode=0o700)
        record, summary = _stage(archive_path, stage)
        _rename_noreplace(stage, target)
    return {"output": str(target), "project": str(target / record["manifest"]),
            "sha256": record["sha256"], "files": len(record["files"]), **summary}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack")
    p.add_argument("project")
    p.add_argument("--out", required=True)
    r = commands.add_parser("restore")
    r.add_argument("bundle")
    r.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        result = pack(args.project, args.out) if args.command == "pack" else restore(args.bundle, args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, zipfile.BadZipFile,
            zipfile.LargeZipFile, EOFError, struct.error) as exc:
        print(f"animei bundle: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
