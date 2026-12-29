import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from anime_engine.acting import compile_acting
from anime_engine.core import Scene, Track
from anime_engine.rig import point


def scene_fixture():
    # A nonzero parent pivot, animated scale/rotation/translation, and
    # an authored target path expose incorrect local/world conversions.
    return {
        "version": 1,
        "canvas": {"width": 160, "height": 160, "fps": 12, "duration": 4},
        "camera": {"keyframes": [{"t": 4, "x": 40, "scale": 1.2}]},
        "layers": [
            {"id": "root", "pivot": [5, 7],
             "transform": {"x": 80, "y": 70, "rotation": -10, "scale": .9},
             "keyframes": [{"t": 4, "x": 92, "y": 73, "rotation": 14, "scale": 1.1}]},
            {"id": "upper", "parent": "root", "transform": {"x": 8, "y": 1}},
            {"id": "lower", "parent": "upper", "transform": {"x": 24}},
            {"id": "target", "parent": "root",
             "transform": {"x": 27, "y": 19, "rotation": 10},
             "keyframes": [{"t": 4, "x": 31, "y": 17, "rotation": 60, "opacity": .5}]},
            {"id": "tip", "parent": "lower", "transform": {"x": 20}},
        ],
        "ik": [{"upper": "upper", "lower": "lower", "target": "target",
                "upper_length": 24, "lower_length": 20, "bend": 1}],
    }


def load_scene(data, directory, name):
    path = directory / name
    path.write_text(json.dumps(data))
    return Scene(path)


class ContactTests(unittest.TestCase):
    def assertPoint(self, p, q, tolerance=1e-6):
        self.assertLessEqual(math.dist(p, q), tolerance)

    def test_capture_lock_under_rotating_scaled_pivot_and_camera(self):
        base = scene_fixture()
        original = copy.deepcopy(base)
        recipe = {"version": 1, "contacts": [{"target": "target", "start": 1, "end": 3}]}
        recipe_copy = copy.deepcopy(recipe)
        result = compile_acting(base, recipe)
        self.assertEqual(base, original)
        self.assertEqual(recipe, recipe_copy)
        self.assertEqual(compile_acting(base, recipe), result)
        self.assertEqual(result["camera"], base["camera"])
        self.assertEqual(result["layers"][:3], base["layers"][:3])
        self.assertEqual(result["layers"][4], base["layers"][4])
        self.assertIn({"t": 4, "rotation": 60, "opacity": .5}, result["layers"][3]["keyframes"])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            before = load_scene(base, root, "base.json")
            after = load_scene(result, root, "out.json")
            anchor = point(before.world_matrices(1)[0]["target"], 0, 0)
            baseline_movement = math.dist(
                point(before.world_matrices(3)[0]["tip"], 0, 0), anchor
            )
            self.assertGreater(baseline_movement, 10)
            for i in range(49):
                t = i / 12
                w_old = before.world_matrices(t)[0]
                w_new = after.world_matrices(t)[0]
                if 12 <= i <= 36:
                    self.assertPoint(point(w_new["tip"], 0, 0), anchor)
                    self.assertPoint(point(w_new["target"], 0, 0), anchor)
                else:
                    self.assertPoint(point(w_old["tip"], 0, 0), point(w_new["tip"], 0, 0))
                for prop in ("rotation", "opacity"):
                    self.assertEqual(
                        before.ids["target"]["track"].evaluate(t)[prop],
                        after.ids["target"]["track"].evaluate(t)[prop],
                    )

    def test_world_explicit_anchor_and_smooth_fades_after_secondary(self):
        base = scene_fixture()
        recipe = {"version": 1,
                  "secondary": [{"layer": "root", "channel": "y", "amplitude": 2, "period": 1.5}],
                  "contacts": [{"target": "target", "start": .5, "end": 3.5,
                                "point": [105, 82], "fade_in": .5, "fade_out": .5}]}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            before = load_scene(compile_acting(base, {"version": 1, "secondary": recipe["secondary"]}), root, "base.json")
            after = load_scene(compile_acting(base, recipe), root, "out.json")
            anchor = (105, 82)
            for i in range(49):
                t = i / 12
                authored = point(before.world_matrices(t)[0]["target"], 0, 0)
                actual = point(after.world_matrices(t)[0]["tip"], 0, 0)
                weight = 0. if i < 6 or i > 42 else min(1., (i-6)/6, (42-i)/6)
                weight = weight * weight * (3 - 2 * weight)
                expected = tuple(a + (b-a)*weight for a, b in zip(authored, anchor))
                self.assertPoint(actual, expected)

    def test_nested_contacts_recompute_parent_after_ancestor_solve(self):
        base = scene_fixture()
        base["layers"].extend([
            {"id": "finger_upper", "parent": "lower", "transform": {"x": 20}},
            {"id": "finger_lower", "parent": "finger_upper", "transform": {"x": 15}},
            {"id": "finger_target", "parent": "lower", "transform": {"x": 40, "y": 5}},
            {"id": "finger_tip", "parent": "finger_lower", "transform": {"x": 15}},
        ])
        base["ik"].append({"upper": "finger_upper", "lower": "finger_lower",
                           "target": "finger_target", "upper_length": 15, "lower_length": 15})
        # Deliberately author the deeper lock first.
        recipe = {"version": 1, "contacts": [
            {"target": "finger_target", "start": 1, "end": 3},
            {"target": "target", "start": 1, "end": 3},
        ]}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old = load_scene(base, root, "old.json")
            new = load_scene(compile_acting(base, recipe), root, "new.json")
            w = old.world_matrices(1)[0]
            anchor1 = point(w["target"], 0, 0)
            anchor2 = point(w["finger_target"], 0, 0)
            for i in range(12, 37):
                w = new.world_matrices(i / 12)[0]
                self.assertPoint(point(w["tip"], 0, 0), anchor1)
                self.assertPoint(point(w["finger_tip"], 0, 0), anchor2)

    def test_unreachable_fails_instead_of_sliding(self):
        base = scene_fixture()
        with self.assertRaisesRegex(ValueError, r"target: unreachable locked contact at frame 0"):
            compile_acting(base, {"version": 1, "contacts": [
                {"target": "target", "start": 0, "end": 2, "point": [150, 150]}
            ]})
        # The anchor initially fits, then root travel pulls it out of reach.
        base["layers"][0]["keyframes"] = [{"t": 4, "x": 200}]
        with self.assertRaisesRegex(ValueError, r"unreachable locked contact at frame"):
            compile_acting(base, {"version": 1, "contacts": [
                {"target": "target", "start": 0, "end": 4}
            ]})

    def test_reject_ambiguous_non_frame_and_overlapping_intervals(self):
        base = scene_fixture()
        pin = {"target": "target", "start": 1, "end": 3}
        for bad, pattern in [
            ([dict(pin, target="upper")], "exactly one"),
            ([dict(pin, start=1.01)], "frame-aligned"),
            ([dict(pin, fade_in=1, fade_out=1)], "fully locked"),
            ([pin, dict(pin, start=3, end=4)], "overlap"),
            ([dict(pin, point=None)], "contact point"),
        ]:
            with self.subTest(pattern=pattern):
                with self.assertRaisesRegex(ValueError, pattern):
                    compile_acting(base, {"version": 1, "contacts": bad})
        base["canvas"].update(duration=300, fps=60)
        with self.assertRaisesRegex(ValueError, "keyframe budget"):
            compile_acting(base, {"version": 1, "contacts": [pin]})


if __name__ == "__main__":
    unittest.main()
