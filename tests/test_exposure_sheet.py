"""Integer cel timing, registered artwork and artist edits through a real Scene."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

from anime_engine.core import Scene
from anime_engine.exposure_sheet import ExposureSheet, compile_scene, save_edit, preview


class ExposureSheetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve(); self.path = self.root/"sheet.json"
        for name, color in (("a", "red"), ("b", "blue"), ("c", "green")):
            Image.new("RGBA", (48,32), color).save(self.root/f"{name}.png")
        overlay = Image.new("RGBA", (48,32))
        overlay.putpixel((25,16), (255,255,255,255)); overlay.save(self.root/"overlay.png")
        self.data = {"version":1,"canvas":{"width":48,"height":32,"fps":29,"frames":13},
          "tracks":[{"id":"drawings","note":"Keep pose registration", "exposures":[
              {"drawing":"a.png","hold":4,"note":"Hold opening"}, {"drawing":"b.png","hold":5},
              {"drawing":"c.png","hold":4,"note":"Payoff"}]},
            {"id":"line-detail","exposures":[{"drawing":"overlay.png","hold":13}]}]}
        self.write(self.path,self.data)

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_compile_exact_fractional_fps_boundary_and_registration(self):
        sheet = ExposureSheet(self.path)
        self.assertEqual(sheet.summary()["tracks"][0]["exposures"][1]["start"],4)
        target = self.root/"scene.json"
        result = compile_scene(sheet,target)
        scene = Scene(target)
        self.assertEqual((result["frames"], scene.frames, scene.fps),(13,13,29))
        expected = [(255,0,0,255)]*4 + [(0,0,255,255)]*5 + [(0,128,0,255)]*4
        for index,color in enumerate(expected):
            image = scene.frame(index)
            self.assertEqual(image.getpixel((4,4)), color)
            self.assertEqual(image.getpixel((25,16)), (255,255,255,255))
        self.assertEqual([row["t"] for row in json.loads(target.read_text())["layers"][0]["cels"]], [0,4/29,9/29])

    def test_boundary_retime_preserves_total_and_other_track(self):
        sheet = ExposureSheet(self.path)
        edit = sheet.retime("drawings",1,6)
        self.assertEqual([row["hold"] for row in edit["tracks"][0]["exposures"]], [6,3,4])
        self.assertEqual(edit["tracks"][1],self.data["tracks"][1])
        self.assertEqual(edit["tracks"][0]["exposures"][0]["note"],"Hold opening")
        target=self.root/"retime.json"
        save_edit(sheet,edit,target)
        compile_scene(ExposureSheet(target),self.root/"retime-scene.json")
        scene=Scene(self.root/"retime-scene.json")
        self.assertEqual(scene.frame(5).getpixel((4,4)),(255,0,0,255))
        self.assertEqual(scene.frame(6).getpixel((4,4)),(0,0,255,255))
        self.assertEqual(scene.frame(9).getpixel((4,4)),(0,128,0,255))
        for index, hold in ((3,2),(0,1),(1,9),(1,0),(1,True)):
            with self.subTest(index=index,hold=hold),self.assertRaises(ValueError):
                sheet.retime("drawings",index,hold)

    def test_insert_and_duplicate_split_holds_and_exact_frames(self):
        sheet=ExposureSheet(self.path)
        edit = sheet.insert("drawings",2,7,"c.png","Inserted acting accent")
        self.assertEqual([(r["drawing"],r["hold"]) for r in edit["tracks"][0]["exposures"]],
                         [("a.png",2),("c.png",5),("b.png",2),("c.png",4)])
        target=self.root/"insert.json"; save_edit(sheet,edit,target)
        dup=ExposureSheet(target).duplicate("drawings",1,7,10)
        self.assertEqual([(r["drawing"],r["hold"]) for r in dup["tracks"][0]["exposures"]],
                         [("a.png",2),("c.png",5),("a.png",3),("c.png",3)])
        self.assertEqual(dup["tracks"][0]["exposures"][2]["note"], "Hold opening")
        out=self.root/"dup.json";save_edit(ExposureSheet(target),dup,out)
        compile_scene(ExposureSheet(out),self.root/"dup-scene.json")
        scene=Scene(self.root/"dup-scene.json")
        expected = [(255,0,0,255)]*2+[(0,128,0,255)]*5+[(255,0,0,255)]*3+[(0,128,0,255)]*3
        self.assertEqual([scene.frame(i).getpixel((4,4)) for i in range(13)],expected)
        self.assertEqual(json.loads(self.path.read_text()),self.data)

    def test_reject_gap_bad_registration_traversal_and_unknown_fields(self):
        for mutate in (lambda d:d["tracks"][0]["exposures"][0].update(hold=3),
                       lambda d:d["tracks"][0]["exposures"][0].update(hold=False),
                       lambda d:d["tracks"][0]["exposures"][0].update(drawing="../escape.png"),
                       lambda d:d["tracks"][0].update(unexpected=True)):
            data=copy.deepcopy(self.data);mutate(data);self.write(self.path,data)
            with self.assertRaises(ValueError):ExposureSheet(self.path)
        Image.new("RGBA",(24,16),"plum").save(self.root/"cropped.png")
        self.write(self.path,self.data);sheet=ExposureSheet(self.path)
        with self.assertRaisesRegex(ValueError,"canvas mismatch"):
            sheet.insert("drawings",0,1,"cropped.png")
        (self.root/"alias.png").symlink_to(self.root/"a.png")
        with self.assertRaises(ValueError):sheet.insert("drawings",0,1,"alias.png")
        with tempfile.TemporaryDirectory() as outside:
            outside_file=Path(outside)/"external.png";Image.new("RGBA",(48,32)).save(outside_file)
            (self.root/"escape.png").symlink_to(outside_file)
            with self.assertRaises(ValueError):sheet.insert("drawings",0,1,"escape.png")

    def test_stale_assets_or_existing_output_refused(self):
        sheet=ExposureSheet(self.path);target=self.root/"scene.json"
        compile_scene(sheet,target);previous=target.read_bytes()
        with self.assertRaises(ValueError):compile_scene(sheet,target)
        self.assertEqual(target.read_bytes(),previous)
        Image.new("RGBA",(48,32),"navy").save(self.root/"a.png")
        with self.assertRaisesRegex(ValueError,"changed"):
            compile_scene(sheet,self.root/"stale.json")
        self.assertFalse((self.root/"stale.json").exists())
        self.assertEqual(list(self.root.glob(".exposure-*")),[])

    def test_cli_workflow_and_preview(self):
        def run(*args):
            p=subprocess.run([sys.executable,"-m","anime_engine.exposure_sheet",*map(str,args)],text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr);return json.loads(p.stdout)
        result=run("validate",self.path);self.assertEqual(result["unique_drawings"],4)
        edit=self.root/"edit.json"
        run("duplicate",self.path,"--track","drawings","--exposure",2,"--start",1,"--end",3,"--out",edit)
        compiled=self.root/"compiled.json";run("compile",edit,"--out",compiled)
        png=self.root/"preview.png";run("preview",edit,"--frame",2,"--out",png)
        with Image.open(png) as image:
            self.assertEqual(image.convert("RGBA").tobytes(),Scene(compiled).frame(2).tobytes())
        self.assertEqual(list(self.root.glob(".exposure-*")),[])

    def test_reject_animated_or_disguised_png_and_pixel_budget(self):
        from unittest.mock import patch
        sheet=ExposureSheet(self.path)
        Image.new("RGBA",(48,32),"red").save(self.root/"fake.png",format="GIF")
        with self.assertRaisesRegex(ValueError,"single-frame PNG"):
            sheet.insert("drawings",0,1,"fake.png")
        Image.new("RGBA",(48,32),"red").save(self.root/"animation.png",save_all=True,
            append_images=[Image.new("RGBA",(48,32),"blue")],duration=100,loop=0)
        with self.assertRaisesRegex(ValueError,"single-frame PNG"):
            sheet.insert("drawings",0,1,"animation.png")
        with patch("anime_engine.exposure_sheet.MAX_TOTAL_PIXELS",48*32*3):
            with self.assertRaisesRegex(ValueError,"pixel budget"):
                ExposureSheet(self.path)
