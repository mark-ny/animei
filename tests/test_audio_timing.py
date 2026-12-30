"""Real local AAC export and timestamp regressions; no licensed media."""
import json
import math
import random
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from anime_engine.core import Scene
from anime_engine.rendering import AUDIO_RATE, audio_samples, probe, render, verify_mp4


def calibration(path, rate, seconds, windows):
    """Original non-musical noise pulses at known sample positions."""
    rng = random.Random(53)
    values = []
    for i in range(round(seconds * rate)):
        t = i / rate
        values.append(rng.randrange(-20000, 20000)
                      if any(a <= t < b for a, b in windows) else 0)
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(struct.pack(f"<{len(values)}h", *values))


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                          "-map", "0:a:0", "-ac", "1", "-f", "s16le", "-"],
                         check=True, capture_output=True, timeout=30).stdout
    return struct.unpack(f"<{len(raw)//2}h", raw)


def rms(samples, start, end):
    window = samples[round(start * AUDIO_RATE):round(end * AUDIO_RATE)]
    return math.sqrt(sum(n * n for n in window) / len(window))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg absent")
class AudioTimingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def scene(self, audio="recording.wav", fps=29, frames=37):
        path = self.root / "scene.json"
        path.write_text(json.dumps({"version": 1,
            "canvas": {"width": 64, "height": 64, "fps": fps,
                       "duration": frames / fps},
            "audio": audio, "layers": [{"id": "empty"}]}))
        return Scene(path)

    def test_short_resampled_recording_retains_pulse_times_and_pads_silence(self):
        calibration(self.root / "recording.wav", 44100, .39,
                    [(.12, .15), (.26, .29)])
        s = self.scene()
        out = self.root / "short.mp4"
        result = render(s, out)
        self.assertEqual(result["decoded_frames"], 37)
        self.assertEqual(result["audio_timeline_samples"], 61241)
        self.assertEqual(result["audio_sample_rate"], AUDIO_RATE)
        pcm = decode(out)
        self.assertEqual(result["decoded_audio_samples"], len(pcm))
        self.assertLessEqual(len(pcm) - audio_samples(s), 1023)
        self.assertGreater(rms(pcm, .125, .145), 3000)
        self.assertGreater(rms(pcm, .265, .285), 3000)
        self.assertLess(rms(pcm, .04, .09), 100)
        self.assertLess(rms(pcm, .45, 1.20), 100)

    def test_long_offset_recording_starts_at_zero_and_trims_without_stretch(self):
        wav = self.root / "long.wav"
        calibration(wav, 32000, 1.2, [(.12, .15), (.52, .55), (.90, .93)])
        # A container timestamp offset is not authored silence. The first
        # actual audio sample should still be placed at scene time zero.
        shifted = self.root / "offset.mka"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav),
                        "-output_ts_offset", "2", "-c:a", "pcm_s16le", str(shifted)],
                       check=True, timeout=30)
        self.assertGreater(float(probe(shifted)["format"]["start_time"]), 1)
        s = self.scene(audio="offset.mka", fps=30, frames=20)
        out = self.root / "trim.mp4"
        result = render(s, out)
        self.assertEqual(result["audio_timeline_samples"], 32000)
        pcm = decode(out)
        self.assertGreater(rms(pcm, .125, .145), 3000)
        self.assertGreater(rms(pcm, .525, .545), 3000)
        self.assertLess(rms(pcm, .25, .40), 100)
        self.assertLessEqual(len(pcm), 33023)
        self.assertLess(len(pcm) / AUDIO_RATE, .90)

    def test_reject_late_or_short_audio_even_when_video_is_valid(self):
        calibration(self.root / "recording.wav", AUDIO_RATE, .39, [(.1, .15)])
        s = self.scene()
        good = self.root / "good.mp4"
        render(s, good)
        # Stream-copy a verified 37-frame video; shift its already-valid
        # 48 kHz AAC track. The old verifier accepted this audio placement.
        late = self.root / "late.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(good),
                        "-itsoffset", "0.25", "-i", str(good),
                        "-map", "0:v:0", "-map", "1:a:0", "-c", "copy",
                        str(late)], check=True, timeout=30)
        with self.assertRaisesRegex(ValueError, "audio does not start"):
            verify_mp4(late, s)
        short = self.root / "short-invalid.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(good),
                        "-i", str(self.root / "recording.wav"), "-map", "0:v:0",
                        "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", str(short)],
                       check=True, timeout=30)
        with self.assertRaisesRegex(ValueError, "audio duration"):
            verify_mp4(short, s)
        # A missing packet range can still leave *identical* duration and
        # start metadata. Only decoded PTS continuity exposes this corruption.
        gap = self.root / "gap.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(good),
                        "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
                        "-af", "aselect='not(between(t,0.20,0.30))'", "-c:a", "aac",
                        "-movie_timescale", str(AUDIO_RATE), "-t",
                        f"{audio_samples(s) / AUDIO_RATE:.9f}", str(gap)],
                       check=True, timeout=30)
        good_audio, gap_audio = (next(x for x in probe(p)["streams"] if x["codec_type"] == "audio")
                                 for p in (good, gap))
        for key in ("start_pts", "duration_ts", "time_base", "sample_rate"):
            self.assertEqual(good_audio[key], gap_audio[key])
        with self.assertRaisesRegex(ValueError, "decoded audio timeline"):
            verify_mp4(gap, s)

    def test_minimum_one_frame_at_60fps(self):
        calibration(self.root / "recording.wav", AUDIO_RATE, .05, [(.002, .012)])
        s = self.scene(fps=60, frames=1)
        result = render(s, self.root / "one-frame.mp4")
        self.assertEqual(result["decoded_frames"], 1)
        self.assertEqual(result["audio_timeline_samples"], 800)
        self.assertGreaterEqual(result["decoded_audio_samples"], 800)
        self.assertLess(result["decoded_audio_samples"], 1824)


if __name__ == "__main__":
    unittest.main()
