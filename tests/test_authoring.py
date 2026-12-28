import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops
from anime_engine.authoring import make_rig
from anime_engine.core import Scene
from anime_engine.ora import import_ora
from anime_engine.paint import paint, render_layer


class AuthoringTests(unittest.TestCase):
    def test_taper_antialias_and_opacity(self):
        layer={"shapes":[{"type":"brush","stroke":"#FF660080","width":20,
                         "points":[[10,32,.1],[45,32,1],[80,32,.1]]}]}
        im=render_layer(layer,(96,64),4)
        a=im.getchannel("A")
        self.assertLess(sum(a.getpixel((12,y))>64 for y in range(64)),8)
        self.assertGreater(sum(a.getpixel((45,y))>64 for y in range(64)),17)
        self.assertEqual(a.getpixel((45,32)),128)
        self.assertTrue(sum(a.histogram()[1:128])>0)
        # A coincident sample must not cause translucent ink to build up.
        layer["shapes"][0]["points"].insert(2,[45,32,1])
        self.assertIsNone(ImageChops.difference(im,render_layer(layer,(96,64),4)).getbbox(alpha_only=False))

    def test_invalid_brush(self):
        for point in ([10,10,1.1],[10,10,True],[10,10],["bad",10,.3]):
            with self.subTest(point=point),self.assertRaises(ValueError):
                render_layer({"shapes":[{"type":"brush","stroke":"#fff","points":[point]}]},(32,32),2)

    def test_ora_rig_rest_matches_import_and_moves(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"art.json"
            src.write_text(json.dumps({"width":64,"height":64,"layers":[
                {"name":"body","shapes":[{"type":"ellipse","fill":"blue","box":[8,8,35,35]}]},
                {"name":"arm","shapes":[{"type":"brush","width":8,"stroke":"white","points":[[32,22,1],[52,22,.5]]}]},
                {"name":"hidden","visible":False,"shapes":[{"type":"rect","fill":"red","box":[0,0,63,63]}]}
            ]}))
            ora=paint(src,root/"paint")
            import_ora(ora,root/"imported")
            spec=root/"rig.json";spec.write_text(json.dumps({"controls":[{"id":"body control","pivot":[20,20]},{"id":"arm control","pivot":[32,22],"parent":"body control"}],"attachments":{"body":"body control","arm":"arm control","hidden":"body control"}}))
            scene=make_rig(root/"imported/layers.json",spec)
            s=Scene(scene)
            with Image.open(root/"imported/merged.png") as im:
                self.assertIsNone(ImageChops.difference(s.frame(0,transparent=True),im).getbbox(alpha_only=False))
            # Make a genuine animation by keying the imported layer's control.
            d=json.loads(scene.read_text());d["layers"][1]["keyframes"]=[{"t":1,"rotation":90}]
            scene.write_text(json.dumps(d));s=Scene(scene)
            self.assertNotEqual(s.frame(0).tobytes(),s.frame(24).tobytes())
            self.assertGreater(s.frame(24).getpixel((32,40))[3],128)
            with self.assertRaises(ValueError):make_rig(root/"imported/layers.json",spec)

    def test_manifest_validation_and_no_output_on_failure(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);project=p/"project";project.mkdir()
            Image.new("RGBA",(32,32),"white").save(project/"ok.png")
            Image.new("RGBA",(32,32),"white").save(p/"outside.png")
            manifest=project/"layers.json";spec=p/"spec.json"
            row={"name":"body","asset":"ok.png"}
            for rows,cfg in [
                ([row,row],{}),
                ([dict(row,asset="../outside.png")],{}),
                ([dict(row,visible="false")],{}),
                ([row],{"attachments":{"unknown":"root"},"controls":[{"id":"root","pivot":[0,0]}]}),
                ([row],{"controls":[{"id":"a","pivot":[0,0],"parent":"a"}]}),
            ]:
                manifest.write_text(json.dumps({"width":32,"height":32,"layers":rows}))
                spec.write_text(json.dumps(cfg))
                with self.subTest(rows=rows,cfg=cfg),self.assertRaises(ValueError):make_rig(manifest,spec)
                self.assertFalse((project/"scene.json").exists())
                self.assertEqual(sorted(x.name for x in project.iterdir()),["layers.json","ok.png"])
            manifest.write_text(json.dumps({"width":32,"height":32,"layers":[row]}))
            with self.assertRaises(ValueError):make_rig(manifest,output="../scene.json")


if __name__=="__main__":unittest.main()
