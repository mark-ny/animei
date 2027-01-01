"""Grounded lantern retrieval and an original editable full-body acting study."""
from __future__ import annotations
import json, math, tempfile, unittest
from pathlib import Path
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import emberstep as e


class EmberstepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'emberstep'
        e.build(cls.root,ss=1)
        cls.scene=Scene(cls.root/'scene.json')
        cls.report=json.loads((cls.root/'emberstep-report.json').read_text())

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_native_project_and_editable_exposures(self):
        p=Project(self.root/'project.json')
        self.assertEqual((p.size,p.fps,p.frames),(e.SIZE,e.FPS,e.FRAMES))
        self.assertFalse(p.audio or p.audio_clips)
        self.assertLessEqual(self.report['decoded_source_pixels'],64_000_000)
        for name in ('torso','near-leg','far-leg','near-sleeve','back-sleeve','near-hand','back-hand','near-forearm'):
            self.assertEqual(len(self.scene.ids[name]['cels']),len(e.EXPOSURES))
            self.assertEqual(len({e.sha(z[1].tobytes()) for z in self.scene.ids[name]['cels']})>15,True)
        self.assertEqual(len(set(self.report['sample_sha256'].values())),len(e.SAMPLES))
        self.assertEqual(self.report['min_attachment_alpha'],255)

    def test_grounded_crouch_and_weight_transfer(self):
        self.assertLess(self.report['bone_length_error'],1e-6)
        initial,loaded,raised=e.pose(0),e.pose(e.CONTACT),e.pose(76)
        self.assertGreater(loaded['root'][1]-initial['root'][1],110)
        self.assertGreater(loaded['head'][1]-initial['head'][1],100)
        self.assertLess(raised['root'][1],initial['root'][1]+15)
        self.assertEqual(initial['near'][-1],e.NEAR_FOOT)
        self.assertEqual(loaded['far'][-1],e.FAR_FOOT)
        self.assertEqual(e.pose(e.STEP[1])['far'][-1],e.NEW_FAR_FOOT)
        self.assertEqual(e.pose(e.STEP[1])['near'][-1],e.NEAR_FOOT)
        self.assertGreater(817-e.pose(104)['far'][-1][1],40)
        for f in range(e.FRAMES):
            p=e.pose(f)
            self.assertEqual(p['near'][-1],e.NEAR_FOOT)
            if f<=e.STEP[0]:self.assertEqual(p['far'][-1],e.FAR_FOOT)
            if f>=e.STEP[1]:self.assertEqual(p['far'][-1],e.NEW_FAR_FOOT)
        self.assertEqual(len(self.report['planted_sole_frames']),2*e.FRAMES-(e.STEP[1]-e.STEP[0]-1))
        self.assertTrue(all(v['alpha']>=110 for v in self.report['projected_planted_feet']))

    def test_glass_lantern_support_and_exact_grip(self):
        self.assertEqual(len(self.report['held_lantern_frames']),e.FRAMES-e.CONTACT)
        self.assertEqual(len(self.report['projected_lantern_contact']),e.FRAMES-e.CONTACT)
        self.assertTrue(all(min(v['alpha'])>=110 for v in self.report['projected_lantern_contact']))
        for f in (0,e.CONTACT):
            self.assertTrue(all(v>=80 for v in self.report['pose_rows'][f]['plinth_support_alpha']))
        for f in range(e.FRAMES):
            p=e.pose(f)
            m=self.scene.world_matrices(f/e.FPS)[0]
            q=point(m['lamp-control'],0,0)
            self.assertLess(math.dist(q,e.n(p['grip'])),1e-6)
            if f<e.CONTACT:self.assertEqual(p['grip'],e.LAMP_START)
            else:self.assertAlmostEqual(p['grip'][0]-p['arm'][-1][0],19.)
        self.assertGreater(e.pose(42)['grip'][1]-e.pose(76)['grip'][1],120)

    def test_closer_story_payoff_and_no_overwrite(self):
        track=self.scene.camera
        self.assertLess(track.evaluate(121/e.FPS)['scale'],1.05)
        self.assertGreater(track.evaluate(122/e.FPS)['scale'],1.65)
        self.assertEqual(self.scene.ids['lamp-lit']['track'].evaluate(75/e.FPS)['opacity'],1)
        self.assertGreater(self.scene.ids['face-warm']['track'].evaluate(142/e.FPS)['opacity'],.65)
        self.assertEqual(self.scene.ids['face-ink']['cels'][0][0],0)
        data=(self.root/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):e.build(self.root,ss=1)
        self.assertEqual((self.root/'project.json').read_bytes(),data)


if __name__=='__main__':unittest.main()
