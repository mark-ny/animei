"""Animated prop-local contacts through actual independently solved fingertips."""
import copy
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

from anime_engine.acting import compile_acting
from anime_engine.core import Scene
from anime_engine.rig import point
from test_contacts import load_scene

DEMO = Path(__file__).resolve().parents[1] / "examples" / "pinch_grip_demo.py"
spec = importlib.util.spec_from_file_location("pinch_demo", DEMO)
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class FollowContactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = demo.make(self.temp.name)
        import json
        self.base = json.loads((self.root/"base.json").read_text())
        self.recipe = json.loads((self.root/"acting.json").read_text())

    def compiled(self, recipe=None):
        return load_scene(compile_acting(self.base, recipe or self.recipe),
                          self.root, "compiled.json")

    def test_two_fingers_follow_translating_rotating_prop_and_release(self):
        original = copy.deepcopy(self.base)
        before = Scene(self.root/"base.json")
        after = self.compiled()
        self.assertEqual(original, self.base)
        self.assertEqual(after.ids["prop"]["track"].channels, before.ids["prop"]["track"].channels)
        baseline_gap, solved_gap = [], []
        for i in range(49):
            t=i/24
            old=before.world_matrices(t)[0]
            new=after.world_matrices(t)[0]
            self.assertEqual(new["prop"],old["prop"])
            w=0 if not 4<=i<=44 else min(1,(i-4)/8,(44-i)/8)
            w=w*w*(3-2*w)
            for digit, side, bend in (("index",-1,1),("thumb",1,-1)):
                anchor=point(new[digit+"_anchor"],0,0)
                expected=tuple(a+(b-a)*w for a,b in zip(point(old[digit+"_target"],0,0),anchor))
                solved=point(new[digit+"_tip"],0,0)
                self.assertLess(math.dist(expected,solved),1e-6)
                upper_x,upper_y=point(new[digit+"_upper"],0,0)
                lower_x,lower_y=point(new[digit+"_lower"],0,0)
                self.assertAlmostEqual(math.dist((upper_x,upper_y),(lower_x,lower_y)),48)
                self.assertAlmostEqual(math.dist((lower_x,lower_y),solved),38)
                if w == 1:
                    baseline_gap.append(math.dist(point(old[digit+"_tip"],0,0),anchor))
                    solved_gap.append(math.dist(solved,anchor))
                    upper=math.atan2(new[digit+"_upper"][1],new[digit+"_upper"][0])
                    lower=math.atan2(new[digit+"_lower"][1],new[digit+"_lower"][0])
                    relative=math.degrees(math.atan2(math.sin(lower-upper),math.cos(lower-upper)))
                    self.assertTrue(0 <= relative * bend <= 145)
        self.assertGreater(max(baseline_gap),20)
        self.assertLess(max(solved_gap),1e-6)

    def test_invalid_follow_and_joint_limits(self):
        bads=[
            {"follow":{"layer":"missing","point":[0,0]}},
            {"follow":{"layer":"index_tip","point":[0,0]}},
            {"follow":{"layer":"thumb_target","point":[0,0]}},
            {"follow":{"layer":"prop","point":[True,0]}},
            {"follow":{"layer":"prop","point":[0,0]}, "point":[0,0]},
            {"follow":{"layer":"prop","point":[1000,0]}},
            {"joint_limits":{"lower":[0,1]}},
            {"joint_limits":{"lower":[100,0]}},
            {"joint_limits":{"wrist":[0,120]}},
        ]
        for changes in bads:
            with self.subTest(changes=changes):
                recipe=copy.deepcopy(self.recipe)
                recipe["contacts"][0].update(changes)
                with self.assertRaises(ValueError): self.compiled(recipe)


if __name__ == "__main__": unittest.main()
