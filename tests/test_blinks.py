"""Blink schedules preserve authored acting and switch real held eye sprites."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from anime_engine.acting import compile_acting, compile_file
from anime_engine.core import Scene


class BlinkTests(unittest.TestCase):
    def setUp(self):
        self.scene = {"version":1, "canvas":{"width":64,"height":64,"fps":24,"duration":2},
                      "layers":[{"id":"head","transform":{"x":5}},
                                {"id":"left","asset":"open.png","parent":"head","z":2},
                                {"id":"right","asset":"open.png","parent":"head","z":3,
                                 "transform":{"x":24}},
                                {"id":"mouth","asset":"mouth.png","parent":"head","z":4,
                                 "transform":{"y":20},"keyframes":[{"t":1,"rotation":1}]}]}
        self.recipe={"version":1,"blinks":[
            {"layer":"left","half":"half.png","closed":"closed.png",
             "events":[{"frame":3},{"frame":20,"close_frames":2,"hold_frames":3,"open_frames":4}]},
            {"layer":"right","half":"half.png","closed":"closed.png","events":[{"frame":3}]}
        ]}

    def test_cel_boundaries_and_wink_are_exact(self):
        result=compile_acting(self.scene,self.recipe)
        left=result["layers"][1]
        self.assertNotIn("asset",left)
        self.assertEqual([(round(c["t"]*24),c["asset"]) for c in left["cels"]],
                         [(0,"open.png"),(3,"half.png"),(4,"closed.png"),(5,"half.png"),
                          (7,"open.png"),(20,"half.png"),(22,"closed.png"),(25,"half.png"),
                          (29,"open.png")])
        self.assertEqual(len(result["layers"][2]["cels"]),5)

    def test_different_durations_and_poses_do_not_mutate_source(self):
        before=copy.deepcopy(self.scene)
        self.recipe.update(poses={"turn":{"head":{"rotation":8}}},beats=[{"at":0.5,"pose":"turn","blend":0.25}])
        saved=copy.deepcopy(self.recipe)
        result=compile_acting(self.scene,self.recipe)
        self.assertEqual(before,self.scene)
        self.assertEqual(saved,self.recipe)
        self.assertEqual(before["layers"][3],result["layers"][3])
        self.assertTrue(result["layers"][0]["keyframes"])
        self.assertEqual(result,compile_acting(self.scene,self.recipe))

    def test_reject_invalid_and_overlapping_windows(self):
        rows=([
            {"frame":0},
            {"frame":2.5},
            {"frame":True},
            {"frame":46},
            {"frame":1,"close_frames":0},
            {"frame":1,"hold_frames":0},
            {"frame":1,"open_frames":65}
        ])
        for event in rows:
            with self.subTest(event=event):
                bad=copy.deepcopy(self.recipe)
                bad["blinks"][0]["events"]=[event]
                with self.assertRaises(ValueError):
                    compile_acting(self.scene,bad)
        self.recipe["blinks"][0]["events"][1]={"frame":7}
        with self.assertRaisesRegex(ValueError,"ordered"):
            compile_acting(self.scene,self.recipe)

    def test_reject_existing_cels_and_duplicate_group(self):
        source=copy.deepcopy(self.scene)
        left=source["layers"][1]
        left["cels"]=[{"t":0,"asset":left.pop("asset")}]
        with self.assertRaisesRegex(ValueError,"static asset"):
            compile_acting(source,self.recipe)
        self.recipe["blinks"].append(copy.deepcopy(self.recipe["blinks"][0]))
        with self.assertRaisesRegex(ValueError,"static asset"):
            compile_acting(self.scene,self.recipe)

    def test_reject_invalid_paths_or_same_state(self):
        for val in (None,"",[], "open.png"):
            bad=copy.deepcopy(self.recipe)
            bad["blinks"][0]["half"]=val
            with self.assertRaises(ValueError):
                compile_acting(self.scene,bad)

    def test_real_rendered_pixels_and_registration(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name,color in (("open","red"),("half","green"),("closed","blue"),("mouth","white")):
                Image.new("RGBA",(10,10),color).save(root/f"{name}.png")
            (root/"base.json").write_text(json.dumps(self.scene))
            (root/"recipe.json").write_text(json.dumps(self.recipe))
            path=compile_file(root/"base.json",root/"recipe.json",root/"compiled.json")
            s=Scene(path)
            rgb={"open":(255,0,0),"half":(0,128,0),"closed":(0,0,255)}
            expected={0:("open","open"),3:("half","half"),4:("closed","closed"),
                      5:("half","half"),6:("half","half"),7:("open","open"),
                      20:("half","open"),22:("closed","open"),25:("half","open"),
                      28:("half","open"),29:("open","open"),47:("open","open")}
            for f,(left,right) in expected.items():
                rendered=s.frame(f)
                self.assertEqual(rendered.getpixel((7,2))[:3],rgb[left],f"left frame {f}")
                self.assertEqual(rendered.getpixel((31,2))[:3],rgb[right],f"right frame {f}")
            Image.new("RGBA",(9,10),"green").save(root/"half.png")
            with self.assertRaisesRegex(ValueError,"matching dimensions"):
                compile_file(root/"base.json",root/"recipe.json",root/"bad.json")
            self.assertFalse((root/"bad.json").exists())


if __name__=="__main__":
    unittest.main()
