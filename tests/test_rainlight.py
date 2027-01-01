"""Native authored figure, redrawn secondary motion and a visible contact."""
import json
import math
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageChops
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import rainlight as r


class RainlightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'rainlight'
        r.build(cls.root,ss=1)
        cls.scene=Scene(cls.root/'scene.json')
        cls.report=json.loads((cls.root/'rainlight-report.json').read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_native_duration_and_cel_budget(self):
        p=Project(self.root/'project.json')
        self.assertEqual((p.size,p.fps,p.frames),(r.SIZE,r.FPS,r.FRAMES))
        self.assertEqual(p.summary()['cuts'],[])
        self.assertFalse(p.audio or p.audio_clips)
        self.assertLessEqual(self.report['crop_asset_pixels'],64_000_000)
        self.assertEqual(len(set(self.report['sample_sha256'].values())),8)
        self.assertEqual(self.report['arm_cels'],len(r.ARM_FRAMES))
        self.assertEqual(self.report['secondary_cels_each'],len(r.SECONDARY_FRAMES))

    def test_actual_fingertip_and_moth_contact(self):
        s=self.scene
        self.assertLess(self.report['bone_length_error'],1e-6)
        self.assertEqual(len(self.report['contact_frames']),18)
        self.assertEqual(len(self.report['projected_contact_alpha']),18)
        self.assertEqual(len(self.report['cuff_and_wrist_alpha']),len(r.ARM_FRAMES))
        self.assertTrue(all(min(q['alpha'])>=110 for q in self.report['projected_contact_alpha']))
        self.assertTrue(all(min(q['alpha'])>=210 for q in self.report['cuff_and_wrist_alpha']))
        for f in range(r.FRAMES):
            pose=max(i for i in r.ARM_FRAMES if i<=f)
            w,e,_=r.arm_pose(pose)
            self.assertAlmostEqual(math.dist(r.SHOULDER,e),r.UPPER)
            self.assertAlmostEqual(math.dist(e,w),r.LOWER)
            m=s.world_matrices(f/r.FPS)[0]
            self.assertLess(math.dist(point(m['hand-control'],*r.native(r.WRIST)),r.native(w)),1e-6)
            if r.CONTACT_START<=f<=r.CONTACT_END:
                self.assertLess(math.dist(point(m['hand-control'],*r.native(r.HAND_TIP)),
                                          point(m['moth-control'],*r.native(r.MOTH_PIN))),1e-6)

    def test_drawn_intermediates_and_facial_changes(self):
        def delta(a,b,alpha=False):
            with Image.open(self.root/(a+'.png')) as im, Image.open(self.root/(b+'.png')) as jm:
                self.assertEqual(im.size,jm.size)
                if alpha:
                    d=ImageChops.difference(im.getchannel('A'),jm.getchannel('A'))
                    return sum(d.histogram()[1:])
                return sum(ImageChops.difference(im.convert('RGB'),jm.convert('RGB')).convert('L').histogram()[1:])
        self.assertGreater(delta('sleeve-000','sleeve-044',True),10000)
        self.assertGreater(delta('lock-000','lock-020',True),500)
        self.assertGreater(delta('scarf-000','scarf-024',True),3000)
        self.assertGreater(delta('hand-open','hand-unfurl',True),100)
        self.assertGreater(delta('hand-half','hand-unfurl',True),100)
        self.assertGreater(delta('face-discover','face-smile'),1000)
        self.assertGreater(delta('face-smile','face-smile-closed'),100)
        self.assertGreater(delta('moth-wide','moth-folded',True),300)
        self.assertGreater(delta('lamp-dark','lamp-lit'),1000)

    def test_light_story_and_no_overwrite(self):
        s=self.scene
        lights=s.ids['lit-lantern']['track']
        self.assertLess(lights.evaluate(10/r.FPS)['opacity'],.05)
        self.assertLess(lights.evaluate(70/r.FPS)['opacity'],.05)
        self.assertEqual(lights.evaluate(84/r.FPS)['opacity'],1)
        data=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):
            r.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),data)


if __name__=='__main__':unittest.main()
