import hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageChops
from anime_engine.core import Scene
from examples import courier_dialogue_portrait as prior
from examples import courier_turn_portrait as turn

class CourierTurnPortrait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.path=turn.make(cls.root/'turn',ss=1)
        cls.folder=cls.path.parent
        cls.old=prior.make(cls.root/'prior',ss=1).parent
        cls.model=json.loads((cls.folder/'courier-turn-model-sheet.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_all_endpoint_bytes_and_registered_new_cels(self):
        def inv(p):return {v.name:hashlib.sha256(v.read_bytes()).hexdigest() for v in p.iterdir() if v.is_file()}
        before=inv(self.old);after=inv(self.folder)
        self.assertEqual(len(before),58)
        self.assertEqual(self.model['preserved_prior_files'],before)
        self.assertEqual({k:after[k] for k in before},before)
        self.assertEqual(self.model['turn_order'],['attentive','turn-1','turn-2','front'])
        self.assertEqual(self.model['silent_turn_only'],['turn-1','turn-2'])
        self.assertEqual(len(self.model['cel_checks']),50)
        for pose in turn.POSES:
            self.assertEqual(set(self.model['mouths'][pose]),{'X'})
            self.assertEqual(set(self.model['eyes'][pose]),{'open','half','closed'})
            self.assertEqual(set(self.model['brows'][pose]),{'neutral','resolve'})
            with Image.open(self.folder/f'head-{pose}.png') as h:
                self.assertGreaterEqual(h.getpixel(turn.PIVOT)[3],128)
                for cat in ('eyes','brows','mouth'):
                    for n in self.model[cat if cat!='mouth' else 'mouths'][pose].values():
                        with Image.open(self.folder/n) as cell:
                            self.assertEqual(cell.size,(turn.CROPS[cat][2]-turn.CROPS[cat][0],turn.CROPS[cat][3]-turn.CROPS[cat][1]))
                            shadow=ImageChops.multiply(cell.getchannel('A'),ImageChops.invert(h.getchannel('A').crop(turn.CROPS[cat])))
                            self.assertLessEqual(shadow.getextrema()[1],8)

    def test_genuine_silhouette_progress_and_evaluated_previews(self):
        report=self.model['contour_review']
        self.assertTrue(all(0<v<report['direct_endpoint_changed_pixels'] for v in report['adjacent_changed_pixels']))
        four=[]
        for p in self.model['turn_order']:
            if p in turn.POSES:
                manifest=self.folder/f'courier-{p}-scene.json'
                expected=self.folder/f'courier-{p}-preview.png'
                actual=Scene(manifest).frame(0).convert('RGB')
                with Image.open(expected) as ref:
                    self.assertIsNone(ImageChops.difference(actual,ref.convert('RGB')).getbbox())
                four.append(actual)
            else:four.append(Scene(self.folder/f'courier-{p}-turn-review-scene.json').frame(0).convert('RGB'))
        for a,b in zip(four,four[1:]):
            diff=ImageChops.difference(a,b);box=diff.getbbox()
            self.assertIsNotNone(box)
            self.assertTrue(285<=box[0]<box[2]<=780 and 175<=box[1]<box[3]<=1000,box)
            # Capsule, hand and body stay exact during these static art comparisons.
            self.assertIsNone(diff.crop((0,1000,1080,1920)).getbbox())
    def test_existing_output_is_not_overwritten(self):
        h=hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):turn.make(self.folder,ss=1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),h)

if __name__=='__main__':unittest.main()
