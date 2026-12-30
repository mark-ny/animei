"""Optional bounded raster caching, profiling and stall-safe local MP4 export."""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import weakref

from PIL import Image
from .core import fail, integer


class PatchCache:
    """One scene per cache; source images must remain immutable while rendering.

    The budget covers cached pixel buffers, not temporary rendering allocations,
    decoded scene assets, Python metadata or the encoder's own memory.
    """
    def __init__(self, mib):
        integer(mib, "cache MiB", 1, 128)
        self.budget = mib * 1024 * 1024
        self.entries = OrderedDict()
        # A small, key-only history prevents one-off animated transforms from
        # polluting the shared pixel budget. It is scoped to the same scene.
        self.recent_patches = OrderedDict()
        # Alpha-extrema metadata only: bounded weak references, no pixel buffers.
        self.opaque_sources = OrderedDict()
        self.integer_crops = self.opaque_crops = self.opacity_checks = 0
        self.patch_bypasses = self.patch_admissions = self.patch_oversize = 0
        self.bytes = self.peak_bytes = self.evictions = 0
        self.patch_hits = self.patch_misses = 0
        self.source_hits = self.source_misses = 0
        self.scene = None

    def bind(self, scene):
        if self.scene is not scene:
            self.entries.clear()
            self.recent_patches.clear()
            self.opaque_sources.clear()
            self.bytes = 0
            self.scene = scene

    def _get(self, key):
        if key not in self.entries:
            return None
        self.entries.move_to_end(key)
        return self.entries[key][0]

    def _put(self, key, value, image):
        size = image.width * image.height * 4
        if size > self.budget:
            return
        if key in self.entries:
            self.bytes -= self.entries.pop(key)[1]
        while self.entries and (self.bytes + size > self.budget or len(self.entries) >= 128):
            self.bytes -= self.entries.popitem(last=False)[1][1]
            self.evictions += 1
        self.entries[key] = (value, size)
        self.bytes += size
        self.peak_bytes = max(self.bytes, self.peak_bytes)

    def get_patch(self, key):
        value = self._get(("patch", key))
        if value is None:
            self.patch_misses += 1
        else:
            self.patch_hits += 1
        return value

    def put_patch(self, key, image, dest):
        # Admit an exact raster patch only after a repeated observation.
        # A camera pan/zoom usually generates a new key every frame, while
        # holds and static layers benefit after a short warm-up. Oversize
        # patches can never fit and do not need history slots.
        if image.width * image.height * 4 > self.budget:
            self.patch_oversize += 1
            return
        if ("patch", key) not in self.entries:
            if key not in self.recent_patches:
                self.recent_patches[key] = None
                if len(self.recent_patches) > 256:
                    self.recent_patches.popitem(last=False)
                self.patch_bypasses += 1
                return
            self.recent_patches.pop(key)
            self.patch_admissions += 1
        self._put(("patch", key), (image, dest), image)

    def _opaque(self, source):
        """Memoize exact all-opaque status for immutable scene sources only."""
        key = id(source)
        found = self.opaque_sources.get(key)
        if found is not None and found[0]() is source:
            self.opaque_sources.move_to_end(key)
            return found[1]
        opaque = source.mode == "RGBA" and source.getextrema()[3] == (255, 255)
        self.opacity_checks += 1
        self.opaque_sources[key] = (weakref.ref(source), opaque)
        self.opaque_sources.move_to_end(key)
        if len(self.opaque_sources) > 128:
            self.opaque_sources.popitem(last=False)
        return opaque

    @staticmethod
    def _integer_crop(size, affine):
        # Pure integer translation samples exactly at pixel centers, and
        # Pillow's crop uses the same zero-fill outside the source image.
        a, c, e, b, d, f = affine
        if a != 1 or c != 0 or b != 0 or d != 1:
            return None
        # Reject subpixel, nonfinite and extreme coordinates; the general
        # Pillow transform keeps ownership of those edge cases.
        if (not -2**30 <= e <= 2**30 or not -2**30 <= f <= 2**30 or
                e != int(e) or f != int(f)):
            return None
        x, y = int(e), int(f)
        return (x, y, x + size[0], y + size[1])

    def transform(self, source, size, affine):
        # Pillow's RGBA bicubic path transforms premultiplied RGBa, then
        # converts back. Cache that same intermediate, no changed resampler.
        crop = self._integer_crop(size, affine) if source.mode == "RGBA" else None
        if crop is not None:
            self.integer_crops += 1
            if self._opaque(source):
                # All source alpha is 255, so premultiplied and straight
                # colors are identical; preserve exact bytes, avoid a
                # full-image conversion even for oversize backgrounds.
                self.opaque_crops += 1
                return source.crop(crop)
        key = ("source", id(source))
        premul = self._get(key)
        if premul is None:
            self.source_misses += 1
            premul = source.convert("RGBa")
            self._put(key, premul, premul)
        else:
            self.source_hits += 1
        if crop is not None:
            # Keep the exact premultiply/unpremultiply rounding for
            # translucent artwork; never crop straight RGBA in this case.
            return premul.crop(crop).convert("RGBA")
        return premul.transform(size, Image.Transform.AFFINE, affine,
                                Image.Resampling.BICUBIC).convert("RGBA")

    def stats(self):
        return dict(budget_bytes=self.budget, peak_cached_bytes=self.peak_bytes,
                    entries=len(self.entries), evictions=self.evictions,
                    patch_hits=self.patch_hits, patch_misses=self.patch_misses,
                    source_hits=self.source_hits, source_misses=self.source_misses,
                    patch_bypasses=self.patch_bypasses,
                    patch_admissions=self.patch_admissions,
                    patch_oversize=self.patch_oversize,
                    recent_patch_keys=len(self.recent_patches),
                    integer_crops=self.integer_crops, opaque_crops=self.opaque_crops,
                    opacity_checks=self.opacity_checks, opacity_keys=len(self.opaque_sources))


def make_cache(mib):
    integer(mib, "cache MiB", 0, 128)
    return PatchCache(mib) if mib else None


def peak_rss_mib():
    """Process peak RSS only; not encoder children or aggregate system RAM."""
    try:
        import resource
        import sys
        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(raw / (1024 * 1024 if sys.platform == "darwin" else 1024), 3)
    except (ImportError, AttributeError):
        return None


def profile(scene, cache_mib=0, start=0, step=1, max_frames=120):
    """Hash and time sampled RGBA frames without writing a video."""
    integer(start, "start", 0, scene.frames - 1)
    integer(step, "step", 1, 18_000)
    integer(max_frames, "max frames", 1, 18_000)
    cache = make_cache(cache_mib)
    indices = range(start, scene.frames, step)[:max_frames]
    digest = sha256()
    total = 0.
    slowest = 0.
    for index in indices:
        begin = time.monotonic()
        im = scene.frame(index, patch_cache=cache)
        elapsed = time.monotonic() - begin
        total += elapsed
        slowest = max(slowest, elapsed)
        digest.update(im.tobytes())
    return dict(sampled_frames=len(indices), first_frame=indices[0],
                last_frame=indices[-1], frame_step=step, size=list(scene.size),
                rgba_sha256=digest.hexdigest(), render_seconds=round(total, 4),
                frames_per_second=round(len(indices) / max(total, 1e-9), 3),
                worst_frame_ms=round(slowest * 1000, 3),
                process_peak_rss_mib=peak_rss_mib(),
                cache=cache.stats() if cache else None)


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                             "-show_format", "-of", "json", str(path)],
                            check=True, capture_output=True, text=True, timeout=30)
    return json.loads(result.stdout)


def _write_all(stream, data):
    pending = memoryview(data)
    while pending:
        wrote = stream.write(pending)
        if not wrote:
            raise BrokenPipeError("encoder stopped reading frames")
        pending = pending[wrote:]


def _encode(args, scene, cache, stall_timeout=120):
    """One raw frame in flight; kill stalled FFmpeg to release blocked writes."""
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args, stdin=subprocess.PIPE, stderr=errors,
                              bufsize=0) as proc:
            pool = ThreadPoolExecutor(max_workers=1)
            try:
                for n in range(scene.frames):
                    data = scene.frame(n, patch_cache=cache).convert("RGB").tobytes()
                    job = pool.submit(_write_all, proc.stdin, data)
                    try:
                        job.result(timeout=stall_timeout)
                    except TimeoutError as exc:
                        raise ValueError(f"encoder stalled while writing frame {n}") from exc
                proc.stdin.close()
                if proc.wait(timeout=120) != 0:
                    fail("encoder failed")
            except (BrokenPipeError, ValueError, subprocess.SubprocessError) as exc:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                errors.seek(max(0, errors.seek(0, os.SEEK_END) - 2048))
                detail = errors.read(2048).decode("utf-8", "replace").strip()
                raise ValueError(f"{exc}" + (f": {detail}" if detail else "")) from exc
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                pool.shutdown(wait=True)


def verify_mp4(path, scene):
    """Check stream metadata and fully decode every frame, failing on errors."""
    info = probe(path)
    streams = info["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    if len(video) != 1 or len(audio) != bool(scene.audio):
        fail("encoded stream count mismatch")
    v = video[0]
    if (v["codec_name"], v["width"], v["height"], int(v.get("nb_frames", -1))) != (
            "h264", scene.width, scene.height, scene.frames):
        fail("encoded dimensions/codec/frame count mismatch")
    if v.get("avg_frame_rate") not in (f"{scene.fps}/1", str(scene.fps)):
        fail("encoded frame rate mismatch")
    args = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(path),
            "-map", "0:v:0"]
    if scene.audio:
        args += ["-map", "0:a:0"]
    args += ["-vsync", "0", "-progress", "pipe:1", "-nostats", "-f", "null", "-"]
    result = subprocess.run(args, check=True, capture_output=True, text=True, timeout=180)
    progress = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    if progress.get("progress") != "end" or int(progress.get("frame", "-1")) != scene.frames:
        fail("decoded frame count mismatch")
    return scene.frames


def render(scene, path, cache_mib=0):
    target = Path(path)
    if target.is_symlink():fail("render output cannot be a symbolic link")
    path = target.resolve()
    if path.suffix.lower() != ".mp4":
        fail("render output must be MP4")
    if scene.width % 2 or scene.height % 2:
        fail("H.264 output needs even width and height")
    cache = make_cache(cache_mib)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        fail("output already exists; choose another filename")
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".anime-render-") as folder:
        tmp = Path(folder) / "out.mp4"
        args = ["ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo",
                "-pix_fmt", "rgb24", "-s", f"{scene.width}x{scene.height}",
                "-r", str(scene.fps), "-i", "pipe:0"]
        if scene.audio:
            args += ["-i", str(scene.audio)]
        args += ["-map", "0:v:0"]
        if scene.audio:
            args += ["-map", "1:a:0", "-af", "apad", "-c:a", "aac", "-b:a", "160k"]
        args += ["-t", f"{scene.duration:.9f}", "-c:v", "libx264",
                 "-preset", "fast", "-crf", "18", "-threads", "2",
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)]
        _encode(args, scene, cache)
        encoded = time.monotonic()
        decoded = verify_mp4(tmp, scene)
        # Atomic publication after full verification; existing target is never replaced.
        os.link(tmp, path)
    return dict(output=str(path), frames=scene.frames, fps=scene.fps,
                duration=scene.duration, size=list(scene.size), audio=bool(scene.audio),
                seconds=round(time.monotonic() - start, 2), decoded_frames=decoded,
                encode_seconds=round(encoded - start, 3), cache=cache.stats() if cache else None,
                process_peak_rss_mib=peak_rss_mib())
