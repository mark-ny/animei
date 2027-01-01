"""Original continuous portrait action, redrawn sleeve and actual contact."""
import json
import math
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageChops
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import courier_signalglass as demo


class SignalglassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'signalglass'
        demo.build(cls.root,ss=1)
        cls.scene=Scene(cls.root/'scene.json')
        cls.report=json.loads((cls.root/'signalglass-report.json').read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_native_single_shot_and_no_audio(self):
        p=Project(self.root/'project.json')
        self.assertEqual((p.size,p.fps,p.frames),(demo.SIZE,demo.FPS,demo.FRAMES))
        self.assertEqual(p.summary()['cuts'],[])
        self.assertFalse(p.audio or p.audio_clips)
        self.assertEqual(len({r['rgba_sha256'] for r in self.report['samples']}),10)
        self.assertNotEqual(p.frame(0).tobytes(),p.frame(32).tobytes())
        self.assertNotEqual(p.frame(32).tobytes(),p.frame(95).tobytes())

    def test_all_bone_lengths_wrist_contact_and_visible_sighting(self):
        r=self.report
        self.assertLess(r['upper_and_forearm_max_native_length_error'],1e-6)
        self.assertLess(r['wrist_max_native_error'],1e-6)
        self.assertLess(r['eye_max_native_error'],1e-6)
        self.assertGreaterEqual(r['min_sleeve_alpha'],220)
        self.assertGreaterEqual(r['min_head_eye_alpha'],220)
        self.assertGreaterEqual(r['min_finger_grip_alpha'],220)
        self.assertEqual(r['sight_frames'],18)
        self.assertGreaterEqual(r['min_prop_frame_margin'],12)
        self.assertEqual(len(r['rendered_pin_checks']),12)
        self.assertEqual(len(r['occlusion_checks']),len(demo.EXPOSURES))
        self.assertTrue(all(not c['opaque_overlap'] for c in r['occlusion_checks'] if c['frame']<30 or c['frame']>=52))
        self.assertGreaterEqual(min(r['native_asset_pins'].values()),220)
        s=self.scene
        positions=[]
        for f in range(demo.FRAMES):
            exposure=max(i for i in demo.EXPOSURES if i<=f)
            w,e,_=demo.pose_at(exposure)
            self.assertAlmostEqual(math.dist(demo.SHOULDER,e),demo.UPPER)
            self.assertAlmostEqual(math.dist(e,w),demo.FOREARM)
            mats=s.world_matrices(f/demo.FPS)[0]
            self.assertLess(math.dist(point(mats['palm'],*demo.WRIST),w),1e-6)
            self.assertLess(math.dist(point(mats['glass'],*demo.GRIP),
                                     point(mats['fingers'],*demo.GRIP)),1e-6)
            pin=point(mats['glass'],*demo.EYEPIECE)
            if demo.SIGHT_FIRST<=f<=demo.SIGHT_LAST:
                self.assertLess(math.dist(pin,demo.EYE),1e-6)
            positions.append(pin)
        self.assertGreater(math.dist(positions[0],demo.EYE),250)
        self.assertGreater(math.dist(positions[-1],demo.EYE),250)
        self.assertTrue(all(x<=8 for x in r['face_outside'].values()))

    def test_redrawn_cloth_and_real_focus_fingers(self):
        self.assertEqual(self.report['sleeve_exposures'],len(demo.EXPOSURES))
        self.assertLess(self.report['asset_pixels'],64_000_000)
        # Fixed-origin, changeable actual native drawings; shoulder remains
        # anchored without substituting a global affine transform.
        with Image.open(self.root/'sleeve-000.png') as a, Image.open(self.root/'sleeve-032.png') as b:
            self.assertEqual(a.size,b.size)
            self.assertGreater(sum(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).histogram()[1:]),20000)
        with Image.open(self.root/'fingers.png') as a, Image.open(self.root/'fingers-focus.png') as b:
            self.assertEqual(a.size,b.size)
            self.assertGreater(sum(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).histogram()[1:]),60)
            self.assertGreaterEqual(min(a.getpixel(demo.GRIP)[3],b.getpixel(demo.GRIP)[3]),220)

    def test_no_overwrite(self):
        original=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):
            demo.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),original)


if __name__=='__main__':
    unittest.main()
