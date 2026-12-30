"""Coordinated pose and expression offsets through real scene evaluation."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image

from anime_engine.acting import compile_acting, compile_file
from anime_engine.core import Scene


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for name,color in (("neutral","red"),("raised","green"),("rest","white"),("smile","blue")):
            Image.new("RGBA",(8,8),color).save(self.root/f"{name}.png")
        self.base={"version":1,"canvas":{"width":64,"height":64,"fps":24,"duration":2},
                   "layers":[{"id":"head","transform":{"x":5,"y":5}},
                             {"id":"brows","parent":"head","asset":"neutral.png"},
                             {"id":"mouth","parent":"head","asset":"rest.png","transform":{"y":12}},
                             {"id":"arm","transform":{"x":30}}]}
        self.recipe={"version":1,"poses":{"greet":{"arm":{"rotation":30}},"rest":{"arm":{"rotation":0}}},
            "performance":{"states":{"brows":{"neutral":"neutral.png","raise":"raised.png"},
                                     "mouth":{"rest":"rest.png","smile":"smile.png"}},
                           "cues":[{"frame":18,"pose":"greet","blend_frames":6,
                                    "cels":{"brows":{"state":"raise","offset_frames":-3},
                                            "mouth":{"state":"smile","offset_frames":4}}},
                                   {"frame":36,"pose":"rest","blend_frames":8,
                                    "cels":{"brows":{"state":"neutral","offset_frames":-2},
                                            "mouth":{"state":"rest","offset_frames":2}}}]}}

    def file(self, recipe=None, name="out.json"):
        (self.root/"base.json").write_text(json.dumps(self.base))
        (self.root/"recipe.json").write_text(json.dumps(recipe or self.recipe))
        return compile_file(self.root/"base.json",self.root/"recipe.json",self.root/name)

    def test_actual_cel_pixels_and_pose_arrivals(self):
        base, recipe=copy.deepcopy(self.base),copy.deepcopy(self.recipe)
        scene=Scene(self.file())
        self.assertEqual(base,self.base)
        self.assertEqual(recipe,self.recipe)
        for i in range(48):
            frame=scene.frame(i)
            self.assertEqual(frame.getpixel((7,7))[:3], (0,128,0) if 15<=i<34 else (255,0,0))
            self.assertEqual(frame.getpixel((7,19))[:3], (0,0,255) if 22<=i<38 else (255,255,255))
        t=scene.ids["arm"]["track"]
        self.assertAlmostEqual(t.evaluate(12/24)["rotation"],0)
        self.assertAlmostEqual(t.evaluate(15/24)["rotation"],15)
        self.assertAlmostEqual(t.evaluate(18/24)["rotation"],30)
        self.assertAlmostEqual(t.evaluate(36/24)["rotation"],0)
        # Changing a single cue frame preserves independent timing offsets.
        revised=copy.deepcopy(self.recipe)
        revised["performance"]["cues"][0]["frame"]=20
        s=Scene(self.file(revised,"retimed.json"))
        self.assertEqual(s.frame(16).getpixel((7,7))[:3],(255,0,0))
        self.assertEqual(s.frame(17).getpixel((7,7))[:3],(0,128,0))
        self.assertAlmostEqual(s.ids["arm"]["track"].evaluate(20/24)["rotation"],30)
        self.assertEqual(s.frame(24).getpixel((7,19))[:3],(0,0,255))

    def test_reject_ambiguity_invalid_ranges_and_existing_schedule(self):
        edits=[
            lambda p:p["cues"][0].update(frame=True),
            lambda p:p["cues"][0].update(blend_frames=19),
            lambda p:p["cues"][0]["cels"]["brows"].update(offset_frames=-19),
            lambda p:p["cues"][0]["cels"]["mouth"].update(state="not-a-state"),
            lambda p:p["cues"][1]["cels"]["brows"].update(offset_frames=-21),
            lambda p:p["cues"][1].update(frame=18),
            lambda p:p["cues"][0].update(pose="missing"),
            lambda p:p["cues"][1].update(malformed=True),
        ]
        for edit in edits:
            r=copy.deepcopy(self.recipe)
            edit(r["performance"])
            with self.subTest(r=r),self.assertRaises(ValueError):
                compile_acting(self.base,r)
        r=copy.deepcopy(self.recipe)
        r["beats"]=[{"at":18/24,"pose":"rest"}]
        with self.assertRaises(ValueError):
            compile_acting(self.base,r)
        base=copy.deepcopy(self.base)
        base["layers"][1]["cels"]=[{"t":0,"asset":base["layers"][1].pop("asset")}]
        with self.assertRaises(ValueError):
            compile_acting(base,self.recipe)

    def test_mismatched_art_cannot_publish(self):
        Image.new("RGBA",(7,8),"green").save(self.root/"raised.png")
        with self.assertRaisesRegex(ValueError,"matching dimensions"):
            self.file()
        self.assertFalse((self.root/"out.json").exists())
        # A mismatched replacement at frame 0 must also fail, even though
        # that original artwork would not appear in the compiled schedule.
        recipe={"version":1,"performance":{
            "states":{"brows":{"raise":"raised.png"}},
            "cues":[{"frame":0,"cels":{"brows":{"state":"raise"}}}]}}
        with self.assertRaisesRegex(ValueError,"matching dimensions"):
            self.file(recipe)
        self.assertFalse((self.root/"out.json").exists())
