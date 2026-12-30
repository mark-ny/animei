"""Real frame-boundary, edit, validation and one-active-scene checks."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import weakref

from PIL import Image

from anime_engine.core import Scene
from anime_engine.rendering import PatchCache
from anime_engine.timeline import Project, preview


class TimelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "project.json"
        self.scenes = {}
        self.docs = {}
        for ident, colors in (("wide", ("#F12345", "#12AB45")), ("detail", ("#4521AD", "#FEDD11"))):
            folder = self.root / ident
            folder.mkdir()
            for i, color in enumerate(colors):
                Image.new("RGBA", (40, 24), color).save(folder / f"cel-{i}.png")
            doc = {"version": 1, "canvas": {"width": 40, "height": 24, "fps": 12,
                   "duration": 1, "background": "#000"}, "layers": [
                       {"id": "subject", "cels": [{"t": 0, "asset": "cel-0.png"},
                                                  {"t": 0.5, "asset": "cel-1.png"}]}
                   ]}
            path = folder / "scene.json"
            path.write_text(json.dumps(doc))
            self.scenes[ident] = path
            self.docs[ident] = doc
        self.data = {"version": 1, "canvas": {"width": 40, "height": 24, "fps": 12}, "shots": [
            {"id": "establish", "scene": "wide/scene.json", "start": 4, "end": 8},
            {"id": "detail", "scene": "detail/scene.json", "start": 5, "end": 9},
            {"id": "return", "scene": "wide/scene.json", "start": 9, "end": 11}
        ]}
        self.write()

    def write(self, data=None):
        self.path.write_text(json.dumps(self.data if data is None else data))
        return Project(self.path)

    def test_global_frame_boundaries_and_real_pixel_parity(self):
        project = self.write()
        self.assertEqual(project.frames, 10)
        self.assertEqual(project.duration, 10/12)
        self.assertEqual(project.size, (40, 24))
        self.assertEqual(project.summary()["cuts"], [4,8])
        expected = [("establish", "wide", n) for n in range(4,8)] + [
                    ("detail", "detail", n) for n in range(5,9)] + [
                    ("return", "wide", n) for n in range(9,11)]
        cache = PatchCache(1)
        for n, (ident, scene, source) in enumerate(expected):
            shot, local = project.shot_at(n)
            self.assertEqual((shot.id, local), (ident, source))
            exact = Scene(self.scenes[scene]).frame(source).tobytes()
            self.assertEqual(project.frame(n).tobytes(), exact)
            self.assertEqual(project.frame(n, patch_cache=cache).tobytes(), exact)
        for index in (-1, 10, True, 1.25):
            with self.subTest(index=index), self.assertRaises(ValueError):
                project.shot_at(index)

    def test_cache_only_one_active_scene_switch_releases_old(self):
        project = self.write()
        self.assertIsNone(project._active_scene)
        cache = PatchCache(1)
        project.frame(0, patch_cache=cache)
        old = weakref.ref(project._active_scene)
        project.frame(1, patch_cache=cache)
        self.assertIs(old(), project._active_scene)
        project.frame(4, patch_cache=cache)
        self.assertIsNone(old())
        self.assertIs(project._active_scene, cache.scene)
        self.assertEqual(project._active_scene.path, self.scenes["detail"])
        project.frame(8, patch_cache=cache)
        self.assertEqual(project._active_scene.path, self.scenes["wide"])

    def test_trim_reorder_save_atomic_no_overwrite(self):
        source = {p: p.read_bytes() for p in [self.path, *self.scenes.values()]}
        project = Project(self.path)
        first = self.root / "trimmed.json"
        result = project.write_edited(first, trim=("detail", 6, 10))
        self.assertEqual(result["cuts"], [4,8])
        reordered = self.root / "reordered.json"
        saved = Project(first).write_edited(reordered, order=["detail", "return", "establish"])
        self.assertEqual(saved["cuts"], [4,6])
        final = Project(reordered)
        self.assertEqual(final.shot_at(0)[1], 6)
        self.assertEqual(final.frame(0).tobytes(), Scene(self.scenes["detail"]).frame(6).tobytes())
        target = self.root / "save.json"
        final.write_edited(target)
        self.assertEqual(Project(target).manifest(), final.manifest())
        self.assertEqual(project.manifest()["shots"][1]["start"], 5)
        for path, before in source.items():
            self.assertEqual(path.read_bytes(), before)
        for bad, kwargs in [
            (target, {}), (self.root / "bad.json", {"trim": ("missing", 0, 1)}),
            (self.root / "bad.json", {"trim": ("detail", 9,13)}),
            (self.root / "bad.json", {"order": ["return","return","detail"]}),
            (self.root / "wide" / "misplaced.json", {})
        ]:
            with self.subTest(target=bad, kwargs=kwargs), self.assertRaises(ValueError):
                final.write_edited(bad, **kwargs)
        self.assertFalse((self.root / "bad.json").exists())
        self.assertEqual(list(self.root.glob(".timeline-*")), [])

    def test_preview_cli_and_safe_source_references(self):
        out = self.root / "edge.png"
        result = subprocess.run([sys.executable, "-m", "anime_engine.timeline", "preview", str(self.path),
                                 "--frame", "4", "--out", str(out)],
                                check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout)["source_frame"], 5)
        with Image.open(out) as im:
            self.assertEqual(im.convert("RGBA").tobytes(), Scene(self.scenes["detail"]).frame(5).tobytes())
        with self.assertRaises(ValueError):
            preview(Project(self.path), 0, out)
        with tempfile.TemporaryDirectory() as outside:
            outside_scene = Path(outside) / "scene.json"
            outside_scene.write_bytes(self.scenes["wide"].read_bytes())
            (self.root / "escape.json").symlink_to(outside_scene)
            for name in ("wide/../wide/scene.json", "./wide/scene.json", "wide//scene.json",
                         "../outside.json", str(self.scenes["wide"]), "https://example.invalid/a.json",
                         "wide\\scene.json", "escape.json", "wide/not-present.json"):
                data = copy.deepcopy(self.data)
                data["shots"][0]["scene"] = name
                with self.subTest(name=name), self.assertRaises(ValueError):
                    self.write(data)

    def test_manifest_bounds_and_reject_audio_mismatched_scenes(self):
        def expect_bad(mutator):
            data = copy.deepcopy(self.data)
            mutator(data)
            with self.assertRaises(ValueError):
                self.write(data)
        for mutate in [
            lambda d:d.update(version=True), lambda d:d.update(extra="x"),
            lambda d:d["canvas"].update(fps=13), lambda d:d["canvas"].update(width=42),
            lambda d:d.update(shots=[]), lambda d:d.update(shots=d["shots"]*34),
            lambda d:d["shots"][0].update(id="detail"),
            lambda d:d["shots"][0].update(start=True),
            lambda d:d["shots"][0].update(start=8, end=8),
            lambda d:d["shots"][0].update(end=13),
            lambda d:d["shots"][0].update(speed=2)
        ]:
            expect_bad(mutate)
        (self.root/"wide"/"track.wav").write_bytes(b"not a real recording")
        doc = copy.deepcopy(self.docs["wide"])
        doc["audio"] = "track.wav"
        self.scenes["wide"].write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "require silent scenes"):
            self.write()
        self.scenes["wide"].write_text(json.dumps(self.docs["wide"]))
        self.path.write_text('{"version":1,"version":1,"canvas":{},"shots":[]}')
        with self.assertRaisesRegex(ValueError, "duplicate project key"):
            Project(self.path)
        # A long scene with no large images; assembling two repetitions must
        # reject aggregate length without rendering any frames.
        longdoc = copy.deepcopy(self.docs["wide"])
        longdoc["canvas"]["duration"] = 300
        self.scenes["wide"].write_text(json.dumps(longdoc))
        data = copy.deepcopy(self.data)
        data["shots"] = [{"id":"a","scene":"wide/scene.json"},{"id":"b","scene":"wide/scene.json","end":1}]
        with self.assertRaisesRegex(ValueError, "300 seconds"):
            self.write(data)

    def test_source_changes_require_reopen_and_dont_reuse_stale_cache(self):
        project = self.write()
        cache = PatchCache(1)
        project.frame(0, patch_cache=cache)
        # Asset edit while another source is active must not be silently read
        # after the project validated the previous version.
        project.frame(4, patch_cache=cache)
        Image.new("RGBA", (40, 24), "#FFFFFF").save(self.root/"wide"/"cel-1.png")
        with self.assertRaisesRegex(ValueError, "asset changed"):
            project.frame(8, patch_cache=cache)
        reopened = Project(self.path)
        self.assertEqual(reopened.frame(8, patch_cache=cache).getpixel((4,4)), (255,255,255,255))
        doc = self.docs["wide"].copy()
        doc["canvas"] = dict(doc["canvas"], background="#FFFFFF")
        self.scenes["wide"].write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "scene changed"):
            reopened.frame(8, patch_cache=cache)


if __name__ == "__main__":
    unittest.main()
