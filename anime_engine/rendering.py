"""Optional bounded raster caching, profiling and stall-safe local MP4 export."""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from hashlib import sha256
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import weakref

from PIL import Image
from .core import fail, integer
from .raster_bytes import raster_chunks, update_rgba_digest


SOURCE_PROTECT_ACCESSES = 128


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
        self.source_window_hits = self.source_window_conversions = 0
        self.source_pixels_converted = self.source_pixels_avoided = 0
        self.scene = None
        policy = os.environ.get("ANIMEI_CACHE_SCAN_RESISTANT", "0")
        if policy not in ("0", "1"):
            fail("ANIMEI_CACHE_SCAN_RESISTANT must be 0 or 1")
        self.scan_resistant = policy == "1"
        opaque_mode = os.environ.get("ANIMEI_OPAQUE_AFFINE_RGB", "0")
        if opaque_mode not in ("0", "1"):
            fail("ANIMEI_OPAQUE_AFFINE_RGB must be 0 or 1")
        self.opaque_affine_rgb = opaque_mode == "1"
        self.opaque_affine_rgb_transforms = self.opaque_affine_rgb_hits = 0
        self.source_clock = 0
        # One timestamp per resident source; no growing history or extra pixel pool.
        self.source_touches = {}
        self.source_pressure_bypasses = self.patch_pressure_bypasses = 0

    def bind(self, scene):
        if self.scene is not scene:
            self.entries.clear()
            self.recent_patches.clear()
            self.opaque_sources.clear()
            self.source_touches.clear()
            self.source_clock = 0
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
            return False
        if self.scan_resistant and self.scene is not None:
            # Don't evict any resident buffers unless the entire admission can
            # fit. Protect hot source conversions across cyclic layer scans;
            # stale sources and ordinary patches are still reclaimable.
            old = self.entries.get(key)
            trial_bytes = self.bytes - (old[1] if old else 0)
            trial_count = len(self.entries) - bool(old)
            victims = []
            for candidate, (_, victim_bytes) in self.entries.items():
                if trial_bytes + size <= self.budget and trial_count < 128:
                    break
                if candidate == key:
                    continue
                touched = self.source_touches.get(candidate)
                if touched is not None and self.source_clock - touched < SOURCE_PROTECT_ACCESSES:
                    continue
                victims.append(candidate)
                trial_bytes -= victim_bytes
                trial_count -= 1
            if trial_bytes + size > self.budget or trial_count >= 128:
                if key[0] == "source":
                    self.source_pressure_bypasses += 1
                else:
                    self.patch_pressure_bypasses += 1
                return False
            if old:
                self.bytes -= self.entries.pop(key)[1]
            for victim in victims:
                self.bytes -= self.entries.pop(victim)[1]
                self.source_touches.pop(victim, None)
                self.evictions += 1
        else:
            if key in self.entries:
                self.bytes -= self.entries.pop(key)[1]
            while self.entries and (self.bytes + size > self.budget or len(self.entries) >= 128):
                self.bytes -= self.entries.popitem(last=False)[1][1]
                self.evictions += 1
        self.entries[key] = (value, size)
        self.bytes += size
        self.peak_bytes = max(self.bytes, self.peak_bytes)
        return True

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
            if self._put(("patch", key), (image, dest), image):
                self.patch_admissions += 1
            return
        self._put(("patch", key), (image, dest), image)

    def _opaque(self, source):
        """Memoize exact all-opaque status for immutable scene sources only."""
        key = id(source)
        found = self.opaque_sources.get(key)
        if found is not None and found[0]() is source:
            self.opaque_sources.move_to_end(key)
            return found[1]
        # Scan the actual alpha band; RGB extrema do not establish opacity.
        opaque = source.mode == "RGBA" and source.getchannel("A").getextrema() == (255, 255)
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

    @staticmethod
    def _interior_affine(source_size, size, affine):
        """Conservatively guarantee the inverse map samples inside the image.

        For an affine map the extrema over destination pixel centers occur
        at four corners. Restrict coefficients and insist on an interior
        quarter-pixel margin, far larger than rounding error on the allowed
        canvas. Near-boundary, nonfinite, ill-scaled and outside samples
        deliberately retain Pillow's established premultiplied RGBA path.
        Pillow bicubic extends edge pixels, so a fully opaque source yields
        opaque samples throughout this interior map.
        """
        w,h = size
        sw,sh = source_size
        if not 1 <= w <= 3840 or not 1 <= h <= 3840:
            return False
        a,c,e,b,d,f = affine
        if (not all(math.isfinite(v) for v in affine) or
                max(abs(a),abs(b),abs(c),abs(d)) > 32 or
                max(abs(e),abs(f)) > 8192):
            return False
        for x in (.5,w-.5):
            for y in (.5,h-.5):
                sx,sy = a*x+c*y+e,b*x+d*y+f
                if not .25 <= sx <= sw-.25 or not .25 <= sy <= sh-.25:
                    return False
        return True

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
        # RGB bicubic uses Pillow's same channel interpolation as RGBa.
        # For a fully opaque source and guaranteed in-bounds pixel centers,
        # the fourth channel is constant 255 throughout the transform;
        # expanding the RGB result back to RGBA is exact. Do not use this
        # for external mutable buffers, opacity masks, or outside fill.
        rgb_fast = (crop is None and self.opaque_affine_rgb and
                    id(source) in getattr(self.scene, "bboxes", {}) and
                    source.mode == "RGBA" and
                    self._interior_affine(source.size,size,affine) and
                    self._opaque(source))
        # Window only a retained immutable source in the currently bound
        # opt-in Scene. The Scene owns the alpha bbox and source identity;
        # direct cache callers and legacy/default scenes do not crop.
        box = None
        if not rgb_fast and getattr(self.scene,"_affine_window",False):
            from .affine import source_window
            box = source_window(source,self.scene.bboxes.get(id(source)))
        key = (("source",id(source),"opaque-rgb") if rgb_fast else
               ("source",id(source)) if box is None else ("source",id(source),box))
        managed = self.scan_resistant and self.scene is not None and id(source) in getattr(self.scene, "bboxes", {})
        if managed:
            self.source_clock += 1
        premul = self._get(key)
        if premul is None:
            self.source_misses += 1
            sampled=source.crop(box) if box is not None else source
            pixels=sampled.width*sampled.height
            self.source_pixels_converted+=pixels
            self.source_pixels_avoided+=source.width*source.height-pixels
            if box is not None:self.source_window_conversions+=1
            premul = sampled.convert("RGB" if rgb_fast else "RGBa")
            self._put(key, premul, premul)
        else:
            self.source_hits += 1
            if box is not None:self.source_window_hits+=1
            if rgb_fast:self.opaque_affine_rgb_hits+=1
        if managed and key in self.entries:
            self.source_touches[key] = self.source_clock
        if crop is not None:
            # Keep the exact premultiply/unpremultiply rounding for
            # translucent artwork; never crop straight RGBA in this case.
            return premul.crop(crop).convert("RGBA")
        if rgb_fast:self.opaque_affine_rgb_transforms+=1
        return premul.transform(size, Image.Transform.AFFINE, affine,
                                Image.Resampling.BICUBIC).convert("RGBA")

    def stats(self):
        return dict(budget_bytes=self.budget, peak_cached_bytes=self.peak_bytes,
                    entries=len(self.entries), evictions=self.evictions,
                    patch_hits=self.patch_hits, patch_misses=self.patch_misses,
                    source_hits=self.source_hits, source_misses=self.source_misses,
                    source_window_hits=self.source_window_hits,
                    source_window_conversions=self.source_window_conversions,
                    source_pixels_converted=self.source_pixels_converted,
                    source_pixels_avoided=self.source_pixels_avoided,
                    patch_bypasses=self.patch_bypasses,
                    patch_admissions=self.patch_admissions,
                    patch_oversize=self.patch_oversize,
                    recent_patch_keys=len(self.recent_patches),
                    integer_crops=self.integer_crops, opaque_crops=self.opaque_crops,
                    opacity_checks=self.opacity_checks, opacity_keys=len(self.opaque_sources),
                    scan_resistant=self.scan_resistant,
                    opaque_affine_rgb=self.opaque_affine_rgb,
                    opaque_affine_rgb_transforms=self.opaque_affine_rgb_transforms,
                    opaque_affine_rgb_hits=self.opaque_affine_rgb_hits,
                    source_pressure_bypasses=self.source_pressure_bypasses,
                    patch_pressure_bypasses=self.patch_pressure_bypasses,
                    source_protection_keys=len(self.source_touches))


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
    from .frame_reuse import make_frame_reuse
    reuse = make_frame_reuse(scene, cache)
    indices = range(start, scene.frames, step)[:max_frames]
    digest = sha256()
    total = 0.
    slowest = 0.
    for index in indices:
        begin = time.monotonic()
        im = reuse.frame(index) if reuse is not None else scene.frame(index, patch_cache=cache)
        elapsed = time.monotonic() - begin
        total += elapsed
        slowest = max(slowest, elapsed)
        update_rgba_digest(digest, im)
    result = dict(sampled_frames=len(indices), first_frame=indices[0],
                last_frame=indices[-1], frame_step=step, size=list(scene.size),
                rgba_sha256=digest.hexdigest(), render_seconds=round(total, 4),
                frames_per_second=round(len(indices) / max(total, 1e-9), 3),
                worst_frame_ms=round(slowest * 1000, 3),
                process_peak_rss_mib=peak_rss_mib(),
                cache=cache.stats() if cache else None)
    if reuse is not None: result["frame_reuse"] = reuse.stats()
    return result


def probe(path, *, mp4_only=False):
    # The public probe helper is also used for local input recordings. For
    # verification of a rendered file, select the ISO-BMFF demuxer explicitly
    # and disable input protocols other than local files.
    options = ["-protocol_whitelist", "file", "-f", "mov"] if mp4_only else []
    result = subprocess.run(["ffprobe", "-v", "error", *options, "-show_streams",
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


def _write_rgb_frame(stream, frame):
    # Submit one whole frame as a single deadline-bound job, but avoid
    # retaining a whole RGB conversion and packed pixel buffer at once.
    for chunk in raster_chunks(frame, "RGB"):
        _write_all(stream, chunk)


def _encode(args, scene, cache, stall_timeout=120):
    """One raw frame in flight; kill stalled FFmpeg to release blocked writes."""
    from .frame_reuse import make_frame_reuse
    reuse = make_frame_reuse(scene, cache)
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args, stdin=subprocess.PIPE, stderr=errors,
                              bufsize=0) as proc:
            pool = ThreadPoolExecutor(max_workers=1)
            try:
                for n in range(scene.frames):
                    frame = reuse.frame(n) if reuse is not None else scene.frame(n, patch_cache=cache)
                    job = pool.submit(_write_rgb_frame, proc.stdin, frame)
                    del frame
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
    return reuse.stats() if reuse is not None else None


AUDIO_RATE = 48_000


def audio_samples(scene):
    """Nearest audio sample to the authoritative integer video-frame duration."""
    return round(Fraction(scene.frames * AUDIO_RATE, scene.fps))


def _stream_times(stream):
    """Use integer timestamp metadata rather than rounded decimal seconds."""
    try:
        base = Fraction(stream["time_base"])
        start = int(stream["start_pts"]) * base
        duration = int(stream["duration_ts"]) * base
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("missing or invalid encoded stream timing") from exc
    if base <= 0 or duration <= 0:
        fail("invalid encoded stream timebase/duration")
    return start, duration


def _verify_timing(video, audio, scene):
    expected = Fraction(scene.frames, scene.fps)
    start, duration = _stream_times(video)
    # MP4's movie edit list can round by one audio sample; a whole video
    # frame difference is never acceptable. Native video track timestamps
    # should ordinarily equal the exact rational duration.
    tolerance = Fraction(1, AUDIO_RATE)
    if abs(start) > tolerance or abs(duration - expected) > tolerance:
        fail("encoded video start/duration mismatch")
    if not audio:
        return
    track = audio[0]
    if track.get("codec_name") != "aac" or track.get("sample_rate") != str(AUDIO_RATE):
        fail("encoded audio codec/sample rate mismatch")
    start, duration = _stream_times(track)
    if abs(start) > tolerance:
        fail("encoded audio does not start at scene time zero")
    if abs(duration - Fraction(audio_samples(scene), AUDIO_RATE)) > tolerance:
        fail("encoded audio duration does not match scene frame count")


def _verify_decoded_audio(path, scene):
    # framecrc is a bounded, per-decoded-frame text report, not a PCM buffer.
    # 300 seconds of AAC at 48 kHz produces about 14,063 lines. Keeping a
    # small text report avoids capturing tens of MiB of decoded PCM.
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-nostdin",
         "-protocol_whitelist", "file", "-f", "mov", "-i", str(path),
         "-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "framecrc", "-"],
        check=True, capture_output=True, text=True, timeout=180)
    cursor = 0
    timebase_ok = False
    for line in result.stdout.splitlines():
        if line.startswith("#tb 0: "):
            timebase_ok = Fraction(line.split(":", 1)[1].strip()) == Fraction(1, AUDIO_RATE)
        if not line or line.startswith("#"):
            continue
        fields = line.split(",")
        if len(fields) < 6:
            fail("invalid decoded audio frame report")
        stream, dts, pts, samples = map(int, fields[:4])
        if stream != 0 or pts != cursor or dts != cursor or not 0 < samples <= 1024:
            fail("decoded audio timeline has a gap, overlap or invalid packet")
        cursor += samples
    expected = audio_samples(scene)
    # AAC-LC's last decoded packet may contain up to 1023 trailing pad
    # samples; MP4 timing/edit metadata controls their presentation.
    # The effective track duration must still pass _verify_timing above.
    if not timebase_ok or not expected <= cursor <= expected + 1023:
        fail("decoded audio sample count mismatch")
    return cursor


def _verify_mp4(path, scene):
    """Check stream metadata and decode video/audio independently."""
    info = probe(path, mp4_only=True)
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
    _verify_timing(v, audio, scene)
    # Decode every video frame and retain its native PTS. A wrapped frame
    # encoder passes small frame-reference packets to framecrc without
    # serializing full HD pixel buffers or re-encoding H.264. The CRC of
    # the wrapper is not a pixel checksum and is intentionally ignored.
    native_base = Fraction(v["time_base"])
    args = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-copyts",
            "-protocol_whitelist", "file", "-f", "mov", "-i", str(path),
            "-map", "0:v:0", "-vsync", "0", "-enc_time_base", str(native_base),
            "-c:v", "wrapped_avframe", "-f", "framecrc", "-"]
    result = subprocess.run(args, check=True, capture_output=True, text=True, timeout=180)
    decoded = 0
    base = None
    for line in result.stdout.splitlines():
        if line.startswith("#tb 0: "):
            base = Fraction(line.split(":", 1)[1].strip())
            if base != native_base:
                fail("decoded video timebase mismatch")
        if not line or line.startswith("#"):
            continue
        fields = line.split(",")
        if len(fields) < 6 or base is None:
            fail("invalid decoded video frame report")
        stream, dts, pts, duration = map(int, fields[:4])
        if (stream != 0 or dts != pts or base * pts != Fraction(decoded, scene.fps) or
                duration < 0 or duration > 0 and base * duration != Fraction(1, scene.fps)):
            fail("decoded video timeline has a gap, overlap or non-frame-aligned timestamp")
        decoded += 1
    if base is None or decoded != scene.frames:
        fail("decoded frame count mismatch")
    audio_count = _verify_decoded_audio(path, scene) if scene.audio else None
    return scene.frames, audio_count


def verify_mp4(path, scene):
    """Validate streams, timing, and full decode; return video frame count."""
    return _verify_mp4(path, scene)[0]


def render(scene, path, cache_mib=0):
    target = Path(path)
    if target.is_symlink():fail("render output cannot be a symbolic link")
    path = target.resolve()
    if path.suffix.lower() != ".mp4":
        fail("render output must be MP4")
    if scene.width % 2 or scene.height % 2:
        fail("H.264 output needs even width and height")
    # Ordinary direct projects and range previews share the same metadata
    # guards. Prepared-frame exports retain their independent receipt guards.
    from .timeline import Project
    from .preview import PreviewRange
    project = (scene if type(scene) is Project else scene.source_project
               if type(scene) is PreviewRange else None)
    if project is not None:
        project._guard_render_sources()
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
        recording = scene.audio
        audio_path = recording
        clips = getattr(scene, "audio_clips", ())
        # Preview views expose an absolute source timeline sample window.
        # Ordinary Scene and Project exports have no window and keep their
        # original renderer/filter path unchanged.
        window = getattr(scene, "_preview_audio_window", None)
        if clips:
            from .audio_mixer import write_mix
            if window is None:
                audio_path = write_mix(scene, Path(folder) / "mix.wav")
            else:
                audio_path = write_mix(scene.source_project, Path(folder) / "mix.wav",
                                       start_sample=window[0], end_sample=window[1])
        if recording:
            # Project masters are validated as PCM WAV; force that demuxer
            # and file-only access so a disguised playlist is never opened.
            if getattr(scene, "audio_input_format", None) == "wav":
                args += ["-xerror", "-protocol_whitelist", "file", "-f", "wav"]
            args += ["-i", str(audio_path)]
        args += ["-map", "0:v:0"]
        if scene.audio:
            # The recording is a contiguous local sample stream positioned
            # at scene time zero. Normalize sample rate and timestamps,
            # then fit to the frame-authoritative sample count (pad with
            # silence or trim a longer recording, never stretch speech).
            samples = audio_samples(scene)
            audio_filter = f"aresample={AUDIO_RATE},asetpts=N/SR/TB,"
            if window is not None and not clips:
                # Master is resampled from original project time zero first;
                # padding before slicing preserves gaps beyond recording end.
                start_sample, end_sample = window
                audio_filter += (f"apad=whole_len={end_sample},"
                                 f"atrim=start_sample={start_sample}:end_sample={end_sample},"
                                 "asetpts=N/SR/TB,")
            # The absolute source window and relative preview duration can
            # differ by one sample at a fractional frame/sample clock.
            audio_filter += f"apad=whole_len={samples},atrim=end_sample={samples}"
            args += ["-map", "1:a:0", "-af", audio_filter,
                     "-c:a", "aac", "-b:a", "160k"]
        args += ["-t", f"{scene.duration:.9f}", "-c:v", "libx264",
                 "-preset", "fast", "-crf", "18", "-threads", "2",
                 "-pix_fmt", "yuv420p", "-movie_timescale", str(AUDIO_RATE),
                 "-movflags", "+faststart", str(tmp)]
        reuse_stats = _encode(args, scene, cache)
        encoded = time.monotonic()
        decoded, decoded_audio = _verify_mp4(tmp, scene)
        # Recheck a project master identity after encoding and verification.
        # Project.audio fails if the validated source changed; never publish
        # an MP4 after a detectable concurrent edit to the recording.
        if scene.audio != recording:
            fail("audio source changed after validation")
        if project is not None:
            project._guard_render_sources()
        # Atomic publication after full verification; existing target is never replaced.
        os.link(tmp, path)
    result = dict(output=str(path), frames=scene.frames, fps=scene.fps,
                duration=scene.duration, size=list(scene.size), audio=bool(recording),
                audio_sample_rate=AUDIO_RATE if recording else None,
                audio_timeline_samples=audio_samples(scene) if recording else None,
                decoded_audio_samples=decoded_audio,
                seconds=round(time.monotonic() - start, 2), decoded_frames=decoded,
                encode_seconds=round(encoded - start, 3), cache=cache.stats() if cache else None,
                process_peak_rss_mib=peak_rss_mib())
    if reuse_stats is not None: result["frame_reuse"] = reuse_stats
    return result


def _project_shot_report(project):
    """Report canonical source/destination half-open frame ranges."""
    return [
        dict(id=shot.id, source_start=shot.start, source_end=shot.end,
             timeline_start=shot.timeline_start, timeline_end=shot.timeline_end,
             **({"dissolve": shot.dissolve} if shot.dissolve else {}),
             **({"dissolve_alpha": shot.dissolve_alpha} if shot.dissolve_alpha != "straight" else {}))
        for shot in project.shots
    ]


def render_project(manifest, path, cache_mib=0):
    """Validate a project, stream all trimmed shots into one MP4.

    No intermediate per-shot H.264 encoding or concatenation. The timeline
    supplies source frames at the project's frame rate to the same bounded,
    verified, atomic renderer used for a single scene.
    """
    from .timeline import Project

    compact = os.environ.get("ANIMEI_COMPACT_RENDER_ASSETS", "0")
    if compact not in ("0", "1"):
        fail("ANIMEI_COMPACT_RENDER_ASSETS must be 0 or 1")
    project = Project(manifest, _render_compact=True) if compact == "1" else Project(manifest)
    result = render(project, path, cache_mib)
    if compact == "1":
        # Per unique validated scene. These are retained source rasters, not
        # cache/mesh buffers or simultaneous process memory across all shots.
        rows = [dict(scene=str(source.relative_to(project.root)), **storage)
                for source,storage in project._source_storage.items()]
        result["compact_render_assets"] = dict(scenes=rows,
            max_original_scene_rgba_bytes=max(row["original_rgba_bytes"] for row in rows),
            max_retained_scene_rgba_bytes=max(row["retained_rgba_bytes"] for row in rows))
    result["shots"] = _project_shot_report(project)
    if transitions := project.transition_report():
        result["dissolves"] = transitions
    if project.audio_clips:
        result["audio_clips"] = [clip.summary() for clip in project.audio_clips]
    return result


def verify_project_mp4(manifest, path):
    """Recheck the manifest and stream/timing/complete decode of a project MP4.

    This is a structural verification, not authentication of pixel identity.
    Use source-frame comparisons to check edit content at the boundaries.
    """
    from .timeline import Project

    project = Project(manifest)
    local = Path(path).resolve()
    if local.suffix.lower() != ".mp4" or not local.is_file():
        fail("verify-project requires an existing local MP4 file")
    decoded, decoded_audio = _verify_mp4(local, project)
    result = dict(valid=True, frames=project.frames, decoded_frames=decoded,
                fps=project.fps, size=list(project.size),
                duration=project.duration, audio=bool(project.audio),
                audio_sample_rate=AUDIO_RATE if project.audio else None,
                audio_timeline_samples=audio_samples(project) if project.audio else None,
                decoded_audio_samples=decoded_audio,
                shots=_project_shot_report(project))
    if transitions := project.transition_report():
        result["dissolves"] = transitions
    if project.audio_clips:
        result["audio_clips"] = [clip.summary() for clip in project.audio_clips]
    return result
