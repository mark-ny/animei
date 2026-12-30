"""Recover real timeline revisions without moving or overwriting artwork."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

from PIL import Image

from anime_engine.project_history import compare, inspect, restore, snapshot, _digest
from anime_engine.timeline import Project


class ProjectHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name, color in (("wide", "red"), ("detail", "navy")):
            folder = self.root / name
            folder.mkdir()
            Image.new("RGBA", (24, 16), color).save(folder / "art.png")
            self.write(folder / "scene.json", {"version": 1, "canvas": {"width": 24, "height": 16,
                       "fps": 12, "duration": 1}, "layers": [{"id": "art", "asset": "art.png"}]})
        self.project = self.root / "project.json"
        self.write(self.project, {"version": 1, "canvas": {"width": 24, "height": 16, "fps": 12},
              "shots": [{"id": "wide", "scene": "wide/scene.json", "start": 0, "end": 6},
                        {"id": "detail", "scene": "detail/scene.json", "start": 4, "end": 8},
                        {"id": "return", "scene": "wide/scene.json", "start": 6, "end": 9}]})
        self.before = self.root / "v1.checkpoint.json"

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_snapshot_and_restore_render_exact_same_frames(self):
        original = self.project.read_bytes()
        source = Project(self.project)
        result = snapshot(self.project, self.before)
        self.assertEqual(result["dependencies"], 4)  # shared wide source counted once
        same = self.root / "same.checkpoint.json"
        self.assertEqual(result["sha256"], snapshot(self.project, same)["sha256"])
        self.assertTrue(compare(self.before, same)["same_revision"])
        # Change original manifest in place; restore never overwrites it.
        doc = json.loads(original)
        doc["shots"].reverse()
        self.write(self.project, doc)
        changed = self.project.read_bytes()
        target = self.root / "recovered.json"
        returned = restore(self.before, target)
        self.assertEqual(returned["frames"], 13)
        self.assertEqual(self.project.read_bytes(), changed)
        self.assertEqual(source.manifest(), Project(target).manifest())
        recovered = Project(target)
        for n in range(source.frames):
            self.assertEqual(source.frame(n).tobytes(), recovered.frame(n).tobytes())

    def test_compare_order_trim_and_content_revision(self):
        snapshot(self.project, self.before)
        trimmed = self.root / "trim.json"
        Project(self.project).write_edited(trimmed, trim=("detail", 5, 8), order=["return", "detail", "wide"])
        Image.new("RGBA", (24, 16), "cyan").save(self.root / "detail" / "art.png")
        second = self.root / "v2.checkpoint.json"
        snapshot(trimmed, second)
        report = compare(self.before, second)
        self.assertFalse(report["same_revision"])
        self.assertEqual(report["before_frames"], 13)
        self.assertEqual(report["after_frames"], 12)
        self.assertEqual(report["after_order"], ["return", "detail", "wide"])
        self.assertEqual([row["id"] for row in report["changed_shots"]], ["detail"])
        self.assertEqual(report["changed_dependencies"], ["detail/art.png"])
        with self.assertRaisesRegex(ValueError, "source revisions differ"):
            restore(self.before, self.root / "recovered.json")
        self.assertFalse((self.root / "recovered.json").exists())

    def test_scene_change_even_when_manifest_unchanged(self):
        snapshot(self.project, self.before)
        scene = self.root / "detail" / "scene.json"
        doc = json.loads(scene.read_text())
        doc["canvas"]["background"] = "black"
        self.write(scene, doc)
        with self.assertRaisesRegex(ValueError, "detail/scene.json"):
            restore(self.before, self.root / "restore.json")
        self.assertEqual(list(self.root.glob(".recovery-*")), [])

    def test_reject_overwrites_cross_directory_outputs_and_symlinks(self):
        snapshot(self.project, self.before)
        with self.assertRaisesRegex(ValueError, "output exists"):
            snapshot(self.project, self.before)
        with self.assertRaisesRegex(ValueError, "output exists"):
            restore(self.before, self.project)
        with self.assertRaises(ValueError):
            restore(self.before, self.root / "wide" / "recovered.json")
        alias = self.root / "alias.json"
        alias.symlink_to(self.project)
        with self.assertRaises(ValueError):
            restore(self.before, alias)
        with self.assertRaises(ValueError):
            snapshot(alias, self.root / "bad.json")
        with self.assertRaises(ValueError):
            inspect(alias)
        self.assertEqual(list(self.root.glob(".history-*")), [])

    def test_checksum_and_traversal_rejected_without_publication(self):
        snapshot(self.project, self.before)
        record = inspect(self.before)
        record["manifest"]["shots"][0]["start"] = 1
        self.write(self.before, record)
        with self.assertRaisesRegex(ValueError, "checksum"):
            restore(self.before, self.root / "bad.json")
        # Even an attacker who recomputes the non-secret checksum cannot
        # force a source path traversal; restore reuses strict Project checks.
        record["manifest"]["shots"][0]["scene"] = "../outside.json"
        record["sha256"] = _digest({k: v for k, v in record.items() if k != "sha256"})
        self.write(self.before, record)
        with self.assertRaisesRegex(ValueError, "relative paths"):
            restore(self.before, self.root / "bad.json")
        self.assertFalse((self.root / "bad.json").exists())

    def test_missing_source_and_symlink_escape_rejected(self):
        snapshot(self.project, self.before)
        image = self.root / "detail" / "art.png"
        image.unlink()
        with self.assertRaises(ValueError):
            restore(self.before, self.root / "bad.json")
        with tempfile.TemporaryDirectory() as other:
            external = Path(other) / "art.png"
            Image.new("RGBA", (24, 16), "navy").save(external)
            image.symlink_to(external)
            with self.assertRaises(ValueError):
                restore(self.before, self.root / "bad.json")
        self.assertFalse((self.root / "bad.json").exists())

    def test_cli_snapshot_compare_restore(self):
        def run(*args):
            return subprocess.run([sys.executable, "-m", "anime_engine.project_history", *map(str, args)],
                                  text=True, capture_output=True)
        made = run("snapshot", self.project, "--out", self.before)
        self.assertEqual(made.returncode, 0, made.stderr)
        target = self.root / "recovered.json"
        restored = run("restore", self.before, "--out", target)
        self.assertEqual(restored.returncode, 0, restored.stderr)
        diff = run("compare", self.before, self.before)
        self.assertEqual(diff.returncode, 0, diff.stderr)
        self.assertTrue(json.loads(diff.stdout)["same_revision"])
        self.assertEqual(run("restore", self.before, "--out", target).returncode, 2)

    @unittest.skipUnless(hasattr(Project, "audio_input_format"), "project master audio not present in this base")
    def test_project_master_audio_is_preserved_and_revision_checked(self):
        audio = self.root / "recording.wav"
        def wav(sample):
            with wave.open(str(audio), "wb") as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(8000)
                stream.writeframes(sample.to_bytes(2, "little", signed=True) * 9600)
        wav(0)  # synthetic neutral calibration, not speech or music
        doc = json.loads(self.project.read_text())
        doc["audio"] = "recording.wav"
        self.write(self.project, doc)
        snapshot(self.project, self.before)
        self.assertIn("recording.wav", inspect(self.before)["dependencies"])
        target = self.root / "restored.json"
        restore(self.before, target)
        self.assertEqual(Project(target).audio, audio)
        wav(1)
        with self.assertRaisesRegex(ValueError, "recording.wav"):
            restore(self.before, self.root / "bad.json")

    def test_dissolve_checkpoint_compare_restore_counts_overlap(self):
        from anime_engine.timeline import Shot
        if not hasattr(Shot, "dissolve"):
            self.skipTest("dissolve timeline not present in this base")
        snapshot(self.project, self.before)
        doc = json.loads(self.project.read_text())
        doc["shots"][1]["dissolve"] = 2
        self.write(self.project, doc)
        after = self.root / "dissolve.checkpoint.json"
        snapshot(self.project, after)
        result = compare(self.before, after)
        self.assertEqual((result["before_frames"], result["after_frames"]), (13, 11))
        self.assertEqual(result["changed_shots"][0]["after"]["dissolve"], 2)
        restored = self.root / "restore.json"
        restore(after, restored)
        original, recovered = Project(self.project), Project(restored)
        self.assertEqual(original.manifest(), recovered.manifest())
        self.assertEqual([original.frame(i).tobytes() for i in range(original.frames)],
                         [recovered.frame(i).tobytes() for i in range(recovered.frames)])
