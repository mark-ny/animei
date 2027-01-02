"""Bounded local PCM clip mixer on the project frame/sample clock."""
from __future__ import annotations

from array import array
from contextlib import ExitStack
from dataclasses import dataclass
from fractions import Fraction
import os
from pathlib import Path
import re
import sys
import wave

from .core import fail, integer, number

RATE = 48000
MAX_CLIPS = 8
MAX_CLIP_FILE = 64 * 1024 * 1024
MAX_CLIP_FILES_BYTES = 128 * 1024 * 1024
MAX_AGGREGATE_FRAMES_SECONDS = 600
BLOCK = 4096
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_REQUIRED = {"id", "file", "start", "end", "timeline_start"}
_OPTIONAL = {"gain", "fade_in", "fade_out"}


def sample_at(frame, fps):
    return round(Fraction(frame * RATE, fps))


def _stamp_stat(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _stamp(path):
    return _stamp_stat(path.stat())


def _path(root, name):
    from .timeline import _local_path
    actual = _local_path(root, name, suffix=".wav", limit=MAX_CLIP_FILE,
                         label="project audio clip")
    # Bundle restores require the exact manifest name, not a symlink alias.
    if root / name != actual:
        fail("audio clip must use a canonical file path (no symlink aliases)")
    return actual


def normalize_rows(raw, fps, frames):
    """Validate clip timing and headroom, without opening any clip files."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_CLIPS:
        fail("audio_clips requires 1–8 clips")
    rows, ids, events = [], set(), {}
    total = 0
    for row in raw:
        if not isinstance(row, dict) or not _REQUIRED <= set(row) <= _REQUIRED | _OPTIONAL:
            fail("audio clip requires id, file, start, end, timeline_start; optionally gain and fades")
        ident = row["id"]
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in ids:
            fail("audio clip id must be unique and valid")
        ids.add(ident)
        if not isinstance(row["file"], str) or not row["file"]:
            fail("audio clip file must be a local relative WAV path")
        start = integer(row["start"], "audio clip source start", 0, fps * 700 - 1)
        end = integer(row["end"], "audio clip source end", start + 1, fps * 700)
        duration = end - start
        at = integer(row["timeline_start"], "audio clip timeline start", 0, frames - 1)
        if at + duration > frames:
            fail("audio clip exceeds project length; explicitly trim or move it")
        gain = number(row.get("gain", 1), "audio clip gain", 0, 1)
        fade_in = integer(row.get("fade_in", 0), "audio clip fade_in", 0, min(2 * fps, duration))
        fade_out = integer(row.get("fade_out", 0), "audio clip fade_out", 0, min(2 * fps, duration))
        if fade_in + fade_out > duration:
            fail("audio clip fade durations exceed its trimmed length")
        total += duration
        if total > fps * MAX_AGGREGATE_FRAMES_SECONDS:
            fail("audio clip mixing budget exceeds 600 aggregate seconds")
        left, right = sample_at(at, fps), sample_at(at + duration, fps)
        level = Fraction(str(gain))
        events[left] = events.get(left, Fraction()) + level
        events[right] = events.get(right, Fraction()) - level
        rows.append(dict(id=ident, file=row["file"], start=start, end=end,
                         timeline_start=at, gain=gain, fade_in=fade_in, fade_out=fade_out))
    current = Fraction()
    for pos in sorted(events):
        current += events[pos]
        if current > 1:
            fail("overlapping audio clip gains exceed 1; reduce gains to avoid clipping")
    return rows


@dataclass(frozen=True)
class AudioClip:
    id: str
    file: str
    path: Path
    stamp: tuple
    start: int
    end: int
    timeline_start: int
    gain: float
    fade_in: int
    fade_out: int
    channels: int
    source_start_sample: int
    source_end_sample: int
    timeline_start_sample: int
    timeline_end_sample: int
    fade_in_samples: int
    fade_out_samples: int

    def manifest_row(self):
        return dict(id=self.id, file=self.file, start=self.start, end=self.end,
                    timeline_start=self.timeline_start, gain=self.gain,
                    fade_in=self.fade_in, fade_out=self.fade_out)

    def summary(self):
        return {**self.manifest_row(),
                "timeline_end": self.timeline_start + self.end - self.start,
                "source_start_sample": self.source_start_sample,
                "source_end_sample": self.source_end_sample,
                "timeline_start_sample": self.timeline_start_sample,
                "timeline_end_sample": self.timeline_end_sample,
                "fade_in_samples": self.fade_in_samples,
                "fade_out_samples": self.fade_out_samples}


def _read_wav(path, stamp):
    """Probe only enough PCM to confirm the header and complete data payload."""
    try:
        with path.open("rb") as raw, wave.open(raw, "rb") as wav:
            if _stamp_stat(os.fstat(raw.fileno())) != stamp:
                fail("audio clip changed during validation")
            channels, count = wav.getnchannels(), wav.getnframes()
            if (wav.getcomptype() != "NONE" or channels not in (1, 2) or
                    wav.getsampwidth() != 2 or wav.getframerate() != RATE or count < 1):
                fail("audio clips require nonempty 48 kHz 16-bit mono/stereo PCM WAV")
            wav.setpos(count - 1)
            if len(wav.readframes(1)) != channels * 2:
                fail("audio clip WAV data is truncated")
            return channels, count
    except (wave.Error, EOFError) as exc:
        raise ValueError("audio clip must be valid uncompressed PCM WAV") from exc


def validate_clips(root, raw, fps, frames):
    rows = normalize_rows(raw, fps, frames)
    clips, files = [], {}
    for row in rows:
        path = _path(root, row["file"])
        stamp = _stamp(path)
        if path not in files:
            channels, count = _read_wav(path, stamp)
            if _stamp(path) != stamp:
                fail("audio clip changed during validation")
            files[path] = stamp, channels, count
            if sum(meta[0][2] for meta in files.values()) > MAX_CLIP_FILES_BYTES:
                fail("audio clip files exceed 128 MiB unique source budget")
        before, channels, count = files[path]
        if stamp != before:
            fail("audio clip changed during validation")
        source_start, source_end = (sample_at(row[key], fps) for key in ("start", "end"))
        if source_end > count:
            fail("audio clip source trim exceeds available PCM samples")
        at, end_frame = row["timeline_start"], row["timeline_start"] + row["end"] - row["start"]
        left, right = sample_at(at, fps), sample_at(end_frame, fps)
        clips.append(AudioClip(**row, path=path, stamp=stamp, channels=channels,
                     source_start_sample=source_start, source_end_sample=source_end,
                     timeline_start_sample=left, timeline_end_sample=right,
                     fade_in_samples=sample_at(at + row["fade_in"], fps) - left,
                     fade_out_samples=right - sample_at(end_frame - row["fade_out"], fps)))
    return tuple(clips)


def check_sources(root, clips):
    for clip in clips:
        path = _path(root, clip.file)
        if path != clip.path or _stamp(path) != clip.stamp:
            fail("audio clip changed after validation; reopen project")


def _accumulate(accum, values, position, count, clip, offset, length):
    """Mix one bounded PCM block, preserving the scalar binary64 equation.

    A wholly constant-gain block (the usual interior of a speech/SFX clip)
    does not need to call the per-sample fade function or repeat channel
    indexing. Strided list operations stay bounded by BLOCK. Fade boundary
    blocks use bounded gain lists with the same arithmetic exactly.
    """
    if (offset >= clip.fade_in_samples and
            offset + count <= length - clip.fade_out_samples):
        stop = position + count * 2
        gain = clip.gain
        if clip.channels == 1:
            weighted = [value * gain for value in values]
            accum[position:stop:2] = [
                a + b for a, b in zip(accum[position:stop:2], weighted)
            ]
            accum[position + 1:stop:2] = [
                a + b for a, b in zip(accum[position + 1:stop:2], weighted)
            ]
        else:
            accum[position:stop:2] = [
                a + b * gain for a, b in zip(accum[position:stop:2], values[::2])
            ]
            accum[position + 1:stop:2] = [
                a + b * gain for a, b in zip(accum[position + 1:stop:2], values[1::2])
            ]
        return
    # Compute only the active parts of each envelope. Preserve both the
    # division-before-multiplication order and any previous fade-in weight;
    # never approximate the envelope by interpolation or a recurrent sum.
    gains = [clip.gain] * count
    fade_in_end = min(count, clip.fade_in_samples - offset)
    if fade_in_end > 0:
        denominator = clip.fade_in_samples - 1
        gains[:fade_in_end] = [
            clip.gain * (p / denominator)
            for p in range(offset, offset + fade_in_end)
        ]
    fade_out_start = max(0, length - clip.fade_out_samples - offset)
    if fade_out_start < count:
        denominator = clip.fade_out_samples - 1
        gains[fade_out_start:] = [
            gain * ((length - 1 - p) / denominator)
            for gain, p in zip(gains[fade_out_start:],
                               range(offset + fade_out_start, offset + count))
        ]
    stop = position + count * 2
    if clip.channels == 1:
        weighted = [value * gain for value, gain in zip(values, gains)]
        accum[position:stop:2] = [
            a + b for a, b in zip(accum[position:stop:2], weighted)
        ]
        accum[position + 1:stop:2] = [
            a + b for a, b in zip(accum[position + 1:stop:2], weighted)
        ]
    else:
        accum[position:stop:2] = [
            a + b * gain for a, b, gain in zip(accum[position:stop:2],
                                              values[::2], gains)
        ]
        accum[position + 1:stop:2] = [
            a + b * gain for a, b, gain in zip(accum[position + 1:stop:2],
                                              values[1::2], gains)
        ]


def write_mix(project, target, *, start_sample=0, end_sample=None):
    """Write exact stereo PCM16 timeline with bounded blocks, never whole PCM buffers.

    Each input is local 48k PCM. Clip source and destination frame boundaries
    use nearest-sample rounding independently; a one-sample mismatch at
    non-divisible fps is handled by trimming or zero-padding the clip tail.
    Optional absolute project sample boundaries select a subrange without
    restarting source trims, clip gains or fade envelopes.
    """
    clips = project.audio_clips
    if not clips:
        fail("project has no clip mixer")
    target = Path(target)
    frames = sample_at(project.frames, project.fps)
    start_sample = integer(start_sample, "mix start sample", 0, frames - 1)
    end_sample = integer(frames if end_sample is None else end_sample,
                         "mix end sample", start_sample + 1, frames)
    if target.exists():
        fail("mix output already exists")
    created = False
    try:
        with ExitStack() as stack:
            readers = []
            for clip in clips:
                fd = os.open(clip.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                raw = stack.enter_context(os.fdopen(fd, "rb"))
                if _stamp_stat(os.fstat(raw.fileno())) != clip.stamp:
                    fail("audio clip changed before mixing")
                wav = stack.enter_context(wave.open(raw, "rb"))
                readers.append((clip, raw, wav))
            raw_target = stack.enter_context(target.open("xb"))
            created = True
            out = stack.enter_context(wave.open(raw_target, "wb"))
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(RATE)
            for base in range(start_sample, end_sample, BLOCK):
                stop = min(base + BLOCK, end_sample)
                accum = [0.0] * (2 * (stop - base))
                for clip, raw, wav in readers:
                    start = max(base, clip.timeline_start_sample)
                    end = min(stop, clip.timeline_end_sample)
                    if end <= start or clip.gain == 0:
                        continue
                    offset = start - clip.timeline_start_sample
                    count = min(end - start, clip.source_end_sample - clip.source_start_sample - offset)
                    if count <= 0:
                        continue
                    wav.setpos(clip.source_start_sample + offset)
                    data = wav.readframes(count)
                    if len(data) != count * clip.channels * 2:
                        fail("audio clip shrank during mixing")
                    values = array("h")
                    values.frombytes(data)
                    if sys.byteorder == "big":
                        values.byteswap()
                    position = 2 * (start - base)
                    length = clip.timeline_end_sample - clip.timeline_start_sample
                    _accumulate(accum, values, position, count, clip, offset, length)
                # Conservative gain validation means no intentional clipping;
                # clamp only to account for rounding of signed 16-bit limits.
                result = array("h", (max(-32768, min(32767, round(value))) for value in accum))
                if sys.byteorder == "big":
                    result.byteswap()
                out.writeframesraw(result.tobytes())
            for clip, raw, wav in readers:
                if _stamp_stat(os.fstat(raw.fileno())) != clip.stamp:
                    fail("audio clip changed during mixing")
            check_sources(project.root, clips)
    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise
    return target
