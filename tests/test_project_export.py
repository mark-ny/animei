"""End-to-end native multi-shot rendering, trim mapping and cut continuity."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

from anime_engine.cli import main
from anime_engine.rendering import probe


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "FFmpeg absent")
class ProjectExportTests(unittest.TestCase):
    size = (64, 64)
    fps = 12
    colors = [
        [(45, 35, 130), (30, 80, 180), (44, 135, 220),
         (45, 185, 240), (80, 225, 175), (110, 210, 110)],
        [(170, 35, 40), (210, 60, 40), (225, 110, 35),
         (240, 150, 45), (250, 220, 60)],
    ]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for shot, colors in zip(("a", "b"), self.colors):
            folder = self.root / shot
            folder.mkdir()
            cels = []
            # Same local asset names across distinct scenes; cached output must
            # not accidentally reuse a previous shot's raster.
            for n, color in enumerate(colors):
                asset = f"frame-{n}.png"
                Image.new("RGBA", self.size, color + (255,)).save(folder / asset)
                cels.append({"t": n / self.fps, "asset": asset})
            doc = {"version": 1, "canvas": {"width": self.size[0],
                   "height": self.size[1], "fps": self.fps,
                   "duration": len(colors) / self.fps, "background": "#000000"},
                   "layers": [{"id": "cel", "cels": cels}]}
            (folder / "scene.json").write_text(json.dumps(doc), encoding="utf-8")
        self.manifest = self.root / "project.json"
        self.doc = {"version": 1, "canvas": {"width": self.size[0],
                    "height": self.size[1], "fps": self.fps}, "shots": [
            {"id": "first", "scene": "a/scene.json", "start": 1, "end": 4},
            {"id": "second", "scene": "b/scene.json", "start": 2, "end": 5},
            {"id": "return", "scene": "a/scene.json", "start": 5, "end": 6},
        ]}
        self.write_project()

    def write_project(self):
        self.manifest.write_text(json.dumps(self.doc), encoding="utf-8")

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = main(list(map(str, args)))
        return rc, stdout.getvalue(), stderr.getvalue()

    def decoded(self, video):
        return subprocess.run([
            "ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(video),
            "-map", "0:v:0", "-vsync", "0", "-f", "rawvideo", "-pix_fmt",
            "rgb24", "-"
        ], check=True, capture_output=True, timeout=30).stdout

    def test_trimmed_project_export_all_frames_and_cache_parity(self):
        expected = self.colors[0][1:4] + self.colors[1][2:5] + self.colors[0][5:6]
        expected_shots = [
            {"id": "first", "source_start": 1, "source_end": 4,
             "timeline_start": 0, "timeline_end": 3},
            {"id": "second", "source_start": 2, "source_end": 5,
             "timeline_start": 3, "timeline_end": 6},
            {"id": "return", "source_start": 5, "source_end": 6,
             "timeline_start": 6, "timeline_end": 7},
        ]
        decoded = []
        for cache in (0, 1):
            out = self.root / f"cut-{cache}.mp4"
            rc, body, err = self.cli("render-project", self.manifest,
                                     "--out", out, "--cache-mib", cache)
            self.assertEqual(rc, 0, err)
            result = json.loads(body)
            self.assertEqual(result["shots"], expected_shots)
            self.assertEqual(result["frames"], len(expected))
            self.assertEqual(result["decoded_frames"], len(expected))
            self.assertFalse(result["audio"])
            self.assertEqual(len(probe(out)["streams"]), 1)
            if cache:
                self.assertLessEqual(result["cache"]["peak_cached_bytes"], 1024 ** 2)
            raw = self.decoded(out)
            stride = self.size[0] * self.size[1] * 3
            self.assertEqual(len(raw), stride * len(expected))
            for index, color in enumerate(expected):
                start = index * stride + (32 * self.size[0] + 32) * 3
                got = tuple(raw[start:start+3])
                # H.264 YUV420p is lossy; check decoded frame content against
                # each expected trim frame, not only frame count/metadata.
                self.assertTrue(all(abs(a-b) <= 8 for a, b in zip(got, color)),
                                (index, color, got))
            decoded.append(raw)
            rc, body, err = self.cli("verify-project", self.manifest, out)
            self.assertEqual(rc, 0, err)
            self.assertEqual(json.loads(body)["shots"], expected_shots)
            # Failed overwrite must preserve existing output exactly.
            old = out.read_bytes()
            self.assertNotEqual(self.cli("render-project", self.manifest,
                                         "--out", out)[0], 0)
            self.assertEqual(out.read_bytes(), old)
        self.assertEqual(decoded[0], decoded[1])

    def test_invalid_and_corrupt_outputs_fail_closed(self):
        # A project export cannot silently omit an audio-bearing scene.
        scene = self.root / "b" / "scene.json"
        doc = json.loads(scene.read_text(encoding="utf-8"))
        with wave.open(str(scene.parent / "silent.wav"), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(bytes(1600))
        doc["audio"] = "silent.wav"
        scene.write_text(json.dumps(doc), encoding="utf-8")
        out = self.root / "invalid.mp4"
        self.assertNotEqual(self.cli("render-project", self.manifest,
                                     "--out", out)[0], 0)
        self.assertFalse(out.exists())
        del doc["audio"]
        scene.write_text(json.dumps(doc), encoding="utf-8")
        rc, _, err = self.cli("render-project", self.manifest,
                             "--out", out)
        self.assertEqual(rc, 0, err)
        # Manifest changing frame-count invalidates verification.
        self.doc["shots"][0]["end"] = 3
        self.write_project()
        rc, _, _ = self.cli("verify-project", self.manifest, out)
        self.assertNotEqual(rc, 0)
        # Truncation of an MP4 also fails, even with original manifest restored.
        self.doc["shots"][0]["end"] = 4
        self.write_project()
        data = out.read_bytes()
        corrupt = self.root / "corrupt.mp4"
        corrupt.write_bytes(data[:len(data)//2])
        self.assertNotEqual(self.cli("verify-project", self.manifest, corrupt)[0], 0)
        # A playlist disguised as MP4 must not trigger network protocols or
        # alternate demuxers. The verifier only accepts local ISO-BMFF input.
        fake = self.root / "playlist.mp4"
        fake.write_text("#EXTM3U\n#EXTINF:1,\nhttps://example.invalid/a.ts\n",
                        encoding="utf-8")
        self.assertNotEqual(self.cli("verify-project", self.manifest, fake)[0], 0)
        self.assertNotEqual(self.cli("verify-project", self.manifest,
                                     "https://example.invalid/a.mp4")[0], 0)
        self.assertFalse(list(self.root.glob(".anime-render-*")))


if __name__ == "__main__":
    unittest.main()
