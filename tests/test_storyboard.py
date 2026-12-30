"""Storyboard cards contain actual selected timeline frames and exact overlap labels."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from anime_engine.storyboard import export, plan, sheet
from anime_engine.timeline import Project


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name, color in (("wide", "red"), ("detail", "blue"), ("end", "green")):
            folder = self.root/name
            folder.mkdir()
            Image.new("RGBA", (48, 32), color).save(folder/"art.png")
            (folder/"scene.json").write_text(json.dumps({"version": 1,
                "canvas": {"width": 48, "height": 32, "fps": 12, "duration": 1},
                "layers": [{"id": "art", "asset": "art.png"}]}))
        self.path = self.root/"project.json"
        self.path.write_text(json.dumps({"version": 1, "canvas": {"width": 48, "height": 32, "fps": 12},
              "shots": [{"id": "wide", "scene": "wide/scene.json", "start": 0, "end": 8},
                        {"id": "detail", "scene": "detail/scene.json", "start": 1, "end": 7, "dissolve": 2},
                        {"id": "end", "scene": "end/scene.json", "start": 5, "end": 6}]}))
        self.project = Project(self.path)

    def test_plan_exact_pure_beats_and_mixed_transition(self):
        data = plan(self.project, mode="beats")
        self.assertEqual(data["timeline_frames"], 13)
        self.assertEqual([s["pure_range"] for s in data["shots"]], [[0,6],[8,12],[12,13]])
        self.assertEqual([c["frame"] for c in data["cards"]], [0,2,5,6,8,9,11,12])
        transition = data["cards"][3]
        self.assertEqual(transition["kind"], "dissolve")
        self.assertEqual(transition["transition_range"], [6,8])
        self.assertEqual(transition["sources"], [
            {"shot": "wide", "scene": "wide/scene.json", "source_frame": 6, "weight": [2,3]},
            {"shot": "detail", "scene": "detail/scene.json", "source_frame": 1, "weight": [1,3]}])
        self.assertEqual(data["cards"][-1]["label"], "OPEN / MID / PAYOFF")
        self.assertEqual(data["shots"][1]["review_notes"], "")
        self.assertEqual(data["shots"][1]["proposed_edit"], "")

    def test_page_renders_only_selected_cards_and_pixel_matches(self):
        original_frame = self.project.frame
        with patch.object(self.project, "frame", wraps=original_frame) as called:
            image, data = sheet(self.project, mode="beats", page_size=3, page=2, columns=2)
        self.assertEqual([call.args[0] for call in called.call_args_list], [6,8,9])
        self.assertEqual(data["page_count"], 3)
        self.assertEqual(data["card_count"], 8)
        self.assertEqual(data["sheet_size"], list(image.size))
        for card in data["cards"]:
            x,y,w,h = card["image_rect"]
            expected = self.project.frame(card["frame"]).convert("RGB").getpixel((12,12))
            self.assertEqual(image.getpixel((x+w//2,y+h//2)), expected)
            self.assertAlmostEqual(w/h, 48/32, places=2)
        self.assertEqual(data["source_pixel_work"], 4*48*32)

    def test_selection_preserves_timeline_order_and_incoming_context(self):
        data = plan(self.project, shot_ids=["end", "detail"])
        self.assertEqual(data["selected_shots"], ["detail", "end"])
        self.assertEqual([c["kind"] for c in data["cards"]], ["dissolve", "shot", "shot"])
        self.assertEqual(data["cards"][0]["sources"][0]["shot"], "wide")
        self.assertEqual([c["frame"] for c in data["cards"]], [6,9,12])
        for selection in [[], ["unknown"], ["wide", "wide"], "wide"]:
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                plan(self.project, shot_ids=selection)

    def test_limits_and_failed_output_are_non_destructive(self):
        with patch("anime_engine.storyboard.MAX_PAGE_SOURCE_PIXELS", 1):
            with patch.object(self.project, "frame", wraps=self.project.frame) as called:
                with self.assertRaisesRegex(ValueError, "reduce --page-size"):
                    sheet(self.project)
                self.assertEqual(called.call_count, 0)
        for options in ({"page_size": 25}, {"columns": 5}, {"page": 100}, {"tile_height": 400}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                sheet(self.project, **options)
        target = self.root/"review"
        with self.assertRaises(ValueError):
            export(self.path, target, page=99)
        self.assertFalse(target.exists())
        before = self.path.read_bytes()
        export(self.path, target)
        old = (target/"sheet.png").read_bytes()
        with self.assertRaisesRegex(ValueError, "fresh output"):
            export(self.path, target)
        self.assertEqual((target/"sheet.png").read_bytes(), old)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(list(self.root.glob(".storyboard-*")))

    def test_cli_and_sidecar_exact_frame_coordinates(self):
        target = self.root/"review"
        result = subprocess.run([sys.executable,"-m","anime_engine.storyboard",str(self.path),"--out",str(target),
                                 "--mode","beats","--shot","detail","--page-size","2","--page","2"],
                                 text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["pages"], 2)
        self.assertEqual(summary["cards"], 2)
        data = json.loads((target/"plan.json").read_text())
        self.assertEqual([card["frame"] for card in data["cards"]], [9,11])
        with Image.open(target/"sheet.png") as image:
            self.assertEqual(image.size, tuple(summary["sheet_size"]))
            for card in data["cards"]:
                x,y,w,h = card["image_rect"]
                self.assertEqual(image.getpixel((x+w//2,y+h//2)), (0,0,255))

    def test_portrait_fits_without_crop_or_stretch(self):
        folder = self.root/"portrait"
        folder.mkdir()
        art = Image.new("RGBA", (32, 48), "orange")
        # Distinct top and bottom content to catch hidden crop.
        for x in range(32):
            art.putpixel((x, 0), (255,0,0,255))
            art.putpixel((x, 47), (0,0,255,255))
        art.save(folder/"art.png")
        (folder/"scene.json").write_text(json.dumps({"version": 1,
            "canvas": {"width": 32, "height": 48, "fps": 12, "duration": 1},
            "layers": [{"id":"art", "asset":"art.png"}]}))
        manifest = self.root/"portrait.json"
        manifest.write_text(json.dumps({"version":1,"canvas":{"width":32,"height":48,"fps":12},
            "shots":[{"id":"portrait","scene":"portrait/scene.json","start":0,"end":2}]}))
        image,data = sheet(Project(manifest), tile_height=240, tile_width=300)
        x,y,w,h = data["cards"][0]["image_rect"]
        self.assertEqual((w,h), (160,240))
        self.assertEqual(image.getpixel((x-1,y+100)), (16,23,34))
        top = image.getpixel((x+w//2,y))
        bottom = image.getpixel((x+w//2,y+h-1))
        self.assertGreater(top[0], top[2])
        self.assertGreater(bottom[2], bottom[0])
