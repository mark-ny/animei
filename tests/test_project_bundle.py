"""A package survives loss of the original, with exact validated content."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import wave
import zipfile

from PIL import Image

from anime_engine.project_bundle import (pack, restore, _digest, _canonical, _info,
                                         INDEX, PREFIX)
from anime_engine.timeline import Project


class ProjectBundleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        scene_dir = self.source / "scene"
        scene_dir.mkdir()
        Image.new("RGBA", (24, 16), "plum").save(scene_dir / "art.png")
        self.write(scene_dir / "scene.json", {"version": 1, "canvas": {"width": 24, "height": 16,
                   "fps": 12, "duration": 1}, "layers": [{"id": "art", "asset": "art.png"}]})
        self.project = self.source / "edit.json"
        with wave.open(str(self.source / "track.wav"), "wb") as audio:
            audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(8000)
            audio.writeframes(b"\0\0" * 8000)  # neutral silent calibration, not music
        self.write(self.project, {"version": 1, "canvas": {"width": 24, "height": 16, "fps": 12},
                   "audio": "track.wav", "shots": [{"id": "one", "scene": "scene/scene.json", "start": 1, "end": 6},
                        {"id": "two", "scene": "scene/scene.json", "start": 6, "end": 10}]})
        (self.source / "unreferenced.txt").write_text("unreferenced local file must not enter bundle")
        self.bundle = self.root / "project.zip"
        self.target = self.root / "recovered"

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def _rewrite(self, *, adjust_index=None, modify=None, extra=None):
        with zipfile.ZipFile(self.bundle) as z:
            entries = [(item.filename, z.read(item)) for item in z.infolist()]
        bad = self.root / "unsafe.zip"
        with zipfile.ZipFile(bad, "w") as z:
            for name, data in entries:
                if name == INDEX and adjust_index:
                    index = json.loads(data)
                    adjust_index(index)
                    index["sha256"] = _digest({k: v for k, v in index.items() if k != "sha256"})
                    data = _canonical(index)
                if modify:
                    data = modify(name, data)
                z.writestr(_info(name), data)
            if extra:
                for name, data in extra:
                    z.writestr(_info(name), data)
        return bad

    def test_restore_independent_exact_content_and_pixels(self):
        original = Project(self.project)
        expected = [original.frame(i).tobytes() for i in range(original.frames)]
        files = {name: (self.source/name).read_bytes() for name in ["edit.json", "scene/scene.json", "scene/art.png", "track.wav"]}
        info = pack(self.project, self.bundle)
        self.assertEqual(info["files"], 4)
        self.assertEqual(info["frames"], 9)
        self.assertEqual(info["sha256"], pack(self.project, self.root / "identical.zip")["sha256"])
        with zipfile.ZipFile(self.bundle) as archive:
            self.assertEqual(set(archive.namelist()), {INDEX} | {PREFIX+n for n in files})
        shutil.rmtree(self.source)
        restored = restore(self.bundle, self.target)
        self.assertEqual(restored["sha256"], info["sha256"])
        self.assertEqual(restored["files"], 4)
        p = Project(restored["project"])
        self.assertEqual(p.audio, self.target / "track.wav")
        self.assertEqual(expected, [p.frame(i).tobytes() for i in range(p.frames)])
        for name, data in files.items():
            self.assertEqual((self.target/name).read_bytes(), data)
        self.assertFalse((self.target / "unreferenced.txt").exists())

    def test_refuses_overwrite_and_cleans_stage(self):
        pack(self.project, self.bundle)
        old = self.bundle.read_bytes()
        with self.assertRaisesRegex(ValueError, "output exists"):
            pack(self.project, self.bundle)
        self.assertEqual(self.bundle.read_bytes(), old)
        self.target.mkdir()
        marker = self.target / "keep.txt"
        marker.write_text("keep")
        with self.assertRaisesRegex(ValueError, "output exists"):
            restore(self.bundle, self.target)
        self.assertEqual(marker.read_text(), "keep")
        self.assertEqual(list(self.root.glob(".bundle-*")), [])

    def test_member_tamper_and_unindexed_entry_rejected(self):
        pack(self.project, self.bundle)
        bad = self._rewrite(modify=lambda name, data: bytes([data[0]^1])+data[1:] if name.endswith("art.png") else data)
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            restore(bad, self.target)
        bad.unlink()
        bad = self._rewrite(extra=[("../escape", b"bad")])
        with self.assertRaisesRegex(ValueError, "exactly its indexed files"):
            restore(bad, self.target)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.root / "escape").exists())
        self.assertEqual(list(self.root.glob(".bundle-*")), [])

    def test_reject_traversal_even_with_valid_index_hash(self):
        pack(self.project, self.bundle)
        def malicious(record):
            record["files"]["../escape"] = {"bytes": 1, "sha256": "0"*64}
        bad = self._rewrite(adjust_index=malicious, extra=[(PREFIX+"../escape", b"x")])
        with self.assertRaises(ValueError):
            restore(bad, self.target)
        self.assertFalse(self.target.exists())

    def test_reject_indexed_file_outside_dependency_closure(self):
        pack(self.project, self.bundle)
        from hashlib import sha256
        def append(record):
            record["files"]["extra.txt"] = {"bytes": 1, "sha256": sha256(b"x").hexdigest()}
        bad = self._rewrite(adjust_index=append, extra=[(PREFIX+"extra.txt", b"x")])
        with self.assertRaisesRegex(ValueError, "dependency closure"):
            restore(bad, self.target)
        self.assertFalse(self.target.exists())

    def test_duplicate_entry_rejected(self):
        pack(self.project, self.bundle)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            bad = self._rewrite(extra=[(PREFIX+"edit.json", b"duplicate")])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            restore(bad, self.target)
        self.assertFalse(self.target.exists())

    def test_external_asset_or_symlink_alias_rejected(self):
        art = self.source / "scene" / "art.png"
        external = self.root / "external.png"
        art.rename(external)
        art.symlink_to(external)
        with self.assertRaises(ValueError):
            pack(self.project, self.bundle)
        art.unlink()
        real = self.source / "scene" / "real.png"
        external.rename(real)
        art.symlink_to(real)
        with self.assertRaises(ValueError):  # lexical alias would not be portable
            pack(self.project, self.bundle)
        self.assertFalse(self.bundle.exists())
        self.assertEqual(list(self.root.glob(".bundle-*")), [])

    def test_real_cli_restore_then_preview(self):
        def run(module, *args):
            result = subprocess.run([sys.executable, "-m", module, *map(str, args)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        run("anime_engine.project_bundle", "pack", self.project, "--out", self.bundle)
        shutil.rmtree(self.source)
        result = run("anime_engine.project_bundle", "restore", self.bundle, "--out", self.target)
        preview = self.root / "preview.png"
        run("anime_engine.timeline", "preview", result["project"], "--frame", 5, "--out", preview)
        with Image.open(preview) as image:
            self.assertEqual(image.getpixel((4, 4)), (221, 160, 221, 255))

    def test_bundle_retains_dissolve_manifest(self):
        from anime_engine.timeline import Shot
        if not hasattr(Shot, "dissolve"):
            self.skipTest("dissolve timeline not present in this base")
        doc = json.loads(self.project.read_text())
        doc["shots"][1]["dissolve"] = 2
        self.write(self.project, doc)
        source = Project(self.project)
        pack(self.project, self.bundle)
        restored = restore(self.bundle, self.target)
        recovered = Project(restored["project"])
        self.assertEqual(recovered.frames, 7)
        self.assertEqual(recovered.manifest(), source.manifest())
        for i in range(source.frames):
            self.assertEqual(source.frame(i).tobytes(), recovered.frame(i).tobytes())
