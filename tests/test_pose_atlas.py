"""Registered logical parts, fixed/moving landmarks, and exact pose depth order."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

from anime_engine.pose_atlas import PoseAtlas, exposure_export, review_export
from anime_engine.exposure_sheet import ExposureSheet, compile_scene
from anime_engine.core import Scene


class PoseAtlasTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        size=(64,64)
        def art(name,box,color):
            im=Image.new("RGBA",size);ImageDraw.Draw(im).rectangle(box,fill=color);im.save(self.root/name)
        art("torso.png",(16,12,44,58),"blue")
        art("arm-rest.png",(10,26,25,40),"red")
        art("arm-cross.png",(20,27,40,39),"red")
        self.path=self.root/"atlas.json"
        self.data={"version":1,"canvas":{"width":64,"height":64,"fps":24,"background":"#00000000"},
            "locked_layers":["torso"],"landmarks":[{"id":"chest","layer":"torso","fixed":[30,20],"max_drift_px":0},
                                                  {"id":"wrist","layer":"arm"}],"poses":[
            {"id":"rest","layers":[{"id":"arm","drawing":"arm-rest.png"},{"id":"torso","drawing":"torso.png"}],
             "landmarks":{"chest":[30,20],"wrist":[13,37]},"note":"Arm behind"},
            {"id":"cross","layers":[{"id":"torso","drawing":"torso.png"},{"id":"arm","drawing":"arm-cross.png"}],
             "landmarks":{"chest":[30,20],"wrist":[30,35]},"note":"Arm in front"}]}
        self.write(self.path,self.data)
        self.sequence=self.root/"sequence.json";self.write(self.sequence,{"version":1,"poses":[
                  {"pose":"rest","hold":3,"note":"Opening"},{"pose":"cross","hold":4},{"pose":"rest","hold":2}]})

    @staticmethod
    def write(path,data):path.write_text(json.dumps(data),encoding="utf-8")

    def test_registered_parts_and_moving_anchors(self):
        atlas=PoseAtlas(self.path);report=atlas.summary()
        self.assertEqual(report["unique_drawings"],3);self.assertEqual(report["locked_drawings"],{"torso":"torso.png"})
        self.assertEqual([p["landmarks"][0]["drift_px"] for p in report["poses"]],[0.0,0.0])
        self.assertEqual([p["landmarks"][1]["point"] for p in report["poses"]],[[13,37],[30,35]])
        self.assertEqual([m["alpha"] for p in report["poses"] for m in p["landmarks"]],[255]*4)

    def test_depth_slot_exposures_render_real_order_changes(self):
        out=self.root/"exposure.json";result=exposure_export(self.path,self.sequence,out)
        self.assertEqual(result["frames"],9)
        rows=json.loads(out.read_text())["tracks"]
        self.assertEqual([e["drawing"] for e in rows[0]["exposures"]],["arm-rest.png","torso.png","arm-rest.png"])
        self.assertEqual([e["drawing"] for e in rows[1]["exposures"]],["torso.png","arm-cross.png","torso.png"])
        self.assertIn("Pose cross / part arm",rows[1]["exposures"][1]["note"])
        target=self.root/"scene.json";compile_scene(ExposureSheet(out),target);scene=Scene(target)
        for n in range(9):
            self.assertEqual(scene.frame(n).getpixel((23,32)),(255,0,0,255) if 3<=n<7 else (0,0,255,255))
        atlas=PoseAtlas(self.path)
        for n,pose in ((0,"rest"),(2,"rest"),(3,"cross"),(6,"cross"),(7,"rest"),(8,"rest")):
            self.assertEqual(scene.frame(n).tobytes(),atlas._frame(atlas.poses[pose]).tobytes())

    def test_invalid_locked_drift_alpha_and_part_set_fail_closed(self):
        cases=[(lambda d:d["poses"][1]["layers"][0].update(drawing="arm-cross.png"),"locked part"),
               (lambda d:d["poses"][1]["landmarks"].update(chest=[31,20]),"fixed landmark"),
               (lambda d:d["poses"][1]["landmarks"].update(wrist=[0,0]),"visible alpha"),
               (lambda d:d["poses"][1]["layers"][1].update(id="different"),"same logical part"),
               (lambda d:d["poses"][1]["layers"][1].update(drawing="../escape.png"),"relative paths")]
        for mutate,error in cases:
            with self.subTest(error=error):
                data=copy.deepcopy(self.data);mutate(data);self.write(self.path,data)
                with self.assertRaisesRegex(ValueError,error):PoseAtlas(self.path)

    def test_non_destructive_review_export_and_stale_assets(self):
        source={p:p.read_bytes() for p in self.root.glob("*.png")}
        target=self.root/"review";review=review_export(self.path,target)
        self.assertEqual(review["poses"],["rest","cross"])
        self.assertTrue((target/"atlas.png").is_file())
        with self.assertRaisesRegex(ValueError,"fresh output"):review_export(self.path,target)
        for path,data in source.items():self.assertEqual(path.read_bytes(),data)
        atlas=PoseAtlas(self.path);Image.new("RGBA",(64,64),"red").save(self.root/"arm-rest.png")
        with self.assertRaisesRegex(ValueError,"changed"):atlas.exposure_document(json.loads(self.sequence.read_text()))
        self.assertEqual(list(self.root.glob(".pose-atlas-*")),[])
        self.assertEqual(list(self.root.glob(".pose-review-*")),[])

    def test_cli_selection_and_editable_sequence(self):
        def run(*args):
            p=subprocess.run([sys.executable,"-m","anime_engine.pose_atlas",*map(str,args)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr);return json.loads(p.stdout)
        review=self.root/"selected";result=run("review",self.path,"--pose","cross","--out",review)
        self.assertEqual(result["poses"],["cross"])
        out=self.root/"exposure.json";run("exposures",self.path,"--sequence",self.sequence,"--out",out)
        self.assertEqual(ExposureSheet(out).frames,9)
        with self.assertRaises(ValueError):exposure_export(self.path,self.sequence,out)
        data=json.loads(self.sequence.read_text());data["poses"][1]["hold"]=6
        revised=self.root/"sequence-v2.json";self.write(revised,data)
        output=self.root/"exposure-v2.json";run("exposures",self.path,"--sequence",revised,"--out",output)
        self.assertEqual(ExposureSheet(output).frames,11)
        self.assertEqual(ExposureSheet(out).frames,9)
