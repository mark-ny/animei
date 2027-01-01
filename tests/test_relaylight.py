"""Regression checks for the original painted source/registered lever scene."""
from pathlib import Path
import math
import tempfile
import unittest

from PIL import Image
from anime_engine.core import Scene, matrix
from anime_engine.rig import point, cross
from examples import relaylight as r


class RelaylightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        cls.parts=r.masks(cls.root)
        cls.pivot=r.render_prop(cls.root)
        r.dump(cls.root/"scene.json",r.scene_doc(cls.parts,cls.pivot,cls.root))
        cls.scene=Scene(cls.root/"scene.json")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_source_art_identity_and_alpha(self):
        expected={
            "engineer-focus.webp":"50eb7f6cf7d3d98c174b698f5e7db651a51ece4d3d37f677757da1bbff784f8a",
            "engineer-smile.webp":"ae6bd71dac2cc9b95f51c430c5313baf60226792900db8ed43763f2b71200bbd",
            "station.webp":"f20e4947325a8bc63da856ce621c1deb2dfef46b1848207cd466270966768df6",
        }
        for name,digest in expected.items():
            f=r.ASSETS/name
            self.assertEqual(r.sha(f.read_bytes()),digest)
            with Image.open(f) as im:
                if "engineer" in name:
                    self.assertEqual(im.size,(1024,1536))
                    self.assertEqual(im.mode,"RGBA")
                    self.assertEqual(im.getpixel((0,0))[3],0)
                    self.assertGreater(im.getchannel("A").getextrema()[1],245)
                else:self.assertEqual(im.size,(1051,1496))
        self.assertEqual(self.parts["head"]["box"],self.parts["head-smile"]["box"])
        self.assertNotEqual(self.parts["head"]["rgba_sha256"],self.parts["head-smile"]["rgba_sha256"])

    def test_actual_ik_targets_and_lever_register_all_frames(self):
        r.check_reach()
        s=self.scene
        for f in range(s.frames):
            t=f/s.fps;world=s.world_matrices(t)[0]
            for chain in s.ik:
                wrist=point(world[chain.lower],chain.b,0)
                self.assertLess(math.dist(wrist,point(world[chain.target],0,0)),1e-5)
            hand=point(world["front-arm-target"],*r.GRIP_OFFSET)
            lever=point(world["lever"],self.pivot[0]+r.LEVER_LENGTH,self.pivot[1])
            self.assertLess(math.dist(hand,lever),1e-5)
            for name in ("front-leg","rear-leg"):
                x,y=r.CHAINS[name][-1]
                self.assertLess(math.dist(point(world[name+"-target"],0,0),
                                         (r.ACTOR[0]+x*r.SCALE,r.ACTOR[1]+y*r.SCALE)),1e-6)
        self.assertGreater(r.pose(55)["hip"][1]-r.pose(0)["hip"][1],100)
        self.assertGreater(abs(r.pose(55)["lever_angle"]-r.pose(0)["lever_angle"]),60)

    def test_mesh_topology_and_actual_grip_pixels(self):
        s=self.scene
        for f in range(s.frames):
            t=f/s.fps;world=s.world_matrices(t)[0]
            for name in r.CHAINS:
                m=s.ids[name]["mesh"]
                dest=m.deform(t,name,world,s.bind,(1,0,0,1,0,0))
                m.check_pose(dest)
        # Real renderer: wide and close insert share the actual solved grip.
        for f in (34,48,72):
            t=f/s.fps;world=s.world_matrices(t)[0]
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960
            xx,yy=map(round,point(matrix(cam,(540,960)),*point(world["front-arm-target"],*r.GRIP_OFFSET)))
            for name in ("front-hand","lever"):
                self.assertGreaterEqual(s.frame(f,layer_ids={name},transparent=True).getpixel((xx,yy))[3],128)


if __name__=="__main__":unittest.main()
