import copy
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from anime_engine.core import Scene, SHAPES
from anime_engine.lip_bake import bake_file, quantize


def cues(*rows):
    return {"mouthCues": [{"start": a, "end": b, "value": s} for a, b, s in rows]}


class LipBakeTests(unittest.TestCase):
    def test_overlap_closure_rescue_and_rest(self):
        source = cues((0, .17, "C"), (.17, .2, "A"), (.2, .4, "D"))
        before = copy.deepcopy(source)
        states, report = quantize(source, 10, 5)
        plain, plain_report = quantize(source, 10, 5, preserve_closures=False)
        self.assertEqual(states, ["C", "A", "D", "D", "X"])
        self.assertEqual(plain, ["C", "C", "D", "D", "X"])
        self.assertEqual(report["rescued_examples"], [{"cue": 1, "frame": 1}])
        self.assertEqual(report["represented_cues"], 3)
        self.assertEqual(plain_report["unrepresented_A_closures"], 1)
        self.assertEqual(source, before)
        self.assertEqual(quantize(source, 10, 5), (states, report))

    def test_impossible_subframe_cues_reported_without_erasing_other_cues(self):
        source = cues((0, .065, "D"), (.065, .1, "A"), (.1, .2, "B"))
        states, report = quantize(source, 10, 3)
        self.assertEqual(states, ["D", "B", "X"])
        self.assertEqual(report["unrepresented_examples"],
                         [{"cue": 1, "shape": "A", "start": .065, "end": .1}])
        self.assertEqual(report["unrepresented_A_closures"], 1)

    def test_offsets_crop_and_ties(self):
        source = cues((0, .1, "A"), (.1, .2, "B"), (.2, .3, "C"), (.3, .4, "D"))
        states, report = quantize(source, 10, 2, offset=-.15)
        self.assertEqual(states, ["B", "C"])
        self.assertEqual(report["outside_shot_cues"], 1)
        self.assertEqual(report["clipped_cues"], 2)
        self.assertEqual(report["represented_cues"] + report["unrepresented_cues"], 3)
        self.assertEqual(quantize(cues((.051, .1, "C")), 10, 2)[0], ["X", "X"])

    def test_invalid_cues_and_bounds(self):
        for invalid in (cues((0, .1, "Y")), cues((.1, .2, "A"), (.19, .3, "B")),
                        cues((.2, .2, "C")), cues((-.1, 0, "A"))):
            with self.assertRaises(ValueError):
                quantize(invalid, 10, 4)
        for fps, frames, offset in ((0, 4, 0), (10, 18001, 0), (10, 3, float("nan"))):
            with self.assertRaises(ValueError):
                quantize(cues(), fps, frames, offset)

    def make_scene(self, root, cue_data, fps=10, duration=.5):
        colors = {s: (i * 19, 255 - i * 19, 80, 255)
                  for i, s in enumerate(sorted(SHAPES))}
        for s, color in colors.items():
            Image.new("RGBA", (8, 8), color).save(root / (s + ".png"))
        Image.new("RGBA", (4, 4), "blue").save(root / "eye.png")
        Image.new("RGBA", (4, 4), "green").save(root / "blink.png")
        (root / "cues.json").write_text(json.dumps(cue_data))
        scene = {"version": 1, "canvas": {"width": 32, "height": 32,
                                           "fps": fps, "duration": duration},
                 "layers": [{"id": "head", "transform": {"x": 2, "y": 3}},
                            {"id": "mouth", "parent": "head", "pivot": [1, 1],
                             "transform": {"x": 3, "y": 2}, "z": 2,
                             "mouths": {s: s + ".png" for s in SHAPES}, "cues": "cues.json"},
                            {"id": "eye", "parent": "head", "transform": {"x": 1, "y": 12},
                             "cels": [{"t": 0, "asset": "eye.png"}, {"t": .1, "asset": "blink.png"}]}]}
        (root / "source.json").write_text(json.dumps(scene))
        return scene, colors

    def test_file_baking_preserves_registered_rig_and_real_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene, colors = self.make_scene(root, cues((0, .17, "C"), (.17, .2, "A"), (.2, .4, "D")))
            original = (root / "source.json").read_bytes()
            report = bake_file(root / "source.json", "mouth", root / "baked.json")
            result = json.loads((root / "baked.json").read_text())
            self.assertEqual(result["layers"][0], scene["layers"][0])
            self.assertEqual(result["layers"][2], scene["layers"][2])
            self.assertEqual(result["layers"][1]["parent"], "head")
            self.assertEqual(result["layers"][1]["pivot"], [1, 1])
            self.assertEqual((root / "source.json").read_bytes(), original)
            self.assertEqual(report["cel_count"], 4)
            baked = Scene(root / "baked.json")
            for f, shape in enumerate("CADDX"):
                self.assertEqual(baked.frame(f).getpixel((6, 6)), colors[shape], f"frame {f}")

    def test_reject_overwrite_wrong_layer_missing_or_mismatched_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_scene(root, cues())
            with self.assertRaises(ValueError):
                bake_file(root / "source.json", "eye", root / "baked.json")
            with self.assertRaises(ValueError):
                bake_file(root / "source.json", "mouth", root / "source.json")
            Image.new("RGBA", (9, 9)).save(root / "A.png")
            with self.assertRaisesRegex(ValueError, "matching dimensions"):
                bake_file(root / "source.json", "mouth", root / "baked.json")
            self.assertFalse((root / "baked.json").exists())

    def test_cel_budget_is_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = cues(*[(i / 10, (i + 1) / 10, "C" if i % 2 else "D")
                            for i in range(1001)])
            self.make_scene(root, source, fps=10, duration=100.1)
            with self.assertRaisesRegex(ValueError, "1000-cel limit"):
                bake_file(root / "source.json", "mouth", root / "baked.json")
            self.assertFalse((root / "baked.json").exists())


if __name__ == "__main__":
    unittest.main()
