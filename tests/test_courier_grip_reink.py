"""Original detailed macro hand, exact grip/forearm registration and ORA."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from anime_engine.core import Scene
from anime_engine.timeline import Project
from examples import courier_signal_insert as original
from examples import courier_grip_reink as demo


def inv(root):
    return {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in root.rglob('*') if f.is_file()}


class CourierGripReinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        source=original.make(cls.root/'original',ss=1)
        # Same released original registered asset scene, with an explicitly
        # authored motion/light variation to test the actual dynamic layer.
        doc=json.loads(source.read_text())
        doc['canvas']['duration']=1
        rows={r['id']:r for r in doc['layers']}
        rows['right-hand']['keyframes']=[{'t':0,'x':885,'y':932,'rotation':-3},
                                       {'t':1,'x':856,'y':936,'rotation':6,'ease':'smooth'}]
        rows['insert-light']['keyframes']=[{'t':0,'opacity':0},{'t':1,'opacity':1,'ease':'linear'}]
        cls.source=source.parent/'test-insert.json';cls.source.write_text(json.dumps(doc))
        cls.original=inv(source.parent)
        cls.output=cls.root/'reink'
        cls.report=demo.build(cls.source,cls.output,ss=1)

    def test_actual_registration_geometry_and_scene_scope(self):
        r=self.report
        p=Project(self.output/'project.json')
        self.assertEqual((p.frames,p.fps,p.size),(24,24,(1080,1920)))
        self.assertEqual(r['mapping'],{'scale':3,'offset':[-1215,-3358],'grip':[660,692],'wrist':[885,932],'center':[540,920]})
        self.assertEqual(r['same_control_checks'],275)
        self.assertLess(r['max_grip_mapping_gap_px'],1e-8)
        self.assertGreaterEqual(min(r['pins'].values()),250)
        self.assertTrue(all(min(x[k] for k in ('hand_grip','capsule_grip','hand_wrist','sleeve_wrist'))>=128 for x in r['actual_pin_samples']))
        self.assertTrue(r['sleeve_alpha_exact'])
        self.assertTrue(r['cel_light_alpha_exact'])
        self.assertTrue(all(r['actual_reflection_alpha_exact']))
        self.assertTrue(all(v>=128 for v in r['actual_sleeve_right_edge_alpha']))
        self.assertTrue(r['intentional_contour_revision'])
        self.assertGreater(r['hand_silhouette_iou'],.55)
        self.assertLess(r['hand_silhouette_iou'],.95)
        self.assertNotEqual(r['old_hand_alpha_sha256'],r['new_hand_alpha_sha256'])
        self.assertGreater(min(x['changed_pixels'] for x in r['review_frames']),20000)
        old=json.loads(self.source.read_text());new=json.loads((self.output/'refined-grip-scene.json').read_text())
        self.assertEqual({k:v for k,v in old.items() if k!='layers'},{k:v for k,v in new.items() if k!='layers'})
        oldrows={x['id']:x for x in old['layers']};newrows={x['id']:x for x in new['layers']}
        self.assertEqual(set(oldrows),set(newrows))
        for ident in oldrows:
            if ident in demo.CHANGED:
                self.assertEqual({k:v for k,v in oldrows[ident].items() if k!='asset'},{k:v for k,v in newrows[ident].items() if k!='asset'})
            else:self.assertEqual(oldrows[ident],newrows[ident])

    def test_actual_native_ora_and_unchanged_sources(self):
        r=self.report
        self.assertTrue(r['ora_roundtrip_exact'])
        self.assertEqual(r['ora_hidden_mask_coverage_exact'],{'shadow':True,'key':True,'rim':True})
        art=self.output/'hand-art-source'
        self.assertTrue((art/'grade'/'artwork.ora').is_file())
        self.assertEqual(Image.open(art/'grade-import'/'merged.png').convert('RGBA').tobytes(),
                         Image.open(self.output/'insert-hand-refined.png').convert('RGBA').tobytes())
        self.assertEqual(Image.open(self.output/'insert-sleeve-refined.png').getchannel('A').tobytes(),
                         Image.open(self.output/'insert-sleeve-art.png').getchannel('A').tobytes())
        self.assertEqual(inv(self.source.parent),self.original)
        for name,digest in r['source_sha256'].items():
            self.assertEqual(hashlib.sha256((self.output/name).read_bytes()).hexdigest(),digest)
        self.assertTrue((self.output/'hand-detail-review.png').is_file())

    def test_fresh_target_and_bad_registration(self):
        with self.assertRaisesRegex(ValueError,'output exists'):
            demo.build(self.source,self.output,ss=1)
        doc=json.loads(self.source.read_text())
        next(r for r in doc['layers'] if r['id']=='right-hand')['pivot']=[886,932]
        bad=self.source.parent/'bad-grip.json';bad.write_text(json.dumps(doc))
        try:
            with self.assertRaisesRegex(ValueError,'control registration'):
                demo.build(bad,self.root/'bad',ss=1)
            self.assertFalse((self.root/'bad').exists())
        finally:bad.unlink()
        self.assertEqual(inv(self.source.parent),self.original)


if __name__=='__main__':unittest.main()
