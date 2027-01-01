"""Bilateral prop contact, expressive camera beats and editable artwork."""
import json, math, tempfile, unittest
from pathlib import Path
from anime_engine.core import Scene
from anime_engine.timeline import Project
from examples import paperlight as p


class PaperlightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.temp.name)/'paperlight'
        p.build(cls.path,ss=1)
        cls.scene=Scene(cls.path/'scene.json')
        cls.report=json.loads((cls.path/'paperlight-report.json').read_text())

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_original_native_layers_and_exposures(self):
        project=Project(self.path/'project.json')
        self.assertEqual((project.size,project.fps,project.frames),(p.SIZE,p.FPS,p.FRAMES))
        self.assertFalse(project.audio or project.audio_clips)
        self.assertLess(self.report['decoded_source_pixels'],64_000_000)
        for name in ('left-sleeve','right-sleeve','left-hand',
                     'right-hand','left-thumb','right-thumb','letter'):
            layer=self.scene.ids[name]['cels']
            self.assertEqual(len(layer),len(p.EXPOSURES))
            self.assertGreater(len({p.sha(k[1].tobytes()) for k in layer}),10)
        self.assertEqual(len(set(self.report['sample_sha256'].values())),len(p.SAMPLES))

    def test_bilateral_registered_fold_and_arm_lengths(self):
        self.assertLess(self.report['bone_length_error'],1e-6)
        self.assertGreaterEqual(self.report['min_source_contact_alpha'],130)
        self.assertEqual(len(self.report['poses']),p.FRAMES)
        self.assertEqual(len(self.report['projected_grip']),len(p.SAMPLES))
        self.assertTrue(all(min(row['alpha'])>=100 for row in self.report['projected_grip']))
        initial=p.pose(0);open_pose=p.pose(84)
        self.assertGreater(math.dist(open_pose['pin_l'],open_pose['pin_r']),
                           2*math.dist(initial['pin_l'],initial['pin_r']))
        self.assertEqual(open_pose['paper']['depth'],0)
        self.assertGreater(initial['paper']['depth'],20)
        for f in range(p.FRAMES):
            a=p.pose(f)
            for side,pin in [('left',a['pin_l']),('right',a['pin_r'])]:
                sh,el,w=a[side]
                self.assertAlmostEqual(math.dist(sh,el),p.UPPER)
                self.assertAlmostEqual(math.dist(el,w),p.LOWER)
                self.assertGreater(math.dist(w,pin),32)

    def test_expressive_motivated_insert_and_reaction(self):
        scene=self.scene;cam=scene.camera
        self.assertLess(cam.evaluate(43/p.FPS)['scale'],1.1)
        self.assertGreater(cam.evaluate(44/p.FPS)['scale'],1.75)
        self.assertGreater(cam.evaluate(90/p.FPS)['scale'],1.75)
        self.assertLess(cam.evaluate(91/p.FPS)['scale'],1.4)
        self.assertGreater(p.pose(44)['head'],12)
        self.assertLess(p.pose(112)['head'],-5)
        self.assertGreater(p.pose(60)['body']['y']-p.pose(112)['body']['y'],15)
        self.assertGreaterEqual(len(scene.ids['face-ink']['cels']),12)
        self.assertGreaterEqual(len(scene.ids['lock']['cels']),7)
        self.assertTrue(all(s['frame'] in p.SAMPLES for s in self.report['projected_grip']))

    def test_no_overwrite(self):
        orig=(self.path/'project.json').read_bytes()
        with self.assertRaises((ValueError,FileExistsError)):
            p.build(self.path,ss=1)
        self.assertEqual((self.path/'project.json').read_bytes(),orig)


if __name__=='__main__':unittest.main()
