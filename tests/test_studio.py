import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine import studio
from anime_engine.timeline import Project


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires ffmpeg")
class StudioWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for n, color in (("a", "red"), ("b", "blue")):
            Image.new("RGBA", (32,64), color).save(self.root/(n+".png"))
            (self.root/(n+".json")).write_text(json.dumps({
                "version":1, "canvas":{"width":32,"height":64,"fps":12,"duration":1},
                "layers":[{"id":"body","asset":n+".png"}]}))
        with wave.open(str(self.root/"voice.wav"), "wb") as f:
            f.setparams((1,2,48000,0,"NONE","not compressed"))
            f.writeframes(b"\x00\x00" * 48000)
        self.original = self.root/"project.json"
        studio.create(self.original, [
            {"id":"a","scene":"a.json","start":0,"end":4},
            {"id":"b","scene":"b.json","start":0,"end":4}], audio="voice.wav")

    def test_end_to_end_review_edit_restore_export(self):
        before = self.original.read_bytes()
        report = studio.open_project(self.original)
        self.assertEqual(report["project"]["frames"], 8)
        checkpoint = self.root/"before.json"
        studio.snapshot(self.original, checkpoint)
        review = self.root/"review"
        verified = studio.review(self.original, review, start=1, end=4, divisor=1)
        self.assertEqual(verified["preview"]["decoded_frames"], 3)
        self.assertEqual(verified["preview"]["audio_timeline_samples"], 12000)
        self.assertTrue(verified["human_visual_review_required"])
        edit = self.root/"edit.json"
        Project(self.original).write_edited(edit, trim=("a",1,4), order=["b","a"])
        self.assertEqual(self.original.read_bytes(), before)
        after = self.root/"after.json"
        studio.snapshot(edit, after)
        self.assertEqual(studio.compare(checkpoint, after)["after_frames"], 7)
        with self.assertRaisesRegex(ValueError,"current project revision"):
            studio.export(edit,self.root/"stale",review_dir=review)
        self.assertFalse((self.root/"stale").exists())
        # Backup source bytes and reopen an independent restored directory.
        archive = self.root/"project.zip"
        studio.pack(self.original, archive)
        restored = studio.restore_bundle(archive,self.root/"restored")
        recovered = Path(restored["project"])
        self.assertEqual(studio.open_project(recovered)["revision"], report["revision"])
        self.assertEqual((recovered.parent/"a.png").read_bytes(), (self.root/"a.png").read_bytes())
        output = self.root/"export"
        exported = studio.export(recovered, output, review_dir=review)
        self.assertEqual(exported["verification"]["decoded_frames"], 8)
        self.assertEqual(exported["verification"]["audio_timeline_samples"], 32000)
        self.assertTrue(exported["human_final_visual_review_required"])
        self.assertTrue((output/"final.mp4").is_file())
        with self.assertRaisesRegex(ValueError,"output exists"):
            studio.export(recovered, output, review_dir=review)

    def test_concurrent_source_edit_does_not_publish_review(self):
        original = studio.storyboard_export
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            Image.new("RGBA",(32,64),"green").save(self.root/"a.png")
            return result
        with patch.object(studio, "storyboard_export", side_effect=changed):
            with self.assertRaisesRegex(ValueError,"dependency changed during workflow"):
                studio.review(self.original,self.root/"concurrent",start=0,end=2)
        self.assertFalse((self.root/"concurrent").exists())
        self.assertFalse(list(self.root.glob(".studio-*")))

    def test_reject_changed_review_source_and_cleanup(self):
        review = self.root/"review"
        studio.review(self.original, review, start=0, end=2, divisor=1)
        asset = self.root/"a.png"
        original = asset.read_bytes()
        Image.new("RGBA",(32,64),"green").save(asset)
        with self.assertRaisesRegex(ValueError,"current project revision"):
            studio.export(self.original, self.root/"changed", review_dir=review)
        asset.write_bytes(original)
        (review/"preview.mp4").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"artifact bytes changed"):
            studio.export(self.original,self.root/"bad",review_dir=review)
        with self.assertRaises(ValueError):
            studio.review(self.original,self.root/"invalid",start=7,end=9)
        self.assertFalse((self.root/"changed").exists())
        self.assertFalse((self.root/"bad").exists())
        self.assertFalse((self.root/"invalid").exists())
        self.assertFalse(list(self.root.glob(".studio-*")))
        with self.assertRaisesRegex(ValueError,"output exists"):
            studio.create(self.original,[{"id":"a","scene":"a.json","start":0,"end":2}])


if __name__ == "__main__":
    unittest.main()
