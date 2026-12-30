"""Bounded local adapter for a user-supplied, trusted Rhubarb executable.

This module does not implement recognition, download executables, or upload
audio. Its validation checks the shape and duration of emitted JSON, not its
phonetic correctness or the binary's identity.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from .core import MouthCues, SHAPES, fail, integer, number

RATE = 16000
MAX_SECONDS = 300
MAX_AUDIO = 64 * 1024 * 1024
MAX_DIALOG = 64 * 1024
MAX_CUES = 2 * 1024 * 1024
# Explicit direct-audio demuxers avoid playlists, concat manifests and
# guessing protocols from arbitrary text input.
FORMATS = {".wav": "wav", ".mp3": "mp3", ".flac": "flac",
           ".ogg": "ogg", ".oga": "ogg", ".opus": "ogg",
           ".m4a": "mov", ".aac": "aac"}
ROUNDING = .011  # Rhubarb outputs centisecond cue times.


def _run(argv, seconds, stage):
    try:
        subprocess.run(argv, check=True, timeout=seconds,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        fail(f"{stage} timed out after {seconds} seconds")
    except subprocess.CalledProcessError as error:
        fail(f"{stage} failed (exit {error.returncode}); check the local input/executable")
    except OSError:
        fail(f"{stage} could not start; check the local executable")


def _dialog(path):
    if path is None:
        return None
    p = Path(path).resolve()
    if not p.is_file() or p.stat().st_size > MAX_DIALOG:
        fail("dialog must be a regular UTF-8 text file of at most 64 KiB")
    try:
        text = p.read_text(encoding="utf-8-sig")
    except UnicodeError:
        fail("dialog must be UTF-8 text")
    if not text.strip() or any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        fail("dialog must be nonempty text without control characters")
    return text


def _pcm_samples(path):
    """Verify the exact normalized audio contract and count real samples."""
    try:
        with wave.open(str(path), "rb") as pcm:
            n = pcm.getnframes()
            if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate(), pcm.getcomptype()) != (1, 2, RATE, "NONE"):
                fail("normalized audio must be mono 16-bit PCM at 16 kHz")
            if not 0 < n <= MAX_SECONDS * RATE:
                fail("voice recording must be longer than zero and at most 300 seconds")
            # Check actual chunks instead of trusting only the WAV header.
            remaining = n
            while remaining:
                count = min(remaining, RATE)
                if len(pcm.readframes(count)) != count * 2:
                    fail("normalized PCM sample data is truncated")
                remaining -= count
            return n
    except (wave.Error, EOFError):
        fail("audio normalization did not produce a valid PCM WAV")


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            fail("recognizer returned duplicate JSON fields")
        out[key] = value
    return out


def _validated_cues(raw_path, samples, recognizer):
    p = Path(raw_path)
    if p.is_symlink() or not p.is_file() or not 0 < p.stat().st_size <= MAX_CUES:
        fail("recognizer must emit a regular JSON cue file of at most 2 MiB")
    try:
        data = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=lambda _: fail("recognizer emitted non-finite JSON"))
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        fail("recognizer returned invalid JSON")
    duration = samples / RATE
    if not isinstance(data, dict) or not isinstance(data.get("metadata"), dict):
        fail("recognizer JSON must include metadata")
    declared = number(data["metadata"].get("duration"), "recognizer duration", 0, MAX_SECONDS+ROUNDING)
    if abs(declared - duration) > ROUNDING:
        fail("recognizer metadata duration does not match actual PCM samples")
    rows = data.get("mouthCues")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100000:
        fail("recognizer must return a nonempty mouthCues array")
    canonical = []
    previous = 0.
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"start", "end", "value"}:
            fail("each recognizer cue needs start, end and value")
        start = number(row["start"], "recognizer cue start", 0, MAX_SECONDS+ROUNDING)
        end = number(row["end"], "recognizer cue end", 0, MAX_SECONDS+ROUNDING)
        shape = row["value"]
        if not isinstance(shape, str) or shape not in SHAPES or end <= start:
            fail("recognizer returned invalid mouth shape or empty interval")
        if abs(start-previous) > 1e-6:
            fail("recognizer cues must cover the recording continuously and without overlap")
        if end > duration + ROUNDING:
            fail("recognizer cue lies outside the PCM recording")
        canonical.append({"start": start, "end": end, "value": shape})
        previous = end
    if abs(previous-duration) > ROUNDING:
        fail("recognizer cues do not reach the recording duration")
    # Preserve timing exactly; strip private input path and unrelated metadata.
    result = {"metadata":{"duration":duration, "sampleRate":RATE, "samples":samples,
                          "source":"local Rhubarb-compatible executable", "recognizer":recognizer},
              "mouthCues":canonical}
    MouthCues(result)
    return result


def lipsync(audio, out, rhubarb, dialog=None, recognizer="pocketSphinx", timeout=300):
    """Convert local direct audio, invoke explicit trusted executable, publish JSON."""
    timeout = integer(timeout, "recognizer timeout", 1, 300)
    if recognizer not in ("pocketSphinx", "phonetic"):
        fail("recognizer must be pocketSphinx or phonetic")
    audio = Path(audio).resolve()
    binary = Path(rhubarb).resolve()
    target = Path(out)
    if target.is_symlink() or target.exists():
        fail("choose a new cue output path (existing files and symlinks refused)")
    out = target.resolve()
    if not audio.is_file() or not 0 < audio.stat().st_size <= MAX_AUDIO:
        fail("audio must be a nonempty local file of at most 64 MiB")
    demuxer = FORMATS.get(audio.suffix.lower())
    if demuxer is None:
        fail("choose direct WAV, MP3, FLAC, Ogg/Opus, M4A or AAC audio (not playlists/URLs)")
    if not binary.is_file() or not os.access(binary,os.X_OK):
        fail("provide the path to an already-installed trusted Rhubarb executable")
    dialogue = _dialog(dialog)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        fail("local FFmpeg is required to normalize audio")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".anime-lipsync-") as folder:
        root = Path(folder)
        wav, raw, ready = root/"voice.wav", root/"raw.json", root/"validated.json"
        # Decode at most slightly beyond the duration limit; the actual
        # sample-count check rejects excess instead of silently truncating.
        _run([ffmpeg,"-nostdin","-v","error","-xerror","-protocol_whitelist","file,pipe",
              "-f",demuxer,"-i",str(audio),"-map","0:a:0","-vn","-sn","-dn",
              "-t",str(MAX_SECONDS+.05),"-ac","1","-ar",str(RATE),"-c:a","pcm_s16le",
              "-f","wav",str(wav)],120,"audio normalization")
        samples = _pcm_samples(wav)
        cmd = [str(binary),"-r",recognizer,"-f","json","-o",str(raw)]
        if dialogue is not None:
            dialogue_file = root/"dialog.txt"
            dialogue_file.write_text(dialogue,encoding="utf-8")
            cmd += ["-d",str(dialogue_file)]
        _run(cmd+[str(wav)],timeout,"local recognizer")
        data = _validated_cues(raw,samples,recognizer)
        ready.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
        # Hard link publication is atomic and never overwrites an existing
        # output even if another process creates it during recognition.
        os.link(ready,out)
        return {"output":str(out),"cues":len(data["mouthCues"]),
                "duration":samples/RATE,"samples":samples,"sample_rate":RATE}
