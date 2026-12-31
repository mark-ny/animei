import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image, ImageChops
from anime_engine.core import Scene
from examples import courier_dialogue_portrait as portrait

class CourierDialoguePortrait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=tempfile.TemporaryDirectory()
        cls.root=Path(cls.work.name)
        cls.path=portrait.make(cls.root/'portrait',ss=1)
        cls.folder=cls.path.parent
        cls.contract=json.loads((cls.folder/'courier-dialogue-model-sheet.json').read_text())
    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_native_registered_cels_and_prop(self):
        c=self.contract
        self.assertEqual(c['canvas'],[1080,1920]);self.assertEqual(c['fps'],24)
        self.assertEqual(len(c['cel_checks']),38)
        self.assertEqual(set(c['pose_states']),{'attentive','front'})
        self.assertEqual(tuple(c['grip']),portrait.GRIP)
        self.assertTrue(all(r['alpha']>=128 for r in c['anchor_checks']))
        d=json.loads(self.path.read_text())
        layers={r['id']:r for r in d['layers']}
        self.assertEqual(layers['capsule-control']['parent'],'right-hand')
        for pose in portrait.POSES:
            self.assertEqual(set(c['mouths'][pose]),set('ABCDEFGHX'))
            self.assertEqual(len(set(c['mouths'][pose].values())),9)
            hashes=[]
            for kind,name in c['mouths'][pose].items():
                with Image.open(self.folder/name) as im:
                    self.assertEqual(im.size,(245,120))
                    hashes.append(hashlib.sha256(im.tobytes()).hexdigest())
            self.assertEqual(len(set(hashes)),9)
        with Image.open(self.folder/'head-attentive.png') as a,Image.open(self.folder/'head-front.png') as b:
            self.assertIsNotNone(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).getbbox())
        r=json.loads((self.folder/'courier-dialogue-mesh-report.json').read_text())
        for m in r.values():
            self.assertEqual(m['bind_alpha_max_difference'],0)
            self.assertLess(m['max_joint_gap_px'],1e-6)
            self.assertGreater(m['min_triangle_area_ratio'],0)

    def test_evaluated_mouth_bank_shares_head_and_slot(self):
        original=json.loads(self.path.read_text());frames={}
        for pose in portrait.POSES:
            for kind in ('A','D','X'):
                d=copy.deepcopy(original)
                for r in d['layers']:
                    if r['id'] in self.contract['pose_states'][pose]:
                        r['asset']=self.contract['pose_states'][pose][r['id']]
                    if r['id']=='mouth-art':r['asset']=self.contract['mouths'][pose][kind]
                p=self.folder/f'check-{pose}-{kind}.json'
                p.write_text(json.dumps(d))
                frames[pose,kind]=Scene(p).frame(0)
            for kind in ('A','X'):
                diff=ImageChops.difference(frames[pose,'D'].convert('RGB'),frames[pose,kind].convert('RGB'))
                box=diff.getbbox();self.assertIsNotNone(box)
                l,t,r,b=portrait.CROPS['mouth']
                self.assertTrue(l<=box[0]<box[2]<=r and t<=box[1]<box[3]<=b,box)
        self.assertIsNotNone(ImageChops.difference(frames['front','X'].convert('RGB'),frames['attentive','X'].convert('RGB')).getbbox())

    def test_existing_target_unchanged(self):
        before=hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):portrait.make(self.folder,ss=1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),before)

if __name__=='__main__':unittest.main()
