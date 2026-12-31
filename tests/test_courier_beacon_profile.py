"""Original profile cut-in: scope, linked drawings, and actual pixel proof."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops
from anime_engine.core import Scene
from anime_engine.timeline import Project
from examples import courier_beacon_profile as demo


class BeaconProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        background=cls.root/'stage.png'
        Image.new('RGB',demo.SIZE,'#344751').save(background)
        cls.art=cls.root/'profile';cls.art.mkdir()
        cls.report=demo.author(cls.art,background,ss=1)
        cls.path=cls.art/'profile.json'
        cls.path.write_text(json.dumps(demo.scene_doc()))
        cls.scene=Scene(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_profile_keys_share_neck_and_actual_face_registration(self):
        self.assertTrue(all(v>=224 for v in self.report['neck_alpha'].values()))
        self.assertGreater(min(self.report['head_silhouette_changed_pixels']),10000)
        self.assertTrue(all(v<=8 for v in self.report['registered_ink_max_outside_alpha'].values()))
        self.assertEqual(len(self.report['registered_ink_max_outside_alpha']),6)
        # Three independently inked profiles, not rotated duplicate frames.
        for p in demo.POSES:
            with Image.open(self.art/f'profile-head-{p}.png') as im:
                self.assertEqual(im.size,demo.SIZE)
                self.assertGreaterEqual(im.getpixel(demo.NECK)[3],224)
        # Independently controlled light on physically visible coat/scarf.
        with Image.open(self.art/'profile-shoulder-light.png') as a, Image.open(self.art/'profile-coat.png') as b, Image.open(self.art/'profile-scarf.png') as c:
            body=ImageChops.lighter(b.getchannel('A'),c.getchannel('A'))
            self.assertIsNotNone(a.getbbox())
            self.assertLessEqual(ImageChops.multiply(a.getchannel('A'),ImageChops.invert(body)).getextrema()[1],64)

    def test_actual_native_expressions_lift_and_close(self):
        s=self.scene
        self.assertEqual((s.size,s.fps,s.frames),(demo.SIZE,demo.FPS,demo.INSERT_FRAMES))
        frames=[s.frame(f) for f in (0,4,8,15,19,23)]
        self.assertEqual(len({demo.sha(im.tobytes()) for im in frames}),6)
        self.assertEqual(frames[-1].size,demo.SIZE)
        # Iris paint exists on open pose, absent in blink source.
        def teal_pixels(name):
            with Image.open(self.art/name) as im:
                raw=im.tobytes()
                return sum(1 for r,g,b,a in zip(raw[0::4],raw[1::4],raw[2::4],raw[3::4]) if a>=128 and 36<=r<=95 and 95<=g<=145 and 85<=b<=145)
        self.assertGreater(teal_pixels('profile-ink-lift-wide.png'),30)
        self.assertEqual(teal_pixels('profile-ink-lift-blink.png'),0)

    def test_non_destructive_project_edit_exact_duration_and_context(self):
        # Actual Project parser and timeline, not only the revised dictionary.
        stage={'version':1,'canvas':{'width':1080,'height':1920,'fps':24,'duration':4},
               'layers':[{'id':'stage'}]}
        (self.root/'wide.json').write_text(json.dumps(stage))
        base={'version':1,'canvas':{'width':1080,'height':1920,'fps':24},
              'shots':[{'scene':'wide.json','id':str(i),'start':0,'end':count}
                    for i,count in enumerate((44,28,54,36,24,60))]
                       +[{'scene':'wide.json','id':'observatory-beacon','start':0,'end':54}]}
        before=copy.deepcopy(base);after=demo.revise_project(base,'profile/profile.json')
        self.assertEqual(base,before)
        self.assertEqual(base['shots'][:6],after['shots'][:6])
        self.assertEqual(after['shots'][-3]['end'],16)
        self.assertEqual(after['shots'][-1]['start'],40)
        self.assertEqual(after['shots'][-1]['scene'],'wide.json')
        path=self.root/'project.json';path.write_text(json.dumps(after))
        project=Project(path)
        self.assertEqual(project.frames,300)
        self.assertEqual(project.summary()['cuts'],demo.CUTS)
        self.assertNotEqual(project.frame(278).tobytes(),project.frame(261).tobytes())

    def test_wrong_finale_refused(self):
        for patch in ({'id':'other'},{'start':1},{'end':55}):
            doc={'shots':[{'id':'observatory-beacon','start':0,'end':54,**patch}]}
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                demo.revise_project(doc,'profile.json')


if __name__=='__main__':unittest.main()
