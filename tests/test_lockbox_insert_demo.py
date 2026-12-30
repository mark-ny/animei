"""Original lockbox exact shot registration and non-destructive editable artwork."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageChops
from examples import lockbox_insert_demo as demo
from anime_engine.core import Scene
from anime_engine.registered_ora import export,revise

class LockboxInsertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.p=Path(cls.tmp.name)
        demo._write(cls.p,ss=1)
        doc=demo.insert_document({'width':1080,'height':1920,'fps':24,'duration':2,'background':'#172a40'})
        cls.scene=cls.p/'insert.json';cls.scene.write_text(json.dumps(doc))
    def test_exact_proportion_registration_and_artist_alpha(self):
        for close,medium in [((620,1060),(530,1360)),((620,976),(530,1332)),((704,1060),(558,1360)),((125,1330),(365,1450))]:
            self.assertEqual(close,(3*medium[0]-970,3*medium[1]-3020))
            for tag,pt in [('insert',close),('medium',medium)]:
                asset='lockbox-body' if close==(125,1330) else 'dial-bezel'
                self.assertGreaterEqual(demo._alpha(self.p/f'{asset}-{tag}.png',pt),128)
        for name,points in [('support-hand',[(125,1330)]),('insert-hand-key',[(620,1060),(902,1009)]),('hand-key',[(825,1470),(842,1564)])]:
            for pt in points:self.assertGreaterEqual(demo._alpha(self.p/(name+'.png'),pt),128)
        # Genuine native direct paths: close shape is larger than medium,
        # exact transform is applied to vector source, no sprite resampling.
        with Image.open(self.p/'lockbox-body-insert.png') as large,Image.open(self.p/'lockbox-body-medium.png') as small:
            a=large.getbbox(alpha_only=True);b=small.getbbox(alpha_only=True)
            for i,v in enumerate(a):
                offset=970/3 if i%2==0 else 3020/3
                self.assertAlmostEqual(v/3+offset,b[i],delta=2)
    def test_moving_dial_keeps_case_fixed_and_unlock_visible(self):
        base=Scene(self.scene).frame(0)
        doc=json.loads(self.scene.read_text())
        for r in doc['layers']:
            if r['id'] in ('dial-control','insert-hand'):r['transform']['rotation']=35
            if r['id'] in ('lock-seam','lock-indicator'):r['transform']['opacity']=1
        path=self.p/'turn.json';path.write_text(json.dumps(doc))
        turned=Scene(path).frame(0);diff=ImageChops.difference(base.convert('RGB'),turned.convert('RGB'))
        self.assertIsNotNone(diff.getbbox())
        self.assertIsNone(diff.crop((175,725,750,835)).getbbox()) # fixed lid
        self.assertIsNotNone(diff.crop((136,855,800,963)).getbbox()) # seam
        self.assertIsNotNone(diff.crop((530,975,708,1145)).getbbox()) # dial
        # Actual arm edge stays continuous through viewport in both poses.
        # Render isolated sleeve/cuff atop transparent scene, not background.
        for theta in (0,17.5,35):
            arm=json.loads(self.scene.read_text())
            arm['canvas']['background']='#00000000'
            arm['layers']=[r for r in arm['layers'] if r['id'] in ('insert-hand','insert-hand-art','insert-sleeve-art')]
            arm['layers'][0]['transform']['rotation']=theta
            f=self.p/f'arm-{theta}.json';f.write_text(json.dumps(arm))
            image=Scene(f).frame(0)
            self.assertGreater(sum(image.getchannel('A').crop((1078,0,1080,1920)).histogram()[128:]),50)
    def test_actual_registered_edit_and_original_preservation(self):
        src={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.p.glob('*.png')}
        hand=self.p/'handoff';export(self.scene,['box-body','dial-bezel','dial-art'],hand)
        edited=self.p/'edited.ora';demo._edit_ora(hand/'artwork.ora',edited,False)
        rev=self.p/'revision';record=revise(self.scene,hand/'registration.json',edited,rev)
        self.assertEqual(record['registered_alpha'],'exact')
        self.assertEqual(len(record['changed']),3)
        for n,digest in src.items():
            self.assertEqual(hashlib.sha256((self.p/n).read_bytes()).hexdigest(),digest)
            if (rev/n).is_file():self.assertEqual(hashlib.sha256((rev/n).read_bytes()).hexdigest(),digest)
        before=Scene(self.scene).frame(0).convert('RGB');after=Scene(rev/self.scene.name).frame(0).convert('RGB')
        diff=ImageChops.difference(before,after)
        self.assertIsNotNone(diff.crop((510,785,610,854)).getbbox()) # new lid engraving
        self.assertIsNone(diff.crop((0,0,1080,500)).getbbox()) # unmodified environment

if __name__=='__main__':unittest.main()
