"""Frame-authoritative overlap with real local media and bounded scene lifetime."""
import json
import shutil
import subprocess
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
import weakref

from PIL import Image

from anime_engine.timeline import Project, preview
from anime_engine.rendering import PatchCache, render_project, verify_project_mp4
from anime_engine.core import Scene
from anime_engine.project_history import snapshot, restore
from test_audio_timing import calibration, decode, rms


class DissolveFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "project.json"
        self.fps = 12
        self.size = (64, 64)
        self.colors = {}
        for n, name in enumerate(("a", "b", "c")):
            folder = self.root / name
            folder.mkdir()
            self.colors[name] = []
            cels = []
            for i in range(12):
                values = [28 + i * 8, 36 + i * 6, 40 + i * 5]
                values[n] += 120
                color = tuple(values)
                self.colors[name].append(color)
                asset = f"cel-{i}.png"
                Image.new("RGBA", self.size, color + (255,)).save(folder / asset)
                cels.append({"t": i / self.fps, "asset": asset})
            (folder / "scene.json").write_text(json.dumps({
                "version": 1, "canvas": {"width": self.size[0], "height": self.size[1],
                                       "fps": self.fps, "duration": 1},
                "layers": [{"id": "art", "cels": cels}]}))
        self.doc = {"version": 1, "canvas": {"width": self.size[0], "height": self.size[1],
                                            "fps": self.fps},
                    "shots": [{"id": "a", "scene": "a/scene.json", "start": 1, "end": 9},
                              {"id": "b", "scene": "b/scene.json", "start": 2, "end": 9,
                               "dissolve": 3},
                              {"id": "c", "scene": "c/scene.json", "start": 3, "end": 11,
                               "dissolve": 2}]}
        self.write()

    def write(self):
        self.manifest.write_text(json.dumps(self.doc))

    def expected(self, index):
        """Independent explicit mapping, including both advancing shot clocks."""
        if index < 5:
            return [("a", 1+index, Fraction(1))]
        if index < 8:
            a = Fraction(index-4, 4)
            return [("a", 1+index, 1-a), ("b", index-3, a)]
        if index < 10:
            return [("b", index-3, Fraction(1))]
        if index < 12:
            a = Fraction(index-9, 3)
            return [("b", index-3, 1-a), ("c", index-7, a)]
        return [("c", index-7, Fraction(1))]

    def expected_pixel(self, index):
        sources = self.expected(index)
        return tuple(sum(Fraction(self.colors[name][frame][k]) * weight
                         for name, frame, weight in sources) for k in range(3))


class ProjectDissolveTests(DissolveFixture):
    def test_source_clocks_hard_frames_and_cache_parity(self):
        project = Project(self.manifest)
        self.assertEqual(project.frames, 18)
        self.assertEqual(project.summary()["cuts"], [])
        self.assertEqual(project.transition_report(), [
            {"outgoing":"a","incoming":"b","timeline_start":5,"timeline_end":8,"frames":3},
            {"outgoing":"b","incoming":"c","timeline_start":10,"timeline_end":12,"frames":2}])
        cache = PatchCache(1)
        for index in [*range(18), 6, 0, 10, 17, 5, 12]:
            expected = self.expected(index)
            sources = [(shot.id, frame, weight) for shot, frame, weight in project.frame_sources(index)]
            self.assertEqual(sources, expected)
            self.assertEqual(sum(weight for _,_,weight in sources), 1)
            frame = project.frame(index, patch_cache=cache)
            for actual, target in zip(frame.getpixel((32,32))[:3], self.expected_pixel(index)):
                self.assertLessEqual(abs(actual-float(target)), 1)
            self.assertEqual(frame.tobytes(), project.frame(index).tobytes())
            if len(sources) == 1:
                name, source_index, _ = sources[0]
                independent = Scene(self.root / name / "scene.json")
                self.assertEqual(frame.tobytes(), independent.frame(source_index).tobytes())
        report = preview(project, 6, self.root / "blend.png")
        self.assertEqual(report["sources"], [
            {"shot_id":"a","source_frame":7,"weight":"1/2"},
            {"shot_id":"b","source_frame":3,"weight":"1/2"}])
        self.assertEqual(Image.open(self.root / "blend.png").tobytes(), project.frame(6).tobytes())

    def test_two_scenes_only_during_overlap_and_same_source_reuse(self):
        project = Project(self.manifest)
        cache = PatchCache(1)
        project.frame(0, patch_cache=cache)
        old = weakref.ref(project._active_scene)
        self.assertIsNone(project._overlap_scene)
        project.frame(5, patch_cache=cache)
        self.assertIsNotNone(old())
        incoming = weakref.ref(project._overlap_scene)
        self.assertIsNotNone(incoming())
        self.assertIs(cache.scene, old())
        project.frame(8, patch_cache=cache)
        self.assertIsNone(old())
        self.assertIsNone(project._overlap_scene)
        self.assertIs(incoming(), project._active_scene)
        project.frame(10, patch_cache=cache)
        new = weakref.ref(project._overlap_scene)
        project.frame(0, patch_cache=cache)
        self.assertIsNone(incoming())
        self.assertIsNone(new())
        self.doc["shots"][1]["scene"] = "a/scene.json"
        self.write()
        project = Project(self.manifest)
        project.frame(5, patch_cache=cache)
        self.assertIs(project._active_scene, project._overlap_scene)

    def test_edit_and_checkpoint_roundtrip(self):
        project = Project(self.manifest)
        target = self.root / "remove.json"
        result = project.write_edited(target, dissolve=("b",0))
        self.assertEqual(result["frames"],21)
        self.assertEqual(result["cuts"],[8])
        self.assertEqual(Project(target).manifest()["shots"][2]["dissolve"],2)
        checkpoint = self.root / "checkpoint.json"
        snapshot(self.manifest, checkpoint)
        restored = self.root / "restored.json"
        restore(checkpoint, restored)
        self.assertEqual(Project(restored).manifest(), project.manifest())
        self.assertEqual(Project(restored).frame(6).tobytes(), project.frame(6).tobytes())
        bad = self.root / "bad.json"
        with self.assertRaises(ValueError):
            project.write_edited(bad, order=["b","a","c"])
        self.assertFalse(bad.exists())
        with self.assertRaises(ValueError):
            project.write_edited(bad, trim=("b",2,7))
        self.assertFalse(bad.exists())

    def test_invalid_overlap_and_pair_asset_budget(self):
        for value in (True, -1, None, 2.5, "2", 7, 25):
            self.doc["shots"][1]["dissolve"] = value
            self.write()
            with self.subTest(value=value), self.assertRaises(ValueError):
                Project(self.manifest)
        self.doc["shots"][1]["dissolve"] = 3
        self.doc["shots"][2]["dissolve"] = 4  # removes all pure b frames
        self.write()
        with self.assertRaisesRegex(ValueError,"pure frame"):
            Project(self.manifest)
        self.doc["shots"][2]["dissolve"] = 2
        self.doc["shots"][0]["dissolve"] = 1
        self.write()
        with self.assertRaisesRegex(ValueError,"first shot"):
            Project(self.manifest)
        del self.doc["shots"][0]["dissolve"]
        self.write()
        # 49,152 source pixels per scene, 98,304 for two. Use a
        # small injected pair bound without allocating enormous test assets.
        with patch("anime_engine.timeline.MAX_TOTAL_PIXELS", 70_000):
            with self.assertRaisesRegex(ValueError,"combined decoded asset"):
                Project(self.manifest)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
class ProjectDissolveExportTests(DissolveFixture):
    def test_decoded_blends_and_master_clock(self):
        self.doc["audio"] = "master.wav"
        self.write()
        # 1.5s timeline; first overlap 5/12–8/12 seconds; second
        # 10/12–12/12. Non-musical noise probes span both boundaries.
        calibration(self.root / "master.wav",44100,1.8,
                    [(.39,.46),(.63,.70),(.80,.87),(.96,1.04),(1.62,1.68)])
        path = self.root / "proof.mp4"
        report = render_project(self.manifest, path, 1)
        self.assertEqual(report["decoded_frames"],18)
        self.assertEqual(report["audio_timeline_samples"],72000)
        self.assertTrue(72000 <= report["decoded_audio_samples"] <= 73023)
        self.assertEqual(len(report["dissolves"]),2)
        rgb = subprocess.run(["ffmpeg","-v","error","-nostdin","-i",str(path),
                             "-map","0:v:0","-f","rawvideo","-pix_fmt","rgb24","-"],
                             capture_output=True,check=True,timeout=30).stdout
        stride = self.size[0]*self.size[1]*3
        self.assertEqual(len(rgb),18*stride)
        for index in range(18):
            offset = index*stride + (32*64+32)*3
            for actual, target in zip(rgb[offset:offset+3],self.expected_pixel(index)):
                self.assertLessEqual(abs(actual-float(target)),8)
        pcm = decode(path)
        self.assertEqual(len(pcm),report["decoded_audio_samples"])
        for a,b in ((.40,.41),(.43,.45),(.64,.65),(.68,.69),(.81,.825),
                    (.845,.86),(.98,.99),(1.01,1.03)):
            self.assertGreater(rms(pcm,a,b),2500)
        self.assertLess(rms(pcm,1.10,1.45),100)
        self.assertLess(len(pcm),round(1.62*48000))
        checked = verify_project_mp4(self.manifest,path)
        self.assertEqual(checked["dissolves"],report["dissolves"])
        self.assertEqual(checked["decoded_audio_samples"],len(pcm))


if __name__ == "__main__":
    unittest.main()
