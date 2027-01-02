"""Refuse observable concurrent local source edits without publishing an MP4."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine import rendering
from anime_engine.audio_mixer import write_mix
from anime_engine.preview import PreviewRange
from anime_engine.project_history import _fingerprint
from anime_engine.timeline import Project


def change_last_byte(path):
    """An in-place, equal-length edit which explicitly restores mtime."""
    before = path.stat()
    with path.open("r+b") as f:
        f.seek(-1, os.SEEK_END)
        byte = f.read(1)
        f.seek(-1, os.SEEK_END)
        f.write(bytes([byte[0] ^ 1]))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = path.stat()
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    assert before.st_ctime_ns != after.st_ctime_ns


class SourceIdentity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.art = self.root / "art.png"
        Image.new("RGBA", (32, 32), (20, 60, 120, 255)).save(self.art)
        self.scene = self.root / "scene.json"
        self.scene.write_text(json.dumps({
            "version": 1, "canvas": {"width": 32, "height": 32, "fps": 12,
                                      "duration": 1, "background": "#000000"},
            "layers": [{"id": "art", "asset": "art.png"}]}))
        self.audio = self.root / "clip.wav"
        with wave.open(str(self.audio), "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(48000)
            f.writeframes(b"\x11\x02" * 48000)
        self.manifest = self.root / "project.json"
        self.doc = {"version": 1, "canvas": {"width": 32, "height": 32, "fps": 12},
                    "shots": [{"id": "one", "scene": "scene.json", "start": 0, "end": 12}]}
        self.write()

    def write(self):
        self.manifest.write_text(json.dumps(self.doc))

    def test_master_same_mtime_edit_rejected(self):
        self.doc["audio"] = "clip.wav"
        self.write()
        p = Project(self.manifest)
        change_last_byte(self.audio)
        with self.assertRaisesRegex(ValueError, "master audio changed"):
            _ = p.audio

    def enable_mix(self):
        self.doc["audio_clips"] = [{"id": "clip", "file": "clip.wav", "start": 0,
                                    "end": 12, "timeline_start": 0}]
        self.write()

    def test_clip_same_mtime_edit_rejected(self):
        self.enable_mix()
        p = Project(self.manifest)
        change_last_byte(self.audio)
        output = self.root / "mix.wav"
        with self.assertRaisesRegex(ValueError, "clip changed"):
            write_mix(p, output)
        self.assertFalse(output.exists())

    def test_clip_changed_while_mixing_discards_partial_output(self):
        self.enable_mix()
        p = Project(self.manifest)
        output = self.root / "mix.wav"
        original = wave.Wave_write.writeframesraw
        changed = False
        def write_and_change(writer, data):
            nonlocal changed
            original(writer, data)
            if not changed:
                changed = True
                change_last_byte(self.audio)
        with patch.object(wave.Wave_write, "writeframesraw", write_and_change):
            with self.assertRaisesRegex(ValueError, "clip changed"):
                write_mix(p, output)
        self.assertTrue(changed)
        self.assertFalse(output.exists())
        self.assertTrue(self.audio.exists())

    def test_checkpoint_refuses_same_mtime_source_change(self):
        p = Project(self.manifest)
        self.assertIn("art.png", _fingerprint(p))
        change_last_byte(self.art)
        with self.assertRaisesRegex(ValueError, "changed"):
            _fingerprint(p)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg absent")
    def test_direct_project_or_preview_dependency_edit_before_publication(self):
        original = rendering._verify_mp4
        for source in ("art", "manifest"):
            # Restore valid PNG and JSON for the next independent render.
            Image.new("RGBA", (32, 32), (20, 60, 120, 255)).save(self.art)
            self.write()
            p = Project(self.manifest)
            owner = p if source == "art" else PreviewRange(p, 1, 8, divisor=1)
            output = self.root / f"{source}.mp4"
            def verify_and_change(path, scene):
                result = original(path, scene)
                change_last_byte(getattr(self, source))
                return result
            with patch.object(rendering, "_verify_mp4", verify_and_change):
                with self.assertRaisesRegex(ValueError, "changed"):
                    rendering.render(owner, output, 1)
            self.assertFalse(output.exists())
            self.assertFalse(list(self.root.glob(".anime-render-*")))
