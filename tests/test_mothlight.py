"""Original upright artwork, animated staging and measured native registration."""
from pathlib import Path
import math
import tempfile
import unittest

from PIL import Image, ImageChops
from anime_engine.core import Scene, matrix
from anime_engine.rig import point
from examples import mothlight as m, relaylight as r

class MothlightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.parts=m.sources(cls.root)
        r.dump(cls.root/"scene.json",m.doc(cls.parts,cls.root))
        cls.scene=Scene(cls.root/"scene.json")
        cls.report=m.audit(cls.scene,cls.parts,draw=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_source_art_and_expression_pixels(self):
        self.assertEqual(r.sha(m.ASSET.read_bytes()),m.SOURCE_HASH)
        with Image.open(m.ASSET) as im:
            self.assertEqual((im.size,im.mode),((1024,1536),"RGBA"))
            self.assertEqual(im.getpixel((0,0))[3],0)
            self.assertGreater(im.getchannel("A").getextrema()[1],245)
        orig=Image.open(self.root/"head-watch.png")
        box=self.parts["head"]["box"]
        digests=set()
        for p in self.root.glob("head-*.png"):
            im=Image.open(p)
            self.assertEqual(im.getchannel("A").tobytes(),orig.getchannel("A").tobytes())
            digests.add(r.sha(im.tobytes()))
            bb=ImageChops.difference(im.convert("RGB"),orig.convert("RGB")).getbbox()
            if p.name!="head-watch.png":
                self.assertIsNotNone(bb)
                x0,y0,x1,y1=bb
                self.assertGreaterEqual(x0+box[0],500)
                self.assertGreaterEqual(y0+box[1],78)
                self.assertLessEqual(x1+box[0],610)
                self.assertLessEqual(y1+box[1],211)
        self.assertEqual(len(digests),7)
        wing_shapes=[Image.open(self.root/f"wing-{i}.png").getchannel("A").tobytes() for i in range(4)]
        self.assertEqual(len(set(wing_shapes)),4)

    def test_all_frames_grounded_joint_mesh_visibility(self):
        q=self.report
        self.assertEqual(q["frames"],144)
        self.assertGreater(q["triangles_checked"],60000)
        self.assertGreater(q["min_triangle_ratio"],.1)
        self.assertLess(q["max_ik_gap_px"],1e-5)
        self.assertEqual(q["max_planted_ankle_drift_px"],0)
        self.assertGreater(q["minimum_wide_body_margin_px"],70)
        self.assertGreater(q["minimum_solid_head_margin_px"],10)
        self.assertEqual(len(q["actual_projected_soles"]),8)
        self.assertGreaterEqual(min(min(a["heel_toe_alpha"]) for a in q["actual_projected_soles"]),240)
        self.assertGreaterEqual(min(min(a["alpha"]) for a in q["actual_projected_joint_seams"]),240)
        self.assertTrue(all(v["disconnected"]==0 for v in q["hand_connectivity"].values()))
        self.assertTrue(all(v["uncovered_solid_pixels"]==0 for v in q["source_mesh_coverage"].values()))

    def test_performance_and_camera_are_authored_not_video_crop(self):
        self.assertGreater(m.pose(36)["hip"][1]-m.pose(0)["hip"][1],35)
        self.assertGreater(math.dist(m.pose(0)["targets"]["far-arm"],m.pose(78)["targets"]["far-arm"]),200)
        self.assertGreater(math.dist(m.pose(0)["targets"]["near-arm"],m.pose(36)["targets"]["near-arm"]),45)
        self.assertGreater(m.pose(36)["head"]-m.pose(104)["head"],24)
        s=self.scene
        self.assertLess(s.camera.evaluate(74/m.FPS)["scale"],1.1)
        self.assertGreater(s.camera.evaluate(75/m.FPS)["scale"],1.7)
        self.assertGreater(s.camera.evaluate(114/m.FPS)["scale"],2.6)
        # All flight positions come from actual scene transforms, continuous
        # even at camera cuts. A visible native moth and smile payoff are distinct.
        for f in range(m.FRAMES):
            W=s.world_matrices(f/m.FPS)[0]
            pos=point(W["moth"],60,60)
            self.assertLess(math.dist(pos,m.flight(f)[:2]),1e-6)
            if f:self.assertLess(math.dist(m.flight(f)[:2],m.flight(f-1)[:2]),25)
        images=[r.sha(s.frame(f).tobytes()) for f in (0,36,82,118,143)]
        self.assertEqual(len(set(images)),5)

if __name__=="__main__":unittest.main()
