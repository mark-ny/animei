import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageDraw
from anime_engine import cel_inbetween as c
from anime_engine.core import Scene
from anime_engine.project_history import _digest


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def drawing(path, tip, color=(68, 124, 150, 255)):
    im = Image.new("RGBA", (28, 36))
    d = ImageDraw.Draw(im)
    d.rectangle((9, 5, 17, 15), fill="#ba9867")
    d.polygon([(9, 12), (17, 12), (tip + 3, 31), (tip - 3, 31)], fill=color)
    im.save(path)
    return im.tobytes()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CelInbetweenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "source"; self.src.mkdir()
        drawing(self.src / "a.png", 5)
        drawing(self.src / "b.png", 23)
        self.candidate = self.root / "new.png"
        drawing(self.candidate, 14)
        Image.new("RGBA", (8, 8), "#aa5040").save(self.src / "other.png")
        self.doc = {"version": 1, "canvas": {"width": 96, "height": 100, "fps": 10, "duration": 1.2},
                    "camera": {"transform": {"scale": 1}, "keyframes": [{"t": 0, "scale": 1}, {"t": 1.2, "scale": 1.1}]},
                    "layers": [{"id": "arm", "pivot": [12, 9], "transform": {"x": 36, "y": 25},
                                "keyframes": [{"t": 0, "rotation": 0}, {"t": 1.2, "rotation": 25}]},
                               {"id": "hand", "parent": "arm", "z": 1,
                                "cels": [{"t": 0, "asset": "a.png"}, {"t": .2, "asset": "a.png"},
                                         {"t": .6, "asset": "b.png"}, {"t": 1.2, "asset": "a.png"}]},
                               {"id": "other", "asset": "other.png", "transform": {"x": 70, "y": 58}, "z": 2}]}
        self.scene = self.src / "scene.json"; write(self.scene, self.doc)
        self.req = {"version": 1, "layer": "hand", "start": 4, "end": 6,
                    "pins": [{"id": "wrist", "point": [13, 9]}]}
        self.request = self.root / "request.json"; write(self.request, self.req)
        self.handoff = self.root / "handoff"; self.review = self.root / "review"

    def prepare(self):
        return c.prepare(self.scene, self.request, self.handoff)

    def preview(self):
        self.prepare()
        return c.plan(self.scene, self.handoff, self.candidate, self.review)

    def test_editable_deterministic_ora_and_native_revision(self):
        before = {p.name: sha(p) for p in self.src.iterdir()}
        handoff = self.prepare()
        self.assertEqual(handoff["exposure"]["local_size"], [28, 36])
        self.assertEqual(handoff["exposure"]["preview_frames"], [3, 4, 5, 6])
        self.assertEqual(handoff["sha256"], _digest({k:v for k,v in handoff.items() if k != "sha256"}))
        repeat = c.prepare(self.scene, self.request, self.root / "handoff2")
        self.assertEqual(handoff, repeat)
        with zipfile.ZipFile(self.handoff / "onion-skin.ora") as z:
            self.assertEqual(z.namelist()[0], "mimetype")
            self.assertEqual(z.read("mimetype"), b"image/openraster")
            xml = ET.fromstring(z.read("stack.xml"))
            rows = xml.find("stack").findall("layer")
            self.assertEqual(len(rows), 6)
            self.assertEqual([r.get("visibility") for r in rows], ["visible"] * 4 + ["hidden"] * 2)
            ims = [Image.open(io.BytesIO(z.read(r.get("src")))).convert("RGBA") for r in rows]
            self.assertEqual(ims[0].getchannel("A").getextrema(), (0, 0))
            for image, source in zip(ims[4:], ("b.png", "a.png")):
                with Image.open(self.src / source) as orig:
                    self.assertEqual(image.tobytes(), orig.convert("RGBA").tobytes())
            merged = Image.new("RGBA", (28, 36))
            for im in reversed(ims[:4]):
                merged.alpha_composite(im)
            with Image.open(io.BytesIO(z.read("mergedimage.png"))) as actual:
                self.assertEqual(actual.tobytes(), merged.tobytes())
            self.assertNotEqual(ims[2].tobytes(), ims[3].tobytes())
        plan = c.plan(self.scene, self.handoff, self.candidate, self.review)
        self.assertEqual(plan["exposure"]["candidate"]["sha256"], sha(self.candidate))
        out = self.root / "revision"
        applied = c.apply(self.scene, self.handoff, self.candidate, self.review / "insert-plan.json", out, plan["sha256"])
        self.assertEqual(plan, applied)
        a, b = Scene(self.scene), Scene(out / "scene.json")
        for frame in range(a.frames):
            self.assertEqual(a.world_matrices(frame/10), b.world_matrices(frame/10))
            self.assertEqual(a.camera.evaluate(frame/10), b.camera.evaluate(frame/10))
            self.assertEqual(a.frame(frame).tobytes() == b.frame(frame).tobytes(), frame not in (4, 5))
        result = json.loads((out / "scene.json").read_text())
        events = result["layers"][1]["cels"]
        self.assertIn({"t": .2, "asset": "a.png"}, events)
        self.assertIn({"t": 1.2, "asset": "a.png"}, events)
        self.assertEqual({p.name: sha(p) for p in self.src.iterdir()}, before)
        for name in ("a.png", "b.png", "other.png"):
            self.assertEqual(sha(out / name), before[name])
        self.assertEqual(sha(out / plan["exposure"]["candidate"]["asset"]), sha(self.candidate))
        with self.assertRaises(ValueError):
            c.apply(self.scene, self.handoff, self.candidate, self.review / "insert-plan.json", out, plan["sha256"])

    def test_refuse_outside_frame_and_nonchanging_neighbors(self):
        for start, end in ((0, 6), (4, 12), (1, 9), (2, 3)):
            self.req.update(start=start, end=end)
            write(self.request, self.req)
            with self.assertRaises(ValueError):
                self.prepare()
            self.assertFalse(self.handoff.exists())

    def test_reject_matte_or_misaligned_pins(self):
        self.req["pins"] = [{"id": "off-art", "point": [25, 5]}]
        write(self.request, self.req)
        with self.assertRaises(ValueError):
            self.prepare()
        self.req["pins"] = [{"id": "wrist", "point": [13, 9]}]
        write(self.request, self.req)
        self.doc["layers"][2]["alpha_matte"] = "hand"
        write(self.scene, self.doc)
        with self.assertRaises(ValueError):
            self.prepare()

    def test_candidate_size_duplicate_blank_wrong_pin_and_symlink(self):
        self.prepare()
        images = [(Image.new("RGBA", (20, 20)), "wrong.png"),
                  (Image.new("RGBA", (28, 36)), "blank.png"),
                  (Image.new("RGBA", (28, 36), "#36424e"), "flattened.png")]
        wrong = Image.new("RGBA", (28, 36)); ImageDraw.Draw(wrong).rectangle((20, 20, 24, 26), fill="#35434a")
        images.append((wrong, "off-pin.png"))
        for im, name in images:
            p = self.root / name; im.save(p)
            with self.assertRaises(ValueError):
                c.plan(self.scene, self.handoff, p, self.review)
            self.assertFalse(self.review.exists())
        with self.assertRaises(ValueError):
            c.plan(self.scene, self.handoff, self.src / "a.png", self.review)
        link = self.root / "link.png"; link.symlink_to(self.candidate)
        with self.assertRaises((ValueError, OSError)):
            c.plan(self.scene, self.handoff, link, self.review)

    def test_tampered_guide_and_stale_source_rejected(self):
        self.prepare()
        path = self.handoff / "onion-skin.ora"
        raw = path.read_bytes()
        path.write_bytes(raw + b"bytes")
        with self.assertRaises(ValueError):
            c.plan(self.scene, self.handoff, self.candidate, self.review)
        path.write_bytes(raw)
        drawing(self.src / "b.png", 20)
        with self.assertRaises(ValueError):
            c.plan(self.scene, self.handoff, self.candidate, self.review)
        self.assertFalse(self.review.exists())

    def test_reviewed_native_image_tampering_rejected(self):
        plan = self.preview()
        image = self.review / "before-after/comparison.png"
        raw = image.read_bytes()
        image.write_bytes(raw + b"tamper")
        with self.assertRaises(ValueError):
            c.apply(self.scene, self.handoff, self.candidate, self.review / "insert-plan.json",
                    self.root / "bad", plan["sha256"])
        self.assertFalse((self.root / "bad").exists())

    def test_exact_approval_and_changed_candidate(self):
        plan = self.preview()
        with self.assertRaises(ValueError):
            c.apply(self.scene, self.handoff, self.candidate, self.review / "insert-plan.json", self.root / "bad", "x"*64)
        drawing(self.candidate, 15)
        with self.assertRaises(ValueError):
            c.apply(self.scene, self.handoff, self.candidate, self.review / "insert-plan.json", self.root / "bad", plan["sha256"])
        self.assertFalse((self.root / "bad").exists())


if __name__ == "__main__":
    unittest.main()
