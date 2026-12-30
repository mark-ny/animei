"""Verified, explicit scene layer and hidden matte interchange."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image,ImageDraw

from anime_engine.core import Scene
from anime_engine.png_sequence import export_sequence,verify_sequence


class LayerPassTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.path=self.root/"scene.json"
        for name,color in (("body",(60,120,200,230)),("light",(255,180,90,160)),
                           ("mask",(70,220,110,140)),("eyes",(240,220,90,255))):
            im=Image.new("RGBA",(30,30))
            ImageDraw.Draw(im).ellipse((2,2,28,28),fill=color)
            im.save(self.root/f"{name}.png")
        self.doc={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,
                                         "background":"#18232A"},
                  "layers":[{"id":"root","transform":{"x":5,"y":3}},
                            {"id":"body","parent":"root","asset":"body.png","z":0},
                            {"id":"mask","parent":"root","asset":"mask.png","matte_only":True,
                             "keyframes":[{"t":0,"x":6},{"t":1,"x":15}]},
                            {"id":"light","asset":"light.png","alpha_matte":"mask","blend_mode":"screen",
                             "transform":{"x":7,"y":10},"z":1},
                            {"id":"eyes","parent":"root","asset":"eyes.png","z":2}]}
        self.path.write_text(json.dumps(self.doc))

    def test_selected_pass_exact_and_order_independent_cli_selection(self):
        p=Scene(self.path);target=self.root/"pass"
        report=export_sequence(self.path,target,scope="scene",start=2,end=6,
                               layers=["eyes","body","light"],transparent_canvas=True,cache_mib=1)
        self.assertEqual(report["layer_selection"],{"mode":"visible_layers","ids":["body","light","eyes"]})
        self.assertEqual(report["transparent_frames"],4)
        for i in range(4):
            expected=p.frame(i+2,layer_ids={"body","light","eyes"},transparent=True)
            with Image.open(target/f"frame_{i:06d}.png") as im:
                self.assertEqual(im.tobytes(),expected.tobytes())
        self.assertTrue(verify_sequence(self.path,target,scope="scene",start=2,end=6,
            layers=["light","eyes","body"],transparent_canvas=True)["valid"])
        with self.assertRaisesRegex(ValueError,"index does not match"):
            verify_sequence(self.path,target,scope="scene",start=2,end=6,
                            layers=["body"],transparent_canvas=True)
        # Matte and transform parents always evaluate even when not visible.
        one=self.root/"light-only"
        export_sequence(self.path,one,scope="scene",start=4,end=5,layers=["light"],transparent_canvas=True)
        self.assertEqual(Image.open(one/"frame_000000.png").tobytes(),
                         p.frame(4,layer_ids={"light"},transparent=True).tobytes())
        self.assertIsNotNone(p.frame(4,layer_ids={"light"},transparent=True).getbbox(alpha_only=True))

    def test_hidden_matte_pass_is_explicit_and_background_transparent(self):
        target=self.root/"hidden"
        report=export_sequence(self.path,target,scope="scene",start=1,end=4,matte_layer="mask")
        self.assertEqual(report["background_mode"],"transparent_canvas")
        self.assertEqual(report["layer_selection"],{"mode":"hidden_matte","ids":["mask"]})
        document=json.loads(json.dumps(self.doc));document["layers"][2].pop("matte_only")
        alt=self.root/"visible-mask.json";alt.write_text(json.dumps(document))
        ref=Scene(alt);p=Scene(self.path)
        for i in range(3):
            with Image.open(target/f"frame_{i:06d}.png") as im:
                self.assertEqual(im.tobytes(),ref.frame(i+1,layer_ids={"mask"},transparent=True).tobytes())
            self.assertIsNone(p.frame(i+1,layer_ids={"mask"},transparent=True).getbbox(alpha_only=True))
        self.assertTrue(verify_sequence(self.path,target,scope="scene",start=1,end=4,matte_layer="mask")["valid"])
        with self.assertRaises(ValueError):
            p.frame(0,layer_ids={"body"},transparent=True,show_matte_only=True)

    def test_invalid_selection_and_full_legacy_header(self):
        for kwargs in ({"layers":[]},{"layers":"body"},{"layers":["body","body"]},
                       {"layers":["root"]},{"layers":["missing"]},{"layers":["mask"]},
                       {"matte_layer":"body"},{"matte_layer":"missing"},
                       {"layers":["body"],"matte_layer":"mask"}):
            target=self.root/"bad"
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                export_sequence(self.path,target,scope="scene",start=0,end=1,**kwargs)
            self.assertFalse(target.exists())
        p=self.root/"project.json";p.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,"fps":12},
                                  "shots":[{"id":"a","scene":"scene.json","start":0,"end":3}]}))
        with self.assertRaisesRegex(ValueError,"scene scope"):
            export_sequence(p,self.root/"project-pass",scope="project",start=0,end=1,layers=["body"])
        target=self.root/"full"
        report=export_sequence(self.path,target,scope="scene",start=0,end=1)
        self.assertNotIn("layer_selection",report)
        with Image.open(target/"frame_000000.png") as im:
            self.assertEqual(im.tobytes(),Scene(self.path).frame(0).tobytes())
        self.assertTrue(verify_sequence(self.path,target,scope="scene",start=0,end=1)["valid"])


if __name__=="__main__":
    unittest.main()
