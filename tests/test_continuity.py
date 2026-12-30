"""Camera-independent registered landmarks at exact hard-cut trim instants."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from PIL import Image
from anime_engine.continuity import check_continuity


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        Image.new("RGBA",(4,4),"red").save(self.root/"dot.png")
        def scene(x,y,direction,camera):
            return {"version":1,"canvas":{"width":64,"height":64,"fps":24,"duration":2},
                    "camera":{"transform":camera},"layers":[{"id":"marker","asset":"dot.png",
                    "transform":{"x":x,"y":y},"keyframes":[{"t":2,"x":x+direction*48,"ease":"linear"}]}]}
        self.out=scene(10,10,1,{"scale":1.1})
        self.incoming=scene(49,23,2,{"scale":1.7,"x":-5})
        self.project={"version":1,"canvas":{"width":64,"height":64,"fps":24},
                      "shots":[{"id":"medium","scene":"medium.json","start":0,"end":12},
                               {"id":"close","scene":"close.json","start":0,"end":20}]}
        self.review={"version":1,"cuts":[{"outgoing":"medium","incoming":"close","markers":[
            {"id":"hand","out":{"layer":"marker","point":[0,0]},
             "in":{"layer":"marker","point":[0,0],"registration":{"scale":2,"translate":[5,3]}},
             "position_tolerance":.001,"velocity_tolerance":.001}]}]}
    def check(self,review=None):
        for name,data in (("medium",self.out),("close",self.incoming),("project",self.project)):
            (self.root/f"{name}.json").write_text(json.dumps(data))
        return check_continuity(self.root/"project.json",review or self.review)

    def test_independent_cameras_and_registered_close_insert(self):
        result=self.check()
        self.assertTrue(result["pass"])
        self.assertEqual(result["project_frames"],32)
        cut=result["cuts"][0]
        self.assertEqual(cut["timeline_cut_frame"],12)
        self.assertEqual(cut["outgoing_last_frame"],11)
        self.assertEqual(cut["outgoing_expected_frame"],12)
        metric=cut["markers"][0]
        self.assertAlmostEqual(metric["position_error_px"],0)
        self.assertAlmostEqual(metric["velocity_error_px_per_frame"],0)
        self.assertEqual(tuple(metric["out_reference"]),(22,10))

    def test_off_by_one_trim_and_velocity_drift_fail(self):
        self.project["shots"][1]["start"]=1
        result=self.check()
        self.assertFalse(result["pass"])
        self.assertAlmostEqual(result["cuts"][0]["markers"][0]["position_error_px"],1)
        self.project["shots"][1]["start"]=0
        self.incoming["layers"][0]["keyframes"][0]["x"]=49
        result=self.check()
        self.assertFalse(result["pass"])
        self.assertAlmostEqual(result["cuts"][0]["markers"][0]["position_error_px"],0)
        self.assertAlmostEqual(result["cuts"][0]["markers"][0]["velocity_error_px_per_frame"],1)

    def test_source_end_velocity_and_actual_cli_failure_report(self):
        self.project["shots"][0]["end"]=48
        self.incoming["layers"][0]["transform"]["x"]=121
        self.incoming["layers"][0]["keyframes"][0]["x"]=217
        result=self.check()
        self.assertTrue(result["pass"])
        self.assertEqual(result["cuts"][0]["outgoing_velocity_sample"],"backward")
        self.project["shots"][1]["start"]=1
        self.check()  # write the explicit off-by-one fixture for the CLI
        review=self.root/"review.json";review.write_text(json.dumps(self.review))
        process=subprocess.run([sys.executable,"-m","anime_engine.continuity",
            str(self.root/"project.json"),"--review",str(review)],capture_output=True,text=True)
        self.assertEqual(process.returncode,2)
        self.assertFalse(json.loads(process.stdout)["pass"])

    def test_reject_unreviewable_or_malformed_marks(self):
        for edit in (
            lambda r:r["cuts"][0].update(incoming="medium"),
            lambda r:r["cuts"][0]["markers"][0]["in"].update(layer="absent"),
            lambda r:r["cuts"][0]["markers"][0]["in"]["registration"].update(scale=0),
            lambda r:r["cuts"][0]["markers"][0].update(position_tolerance=-1),
        ):
            bad=copy.deepcopy(self.review);edit(bad)
            with self.assertRaises(ValueError):self.check(bad)
        self.project["shots"][1]["dissolve"]=2
        with self.assertRaisesRegex(ValueError,"only hard cuts"):self.check()
