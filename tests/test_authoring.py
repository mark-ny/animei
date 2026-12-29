import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops
from anime_engine.authoring import make_rig
from anime_engine.core import Scene
from anime_engine.ora import import_ora
from anime_engine.paint import paint, render_layer, smooth_brush_points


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

    def test_smoothing_preserves_endpoints_and_bounds(self):
        points=[(10,50,0),(50,10,9),(90,50,0)]
        smooth=smooth_brush_points(points,2)
        self.assertEqual(len(smooth),12)
        self.assertEqual((smooth[0],smooth[-1]),(points[0],points[-1]))
        self.assertTrue(all(10<=x<=90 and 10<=y<=50 and 0<=r<=9 for x,y,r in smooth))
        self.assertGreater(min(y for _,y,_ in smooth),10)
        shape={"type":"brush","stroke":"#11223380","width":12,
               "points":[[10,50,.2],[50,10,1],[90,50,.2]]}
        raw=render_layer({"shapes":[shape]},(96,64),4)
        explicit=render_layer({"shapes":[dict(shape,smoothing=0)]},(96,64),4)
        self.assertEqual(raw.tobytes(),explicit.tobytes())
        curved=render_layer({"shapes":[dict(shape,smoothing=2)]},(96,64),4)
        self.assertNotEqual(curved.tobytes(),raw.tobytes())
        self.assertGreater(curved.getpixel((10,50))[3],80)
        self.assertGreater(curved.getpixel((90,50))[3],80)
        # Smoothing is not a second stroke; the alpha remains the original ink alpha
        # allowing small Lanczos ringing only.
        self.assertLessEqual(curved.getchannel("A").getextrema()[1],148)
        for value in (True,-1,3,1.5,"2",None):
            with self.subTest(smoothing=value),self.assertRaisesRegex(ValueError,"brush smoothing"):
                render_layer({"shapes":[dict(shape,smoothing=value)]},(96,64),2)
        for points in ([[10,10,1]],[[10,10,1],[25,10,.1]]):
            shape["points"]=points
            self.assertEqual(render_layer({"shapes":[shape]},(32,32),2).tobytes(),
                             render_layer({"shapes":[dict(shape,smoothing=2)]},(32,32),2).tobytes())

    def test_brush_sample_budget_counts_even_invisible_geometry(self):
        # Zero pressure makes this cheap until the cumulative point-work cap,
        # not a way to avoid the sample budget.
        shape={"type":"brush","stroke":"white","width":1,"smoothing":2,
               "points":[[-20,-20,0]]*4096}
        with self.assertRaisesRegex(ValueError,"sample work budget"):
            render_layer({"shapes":[shape]*17},(16,16),1)

    def test_paint_clips_multiply_alpha_and_survive_ora_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"art.json";out=root/"painted"
            matte={"name":"Matte","visible":False,"shapes":[{"type":"rect","fill":"#FFFFFF80","box":[4,4,22,27]}]}
            tint={"name":"Tint","clip_to":"Matte","shapes":[{"type":"rect","fill":"#FF330080","box":[0,0,30,15]}]}
            accent={"name":"Accent","clip_to":"Tint","shapes":[{"type":"rect","fill":"#0099FF","box":[10,0,28,31]}]}
            src.write_text(json.dumps({"width":32,"height":32,"supersampling":1,"layers":[matte,tint,accent]}))
            ora=paint(src,out)
            with Image.open(out/"layer-001.png") as first, Image.open(out/"layer-002.png") as second:
                self.assertEqual(first.getpixel((10,10)),(255,51,0,64))
                self.assertEqual(first.getpixel((2,10))[3],0)
                self.assertEqual(second.getpixel((10,10)),(0,153,255,64))
                self.assertEqual(second.getpixel((24,10))[3],0)
                self.assertEqual(second.getpixel((10,20))[3],0)
            import_ora(ora,root/"imported")
            spec=root/"rig.json"
            spec.write_text(json.dumps({"controls":[{"id":"actor","pivot":[16,16]}],
                                       "attachments":{"Matte":"actor","Tint":"actor","Accent":"actor"}}))
            scene=make_rig(root/"imported/layers.json",spec)
            with Image.open(out/"merged.png") as expected,Image.open(root/"imported/merged.png") as imported:
                self.assertEqual(expected.tobytes(),imported.tobytes())
                actual=Scene(scene).frame(0,transparent=True)
                # The existing affine sampler can round straight RGB by one
                # for translucent pixels, even at the identity pose.
                diff=ImageChops.difference(expected,actual).getextrema()
                self.assertEqual(diff[3],(0,0))
                self.assertLessEqual(max(hi for lo,hi in diff[:3]),1)
                self.assertEqual(expected.getpixel((10,20))[3],0)
                self.assertGreater(expected.getpixel((10,10))[3],64)

    def test_clip_antialias_preserves_silhouette_when_translated(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"art.json";out=root/"painted"
            layers=[
                {"name":"Silhouette","visible":False,"shapes":[{"type":"ellipse","box":[11,10,28,26],"fill":"white"}]},
                {"name":"Color","clip_to":"Silhouette","shapes":[{"type":"rect","box":[0,0,47,47],"fill":"#EA7937"}]},
            ]
            src.write_text(json.dumps({"width":48,"height":48,"supersampling":4,"layers":layers}))
            paint(src,out)
            with Image.open(out/"layer-000.png") as matte, Image.open(out/"layer-001.png") as color:
                # Opaque paint over full canvas preserves the matte's AA alpha.
                a=matte.getchannel("A")
                self.assertEqual(a.tobytes(),color.getchannel("A").tobytes())
                self.assertGreater(sum(a.histogram()[1:255]),0)
            spec=root/"rig.json";spec.write_text(json.dumps({"controls":[{"id":"ctrl","pivot":[20,20]}],
                "attachments":{"Silhouette":"ctrl","Color":"ctrl"}}))
            scene=make_rig(out/"layers.json",spec)
            d=json.loads(scene.read_text());d["layers"][0]["keyframes"]=[{"t":1,"x":27,"y":22}]
            scene.write_text(json.dumps(d));s=Scene(scene)
            a=s.frame(0,transparent=True).getchannel("A")
            b=s.frame(24,transparent=True).getchannel("A")
            translated=Image.new("L",a.size);translated.paste(a,(7,2))
            self.assertEqual(translated.tobytes(),b.tobytes())

    def test_clip_reference_validation_before_output(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"art.json";out=root/"painted"
            cases=[
                [{"name":"Self","clip_to":"Self"}],
                [{"name":"Forward","clip_to":"Other"},{"name":"Other"}],
                [{"name":"A"},{"name":"B","clip_to":"Missing"}],
                [{"name":"A"},{"name":"A"},{"name":"B","clip_to":"A"}],
                [{"name":"A"},{"name":"B","clip_to":None}],
                [{"name":"A"},{"name":"B","clip_to":[]}],
            ]
            for layers in cases:
                with self.subTest(layers=layers):
                    src.write_text(json.dumps({"width":32,"height":32,"layers":layers}))
                    with self.assertRaises(ValueError):paint(src,out)
                    self.assertFalse(out.exists())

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
