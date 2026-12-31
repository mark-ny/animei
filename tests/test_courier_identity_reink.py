import hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageChops
from anime_engine.core import Scene
from examples import courier_pickup_demo as original
from examples import courier_refinement_demo as refined
from examples import courier_identity_reink as identity

class CourierIdentityReink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        p=original.make(cls.root/'original',ss=1)
        cls.source=refined.make(p,cls.root/'refined',ss=1)
        cls.path=identity.make(cls.source,cls.root/'identity',ss=1)
        cls.folder=cls.path.parent
        cls.report=json.loads((cls.folder/'courier-head-match.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_exact_scope_and_prior_source_preservation(self):
        inv=lambda p:{v.name:hashlib.sha256(v.read_bytes()).hexdigest() for v in p.iterdir() if v.is_file()}
        before,after=inv(self.source.parent),inv(self.folder)
        self.assertEqual(len(before),36);self.assertEqual(len(after),44)
        self.assertEqual(self.report['prior_source_files'],before)
        self.assertEqual(set(self.report['changed_artwork']),identity.FACE_REVISIONS)
        self.assertEqual(len(self.report['unchanged_prior_files']),24)
        self.assertEqual(self.report['unchanged_prior_files'],
                         {k:before[k] for k in before if k not in identity.FACE_REVISIONS|identity.PREVIEWS})
        self.assertTrue(all(after[n]==v for n,v in self.report['unchanged_prior_files'].items()))
        self.assertTrue(all(after[n]!=before[n] for n in identity.FACE_REVISIONS))
        self.assertEqual(self.path.read_bytes(),self.source.read_bytes())
        self.assertEqual((self.folder/'courier-model-sheet.json').read_bytes(),(self.source.parent/'courier-model-sheet.json').read_bytes())
        # A second inventory verifies the original itself never changed.
        self.assertEqual(inv(self.source.parent),before)

    def test_registered_visible_landmarks_and_native_contour(self):
        r=self.report
        self.assertEqual(r['head_pivot'],[420,680])
        self.assertEqual(r['affine'],{'scale':.315,'translate':[249.9,380.75]})
        self.assertEqual([row['id'] for row in r['landmarks']][:4],['hair-highlight','stud','nose-rim','chin'])
        for row in r['landmarks']:
            self.assertEqual(tuple(row['wide']),identity.mapping(row['portrait']))
            self.assertGreaterEqual(min(row['portrait_alpha'],row['wide_alpha']),128)
        self.assertAlmostEqual(r['head_landmark_geometry']['wide_ratio'],r['head_landmark_geometry']['portrait_stud_nose_to_hair_chin_ratio'],places=9)
        m=r['normalized_contour_diagnostic']
        self.assertGreater(m['reink_iou'],.96)
        self.assertGreater(m['reink_iou'],m['original_iou']+.20)
        for pose in identity.BANK:
            with Image.open(self.folder/f'head-{pose}.png') as h:
                self.assertEqual(h.size,(1080,1920));self.assertEqual(h.getpixel((420,680))[3],255)
                for n in [f'face-{pose}.png']+([f'face-{pose}-blink.png'] if pose in ('bend','inspect') else []):
                    with Image.open(self.folder/n) as f:
                        outside=ImageChops.multiply(f.getchannel('A'),ImageChops.invert(h.getchannel('A'))).getextrema()[1]
                        self.assertLessEqual(outside,8)

    def test_actual_scene_unchanged_body_not_only_source_hash(self):
        for name in ('courier-refined-scene.json','courier-refined-inspect-scene.json'):
            a=Scene(self.source.parent/name).frame(0).convert('RGB')
            b=Scene(self.folder/name).frame(0).convert('RGB')
            diff=ImageChops.difference(a,b);box=diff.getbbox()
            self.assertIsNotNone(box)
            self.assertTrue(280<=box[0]<box[2]<=560 and 390<=box[1]<box[3]<=710,box)
            self.assertIsNone(diff.crop((0,710,1080,1920)).getbbox())
        with Image.open(self.folder/'courier-refined-preview.png') as saved:
            self.assertIsNone(ImageChops.difference(Scene(self.path).frame(0).convert('RGB'),saved.convert('RGB')).getbbox())

    def test_no_overwrite(self):
        h=hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):identity.make(self.source,self.folder,ss=1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),h)

if __name__=='__main__':unittest.main()
