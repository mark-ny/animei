import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image

from anime_engine.preflight import inspect_resources


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        im = Image.new("RGBA", (32, 64))
        im.paste((200, 100, 40, 255), (3, 4, 8, 9))
        im.save(self.root/"sparse.png")
        Image.new("RGBA", (32, 64), (3, 4, 5, 255)).save(self.root/"opaque.png")
        self.scene = {
            "version": 1, "canvas": {"width": 32, "height": 64, "fps": 12, "duration": 1},
            "layers": [{"id": "base", "asset": "opaque.png"},
                       {"id": "cel", "cels": [{"t": 0, "asset": "sparse.png"},
                                             {"t": .5, "asset": "opaque.png"}]},
                       {"id": "shared", "asset": "sparse.png"}],
        }
        self.write("a.json", self.scene)
        self.write("b.json", self.scene)

    def write(self, name, data):
        path = self.root/name
        path.write_text(json.dumps(data))
        return path

    def test_scene_unique_asset_and_transparent_margin(self):
        report = inspect_resources(self.root/"a.json")
        source = report["sources"][0]
        self.assertEqual(source["unique_assets"], 2)
        self.assertEqual(source["decoded_rgba_bytes"], 2*32*64*4)
        self.assertEqual(source["outside_alpha_bounds_bytes"], (32*64-25)*4)
        sparse, opaque = source["assets"]
        self.assertEqual(sparse["alpha_bounds"], [3, 4, 8, 9])
        self.assertEqual(sparse["layers"], ["cel", "shared"])
        self.assertEqual(opaque["layers"], ["base", "cel"])
        self.assertEqual(report["peak"]["tracked_bytes"], 3*32*64*4)
        self.assertIsNone(report["within_tracked_budget"])

    def test_project_overlapping_same_and_distinct_sources(self):
        project = self.write("p.json", {
            "version": 1, "canvas": {"width": 32, "height": 64, "fps": 12},
            "shots": [{"id": "a", "scene": "a.json", "end": 6},
                      {"id": "b", "scene": "a.json", "end": 6, "dissolve": 2},
                      {"id": "c", "scene": "b.json", "end": 6, "dissolve": 2}]})
        report = inspect_resources(project, scope="project", cache_mib=2, max_tracked_mib=3)
        self.assertEqual(report["frames"], 14)
        self.assertEqual(len(report["sources"]), 2)
        intervals = report["intervals"]
        self.assertEqual([(x["start"], x["end"]) for x in intervals],
                         [(0,4), (4,6), (6,8), (8,10), (10,14)])
        self.assertEqual(intervals[1]["simultaneous_source_rgba_bytes"], 2*32*64*4)
        # Distinct scenes decode shared files independently.
        self.assertEqual(intervals[3]["simultaneous_source_rgba_bytes"], 4*32*64*4)
        self.assertEqual(report["peak"]["tracked_bytes"], 7*32*64*4+2*1024**2)
        self.assertTrue(report["within_tracked_budget"])
        self.assertFalse(inspect_resources(project, scope="project", cache_mib=2,
                                           max_tracked_mib=2)["within_tracked_budget"])

    def test_cli_readonly_budget_exit_and_invalid_scene(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        command = [sys.executable, "-m", "anime_engine.preflight", str(self.root/"a.json"),
                   "--cache-mib", "1", "--max-tracked-mib", "1"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertFalse(json.loads(result.stdout)["within_tracked_budget"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.scene["layers"][0]["asset"] = "../missing.png"
        self.write("bad.json", self.scene)
        result = subprocess.run([sys.executable, "-m", "anime_engine.preflight",
                                 str(self.root/"bad.json")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing or out-of-project", result.stderr)
        self.assertFalse(result.stdout)

if __name__ == "__main__":
    unittest.main()
