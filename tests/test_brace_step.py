"""Native registration checks for the painted brace-step animation."""
from pathlib import Path
import math
import tempfile
import unittest

from anime_engine.core import Scene, matrix
from anime_engine.rig import point
from examples import brace_step as b, relaylight as r


class BraceStepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        cls.parts=r.masks(cls.root)
        cls.pivot=r.render_prop(cls.root)
        r.dump(cls.root/"scene.json",b.scene_doc(cls.parts,cls.pivot,cls.root))
        cls.scene=Scene(cls.root/"scene.json")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_stance_and_swing_intervals(self):
        s=self.scene
        b.check_reach()
        lifted={name:[] for name in b.FOOT_PHASES}
        for f in range(s.frames):
            w=s.world_matrices(f/s.fps)[0]
            planted=0
            for name,(lo,hi,a,end,*_) in b.FOOT_PHASES.items():
                target=point(w[name+"-target"],0,0)
                if f<=lo or f>=hi:
                    expected=a if f<=lo else end
                    self.assertLess(math.dist(target,r.add(r.ACTOR,(r.SCALE*expected[0],r.SCALE*expected[1]))),1e-6)
                    planted+=1
                else:
                    lifted[name].append(r.ACTOR[1]+r.SCALE*a[1]-target[1])
            self.assertGreaterEqual(planted,1)
        for name,lifts in lifted.items():
            self.assertGreater(max(lifts),50)
            self.assertTrue(all(x>0 for x in lifts))
        self.assertGreater(b.pose(109)["hip"][0]-b.pose(0)["hip"][0],130)
        self.assertGreater(b.pose(65)["hip"][1]-b.pose(0)["hip"][1],70)

    def test_real_contact_and_free_wrist(self):
        s=self.scene
        gaps=[]
        for f in range(s.frames):
            w=s.world_matrices(f/s.fps)[0]
            hand=point(w["front-arm-target"],*r.GRIP_OFFSET)
            lever=point(w["lever"],self.pivot[0]+r.LEVER_LENGTH,self.pivot[1])
            gaps.append(math.dist(hand,lever))
            for chain in s.ik:
                self.assertLess(math.dist(point(w[chain.lower],chain.b,0),point(w[chain.target],0,0)),1e-5)
        self.assertLess(max(gaps[b.CONTACT_START:b.CONTACT_END+1]),1e-5)
        self.assertGreater(gaps[0],55)
        self.assertGreater(gaps[110],55)
        for f in (0,109,117):
            t=f/s.fps;w=s.world_matrices(t)[0]
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960
            cm=matrix(cam,(540,960))
            grip=point(w["lever"],self.pivot[0]+r.LEVER_LENGTH,self.pivot[1])
            xy=tuple(map(round,point(cm,*grip)))
            self.assertLessEqual(s.frame(f,layer_ids={"front-hand"},transparent=True).getpixel(xy)[3],8)

    def test_mesh_topology_and_native_joint_pixels(self):
        s=self.scene
        for f in range(s.frames):
            t=f/s.fps;w=s.world_matrices(t)[0]
            for name in r.CHAINS:
                m=s.ids[name]["mesh"]
                m.check_pose(m.deform(t,name,w,s.bind,(1,0,0,1,0,0)))
        for f,name in ((15,"front-leg"),(64,"front-arm"),(98,"rear-leg"),(109,"rear-leg")):
            t=f/s.fps;w=s.world_matrices(t)[0]
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960
            cm=matrix(cam,(540,960))
            xy=tuple(map(round,point(cm,*point(w[name+"-target"],0,0))))
            distal=name.replace("leg","boot").replace("arm","hand")
            for n in (name,distal):
                self.assertGreaterEqual(s.frame(f,layer_ids={n},transparent=True).getpixel(xy)[3],128)

    def test_close_only_after_foot_recovery(self):
        s=self.scene
        self.assertEqual((s.width,s.height,s.fps,s.frames),(1080,1920,24,144))
        self.assertLess(s.camera.evaluate(118/24)["scale"],1.15)
        self.assertGreater(s.camera.evaluate(119/24)["scale"],1.8)
        self.assertLess(b.FOOT_PHASES["rear-leg"][1],115)
        # Every camera sample retains the full painted background, with
        # no exposed edge from a translation beyond its crop margin.
        for f in range(s.frames):
            camera=s.camera.evaluate(f/s.fps)
            self.assertLessEqual(abs(camera["x"]),s.width*(camera["scale"]-1)/2)
            self.assertLessEqual(abs(camera["y"]),s.height*(camera["scale"]-1)/2)


if __name__ == "__main__":
    unittest.main()
