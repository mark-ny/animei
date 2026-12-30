"""Explicit landmark registration, source preservation and real output pixels."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

from anime_engine.registration import Registration, export
from anime_engine.exposure_sheet import ExposureSheet, compile_scene
from anime_engine.core import Scene


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        Image.new("RGBA",(120,100),"#192534").save(self.root/"reference.png")
        cel=Image.new("RGBA",(40,32));draw=ImageDraw.Draw(cel)
        draw.rectangle((6,7,25,19),fill="orange");draw.rectangle((10,10,12,12),fill="blue")
        cel.save(self.root/"drawing.png")
        self.path=self.root/"registration.json"
        self.spec={"version":1,"reference":"reference.png","drawing":"drawing.png","max_error_px":0.01,
                   "anchors":[{"id":"a","source":[6,7],"target":[36,27]},
                              {"id":"b","source":[25,7],"target":[55,27]},
                              {"id":"c","source":[10,19],"target":[40,39]}]}
        self.write(self.spec)

    def write(self,data):self.path.write_text(json.dumps(data),encoding="utf-8")

    def test_translation_exact_alpha_bounds_and_source_preservation(self):
        before={p:p.read_bytes() for p in (self.path,self.root/"reference.png",self.root/"drawing.png")}
        job=Registration(self.path);report=job.report()
        self.assertEqual(report["matrix"],[1,-0.0,30,0.0,1,20]);self.assertLess(report["max_error_px"],1e-10)
        target=self.root/"registered";result=export(self.path,target)
        with Image.open(result["aligned"]) as aligned,Image.open(self.root/"drawing.png") as source:
            expected=Image.new("RGBA",(120,100));expected.paste(source,(30,20))
            self.assertEqual(aligned.getbbox(alpha_only=True),(36,27,56,40))
            self.assertEqual(aligned.tobytes(),expected.tobytes())
        for path,data in before.items():self.assertEqual(path.read_bytes(),data)
        self.assertTrue((target/"review.png").is_file())
        with self.assertRaisesRegex(ValueError,"fresh folder"):export(self.path,target)
        self.assertEqual(list(self.root.glob(".registration-*")),[])

    def test_rotation_and_scale_match_known_coordinates(self):
        spec=copy.deepcopy(self.spec)
        angle=math.radians(24);s=1.3;a=s*math.cos(angle);b=s*math.sin(angle)
        for row in spec["anchors"]:
            x,y=row["source"];row["target"]=[a*x-b*y+50,b*x+a*y+9]
        self.write(spec)
        result=Registration(self.path);r=result.report()
        self.assertAlmostEqual(r["scale"],1.3,places=9)
        self.assertAlmostEqual(r["rotation_degrees"],24,places=9)
        self.assertLess(r["max_error_px"],1e-9)
        self.assertEqual(result.aligned().size,(120,100))

    def test_reject_reflection_inconsistent_anchors_and_clipped_content(self):
        reflected=copy.deepcopy(self.spec)
        for row in reflected["anchors"]:
            x,y=row["source"];row["target"]=[70-x,20+y]
        self.write(reflected)
        with self.assertRaises(ValueError):Registration(self.path)
        wrong=copy.deepcopy(self.spec);wrong["anchors"][2]["target"][1]+=8;self.write(wrong)
        with self.assertRaisesRegex(ValueError,"residual"):Registration(self.path)
        clipped=copy.deepcopy(self.spec)
        # Valid marker coordinates but opaque pixels reach further left.
        clipped["anchors"]=[{"id":"a","source":[10,10],"target":[0,10]},
                            {"id":"b","source":[20,10],"target":[10,10]}]
        self.write(clipped)
        with self.assertRaisesRegex(ValueError,"alpha bounds"):export(self.path,self.root/"bad")
        self.assertFalse((self.root/"bad").exists())

    def test_reject_unsafe_path_and_stale_art(self):
        for drawing in ("../drawing.png","/tmp/drawing.png"):
            spec=copy.deepcopy(self.spec);spec["drawing"]=drawing;self.write(spec)
            with self.assertRaises(ValueError):Registration(self.path)
        (self.root/"alias.png").symlink_to(self.root/"drawing.png")
        spec=copy.deepcopy(self.spec);spec["drawing"]="alias.png";self.write(spec)
        with self.assertRaises(ValueError):Registration(self.path)
        self.write(self.spec);job=Registration(self.path)
        Image.new("RGBA",(40,32),"red").save(self.root/"drawing.png")
        with self.assertRaisesRegex(ValueError,"changed"):job.aligned()

    def test_real_cli_and_registered_exposure_scene(self):
        target=self.root/"registered"
        run=subprocess.run([sys.executable,"-m","anime_engine.registration","align",str(self.path),"--out",str(target)],
                           capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)
        report=json.loads(run.stdout);self.assertLess(report["max_error_px"],1e-9)
        sheet=self.root/"sheet.json";sheet.write_text(json.dumps({"version":1,"canvas":{"width":120,"height":100,"fps":24,"frames":4},
            "tracks":[{"id":"reference","exposures":[{"drawing":"reference.png","hold":4}]},
                      {"id":"variant","exposures":[{"drawing":"registered/aligned.png","hold":4}]}]}))
        scene=self.root/"scene.json";compile_scene(ExposureSheet(sheet),scene)
        frame=Scene(scene).frame(3)
        self.assertEqual(frame.getpixel((41,31)),(0,0,255,255))
        self.assertEqual(frame.getpixel((37,28)),(255,165,0,255))

    def test_noisy_artist_anchor_fit_reports_bounded_residual(self):
        spec=copy.deepcopy(self.spec)
        spec["max_error_px"]=1.5
        spec["anchors"][2]["target"][1]+=1
        self.write(spec)
        result=Registration(self.path).report()
        self.assertGreater(result["max_error_px"],0)
        self.assertLess(result["max_error_px"],1.5)
        self.assertAlmostEqual(result["rms_error_px"],math.sqrt(sum(x["error_px"]**2 for x in result["landmarks"])/3))
