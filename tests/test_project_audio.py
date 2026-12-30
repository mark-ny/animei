"""Project master audio: real PCM pulses, strict AAC clock, local file boundary."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from anime_engine.rendering import AUDIO_RATE, render_project, verify_project_mp4
from anime_engine.timeline import Project
from test_audio_timing import calibration, decode, rms


class MasterFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "project.json"
        self.document = {"version": 1, "canvas": {"width": 64, "height": 64, "fps": 29},
                         "shots": [{"id": "a", "scene": "a.json", "start": 2, "end": 20},
                                   {"id": "b", "scene": "b.json", "start": 4, "end": 23}],
                         "audio": "audio/master.wav"}
        for name, color in (("a", "#336699"), ("b", "#AA7744")):
            (self.root / (name + ".json")).write_text(json.dumps({
                "version": 1, "canvas": {"width": 64, "height": 64, "fps": 29,
                                          "duration": 30 / 29, "background": color},
                "layers": [{"id": "empty"}]}))
        self.master = self.root / self.document["audio"]
        self.master.parent.mkdir()
        calibration(self.master, 44100, .85, [(.49, .54), (.59, .66), (.72, .77)])
        self.write_project()

    def write_project(self):
        self.manifest.write_text(json.dumps(self.document))


class ProjectMasterValidationTests(MasterFixture):
    def test_audio_path_containment_and_disguised_playlist(self):
        fake = self.root / "fake.wav"
        fake.write_text("#EXTM3U\nhttps://example.invalid/audio\n")
        for bad in ("", None, 3, [], ".", "../external.wav", "./audio/master.wav",
                    "audio//master.wav", "audio\\master.wav", str(self.master),
                    "https://example.invalid/audio.wav", "fake.wav", "missing.wav",
                    "audio/master.mp3"):
            self.document["audio"] = bad
            self.write_project()
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Project(self.manifest)
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        escaped = Path(outside.name) / "master.wav"
        shutil.copyfile(self.master, escaped)
        (self.root / "escape.wav").symlink_to(escaped)
        self.document["audio"] = "escape.wav"
        self.write_project()
        with self.assertRaises(ValueError):
            Project(self.manifest)

    def test_truncation_and_concurrent_changes(self):
        project = Project(self.manifest)
        self.assertEqual(project.audio, self.master)
        self.master.write_bytes(self.master.read_bytes()[:-10])
        with self.assertRaisesRegex(ValueError, "changed after validation"):
            _ = project.audio
        with self.assertRaisesRegex(ValueError, "truncated"):
            Project(self.manifest)

    def test_edits_preserve_master_and_never_discard_shot_audio(self):
        project = Project(self.manifest)
        self.assertTrue(project.summary()["audio"])
        self.assertEqual(project.manifest()["audio"], "audio/master.wav")
        edited = self.root / "edited.json"
        project.write_edited(edited, trim=("a", 5, 20), order=["b", "a"])
        new = Project(edited)
        self.assertEqual(new.audio, project.audio)
        self.assertEqual(new.frames, 34)
        self.assertEqual(new.shots[1].timeline_start, 19)
        scene = self.root / "b.json"
        doc = json.loads(scene.read_text())
        doc["audio"] = "audio/master.wav"
        scene.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "shot scene has audio"):
            Project(self.manifest)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg absent")
class ProjectMasterExportTests(MasterFixture):
    def test_master_pulses_across_cut_pad_and_verify(self):
        # 18 frames at 29 FPS = cut 0.620689655s, right through a
        # continuous pulse. Master samples must remain timeline-relative.
        path = self.root / "proof.mp4"
        report = render_project(self.manifest, path, 0)
        self.assertTrue(report["audio"])
        self.assertEqual(report["audio_sample_rate"], AUDIO_RATE)
        self.assertEqual(report["audio_timeline_samples"], 61241)
        self.assertEqual(report["decoded_frames"], 37)
        self.assertEqual(report["shots"][1]["timeline_start"], 18)
        pcm = decode(path)
        self.assertEqual(report["decoded_audio_samples"], len(pcm))
        self.assertTrue(61241 <= len(pcm) <= 62264)
        for start, end in ((.5, .53), (.600, .615), (.63, .65), (.73, .76)):
            self.assertGreater(rms(pcm, start, end), 3000)
        for start, end in ((.05, .4), (.8, .84), (.92, 1.20)):
            self.assertLess(rms(pcm, start, end), 100)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path),
                              "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True, timeout=30).stdout
        stride = 64 * 64 * 3
        self.assertEqual(len(raw), 37 * stride)
        for index, color in [(17, (51, 102, 153)), (18, (170, 119, 68))]:
            offset = index * stride + (32 * 64 + 32) * 3
            self.assertTrue(all(abs(a - b) <= 8 for a, b in zip(raw[offset:offset+3], color)))
        verified = verify_project_mp4(self.manifest, path)
        self.assertEqual(verified["decoded_audio_samples"], report["decoded_audio_samples"])
        self.assertTrue(verified["audio"])
        # A valid video without any audio cannot verify against this project.
        stripped = self.root / "stripped.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
                        "-c", "copy", str(stripped)], check=True, timeout=30)
        with self.assertRaisesRegex(ValueError, "stream count"):
            verify_project_mp4(self.manifest, stripped)
        # Even valid AAC cannot verify if it starts late on the timeline.
        late = self.root / "late.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path),
                        "-itsoffset", "0.2", "-i", str(path),
                        "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", str(late)],
                       check=True, timeout=30)
        with self.assertRaisesRegex(ValueError, "audio does not start"):
            verify_project_mp4(self.manifest, late)

    def test_trimmed_master_at_project_duration(self):
        calibration(self.master, 32000, 2, [(.3, .35), (.8, .85), (1.52, 1.57)])
        path = self.root / "trimmed.mp4"
        report = render_project(self.manifest, path)
        pcm = decode(path)
        self.assertEqual(report["audio_timeline_samples"], 61241)
        self.assertGreater(rms(pcm, .31, .34), 3000)
        self.assertGreater(rms(pcm, .81, .84), 3000)
        self.assertLess(rms(pcm, .9, 1.2), 100)
        self.assertLess(len(pcm), round(1.52 * AUDIO_RATE))
        self.assertEqual(verify_project_mp4(self.manifest, path)["decoded_frames"], 37)


if __name__ == "__main__":
    unittest.main()
