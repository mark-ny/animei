"""Original courier corrections retain registration, source and mesh-safe visible poses."""
import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageChops

from anime_engine.core import Scene
from examples import courier_pickup_demo as original
from examples import courier_refinement_demo as demo


@unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
class CourierRefinementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder=Path(cls.tmp.name)
        cls.source=original.make(cls.folder/'source',ss=1)
        cls.before={p.name:p.read_bytes() for p in cls.source.parent.iterdir() if p.is_file()}
        cls.rev=demo.make(cls.source,cls.folder/'refined',ss=1)
        cls.report=json.loads((cls.rev.parent/'courier-refinement-report.json').read_text())
        cls.model=json.loads((cls.rev.parent/'courier-refined-model-sheet.json').read_text())

    def test_real_revised_art_and_exact_unrelated_assets(self):
        self.assertEqual({p.name:p.read_bytes() for p in self.source.parent.iterdir() if p.is_file()},self.before)
        self.assertEqual(len(self.report['changed_artwork']),14)
        self.assertEqual(len(self.report['unchanged_artwork']),14)
        self.assertEqual(len(self.report['new_artwork']),1)
        for n,h in self.report['unchanged_artwork'].items():
            self.assertEqual(hashlib.sha256(self.before[n]).hexdigest(),h)
            self.assertEqual((self.rev.parent/n).read_bytes(),self.before[n])
        for n in self.report['changed_artwork']:
            self.assertNotEqual((self.rev.parent/n).read_bytes(),self.before[n])
        self.assertEqual((self.rev.parent/'courier-model-sheet.json').read_bytes(),(self.rev.parent/'courier-refined-model-sheet.json').read_bytes())
        self.assertEqual(self.model['pivots'],original.PIVOTS)
        self.assertEqual(len(self.model['pin_checks']),24)
        for a in self.model['pin_checks']:
            with Image.open(self.rev.parent/(a['asset']+'.png')) as im:
                self.assertGreaterEqual(im.getpixel(tuple(round(v) for v in a['point']))[3],128)
        for pose in original.POSES:
            with Image.open(self.source.parent/f'torso-{pose}.png') as old,Image.open(self.rev.parent/f'torso-{pose}.png') as new:
                self.assertIsNone(ImageChops.difference(old.getchannel('A'),new.getchannel('A')).getbbox())
        for side in ('left','right'):
            with Image.open(self.rev.parent/f'{side}-boot.png') as im:
                mask=im.getchannel('A').point(lambda a:255 if a>=128 else 0)
                self.assertLessEqual(mask.getbbox()[3]-.5-1666,.5)
                self.assertGreaterEqual(im.getpixel(tuple(demo.SOLE[side]))[3],128)

    def test_actual_corrective_visibility_switch_no_mesh_displacement(self):
        root=self.folder/'action';shutil.copytree(self.rev.parent,root)
        doc=json.loads(self.rev.read_text())
        rows={r['id']:r for r in doc['layers']}
        self.assertEqual(rows['right-sleeve-art']['mesh'],rows[demo.BEND_ART]['mesh'])
        self.assertEqual(rows['right-sleeve-art']['parent'],demo.NORMAL)
        self.assertEqual(rows[demo.BEND_ART]['parent'],demo.BENT)
        for ident,values in [(demo.NORMAL,(1,0)),(demo.BENT,(0,1))]:
            rows[ident]['keyframes']=[{'t':0,'opacity':values[0]},{'t':.5,'opacity':values[1],'ease':'hold'}]
        # Same physically angled sleeve geometry on both sides of the paint
        # switch. Only parent opacity changes; no keyframed weighted node.
        for ident,theta in [('right-upper',5),('right-lower',75)]:
            rows[ident]['transform']['rotation']=theta
        f=root/'visibility-check.json';f.write_text(json.dumps(doc))
        scene=Scene(f)
        selected=['right-sleeve-art',demo.BEND_ART]
        a=scene.frame(11,selected,transparent=True);b=scene.frame(12,selected,transparent=True)
        self.assertIsNone(ImageChops.difference(a.getchannel('A'),b.getchannel('A')).getbbox())
        self.assertIsNotNone(ImageChops.difference(a.convert('RGB'),b.convert('RGB')).getbbox())
        for frame,visible in [(11,(1,0)),(12,(0,1))]:
            world,opacity=scene.world_matrices(frame/scene.fps)
            self.assertEqual((opacity['right-sleeve-art'],opacity[demo.BEND_ART]),visible)
            from anime_engine.core import IDENTITY
            m1=scene.ids['right-sleeve-art']['mesh'];m2=scene.ids[demo.BEND_ART]['mesh']
            self.assertEqual(m1.deform(0,'right-sleeve-art',world,scene.bind,IDENTITY),
                             m2.deform(0,demo.BEND_ART,world,scene.bind,IDENTITY))
        self.assertTrue(self.report['corrective_alpha_exact'])
        self.assertEqual(self.report['corrective_mesh_pose_equivalent'],7)
        for n,v in self.report['mesh_checks'].items():
            self.assertTrue(v['valid']);self.assertEqual(v['bind_alpha_max_difference'],0)

    def test_fresh_target_only_and_compiled_actual_scene(self):
        with self.assertRaises(ValueError):demo.make(self.source,self.rev.parent,ss=1)
        self.assertEqual({p.name:p.read_bytes() for p in self.source.parent.iterdir() if p.is_file()},self.before)
        s=Scene(self.rev);self.assertEqual(s.size,(1080,1920));self.assertEqual(s.fps,24)
        self.assertEqual(sum('mesh' in l for l in s.layers),5)
        a=s.frame(0).convert('RGB');b=Scene(self.rev.parent/'courier-refined-inspect-scene.json').frame(0).convert('RGB')
        self.assertIsNotNone(ImageChops.difference(a,b).getbbox())


if __name__=='__main__':unittest.main()
