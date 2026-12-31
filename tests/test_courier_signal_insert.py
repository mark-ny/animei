import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image, ImageChops
from anime_engine.core import Scene
from examples import courier_signal_insert as signal
from examples import courier_turn_portrait as turn

class CourierSignalInsert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        cls.path=signal.make(cls.root/'signal',ss=1);cls.folder=cls.path.parent
        cls.old=turn.make(cls.root/'prior',ss=1).parent
        cls.model=json.loads((cls.folder/'signal-model-sheet.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_prior_preservation_exact_native_map(self):
        inv=lambda p:{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in p.iterdir() if f.is_file()}
        old,new=inv(self.old),inv(self.folder)
        self.assertEqual(len(old),80)
        self.assertEqual(self.model['preserved_prior_files'],old)
        self.assertEqual({k:new[k] for k in old},old)
        self.assertEqual(self.model['affine'],{'scale':3,'translate':[-1215,-3358]})
        for k,p in self.model['medium_landmarks'].items():
            self.assertEqual(tuple(self.model['insert_landmarks'][k]),signal.mapping(p))
        self.assertTrue(all(r['alpha']>=128 for r in self.model['anchor_checks']))
        d=json.loads(self.path.read_text());r={l['id']:l for l in d['layers']}
        self.assertEqual(r['capsule-control']['parent'],'right-hand')
        self.assertEqual(r['sleeve-art']['parent'],'right-hand')
        self.assertEqual(r['right-hand']['pivot'],list(signal.WRIST))
        self.assertEqual(r['capsule-control']['pivot'],list(signal.CENTER))
        with Image.open(self.folder/'insert-sleeve-art.png') as sleeve:
            self.assertEqual(sleeve.size,(1800,2200))

    def test_actual_lighted_layers_and_route_aperture(self):
        for name in ('signal-insert','signal-wall'):
            a=Scene(self.folder/f'{name}-unlit-scene.json').frame(0).convert('RGB')
            b=Scene(self.folder/f'{name}-lit-scene.json').frame(0).convert('RGB')
            with Image.open(self.folder/f'{name}-lit.png') as ref:
                self.assertIsNone(ImageChops.difference(b,ref.convert('RGB')).getbbox())
            diff=ImageChops.difference(a,b);box=diff.getbbox()
            self.assertEqual(list(box),self.model['lit_unlit'][name]['changed_bounds'])
            self.assertGreater(self.model['lit_unlit'][name]['changed_pixels'],1000)
        with Image.open(self.folder/'wall-arch.png') as wall:
            self.assertEqual(wall.getpixel(signal.BEACON)[3],0)
            self.assertGreaterEqual(wall.getpixel(signal.WALL_CENTER)[3],128)
        for n in ('wall-signal','wall-reflected-light','wall-rays','route-beacon'):
            self.assertEqual(Scene(self.folder/'signal-wall-scene.json').ids[n]['track'].base['opacity'],0)

    def test_sleeve_overscan_in_actual_rotated_frames(self):
        d=json.loads(self.path.read_text())
        for angle in (-12,0,12):
            doc=copy.deepcopy(d)
            for r in doc['layers']:
                if r['id']=='right-hand':r['transform']['rotation']=angle
            manifest=self.folder/f'check-sleeve-{angle}.json';manifest.write_text(json.dumps(doc))
            s=Scene(manifest);im=s.frame(0,layer_ids={'sleeve-art'},transparent=True)
            alpha=im.getchannel('A')
            self.assertGreaterEqual(alpha.getpixel(tuple(map(round,signal.WRIST))),128)
            # Visible sleeve exits the right screen edge instead of ending
            # as a floating cropped stump inside the image.
            self.assertGreaterEqual(alpha.crop((1079,0,1080,1920)).getextrema()[1],128)

    def test_existing_output_not_overwritten(self):
        h=hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):signal.make(self.folder,ss=1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),h)

if __name__=='__main__':unittest.main()
