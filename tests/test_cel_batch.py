import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageDraw
from anime_engine import cel_batch as batch
from anime_engine.core import Scene
from anime_engine.project_history import _digest


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def drawing(path, tip, color, size):
    im = Image.new("RGBA", size)
    d = ImageDraw.Draw(im)
    d.rectangle((8, 3, 15, 11), fill="#ba9867")
    d.polygon([(8, 9), (15, 9), (tip + 2, size[1]-4), (tip - 2, size[1]-4)], fill=color)
    im.save(path)
    return im.tobytes()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CelBatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "source"; self.src.mkdir()
        self.candidates = self.root / "drawings"; self.candidates.mkdir()
        self.req = {"version": 1, "start": 4, "end": 6, "layers": [
            {"layer": "eyeline", "pins": [{"id": "pin-a", "point": [11, 6]}]},
            {"layer": "brow", "pins": [{"id": "pin-b", "point": [11, 6]}]}]}
        rows = []
        self.sizes = ((28, 36), (24, 18))
        for i, (req, size) in enumerate(zip(self.req["layers"], self.sizes), 1):
            prefix = f"{i:02d}"
            color = "#367caa" if i == 1 else "#b36f47"
            drawing(self.src / (prefix+"a.png"), 5, color, size)
            drawing(self.src / (prefix+"b.png"), 20, color, size)
            drawing(self.candidates / (prefix+".png"), 13, color, size)
            rows.append({"id": req["layer"], "parent": "head", "z": i,
                         "transform": {"x": i*30, "y": i*11},
                         "cels": [{"t": 0, "asset": prefix+"a.png"},
                                  {"t": .3, "asset": prefix+"a.png"},
                                  {"t": .6, "asset": prefix+"b.png"},
                                  {"t": 1.2, "asset": prefix+"a.png"}]})
        Image.new("RGBA", (6, 8), "#aaf050").save(self.src / "other.png")
        self.doc = {"version": 1, "canvas": {"width": 144, "height": 112, "fps": 10, "duration": 1.2},
                    "camera": {"transform": {"scale": 1}, "keyframes": [{"t": 0, "scale": 1}, {"t": 1.2, "scale": 1.1}]},
                    "layers": [{"id": "head", "pivot": [12, 9], "transform": {"x": 24, "y": 15},
                                "keyframes": [{"t": 0, "rotation": 0}, {"t": 1.2, "rotation": 10}]},
                               *rows, {"id": "other", "asset": "other.png", "z": 4}]}
        self.scene = self.src / "scene.json"; write(self.scene, self.doc)
        self.request = self.root / "request.json"; write(self.request, self.req)
        self.guide = self.root / "guide"; self.review = self.root / "review"; self.out = self.root / "result"

    def prepare(self):
        return batch.prepare(self.scene, self.request, self.guide)

    def preview(self):
        self.prepare()
        return batch.plan(self.scene, self.guide, self.candidates, self.review)

    def apply(self, plan):
        return batch.apply(self.scene, self.guide, self.candidates, self.review / batch.PLAN_NAME,
                           self.out, plan["sha256"])

    def test_edit_both_layers_in_one_exact_native_revision(self):
        source = {p.name: sha(p) for p in self.src.iterdir()}
        guide = self.prepare()
        original = Scene(self.scene)
        self.assertEqual(guide, batch.prepare(self.scene, self.request, self.root/"guide2"))
        self.assertEqual(guide["sha256"], _digest({k:v for k,v in guide.items() if k!="sha256"}))
        self.assertEqual([c["frame"] for c in guide["context"]], [3, 4, 6])
        for c in guide["context"]:
            native = original.frame(c["frame"])
            with Image.open(self.guide/c["file"]) as img:
                self.assertEqual(img.tobytes(), native.tobytes())
            self.assertEqual(c["native_rgba_sha256"], hashlib.sha256(native.tobytes()).hexdigest())
            self.assertIsNotNone(c["detail_bounds"])
        for tr, size in zip(guide["tracks"], self.sizes):
            slot = tr["slot"]
            self.assertEqual(tr["exposure"]["local_size"], list(size))
            with zipfile.ZipFile(self.guide/slot/"onion-skin.ora") as z:
                stack = ET.fromstring(z.read("stack.xml")).find("stack").findall("layer")
                self.assertEqual(len(stack), 6)
                refs = [Image.open(io.BytesIO(z.read(r.get("src")))).convert("RGBA") for r in stack[-2:]]
                for im, name in zip(refs, (slot+"b.png", slot+"a.png")):
                    self.assertEqual(im.tobytes(), Image.open(self.src/name).convert("RGBA").tobytes())
                self.assertTrue(all(r.get("visibility")=="hidden" for r in stack[-2:]))
        plan = batch.plan(self.scene, self.guide, self.candidates, self.review)
        self.assertEqual(self.apply(plan), plan)
        result = Scene(self.out/"scene.json")
        self.assertEqual({p.name: sha(p) for p in self.src.iterdir()}, source)
        for name, h in source.items():
            if name != "scene.json":
                self.assertEqual(sha(self.out/name), h)
        for r in plan["tracks"]:
            candidate = r["exposure"]["candidate"]
            self.assertEqual(candidate["sha256"], sha(self.candidates/(r["slot"]+".png")))
            self.assertEqual(sha(self.out/candidate["asset"]), candidate["sha256"])
            self.assertEqual(r["exposure"]["terminal_asset"], r["slot"]+"a.png")
        revised = json.loads((self.out/"scene.json").read_text())
        self.assertEqual(revised["layers"][0], self.doc["layers"][0])
        self.assertEqual(revised["layers"][-1], self.doc["layers"][-1])
        for f in range(original.frames):
            self.assertEqual(original.world_matrices(f/10), result.world_matrices(f/10))
            self.assertEqual(original.camera.evaluate(f/10), result.camera.evaluate(f/10))
            self.assertEqual(original.frame(f).tobytes() != result.frame(f).tobytes(), f in (4, 5))
            for layer in ("eyeline", "brow"):
                a = original.frame(f, layer_ids=[layer], transparent=True).tobytes()
                b = result.frame(f, layer_ids=[layer], transparent=True).tobytes()
                self.assertEqual(a != b, f in (4, 5))
        with self.assertRaises(ValueError):
            self.apply(plan)

    def test_failed_second_candidate_does_not_publish_first(self):
        self.prepare()
        (self.candidates/"02.png").unlink()
        with self.assertRaises((ValueError, OSError)):
            batch.plan(self.scene, self.guide, self.candidates, self.review)
        self.assertFalse(self.review.exists())
        Image.new("RGBA", self.sizes[1], "#aabbaa").save(self.candidates/"02.png")
        with self.assertRaises(ValueError):
            batch.plan(self.scene, self.guide, self.candidates, self.review)
        self.assertFalse(self.review.exists())

    def test_context_or_any_guide_tamper_rejected(self):
        self.prepare()
        for name in ("shot-context.png", "context-00004.png", "02/onion-skin.ora"):
            p = self.guide/name; original = p.read_bytes(); p.write_bytes(original+b"changed")
            with self.assertRaises(ValueError):
                batch.plan(self.scene, self.guide, self.candidates, self.review)
            p.write_bytes(original)
        self.assertFalse(self.review.exists())

    def test_revision_source_changed(self):
        self.prepare()
        drawing(self.src/"02b.png", 18, "#b36f47", self.sizes[1])
        with self.assertRaises(ValueError):
            batch.plan(self.scene, self.guide, self.candidates, self.review)
        self.assertFalse(self.review.exists())

    def test_invalid_layer_or_interval(self):
        original = list(self.req["layers"])
        for layers in (original[:1], [original[0], original[0]], [original[0], {"layer": "other", "pins": original[1]["pins"]}]):
            self.req["layers"] = layers
            write(self.request, self.req)
            with self.assertRaises(ValueError): self.prepare()
        self.req["layers"] = original
        self.req["end"] = 11
        write(self.request, self.req)
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.guide.exists())

    def test_review_approval_binds_every_candidate_and_native_board(self):
        plan = self.preview()
        before = (self.candidates/"02.png").read_bytes()
        drawing(self.candidates/"02.png", 14, "#b36f47", self.sizes[1])
        with self.assertRaises(ValueError): self.apply(plan)
        (self.candidates/"02.png").write_bytes(before)
        p = self.review/"before-after"/"comparison.png"
        data = p.read_bytes(); p.write_bytes(data+b"tamper")
        with self.assertRaises(ValueError): self.apply(plan)
        p.write_bytes(data)
        with self.assertRaises(ValueError):
            batch.apply(self.scene, self.guide, self.candidates, self.review/batch.PLAN_NAME,
                        self.out, "x"*64)
        self.assertFalse(self.out.exists())

    def test_nested_asset_symlink_rejected(self):
        self.prepare()
        p = self.candidates/"02.png"
        valid = self.root/"real.png"; p.rename(valid); p.symlink_to(valid)
        with self.assertRaises((ValueError, OSError)):
            batch.plan(self.scene, self.guide, self.candidates, self.review)
        self.assertFalse(self.review.exists())


if __name__ == "__main__":
    unittest.main()
