import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageDraw, ImageChops
from anime_engine.cel_light import shade
from anime_engine.ora import import_ora
from examples.cel_light_observatory_demo import make_art


class CelLightTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name);self.addCleanup(self.tmp.cleanup)
        self.base=Image.new('RGBA',(48,48),(13,19,29,0))
        d=ImageDraw.Draw(self.base)
        d.rectangle((8,8,39,39),fill=(100,120,140,255))
        d.line((8,8,39,8),fill=(100,120,140,128))
        self.base.save(self.root/'base.png')
        self.ink=Image.new('RGBA',(48,48))
        d=ImageDraw.Draw(self.ink)
        d.line((6,10,41,10),fill=(20,30,40,200),width=1)
        self.ink.save(self.root/'ink.png')
        self.mask=Image.new('L',(48,48))
        ImageDraw.Draw(self.mask).rectangle((0,0,23,47),fill=255)
        self.mask.save(self.root/'mask.png')
        self.recipe={'version':1,'base':'base.png','ink':'ink.png',
                     'lights':[{'id':'shadow','mask':'mask.png','channel':'gray','mode':'tint',
                                'color':[200,80,40],'strength':128}]}

    def build(self,r=None,name='output'):
        p=self.root/'recipe.json';p.write_text(json.dumps(self.recipe if r is None else r))
        return shade(p,self.root/name)

    def reject(self,r,message,name='reject'):
        with self.assertRaisesRegex(ValueError,message):
            self.build(r,name)
        self.assertFalse((self.root/name).exists())

    def test_alpha_exact_including_hidden_rgb_and_actual_ink_overlay(self):
        r=self.build()
        out=self.root/'output'
        lit=Image.open(out/'lit-pigment.png').convert('RGBA')
        merged=Image.open(out/'merged.png').convert('RGBA')
        baseline=Image.open(out/'baseline.png').convert('RGBA')
        self.assertEqual(lit.getchannel('A').tobytes(),self.base.getchannel('A').tobytes())
        self.assertEqual(merged.getchannel('A').tobytes(),baseline.getchannel('A').tobytes())
        self.assertEqual(lit.getpixel((12,8)),(150,100,90,128))
        self.assertEqual(lit.getpixel((12,12)),(150,100,90,255))
        self.assertEqual(lit.getpixel((32,12)),self.base.getpixel((32,12)))
        self.assertEqual(lit.getpixel((0,0)),self.base.getpixel((0,0))) # hidden source RGB untouched
        self.assertEqual(merged.getpixel((6,10)),self.ink.getpixel((6,10))) # ink beyond base untouched
        self.assertEqual(r['base_alpha_sha256'],r['lit_alpha_sha256'])
        self.assertEqual(r['baseline_alpha_sha256'],r['merged_alpha_sha256'])
        self.assertEqual(r['lights'][0]['outside_base_pixels'],640)
        for an in ('base','ink'):
            self.assertEqual((out/f'source-{an}.png').read_bytes(),(self.root/f'{an}.png').read_bytes())

    def test_ordered_rgb_modes_and_zero_strength(self):
        r=copy.deepcopy(self.recipe);r.pop('ink')
        r['lights'][0]['mode']='multiply';r['lights'][0]['color']=[128,128,128];r['lights'][0]['strength']=255
        r['lights'].append({'id':'highlight','mask':'mask.png','channel':'gray','mode':'screen','color':[64,128,192],'strength':255})
        self.build(r)
        expected=ImageChops.screen(ImageChops.multiply(Image.new('RGB',(1,1),(100,120,140)),Image.new('RGB',(1,1),(128,128,128))),Image.new('RGB',(1,1),(64,128,192))).getpixel((0,0))
        im=Image.open(self.root/'output'/'lit-pigment.png').convert('RGBA')
        self.assertEqual(im.getpixel((12,8)),(*expected,128))
        for l in r['lights']:l['strength']=0
        result=self.build(r,'off')
        self.assertEqual(result['changed_pixels'],0)
        self.assertEqual(Image.open(self.root/'off'/'lit-pigment.png').tobytes(),self.base.tobytes())

    def test_alpha_mask_and_hidden_editable_ora_roundtrip(self):
        rgba=Image.new('RGBA',(48,48),(255,255,255,0));rgba.putalpha(self.mask)
        rgba.save(self.root/'mask-alpha.png')
        r=copy.deepcopy(self.recipe);r['lights'][0].update(mask='mask-alpha.png',channel='alpha')
        a=self.build(r)
        import_ora(self.root/'output'/'artwork.ora',self.root/'imported')
        layers=json.loads((self.root/'imported'/'layers.json').read_text())['layers']
        self.assertEqual([x['visible'] for x in layers],[False,False,True,True])
        self.assertEqual(layers[1]['name'],'Edit mask: shadow (hidden)')
        m=Image.open(self.root/'imported'/layers[1]['asset']).getchannel('A')
        self.assertEqual(m.tobytes(),self.mask.tobytes())
        self.assertEqual(Image.open(self.root/'imported'/'merged.png').convert('RGBA').tobytes(),
                         Image.open(self.root/'output'/'merged.png').convert('RGBA').tobytes())
        m.save(self.root/'returned.png')
        r['lights'][0].update(mask='returned.png',channel='gray',expect_coverage_sha256=a['lights'][0]['coverage_sha256'])
        r['lights'][0]['color']=[40,95,215]
        b=self.build(r,'revision')
        self.assertEqual(a['lights'][0]['coverage_sha256'],b['lights'][0]['coverage_sha256'])
        self.assertEqual(a['merged_alpha_sha256'],b['merged_alpha_sha256'])
        self.assertNotEqual((self.root/'output'/'merged.png').read_bytes(),(self.root/'revision'/'merged.png').read_bytes())
        self.build(r,'repro')
        files=lambda name:{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (self.root/name).iterdir()}
        self.assertEqual(files('revision'),files('repro'))

    def test_guarded_hashes_registration_and_invalid_fields(self):
        for update,pattern in [
            ({'mode':'add'},'mode must'),
            ({'color':[1,2,3,4]},'requires RGB'),
            ({'strength':True},'expected integer'),
            ({'id':'../bad'},'invalid or duplicate'),
            ({'expect_mask_sha256':'0'*64},'fingerprint differs'),
            ({'expect_coverage_sha256':'0'*64},'fingerprint differs'),
            ({'channel':'alpha'},'explicit alpha'),
            ({'channel':'rgb'},'gray or alpha'),
            ({'mask':'base.png'},'requires an 8-bit grayscale'),
        ]:
            r=copy.deepcopy(self.recipe);r['lights'][0].update(update)
            with self.subTest(update=update):self.reject(r,pattern)
        Image.new('L',(32,48),255).save(self.root/'badsize.png')
        r=copy.deepcopy(self.recipe);r['lights'][0]['mask']='badsize.png'
        self.reject(r,'identical registered canvas')
        r=copy.deepcopy(self.recipe);r['expect_base_sha256']='0'*64
        self.reject(r,'fingerprint differs')
        r=copy.deepcopy(self.recipe);r.pop('ink');r['expect_ink_sha256']='0'*64
        self.reject(r,'requires a source ink')
        r=copy.deepcopy(self.recipe);r['lights'].append(copy.deepcopy(r['lights'][0]))
        self.reject(r,'duplicate')

    def test_source_containment_and_no_overwrite(self):
        result=self.build()
        raw=(self.root/'output'/'lighting-report.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'output exists'):self.build()
        self.assertEqual((self.root/'output'/'lighting-report.json').read_bytes(),raw)
        self.assertEqual(result['source_base_sha256'],hashlib.sha256((self.root/'base.png').read_bytes()).hexdigest())
        r=copy.deepcopy(self.recipe);r['lights'][0]['mask']='../mask.png'
        self.reject(r,'relative|path')
        (self.root/'symlink.png').symlink_to(self.root/'mask.png')
        r['lights'][0]['mask']='symlink.png'
        with self.assertRaises(OSError):self.build(r,'symlink-output')
        self.assertFalse((self.root/'symlink-output').exists())

    def test_actual_original_registered_native_arch(self):
        src=make_art(self.root/'native',ss=1)
        r={'version':1,'base':'base.png','ink':'ink.png',
           'lights':[{'id':'shadow','mask':'shadow.png','channel':'gray','mode':'multiply','color':[74,89,137],'strength':218},
                     {'id':'reflection','mask':'key-revised.png','channel':'gray','mode':'screen','color':[104,171,225],'strength':120}]}
        (src/'recipe.json').write_text(json.dumps(r))
        result=shade(src/'recipe.json',self.root/'native-output')
        self.assertEqual(result['canvas'],[1080,1440])
        self.assertGreater(result['changed_pixels'],150000)
        self.assertEqual(result['base_alpha_sha256'],result['lit_alpha_sha256'])
        self.assertEqual(result['baseline_alpha_sha256'],result['merged_alpha_sha256'])
        im=Image.open(self.root/'native-output'/'merged.png')
        self.assertEqual(im.getpixel((500,850))[3],0) # actual open architectural aperture
        self.assertEqual(im.getpixel((0,0))[3],0)
        self.assertEqual((src/'ink.png').read_bytes(),(self.root/'native-output'/'source-ink.png').read_bytes())


if __name__=='__main__':
    unittest.main()
