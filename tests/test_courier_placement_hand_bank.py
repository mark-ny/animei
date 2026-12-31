"""Independent authored 5× native placement cels; exact held/released pins."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from examples import courier_placement_hand_bank as demo


def inventory(path):
    return {str(f.relative_to(path)):hashlib.sha256(f.read_bytes()).hexdigest()
            for f in path.rglob('*') if f.is_file()}


class CourierPlacementHandBankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        cls.bank=cls.root/'bank'
        cls.model=demo.generate(cls.bank,ss=1)

    def test_exact_5x_registration_and_new_exposures(self):
        r=self.model
        self.assertEqual(r['size'],[640,610])
        self.assertEqual(r['scale'],5)
        self.assertEqual(r['offset'],[-2950,-5365])
        self.assertEqual(r['wrist'],[300,85]);self.assertEqual(r['grip'],[370,410])
        self.assertEqual(set(r['states']),set(demo.STATES))
        self.assertEqual(tuple(demo.STATES),('pinch','loosen-1','loosen-2','loosen-3','open'))
        for state in demo.STATES:
            row=r['records'][state];name=r['states'][state]
            im=Image.open(self.bank/name).convert('RGBA')
            self.assertEqual(im.size,(640,610))
            self.assertEqual(im.getpixel((300,85))[3],255)
            self.assertEqual(row['sha256'],hashlib.sha256((self.bank/name).read_bytes()).hexdigest())
            self.assertEqual(row['alpha_sha256'],hashlib.sha256(im.getchannel('A').tobytes()).hexdigest())
            self.assertTrue(row['base_grade_alpha_exact'])
        for state in ('pinch','loosen-1'):
            self.assertGreaterEqual(r['records'][state]['grip_alpha'],250)
        self.assertLess(r['records']['loosen-2']['grip_alpha'],128)
        self.assertLess(max(r['records']['loosen-2']['released_handle_alphas'][:2]),128)
        for state in ('loosen-3','open'):
            self.assertLess(max(r['records'][state]['released_handle_alphas'][2:]),128)

    def test_real_wrist_and_pose_geometry(self):
        alphas=[Image.open(self.bank/self.model['states'][s]).getchannel('A') for s in demo.STATES]
        upper=[a.crop((0,0,640,180)).tobytes() for a in alphas]
        self.assertEqual(len(set(upper)),1)
        self.assertEqual(hashlib.sha256(upper[0]).hexdigest(),self.model['shared_upper_wrist_alpha_sha256'])
        masks=[a.point([0]*128+[255]*128) for a in alphas]
        deltas=[sum(ImageChops.difference(a,b).histogram()[1:]) for a,b in zip(masks,masks[1:])]
        self.assertEqual(deltas,self.model['adjacent_silhouette_changed_pixels'])
        self.assertGreater(min(deltas),1000)
        normalized=[d/sum(ImageChops.lighter(a,b).histogram()[1:]) for d,a,b in zip(deltas,masks,masks[1:])]
        self.assertLess(max(normalized),.30)
        # Full release is not a duplicate or rescaled bitmap of pinch.
        self.assertEqual(len(set(a.tobytes() for a in alphas)),5)
        self.assertGreater(alphas[-1].getbbox()[3],alphas[0].getbbox()[3]+50)

    def test_actual_editable_ora_mask_and_visible_round_trip(self):
        for state in demo.STATES:
            row=self.model['records'][state]
            self.assertTrue(row['ora_visible_exact'])
            self.assertEqual(row['ora_masks_exact'],{'shadow':True,'key':True,'rim':True})
            src=self.bank/state
            for name in ('base.png','ink.png','shadow.png','key.png','rim.png','grade.json'):
                self.assertTrue((src/name).is_file())
            grade=self.bank/(state+'-grade')
            self.assertTrue((grade/'artwork.ora').is_file())
            imported=self.bank/(state+'-ora-import')
            self.assertEqual(Image.open(imported/'merged.png').convert('RGBA').tobytes(),
                             Image.open(self.bank/self.model['states'][state]).convert('RGBA').tobytes())
            self.assertEqual(hashlib.sha256((grade/'lighting-report.json').read_bytes()).hexdigest(),
                             row['grade_report_sha256'])

    def test_fresh_output_and_exact_reproducibility(self):
        original=inventory(self.bank)
        with self.assertRaisesRegex(ValueError,'output exists'):demo.generate(self.bank,ss=1)
        self.assertEqual(inventory(self.bank),original)
        new=self.root/'again';demo.generate(new,ss=1)
        self.assertEqual(inventory(new),original)


if __name__=='__main__':unittest.main()
