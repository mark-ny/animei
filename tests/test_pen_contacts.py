"""Moving prop landmark contact is tested through the real scene IK evaluator."""
import copy
import math
from pathlib import Path
import tempfile
import unittest

from anime_engine.acting import compile_acting
from anime_engine.rig import point
from test_contacts import load_scene, scene_fixture


class PenContactTests(unittest.TestCase):
    def setUp(self):
        self.base = scene_fixture()
        # The wrist target rotates while the pen landmark lies 10px away.
        # Parent also rotates/scales and has a nonzero pivot.
        self.base["layers"].append({"id": "nib", "parent": "target",
                                    "transform": {"x": 8, "y": 6}})
        self.pin = {
            "target": "target", "start": 1, "end": 3, "offset": [8, 6],
            "path": [{"t": 1, "point": [101, 83]},
                     {"t": 2, "point": [111, 87], "ease": "smooth"},
                     {"t": 3, "point": [108, 95], "ease": "linear"}],
        }

    def test_landmark_trace_under_rotating_scaled_parent_and_grip(self):
        original = copy.deepcopy(self.base)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            before = load_scene(self.base, root, "base.json")
            after = load_scene(compile_acting(self.base, {"version": 1, "contacts": [self.pin]}),
                               root, "compiled.json")
            self.assertEqual(self.base, original)
            for i in range(49):
                t = i / 12
                old = before.world_matrices(t)[0]
                new = after.world_matrices(t)[0]
                wrist_gap = math.dist(point(new["tip"], 0, 0), point(new["target"], 0, 0))
                self.assertLess(wrist_gap, 1e-6)
                if 12 <= i <= 24:
                    w = (i-12)/12
                    w = w*w*(3-2*w)
                    expected = (101+10*w, 83+4*w)
                elif 24 < i <= 36:
                    w = (i-24)/12
                    expected = (111-3*w, 87+8*w)
                else:
                    expected = point(old["nib"], 0, 0)
                self.assertLess(math.dist(point(new["nib"], 0, 0), expected), 1e-6)
                self.assertEqual(before.ids["target"]["track"].evaluate(t)["rotation"],
                                 after.ids["target"]["track"].evaluate(t)["rotation"])
                self.assertEqual(new["nib"][:4], old["nib"][:4])
            # The wrist is not the pen nib: placing it on the path is incorrect.
            w = after.world_matrices(2)[0]
            self.assertGreater(math.dist(point(w["tip"], 0, 0), (111, 87)), 5)

    def test_captured_offset_anchor_and_fades(self):
        pin = {"target": "target", "start": .5, "end": 3.5, "offset": [8, 6],
               "fade_in": .5, "fade_out": .5}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            before = load_scene(self.base, root, "base.json")
            after = load_scene(compile_acting(self.base, {"version": 1, "contacts": [pin]}),
                               root, "compiled.json")
            anchor = point(before.world_matrices(.5)[0]["nib"], 0, 0)
            for i in range(49):
                t = i/12
                w = 0 if i < 6 or i > 42 else min(1, (i-6)/6, (42-i)/6)
                w = w*w*(3-2*w)
                authored = point(before.world_matrices(t)[0]["nib"], 0, 0)
                expected = tuple(a+(b-a)*w for a,b in zip(authored,anchor))
                actual = point(after.world_matrices(t)[0]["nib"], 0, 0)
                self.assertLess(math.dist(actual, expected), 1e-6)

    def test_offset_unreachable_reports_actual_wrist_failure(self):
        # The desired landmark is near the shoulder but its 300px offset
        # would demand an unreachable wrist position.
        pin = dict(self.pin, offset=[300, 0])
        with self.assertRaisesRegex(ValueError, "unreachable locked contact at frame 12"):
            compile_acting(self.base, {"version": 1, "contacts": [pin]})

    def test_invalid_paths_are_rejected(self):
        for patch, message in [
            ({"point": [1, 2]}, "mutually exclusive"),
            ({"offset": [1]}, "offset must be"),
            ({"path": []}, "2-2048"),
            ({"path": [{"t": 1.1, "point": [100, 80]}, {"t": 3, "point": [108,95]}]}, "frame-aligned"),
            ({"path": self.pin["path"][1:]}, "span the full"),
            ({"path": [self.pin["path"][0], self.pin["path"][0], self.pin["path"][-1]]}, "increase strictly"),
            ({"path": [self.pin["path"][0], dict(self.pin["path"][-1], ease="hold")]}, "continuous easing"),
            ({"path": [self.pin["path"][0], dict(self.pin["path"][-1], point=[float("nan"), 1])]}, "finite number"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                compile_acting(self.base, {"version": 1, "contacts": [dict(self.pin, **patch)]})


if __name__ == "__main__":
    unittest.main()
