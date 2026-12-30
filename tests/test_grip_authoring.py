import json
import math
from pathlib import Path
import tempfile
import unittest

from anime_engine.authoring import make_rig
from anime_engine.core import Scene
from anime_engine.paint import paint


class GripAuthoringTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.out=self.root/"art"
        src=self.root/"art.json"
        src.write_text(json.dumps({"width":64,"height":64,"supersampling":1,
            "layers":[
                {"name":"Rear finger","shapes":[{"type":"rect","box":[10,10,35,45],"fill":"#CA9277"}]},
                {"name":"Front finger","shapes":[{"type":"rect","box":[25,23,42,30],"fill":"#F5BB91"}]},
                {"name":"Pen","shapes":[{"type":"rect","box":[30,5,35,55],"fill":"#183451"}]},
            ]}))
        paint(src,self.out)
        self.spec=self.root/"spec.json"
        self.config={
            "controls":[{"id":"wrist","pivot":[24,32]},
                        {"id":"prop","pivot":[32,27],"parent":"wrist"}],
            "attachments":{"Rear finger":"wrist","Front finger":"wrist","Pen":"prop"},
            "landmarks":[{"id":"grip","parent":"prop","point":[32,27]},
                         {"id":"touch","parent":"wrist","point":[32,27]},
                         {"id":"tip","parent":"prop","point":[32,55]}],
            "draw_order":["Rear finger","Pen","Front finger"]
        }

    def rig(self):
        self.spec.write_text(json.dumps(self.config))
        return make_rig(self.out/"layers.json",self.spec)

    def test_grip_depth_and_preview(self):
        scene=Scene(self.rig())
        im=scene.frame(0,transparent=True)
        self.assertEqual(im.getpixel((32,27)),(245,187,145,255))
        self.assertEqual(im.getpixel((32,17)),(24,52,81,255))
        self.assertEqual(im.getpixel((18,17)),(202,146,119,255))
        # Authoring changes scene depth, not the original art stack or ORA.
        from PIL import Image
        with Image.open(self.out/"merged.png") as raw:
            self.assertEqual(raw.getpixel((32,27)),(24,52,81,255))

    def test_landmarks_follow_nested_controls_and_remain_invisible(self):
        path=self.rig()
        data=json.loads(path.read_text())
        for layer in data["layers"]:
            if layer["id"]=="wrist":
                layer["keyframes"]=[{"t":1,"rotation":90}]
            elif layer["id"]=="prop":
                layer["keyframes"]=[{"t":1,"rotation":-90}]
        path.write_text(json.dumps(data))
        scene=Scene(path)
        start,_=scene.world_matrices(0)
        end,_=scene.world_matrices(1)
        self.assertEqual(start["grip"][4:6],(32.,27.))
        self.assertEqual(start["tip"][4:6],(32.,55.))
        for a,b in zip(end["grip"][4:6],(29.,40.)):
            self.assertAlmostEqual(a,b)
        self.assertTrue(math.dist(end["grip"][4:6],end["touch"][4:6])<1e-9)
        self.assertTrue(math.dist(end["tip"][4:6],(29.,68.))<1e-9)
        # Landmark-only render doesn't expose pointers or debug overlays.
        self.assertIsNone(scene.frame(24,{"grip","touch","tip"},True).getbbox())

    def test_no_draw_order_preserves_manifest_order(self):
        del self.config["draw_order"]
        self.assertEqual(Scene(self.rig()).frame(0).getpixel((32,27)),(24,52,81,255))

    def test_invalid_landmarks_and_order_rejected_without_scene(self):
        cases=[
            {"landmarks":[{"id":"wrist","parent":"prop","point":[1,2]}]},
            {"landmarks":[{"id":"Pen","parent":"prop","point":[1,2]}]},
            {"landmarks":[{"id":"bad","parent":"missing","point":[1,2]}]},
            {"landmarks":[{"id":"bad","parent":"prop","point":[1,True]}]},
            {"landmarks":[{"id":"bad","parent":"prop","point":[1,2,3]}]},
            {"draw_order":["Pen","Pen","Front finger"]},
            {"draw_order":["Pen","Front finger"]},
            {"draw_order":["Pen","Front finger","Other"]},
            {"draw_order":["Pen",{}, "Rear finger"]},
        ]
        initial=dict(self.config)
        for change in cases:
            with self.subTest(change=change):
                self.config=initial|change
                with self.assertRaises(ValueError):
                    self.rig()
                self.assertFalse((self.out/"scene.json").exists())
