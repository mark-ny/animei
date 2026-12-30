import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from anime_engine.core import Scene
from anime_engine.keyframe_edit import inspect, create_plan, apply
from anime_engine.project_history import _digest


class KeyframeEditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.folder=self.root/"original";self.folder.mkdir()
        self.scene=self.folder/"scene.json"
        image=Image.new("RGBA",(64,64));ImageDraw.Draw(image).rectangle((12,18,28,36),fill=(30,180,220,255))
        image.save(self.folder/"art.png")
        self.data={"version":1,"canvas":{"width":64,"height":64,"fps":8,"duration":1.5},
            "layers":[{"id":"control","pivot":[0,0],"keyframes":[
                {"t":0,"x":0,"y":0,"ease":"hold"},
                {"t":3/8,"x":8,"y":2,"ease":"ease-in"},
                {"t":.45,"y":9,"ease":"linear"}, # deliberately off-grid
                {"t":6/8,"x":12,"rotation":10,"ease":"smooth"},
                {"t":11/8,"x":2,"y":3,"ease":"hold"}]},
                {"id":"body","asset":"art.png","parent":"control"}]}
        self.scene.write_text(json.dumps(self.data))

    def request(self,ops,frames=(0,3,4,6,10)):
        p=self.root/"request.json";p.write_text(json.dumps({"version":1,"operations":ops,"preview_frames":list(frames)}));return p

    def op(self,name,frame,channel="x",**rest):
        return {"op":name,"layer":"control","channel":channel,"frame":frame,**rest}

    def make_plan(self,ops,frames=(0,3,4,6,10)):
        return create_plan(self.scene,self.request(ops,frames),self.root/"plan.json")

    def test_actual_safe_edit_and_preview(self):
        src=self.scene.read_bytes();art=(self.folder/"art.png").read_bytes()
        plan=self.make_plan([self.op("move",3,to=4),self.op("copy",6,to=10),
                             self.op("set",6,"rotation",value=20,ease="hold")])
        self.assertEqual(plan["sha256"],_digest({k:v for k,v in plan.items() if k!="sha256"}))
        out=self.root/"edit";result=apply(self.scene,self.root/"plan.json",out)
        self.assertTrue(result["valid"]);new=Scene(out/"scene.json");old=Scene(self.scene)
        self.assertEqual(new.ids["control"]["track"].channels["y"],old.ids["control"]["track"].channels["y"])
        self.assertEqual(new.ids["control"]["track"].channels["opacity"],old.ids["control"]["track"].channels["opacity"])
        # Interpolation uses the next key's easing. Splitting x/rotation
        # out of shared rows must not alter y at *fractional* times.
        for j in range(193):
            t=j/128
            for ch in ("y","scale","opacity"):
                self.assertEqual(new.ids["control"]["track"].evaluate(t)[ch],
                                 old.ids["control"]["track"].evaluate(t)[ch])
        self.assertEqual(new.ids["control"]["track"].evaluate(4/8)["x"],8)
        self.assertEqual(new.ids["control"]["track"].evaluate(10/8)["x"],12)
        self.assertEqual(new.ids["control"]["track"].evaluate(6/8)["rotation"],20)
        self.assertEqual(new.ids["control"]["track"].evaluate(3/8)["y"],2)
        self.assertEqual(src,self.scene.read_bytes());self.assertEqual(art,(self.folder/"art.png").read_bytes())
        self.assertEqual(art,(out/"art.png").read_bytes())
        self.assertNotEqual((out/"art.png").stat().st_ino,(self.folder/"art.png").stat().st_ino)
        self.assertNotEqual((out/"scene.json").stat().st_ino,self.scene.stat().st_ino)
        self.assertEqual(json.loads((out/"scene.json").read_text())["layers"][1],self.data["layers"][1])
        review=json.loads((out/"before-after/review.json").read_text())
        self.assertEqual(review["frames"][0]["pixel_difference"]["rgba"]["pixels"],0)
        self.assertTrue(any(r["pixel_difference"]["rgba"]["pixels"]>0 for r in review["frames"][1:]))
        with Image.open(out/"keyframe-timeline.png") as im:self.assertEqual(im.size,(1080,360))
        with self.assertRaises(ValueError):apply(self.scene,self.root/"plan.json",out)
        self.assertEqual(inspect(self.scene,"control","y")["explicit_keys"][2]["frame"],None)

    def test_simultaneous_swap_and_untouched_easing(self):
        self.make_plan([self.op("move",3,to=6),self.op("move",6,to=3)])
        out=self.root/"swap";apply(self.scene,self.root/"plan.json",out)
        t=Scene(out/"scene.json").ids["control"]["track"]
        self.assertIn((3/8,12.0,"smooth"),t.channels["x"])
        self.assertIn((6/8,8.0,"ease-in"),t.channels["x"])
        self.assertIn((3/8,2.0,"ease-in"),t.channels["y"])
        self.assertIn((6/8,10.0,"smooth"),t.channels["rotation"])

    def test_reject_ambiguous_and_unselected_occupied(self):
        for ops in (
            [self.op("move",3,to=6)],
            [self.op("copy",3,to=6)],
            [self.op("move",0,to=1)],
            [self.op("set",3,"rotation",value=12)],
            [self.op("set",4,"y",value=12)],
            [self.op("set",3,value=8)],
            [self.op("set",3,value=True)],
            [self.op("set",3,ease="execute")],
            [self.op("set",3,value=10),self.op("copy",3,to=10)],
            [self.op("move",3,to=5),self.op("copy",6,to=5)],
            [self.op("move",3,to=13)],
            [self.op("move",3,to=True)],
        ):
            with self.subTest(ops=ops),self.assertRaises(ValueError):
                self.make_plan(ops)
            self.assertFalse((self.root/"plan.json").exists())

    def test_refuse_stale_art_and_modified_plan(self):
        plan=self.make_plan([self.op("set",3,value=15)])
        path=self.root/"plan.json";plan["channels"][0]["after"][0]["value"]=999
        path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,"plan differs"):apply(self.scene,path,self.root/"bad")
        self.assertFalse((self.root/"bad").exists())
        path.unlink();self.make_plan([self.op("set",3,value=15)])
        art=self.folder/"art.png";im=Image.open(art).convert("RGBA");im.putpixel((2,3),(1,2,3,255));im.save(art)
        with self.assertRaisesRegex(ValueError,"plan differs"):apply(self.scene,path,self.root/"bad")
        self.assertFalse((self.root/"bad").exists())

    def test_reject_symlink_and_source_drift(self):
        path=self.folder/"art.png";target=self.root/"outside.png"
        path.rename(target);path.symlink_to(target)
        with self.assertRaises(OSError):self.make_plan([self.op("set",3,value=15)])
        path.unlink();target.rename(path)
        self.make_plan([self.op("set",3,value=15)])
        from anime_engine import keyframe_edit as mod
        original=mod.review
        def mutate(*args,**kwargs):
            result=original(*args,**kwargs)
            data=json.loads(self.scene.read_text());data["canvas"]["background"]="#ff0000";self.scene.write_text(json.dumps(data))
            return result
        with patch("anime_engine.keyframe_edit.review",mutate):
            with self.assertRaisesRegex(ValueError,"source changed"):
                apply(self.scene,self.root/"plan.json",self.root/"bad")
        self.assertFalse((self.root/"bad").exists())
        self.assertFalse(any(self.root.glob(".keyframe-edit-*")))
        alias=self.root/"alias";alias.symlink_to(self.folder,target_is_directory=True)
        with self.assertRaises(ValueError):
            apply(self.scene,self.root/"plan.json",alias)
        scene_alias=self.root/"scene-alias.json";scene_alias.symlink_to(self.scene)
        with self.assertRaises(ValueError):
            create_plan(scene_alias,self.request([self.op("set",3,value=17)]),self.root/"another-plan.json")

    def test_actual_cli_roundtrip(self):
        request=self.request([self.op("set",3,value=19)],frames=[3])
        cmd=[sys.executable,"-m","anime_engine.keyframe_edit"]
        subprocess.run([*cmd,"plan",str(self.scene),str(request),"--out",str(self.root/"plan.json")],check=True,capture_output=True)
        output=self.root/"edit"
        subprocess.run([*cmd,"apply",str(self.scene),str(self.root/"plan.json"),"--out",str(output)],check=True,capture_output=True)
        self.assertEqual(Scene(output/"scene.json").ids["control"]["track"].evaluate(3/8)["x"],19)
        failed=subprocess.run([*cmd,"apply",str(self.scene),str(self.root/"plan.json"),"--out",str(output)],capture_output=True)
        self.assertEqual(failed.returncode,2)

if __name__=="__main__":unittest.main()
