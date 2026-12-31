"""Original stage restaging preserves the existing authored native action."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from anime_engine.core import Scene
from anime_engine.timeline import Project
from examples import courier_pickup_demo as pickup
from examples import courier_refinement_demo as refinement
from examples import courier_identity_reink as identity
from examples import courier_place_release_demo as place
from examples import courier_observatory_stage as demo


def inventory(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


@unittest.skipUnless(importlib.util.find_spec('numpy'),'optional mesh dependency missing')
class CourierObservatoryStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        source=pickup.make(cls.root/'original',ss=1)
        refined=refinement.make(source,cls.root/'refined',ss=1)
        art=identity.make(refined,cls.root/'identity',ss=1)
        project=place.build(art,cls.root/'action')
        cls.source=project.parent/'place-scene.json'
        cls.before=inventory(cls.source.parent)
        cls.output=cls.root/'observatory'
        cls.report=demo.build(cls.source,cls.output,ss=1,frames=(0,48,64))
        cls.scene=Scene(cls.output/'observatory-place-scene.json')

    def test_exact_original_action_and_native_stage(self):
        r=self.report
        p=Project(self.output/'project.json')
        self.assertEqual((p.frames,p.fps,p.size),(120,24,(1080,1920)))
        self.assertEqual(r['immutable_transform_checks'],r['immutable_layer_rows']*121)
        self.assertEqual(r['foreground_overlap_pixels'],[0,0,0])
        self.assertEqual(r['pedestal_rendered_alpha_exact'],[True,True,True])
        self.assertTrue(r['arch_alpha_equal'])
        self.assertGreater(r['conservative_full_action_x_bounds'][0],100)
        self.assertLess(r['conservative_full_action_x_bounds'][1],980)
        self.assertEqual(r['seat'],[800,1350]);self.assertEqual(r['floor_sole_y'],1666)
        self.assertLessEqual(r['new_asset_pixels'],64_000_000)
        self.assertEqual(r['review_frames'][0]['frame'],0)
        self.assertGreater(min(x['changed_pixels'] for x in r['review_frames']),300000)
        self.assertTrue((self.output/'stage-before-after.png').is_file())
        old=json.loads(self.source.read_text())
        new=json.loads((self.output/'observatory-place-scene.json').read_text())
        oldrows={r['id']:r for r in old['layers']}
        newrows={r['id']:r for r in new['layers']}
        self.assertEqual(old['camera'],new['camera'])
        for ident in set(oldrows)-demo.OLD_STAGE_IDS:
            self.assertEqual(oldrows[ident],newrows[ident])
        self.assertEqual(inventory(self.source.parent),self.before)
        for name,digest in self.report['original_dependencies_sha256'].items():
            self.assertEqual(hashlib.sha256((self.output/name).read_bytes()).hexdigest(),digest)

    def test_actual_seat_and_reaction_registration(self):
        old=Image.open(self.source.parent/'step-front.png').getchannel('A')
        new=Image.open(self.output/'stage-art-source'/'stage-plinth-full.png').getchannel('A')
        self.assertEqual(old.tobytes(),new.tobytes())
        self.assertEqual(old.getpixel((800,1350)),self.report['seat_original_alpha'])
        floor=Image.open(self.output/'stage-art-source'/'stage-floor-full.png').getchannel('A')
        self.assertGreaterEqual(min(floor.crop((100,1666,980,1667)).tobytes()),250)
        self.assertEqual(self.scene.world_matrices(48/24)[1]['stage-seated-light'],0)
        self.assertGreater(self.scene.world_matrices(65/24)[1]['stage-seated-light'],.8)
        self.assertIsNone(self.scene.frame(48,layer_ids=['stage-seated-light'],transparent=True).getchannel('A').getbbox())
        self.assertIsNotNone(self.scene.frame(65,layer_ids=['stage-seated-light'],transparent=True).getchannel('A').getbbox())
        self.assertGreater(self.report['reaction_first_visible_frame'],48)

    def test_invalid_registration_and_fresh_output_guards(self):
        with self.assertRaisesRegex(ValueError,'output exists'):
            demo.build(self.source,self.output,ss=1,frames=(0,))
        with self.assertRaisesRegex(ValueError,'review frames'):
            demo.build(self.source,self.root/'bad-frames',ss=1,frames=(120,))
        self.assertFalse((self.root/'bad-frames').exists())
        doc=json.loads(self.source.read_text())
        next(r for r in doc['layers'] if r['id']=='capsule-control')['pivot']=[801,1316]
        altered=self.source.parent/'bad-reg.json'
        altered.write_text(json.dumps(doc))
        try:
            with self.assertRaisesRegex(ValueError,'placement registration'):
                demo.build(altered,self.root/'bad-reg',ss=1,frames=(0,))
            self.assertFalse((self.root/'bad-reg').exists())
        finally:
            altered.unlink()
        self.assertEqual(inventory(self.source.parent),self.before)


if __name__=='__main__':unittest.main()
