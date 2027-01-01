"""Native gatehouse tests: authored mechanism, pose support and complete motion."""
from __future__ import annotations
import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops, ImageStat
from anime_engine.core import Scene, IDENTITY
from anime_engine.timeline import Project
from anime_engine.rig import point
from examples import courier_gatehouse as demo


class GatehouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'gatehouse'
        # Full original native rig from published source and the exact local
        # entry point, no repository test media or private source dependency.
        demo.build(cls.root,ss=1)
        cls.project=Project(cls.root/'project.json')
        cls.wide=Scene(cls.root/'wide/scene.json')
        cls.gear=Scene(cls.root/'gears/scene.json')
        cls.report=json.loads((cls.root/'gatehouse-report.json').read_text())

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_project_clock_and_cut_boundaries(self):
        p=self.project
        self.assertEqual((p.frames,p.fps,p.size),(144,24,(1080,1920)))
        self.assertEqual(p.summary()['cuts'],[48,72]);self.assertFalse(p.audio or p.audio_clips)
        for f in (0,27,47,48,71,72,143):
            self.assertEqual(p.frame(f).size,demo.SIZE)
        for a,b in ((47,48),(71,72),(0,143)):
            self.assertNotEqual(p.frame(a).tobytes(),p.frame(b).tobytes())

    def test_whole_rig_contact_and_actual_mesh_pose(self):
        r=self.report
        self.assertEqual(r['grip_checks'],35);self.assertEqual(r['planted_checks'],266)
        for key in ('max_grip_error_px','max_grip_angle_error_deg','max_planted_error_px','max_joint_gap_px'):
            self.assertLess(r[key],1e-6)
        self.assertLessEqual(r['max_boot_ink_depth_px'],.50001)
        self.assertGreater(r['max_lift_px'],30)
        self.assertGreater(r['mesh_triangle_checks'],30_000)
        self.assertEqual(r['released_hand_ink_checks'],73)
        self.assertGreater(r['min_released_hand_ink_to_knob_px'],40)
        self.assertTrue(all(v>=128 for v in r['pin_alpha'].values()))
        # Independently recompute all grip frames and check the whole rig
        # even during the gear cut. This caught a failed tight elbow draft.
        s=self.wide
        for f in range(s.frames):
            w,_=s.world_matrices(f/demo.FPS)
            for l in s.layers:
                if 'mesh' in l:
                    m=l['mesh'];m.check_pose(m.deform(f/demo.FPS,l['id'],w,s.bind,IDENTITY))
            if demo.CONTACT[0]<=f<=demo.CONTACT[1]:
                self.assertLess(math.dist(point(w['right-hand'],*demo.HAND),
                                          point(w['lever-control'],*demo.GRIP)),1e-6)

    def test_gate_follows_lever_and_actual_warm_opening(self):
        s=self.wide;t=s.ids['portcullis']['track'];origin=self.report['cropped_asset_origins']['portcullis'][1]
        self.assertAlmostEqual(t.evaluate(52/demo.FPS)['y'],origin)
        self.assertAlmostEqual(s.ids['lever-control']['track'].evaluate(52/demo.FPS)['rotation'],-25)
        self.assertAlmostEqual(t.evaluate(94/demo.FPS)['y']-origin,-1320)
        self.assertLess(s.ids['threshold-light']['track'].evaluate(52/demo.FPS)['opacity'],.01)
        self.assertGreater(s.ids['threshold-light']['track'].evaluate(100/demo.FPS)['opacity'],.99)
        # Actual opening in the composed plate, not just a key or one asset.
        box=(825,805,1018,1020)
        before=ImageStat.Stat(s.frame(0).convert('RGB').crop(box)).mean
        after=ImageStat.Stat(s.frame(101).convert('RGB').crop(box)).mean
        self.assertGreater(after[0]-before[0],45)
        self.assertGreater((after[0]-after[2])-(before[0]-before[2]),30)

    def test_independent_scarf_cels_and_cog_pitch(self):
        r=self.report
        self.assertLess(r['decoded_wide_asset_pixels'],64_000_001)
        with Image.open(self.root/'wide/scarf-tail-0.png') as ref:
            for i in (1,2,3):
                with Image.open(self.root/f'wide/scarf-tail-{i}.png') as cel:
                    self.assertEqual(cel.size,ref.size)
                    self.assertIsNotNone(ImageChops.difference(cel.getchannel('A'),ref.getchannel('A')).getbbox())
        self.assertEqual(r['mechanism']['samples'],25)
        self.assertLess(demo.check_gear(self.gear)['max_pitch_travel_error_px'],1e-6)
        self.assertNotEqual(self.gear.frame(0).tobytes(),self.gear.frame(23).tobytes())

    def test_refuses_to_overwrite_existing_project(self):
        before=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):demo.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),before)


if __name__=='__main__':unittest.main()
