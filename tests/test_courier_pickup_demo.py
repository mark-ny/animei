"""Native original courier pose registration, physical attachments and mesh coverage."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from anime_engine.core import Scene
from examples import courier_pickup_demo as demo


@unittest.skipUnless(importlib.util.find_spec("numpy"), "optional mesh dependency missing")
class CourierPickupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder=Path(cls.tmp.name)/'courier';cls.scene=demo.make(cls.folder,ss=1)
        cls.contract=json.loads((cls.folder/'courier-model-sheet.json').read_text())
        cls.mesh=json.loads((cls.folder/'mesh-report.json').read_text())

    def test_full_native_original_pose_banks_and_exact_registered_pins(self):
        scene=Scene(self.scene)
        self.assertEqual(scene.size,(1080,1920))
        self.assertEqual(scene.fps,24)
        self.assertEqual(set(self.contract['pose_states']),set(demo.POSES))
        self.assertEqual(self.contract['pivots'],demo.PIVOTS)
        self.assertEqual(self.contract['grip_bind'],[664,1155])
        self.assertEqual(self.contract['prop_grip'],[800,1260])
        for p in self.contract['pin_checks']:
            with Image.open(self.folder/(p['asset']+'.png')) as im:
                self.assertEqual(im.size,scene.size)
                self.assertEqual(im.getpixel(tuple(round(v) for v in p['point']))[3],p['alpha'])
                self.assertGreaterEqual(p['alpha'],128)
        self.assertEqual(len(self.contract['pin_checks']),24)

    def test_actual_pose_specific_silhouettes_and_blink(self):
        # Every acting key is independently inked. A real alternate head,
        # torso, facial expression and blink changes visible native pixels.
        for part in ('head','torso','face'):
            with Image.open(self.folder/f'{part}-upright.png') as im:base=im.convert('RGBA')
            with Image.open(self.folder/f'{part}-bend.png') as im:bend=im.convert('RGBA')
            alpha=ImageChops.difference(base.getchannel('A'),bend.getchannel('A'))
            self.assertGreater(sum(alpha.histogram()[1:]),100)
            self.assertIsNotNone(ImageChops.difference(base.convert('RGB'),bend.convert('RGB')).getbbox())
        a=Scene(self.scene).frame(0).convert('RGB')
        for n in ('anticipate','bend','inspect'):
            b=Scene(self.folder/f'courier-{n}-scene.json').frame(0).convert('RGB')
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
        with Image.open(self.folder/'face-inspect.png') as normal,Image.open(self.folder/'face-inspect-blink.png') as blink:
            self.assertIsNotNone(ImageChops.difference(normal.getchannel('A'),blink.getchannel('A')).getbbox())
        # Joint geometry is the established checked full-body registration;
        # no body pose is a rewritten skeleton or resized PNG.
        for n in ('right-sleeve-art','left-sleeve-art','right-trouser-art','left-trouser-art'):
            self.assertTrue(self.mesh[n]['valid'])
            self.assertEqual(self.mesh[n]['bind_alpha_max_difference'],0)
            self.assertGreater(self.mesh[n]['min_triangle_area_ratio'],0)
            self.assertEqual(self.mesh[n]['triangles'],80)

    def test_grip_and_boot_registration_and_source_no_overwrite(self):
        for layer,point in [('hand-pinch',demo.HAND_GRIP),('capsule-art',demo.PROP_GRIP),
                            ('left-boot',demo.SOLE['left']),('right-boot',demo.SOLE['right'])]:
            with Image.open(self.folder/(layer+'.png')) as im:self.assertGreaterEqual(im.getpixel(tuple(point))[3],128)
        # Actual scene source has four weighted limbs and independent prop
        # control so actor can pin/transfer instead of faking a glued object.
        s=Scene(self.scene)
        self.assertEqual(sum('mesh' in l for l in s.layers),4)
        self.assertIsNone(s.ids['capsule-control']['parent'])
        self.assertEqual(s.ids['capsule-art']['parent'],'capsule-control')
        before={p.name:p.read_bytes() for p in self.folder.iterdir() if p.is_file()}
        with self.assertRaises(ValueError):demo.make(self.folder,ss=1)
        self.assertEqual({p.name:p.read_bytes() for p in self.folder.iterdir() if p.is_file()},before)


if __name__=='__main__':unittest.main()
