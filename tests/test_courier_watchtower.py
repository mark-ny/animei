"""Native original scene: actual composition, contact and editable cels."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops
from anime_engine.core import Scene, matrix
from anime_engine.timeline import Project
from anime_engine.rig import point
from examples import courier_watchtower as demo


class WatchtowerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'watchtower'
        demo.build(cls.root,ss=1)
        cls.project=Project(cls.root/'project.json')
        cls.control=Scene(cls.root/'control/press.json')
        cls.report=json.loads((cls.root/'watchtower-report.json').read_text())

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_three_actual_shots_and_native_clock(self):
        p=self.project
        self.assertEqual((p.size,p.fps,p.frames),(demo.SIZE,demo.FPS,96))
        self.assertEqual(p.summary()['cuts'],[24,60]);self.assertFalse(p.audio or p.audio_clips)
        samples=self.report['samples']
        self.assertGreaterEqual(len(samples),14)
        self.assertEqual(len({s['native_rgba_sha256'] for s in samples}),len(samples))
        # Real evaluation on both sides of two hard cuts, not image filenames.
        for f in (0,23,24,59,60,95):
            self.assertEqual(p.frame(f).size,demo.SIZE)
        self.assertNotEqual(p.frame(23).tobytes(),p.frame(24).tobytes())
        self.assertNotEqual(p.frame(59).tobytes(),p.frame(60).tobytes())

    def test_registered_press_tracks_and_distinct_drawn_fingers(self):
        self.assertEqual(self.report['control']['contact_frames'],16)
        self.assertEqual(self.report['control']['max_native_pin_error'],0)
        self.assertGreater(min(self.report['control']['changed_contour_pixels']),300)
        for pose,checks in self.report['control']['registered_hand_pins'].items():
            self.assertGreaterEqual(min(checks.values()),230,pose)
        a=self.control
        start=point(a.world_matrices(0)[0]['switch'],*demo.CONTACT)
        pressed=point(a.world_matrices(14/demo.FPS)[0]['switch'],*demo.CONTACT)
        self.assertEqual((pressed[0]-start[0],pressed[1]-start[1]),(0,demo.PRESSED))
        self.assertNotEqual(point(a.world_matrices(0)[0]['hand-control'],*demo.CONTACT),start)
        for f in range(9,25):
            m=a.world_matrices(f/demo.FPS)[0]
            self.assertAlmostEqual(point(m['switch'],*demo.CONTACT)[0],point(m['hand-control'],*demo.CONTACT)[0])
            self.assertAlmostEqual(point(m['switch'],*demo.CONTACT)[1],point(m['hand-control'],*demo.CONTACT)[1])
        for pose in ('reach','touch','press'):
            with Image.open(self.root/f'control/hand-{pose}.png') as hand,Image.open(self.root/f'control/hand-light-{pose}.png') as light:
                self.assertIsNotNone(light.getbbox())
                self.assertLessEqual(ImageChops.multiply(light.getchannel('A'),ImageChops.invert(hand.getchannel('A'))).getextrema()[1],64)

    def test_emission_follows_press_and_face_reaction(self):
        c=self.control;track=c.ids['pilot']['track']
        self.assertEqual(track.evaluate(13/demo.FPS)['opacity'],0)
        self.assertGreater(track.evaluate(18/demo.FPS)['opacity'],.99)
        # Compare actual composed pilot area, accounting for camera movement.
        from PIL import ImageStat
        def pilot_mean(frame):
            cam=c.camera.evaluate(frame/demo.FPS);cx,cy=demo.SIZE[0]/2,demo.SIZE[1]/2
            cam['x']+=cx;cam['y']+=cy
            x,y=map(round,point(matrix(cam,(cx,cy)),*demo.LAMP))
            return ImageStat.Stat(c.frame(frame).convert('RGB').crop((x-60,y-60,x+60,y+60))).mean
        before=pilot_mean(9);after=pilot_mean(19)
        self.assertGreater(after[0]-before[0],25)
        early=Scene(self.root/'portrait/look.json');late=Scene(self.root/'portrait/relief.json')
        self.assertLess(early.ids['rim']['track'].evaluate(12/demo.FPS)['opacity'],.11)
        self.assertGreater(late.ids['rim']['track'].evaluate(12/demo.FPS)['opacity'],.8)
        self.assertTrue(all(v<=8 for v in self.report['portrait']['face_max_outside'].values()))
        self.assertTrue(all(v>=224 for v in self.report['portrait']['neck_alpha'].values()))

    def test_no_overwrite_existing_scene(self):
        before=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):
            demo.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),before)


if __name__=='__main__':unittest.main()
