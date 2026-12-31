import copy
from collections import deque
import hashlib
import json
from pathlib import Path
import random
import tempfile
import unittest
from PIL import Image, ImageDraw, ImageChops
from anime_engine.ink_fill import fill, _flood
from anime_engine.ora import import_ora
from examples.ink_fill_lantern_demo import create_source


class InkFillTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.ink=Image.new('RGBA',(64,64))
        d=ImageDraw.Draw(self.ink)
        d.rectangle((8,8,55,55),outline=(20,22,30,255),width=2)
        d.line((31,8,31,55),fill=(20,22,30,255),width=2)
        self.ink.save(self.root/'ink.png')
        self.recipe={'version':1,'ink':'ink.png',
                     'palette':{'blue':[25,90,165],'amber':[219,170,65]},
                     'regions':[{'id':'left','seed':[16,16],'color':'blue'},
                                {'id':'right','seed':[44,16],'color':'amber'}]}

    def write(self, data, name='recipe.json'):
        path=self.root/name
        path.write_text(json.dumps(data))
        return path

    def build(self, recipe=None, name='output'):
        return fill(self.write(recipe if recipe is not None else self.recipe),self.root/name)

    def reject(self, recipe, pattern, target='bad'):
        with self.assertRaisesRegex(ValueError,pattern):
            self.build(recipe,target)
        self.assertFalse((self.root/target).exists())

    def test_exact_palette_revision_and_existing_ora_import(self):
        original=(self.root/'ink.png').read_bytes()
        a=self.build()
        p=self.root/'output'
        self.assertEqual((p/'source-ink.png').read_bytes(),original)
        self.assertEqual([r['area'] for r in a['regions']],[924,924])
        for name in ('left','right'):
            pix=Image.open(p/f'mask-{name}.png')
            self.assertEqual(pix.getpixel((0,0)),0)
            self.assertEqual(pix.getpixel((16 if name=='left' else 44,16)),255)
        ma=Image.open(p/'mask-left.png');mb=Image.open(p/'mask-right.png')
        self.assertFalse(ImageChops.multiply(ma,mb).getbbox())
        changed=copy.deepcopy(self.recipe)
        changed['palette']['blue']=[200,40,120]
        changed['expect_ink_sha256']=a['source_ink_sha256']
        for row,report in zip(changed['regions'],a['regions']):
            row['expect_mask_sha256']=report['mask_sha256']
            row['min_area']=row['max_area']=report['area']
        b=self.build(changed,'recolor')
        self.assertEqual([r['mask_sha256'] for r in a['regions']],[r['mask_sha256'] for r in b['regions']])
        im=Image.open(p/'merged.png').convert('RGBA')
        revision=Image.open(self.root/'recolor'/'merged.png').convert('RGBA')
        self.assertEqual(im.getchannel('A').tobytes(),revision.getchannel('A').tobytes())
        self.assertEqual(im.getpixel((44,16)),revision.getpixel((44,16)))
        self.assertNotEqual(im.getpixel((16,16)),revision.getpixel((16,16)))
        self.assertEqual(im.getpixel((0,0)),(0,0,0,0))
        import_ora(self.root/'recolor'/'artwork.ora',self.root/'imported')
        self.assertEqual(Image.open(self.root/'imported'/'merged.png').convert('RGBA').tobytes(),revision.tobytes())
        self.assertEqual((self.root/'ink.png').read_bytes(),original)
        # Independent re-execution uses stable ORA member timestamps.
        self.build(changed,'recolor-repro')
        f=lambda p:{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in p.iterdir()}
        self.assertEqual(f(self.root/'recolor'),f(self.root/'recolor-repro'))

    def test_leak_and_explicit_gap_repair(self):
        # A two-pixel hole in the top outline joins the left pane to exterior.
        d=ImageDraw.Draw(self.ink)
        d.rectangle((16,8,17,9),fill=(0,0,0,0))
        self.ink.save(self.root/'ink.png')
        r=copy.deepcopy(self.recipe)
        self.reject(r,'left:.*leaks')
        r['gap_close']=1
        a=self.build(r)
        self.assertGreater(a['virtual_repair_pixels'],0)
        repair=Image.open(self.root/'output'/'virtual-gap-repairs.png')
        self.assertEqual(repair.getpixel((16,8)),255)
        mask=Image.open(self.root/'output'/'mask-left.png')
        self.assertEqual(mask.getpixel((16,8)),0)  # virtual repair never becomes painted ink
        self.assertEqual((self.root/'output'/'source-ink.png').read_bytes(),(self.root/'ink.png').read_bytes())
        self.assertEqual(Image.open(self.root/'output'/'merged.png').getpixel((0,0))[3],0)

    def test_matte_caps_fill_not_source_line_and_preserves_fractional_coverage(self):
        matte=Image.new('RGBA',(64,64))
        d=ImageDraw.Draw(matte)
        d.rectangle((11,11,51,51),fill=(255,255,255,255))
        d.line((11,10,51,10),fill=(255,255,255,80))
        matte.save(self.root/'matte.png')
        r=copy.deepcopy(self.recipe);r['matte']='matte.png';r['underpaint']=3
        self.build(r)
        for name in ('left','right'):
            mask=Image.open(self.root/'output'/f'mask-{name}.png')
            self.assertIsNone(ImageChops.subtract(mask,matte.getchannel('A')).getbbox())
        out=Image.open(self.root/'output'/'merged.png').convert('RGBA')
        self.assertEqual(out.getpixel((16,10))[3],80)
        self.assertEqual(out.getpixel((8,8)),self.ink.getpixel((8,8))) # line unchanged
        self.assertEqual(out.getpixel((10,16))[3],0)
        self.assertEqual((self.root/'output'/'source-matte.png').read_bytes(),(self.root/'matte.png').read_bytes())

    def test_reject_invalid_seed_area_geometry_and_source_fingerprints(self):
        for update,pattern in [
            ({'seed':[8,8]},'on ink'),
            ({'seed':[44,16]},'previously selected'),
            ({'max_area':10},'area bound'),
            ({'min_area':2000},'below'),
            ({'expect_mask_sha256':'0'*64},'coverage differs'),
            ({'seed':[True,16]},'expected integer'),
            ({'id':'../evil'},'invalid ink-fill ID'),
        ]:
            r=copy.deepcopy(self.recipe);r['regions'][0].update(update)
            with self.subTest(update=update):self.reject(r,pattern)
        r=copy.deepcopy(self.recipe);r['expect_ink_sha256']='0'*64
        self.reject(r,'fingerprint differs')
        r=copy.deepcopy(self.recipe);r['expect_matte_sha256']='0'*64
        self.reject(r,'requires a matte')
        r=copy.deepcopy(self.recipe);r['palette']['blue']=[1,2,3,4]
        self.reject(r,'opaque RGB')
        r=copy.deepcopy(self.recipe);r['regions'][1]['id']='left'
        self.reject(r,'duplicate region')

    def test_no_overwrite_and_path_containment(self):
        a=self.build()
        output=self.root/'output'; report=(output/'fill-report.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'output exists'):
            self.build()
        self.assertEqual((output/'fill-report.json').read_bytes(),report)
        self.assertEqual(a['source_ink_sha256'],hashlib.sha256((self.root/'ink.png').read_bytes()).hexdigest())
        r=copy.deepcopy(self.recipe);r['ink']='../ink.png'
        self.reject(r,'relative|path')
        (self.root/'link.png').symlink_to(self.root/'ink.png')
        r['ink']='link.png'
        with self.assertRaises(OSError):
            self.build(r,'symlink-bad')
        self.assertFalse((self.root/'symlink-bad').exists())

    def test_scanline_matches_reference_four_connected_components(self):
        rng=random.Random(42);w=h=24
        for _ in range(30):
            grid=bytearray(255 if (x in (0,w-1) or y in (0,h-1) or rng.random()<.35) else 0
                           for y in range(h) for x in range(w))
            grid[12*w+12]=0
            seed=(12,12);seen={seed};queue=deque([seed])
            while queue:
                x,y=queue.popleft()
                for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                    if (a,b) not in seen and grid[b*w+a]==0:
                        seen.add((a,b));queue.append((a,b))
            result=bytearray(grid)
            self.assertEqual(_flood(result,w,h,seed,1,w*h),len(seen))
            self.assertEqual({(k%w,k//w) for k,v in enumerate(result) if v==1},seen)

    def test_native_original_two_glass_panes_distinct(self):
        src=create_source(self.root/'native',ss=1)
        r={'version':1,'ink':'lantern-ink.png','matte':'lantern-matte.png',
           'threshold':128,'underpaint':2,'palette':{'a':[25,90,165],'b':[219,170,65]},
           'regions':[{'id':'left','seed':[448,550],'color':'a'},
                      {'id':'right','seed':[632,550],'color':'b'}]}
        (src/'recipe.json').write_text(json.dumps(r))
        report=fill(src/'recipe.json',self.root/'native-fill')
        self.assertEqual(report['canvas'],[1080,1360])
        self.assertGreater(report['regions'][0]['area'],65000)
        self.assertGreater(report['regions'][1]['area'],65000)
        self.assertNotEqual(report['regions'][0]['mask_sha256'],report['regions'][1]['mask_sha256'])
        a=Image.open(self.root/'native-fill'/'mask-left.png')
        b=Image.open(self.root/'native-fill'/'mask-right.png')
        self.assertFalse(ImageChops.multiply(a,b).getbbox())
        self.assertEqual(a.getpixel((448,550)),255)
        self.assertEqual(b.getpixel((632,550)),255)
        self.assertEqual(a.getpixel((540,200)),0) # visible intentional ring aperture
        self.assertEqual((src/'lantern-ink.png').read_bytes(),(self.root/'native-fill'/'source-ink.png').read_bytes())


if __name__=='__main__':
    unittest.main()
