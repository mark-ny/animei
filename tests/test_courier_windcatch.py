"""Native ballistic catch, authored recoil, and silhouette contact regression."""
from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops
from anime_engine.core import Scene, IDENTITY, matrix
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import courier_windcatch as demo


class WindcatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'windcatch'
        demo.build(cls.root,ss=1)
        cls.scene=Scene(cls.root/'scene.json')
        cls.project=Project(cls.root/'project.json')
        cls.report=json.loads((cls.root/'windcatch-report.json').read_text())

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_single_native_take(self):
        p=self.project
        self.assertEqual((p.frames,p.fps,p.size),(96,24,(1080,1920)))
        self.assertEqual(p.summary()['cuts'],[])
        self.assertFalse(p.audio or p.audio_clips)
        frames=[p.frame(f).tobytes() for f in (0,13,19,23,24,31,36,55,77,95)]
        self.assertEqual(len(set(frames)),10)

    def test_independent_ballistic_path_and_carry(self):
        s=self.scene;c=demo.CATCH;flight=[];grips=[]
        for f in range(demo.FRAMES+1):
            w=s.world_matrices(f/demo.FPS)[0]
            hand=point(w['right-hand'],*demo.HAND)
            prop=point(w['dispatch-control'],*demo.PIN)
            if f<=c:flight.append(prop)
            if f>=c:grips.append(math.dist(hand,prop))
        self.assertEqual(len(grips),73)
        self.assertLess(max(grips),1e-6)
        for a,b in zip(flight,flight[1:]):self.assertAlmostEqual(b[0]-a[0],-17,places=6)
        for a,b,c in zip(flight,flight[1:],flight[2:]):self.assertAlmostEqual(c[1]-2*b[1]+a[1],.7,places=6)
        self.assertGreater(math.dist(flight[0],flight[-1]),400)
        # Momentum is absorbed by the actual body motion after catch;
        # no arbitrary object snap back or delay before attached transport.
        track=s.ids['dispatch-control']['track']
        self.assertLess(track.evaluate(31/demo.FPS)['x'],track.evaluate(24/demo.FPS)['x']-100)
        self.assertGreater(track.evaluate(31/demo.FPS)['y'],track.evaluate(24/demo.FPS)['y']+80)

    def test_anchored_recoil_and_actual_mesh(self):
        r=self.report
        self.assertGreater(r['mesh_triangle_checks'],25_000)
        self.assertEqual(r['planted_checks'],169)
        self.assertLess(r['max_planted_error_px'],1e-6)
        self.assertLess(r['max_joint_error_px'],1e-6)
        self.assertLess(r['max_grip_angle_error_deg'],1e-6)
        self.assertLessEqual(r['max_boot_ink_depth_px'],1.01)
        self.assertGreater(r['max_lift_px'],30)
        s=self.scene
        # Inspect every mesh at all frame boundaries, including the
        # held endpoint even though it is outside encoded presentation.
        for f in range(s.frames+1):
            w=s.world_matrices(f/demo.FPS)[0]
            for l in s.layers:
                if 'mesh' in l:
                    m=l['mesh'];m.check_pose(m.deform(f/demo.FPS,l['id'],w,s.bind,IDENTITY))
        root=s.ids['pelvis']['track']
        self.assertGreater(root.evaluate(36/demo.FPS)['y']-root.evaluate(24/demo.FPS)['y'],55)
        self.assertGreater(root.evaluate(36/demo.FPS)['y']-root.evaluate(95/demo.FPS)['y'],60)

    def test_rendered_contact_and_authored_finger_exposure(self):
        s=self.scene
        for f in (19,24,31,55,95):
            w=s.world_matrices(f/demo.FPS)[0]
            c=s.camera.evaluate(f/demo.FPS);c['x']+=540;c['y']+=960
            cam=matrix(c,(540,960))
            pin=tuple(round(v) for v in point(cam,*point(w['dispatch-control'],*demo.PIN)))
            h=s.frame(f,layer_ids=['hand-art'],transparent=True).getchannel('A')
            p=s.frame(f,layer_ids=['dispatch'],transparent=True).getchannel('A')
            if f<demo.CATCH:self.assertEqual(sum(ImageChops.multiply(h,p).histogram()[128:]),0)
            else:
                self.assertGreaterEqual(h.getpixel(pin),128)
                self.assertGreaterEqual(p.getpixel(pin),128)
        with Image.open(self.root/'hand-open.png') as a, Image.open(self.root/'hand-curl.png') as b, Image.open(self.root/'hand-pinch.png') as c:
            self.assertEqual(a.size,b.size);self.assertEqual(b.size,c.size)
            self.assertIsNotNone(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).getbbox())
            self.assertIsNotNone(ImageChops.difference(c.getchannel('A'),b.getchannel('A')).getbbox())
            self.assertGreaterEqual(b.getpixel(demo.PIVOTS['right-hand'])[3],128)
        with Image.open(self.root/'face-inspect.png') as a, Image.open(self.root/'face-relief.png') as b, Image.open(self.root/'head-inspect.png') as h:
            self.assertIsNotNone(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).getbbox())
            self.assertLessEqual(ImageChops.multiply(b.getchannel('A'),ImageChops.invert(h.getchannel('A'))).getextrema()[1],8)
        self.assertLessEqual(self.report['asset_pixels'],64_000_000)

    def test_refuses_existing_destination(self):
        before=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):demo.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),before)


if __name__=='__main__':unittest.main()
