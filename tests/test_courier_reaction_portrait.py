"""Original silent native reaction, actual pose bank and editable keyfaces."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image,ImageChops
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.ora import import_ora
from examples import courier_reaction_portrait as demo


class CourierReactionPortraitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        cls.out=cls.root/'reaction'
        cls.model=demo.build(cls.out,ss=1,with_handoff=True)
        cls.scene=Scene(cls.out/'reaction-scene.json')

    def test_native_registered_person_and_distinct_linked_pose_bank(self):
        m=self.model
        p=Project(self.out/'project.json')
        self.assertEqual((p.frames,p.fps,p.size),(96,24,(1080,1920)))
        self.assertEqual(m['head_pivot'],[540,950])
        self.assertEqual(m['wide_mapping'],{'scale':.315,'offset':[249.9,380.75]})
        self.assertEqual(m['angles'],['front','near','quarter','lower'])
        self.assertEqual(len(set(m['states'])),13)
        self.assertTrue(all(x>=250 for x in m['head_pins'].values()))
        self.assertTrue(all(x>2000 for x in m['head_silhouette_changed_pixels']))
        self.assertLessEqual(m['scene_asset_pixels'],64_000_000)
        self.assertTrue(m['stage_alpha_exact'])
        rows={r['id']:r for r in json.loads((self.out/'reaction-scene.json').read_text())['layers']}
        self.assertNotIn('capsule-art',rows);self.assertNotIn('hand-art',rows)
        for ident in ('head-art','eyes-art','brows-art','mouth-art'):
            self.assertEqual([round(x['t']*24) for x in rows[ident]['cels']],[f for f,s in demo.SCHEDULE])
            self.assertEqual([x['asset'] for x in rows[ident]['cels']],[m['states'][s][ident] for f,s in demo.SCHEDULE])
        # Every new face layer remains inside its pose head silhouette and
        # registered crop (the generator also validates this at build time).
        for state,bank in m['states'].items():
            alpha=Image.open(self.out/bank['head-art']).getchannel('A')
            for cat,box in m['face_crops'].items():
                im=Image.open(self.out/bank[cat+'-art']).getchannel('A')
                self.assertIsNotNone(im.getbbox())
                self.assertLessEqual(ImageChops.multiply(im,ImageChops.invert(alpha.crop(box))).getextrema()[1],8)

    def test_actual_source_pupil_motion_and_blink(self):
        r=self.model['pupil_observations']
        for state in ('lower-blink','front-blink'):
            self.assertTrue(all(x['pupil_pixels']==0 and x['normalized_pupil'] is None for x in r[state]))
        for before,after in (('front-check','front-relief'),('near-check','near-rise'),('lower-check','lower-relief')):
            for a,b in zip(r[before],r[after]):
                x,y=a['normalized_pupil'];X,Y=b['normalized_pupil']
                self.assertGreater(x-X,.035);self.assertGreater(y-Y,.035)
                self.assertGreater(a['pupil_pixels'],20)
        # Front final blink's half-lid preserves the intended settled
        # horizontal eyeline rather than jumping sideways.
        for a,b in zip(r['front-half'],r['front-relief']):
            self.assertLess(abs(a['normalized_pupil'][0]-b['normalized_pupil'][0]),.025)

    def test_actual_native_render_and_editable_keypose_ora(self):
        m=self.model
        for rec in m['review_frames']:
            im=self.scene.frame(rec['frame'])
            self.assertEqual(hashlib.sha256(im.tobytes()).hexdigest(),rec['native_rgba_sha256'])
        self.assertEqual(m['editable_batch_pose_count'],3)
        handoff=self.out/'artist-pose-handoff'
        self.assertEqual(hashlib.sha256((handoff/'batch.json').read_bytes()).hexdigest(),m['editable_batch_sha256'])
        ora=handoff/'poses'/'lower-relief'/'handoff'/'artwork.ora'
        if not ora.is_file():
            ora=next((handoff/'poses'/'lower-relief').rglob('artwork.ora'))
        target=self.root/'ora-roundtrip'
        import_ora(ora,target)
        src=self.out/'artist-pose-source'/'lower-relief'
        expected=Image.new('RGBA',(1080,1920))
        for ident in ('head-art','eyes-art','brows-art','mouth-art'):
            expected.alpha_composite(Image.open(src/(ident+'.png')).convert('RGBA'))
        self.assertEqual(Image.open(target/'merged.png').convert('RGBA').tobytes(),expected.tobytes())

    def test_fresh_output_guard(self):
        raw=(self.out/'reaction-model.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'output exists'):
            demo.build(self.out,ss=1,with_handoff=False)
        self.assertEqual((self.out/'reaction-model.json').read_bytes(),raw)


if __name__=='__main__':unittest.main()
