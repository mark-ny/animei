"""Actual original action fixture, immutable source and explicit contact timing."""
import hashlib
import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import courier_pickup_demo as pickup, courier_refinement_demo as refinement
from examples import courier_identity_reink as identity, courier_place_release_demo as demo

def inventory(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}

@unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
class PlaceReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        source=pickup.make(cls.root/"original",ss=1)
        refined=refinement.make(source,cls.root/"refined",ss=1)
        cls.art=identity.make(refined,cls.root/"identity",ss=1)
        cls.before=inventory(cls.art.parent)
        cls.output=demo.build(cls.art,cls.root/"action")
        cls.report=json.loads((cls.output.parent/"place-report.json").read_text())
        cls.scene=Scene(cls.output.parent/"place-scene.json")

    def test_real_native_contacts_and_release(self):
        p=Project(self.output)
        self.assertEqual((p.frames,p.fps,p.size),(120,24,(1080,1920)))
        self.assertEqual(self.report["grip_checks"],57)
        self.assertEqual(self.report["seated_checks"],73)
        self.assertEqual(self.report["planted_checks"],212)
        for key in ("max_grip_gap_px","max_seated_drift_px","max_planted_drift_px","max_joint_gap_px"):
            self.assertLess(self.report[key],1e-6)
        self.assertLessEqual(self.report["max_boot_ink_depth_px"],.501)
        self.assertLessEqual(self.report["max_capsule_ink_depth_px"],self.report["bind_capsule_ink_depth_px"]+.01)
        for f in range(57):
            w=self.scene.world_matrices(f/24)[0]
            hand,prop=w["right-hand"],w["capsule-control"]
            delta=math.degrees(math.atan2(hand[1],hand[0])-math.atan2(prop[1],prop[0]))
            self.assertLess(abs(math.remainder(delta-10,360)),1e-7)
        for f in range(48,120):
            w=self.scene.world_matrices(f/24)[0]
            self.assertLess(math.dist(point(w["capsule-control"],*demo.PROP),demo.PROP),1e-8)
        w=self.scene.world_matrices(119/24)[0]
        self.assertGreater(math.dist(point(w["right-hand"],*demo.HAND),demo.HANDLE),150)

    def test_discrete_bank_links_and_pose_pixels(self):
        j=json.loads((self.output.parent/"place-scene.json").read_text())
        cels={l["id"]:l["cels"] for l in j["layers"] if "cels" in l}
        def asset(layer,f):
            return next(row["asset"] for row in reversed(cels[layer]) if row["t"]<=f/24+1e-9)
        for f,pose in ((0,"inspect"),(24,"anticipate"),(48,"bend"),(92,"upright")):
            self.assertEqual([asset(l,f) for l in ("torso-art","head-art","face-art")],
                             [f"{l}-{pose}.png" for l in ("torso","head","face")])
        self.assertEqual(asset("hand-art",56),"hand-pinch.png")
        self.assertEqual(asset("hand-art",57),"hand-open.png")
        self.assertEqual(asset("hand-art",76),"hand-rest.png")
        a=self.scene.frame(0);b=self.scene.frame(48);c=self.scene.frame(119)
        self.assertNotEqual(a.tobytes(),b.tobytes());self.assertNotEqual(b.tobytes(),c.tobytes())

    def test_source_immutable_repeat_and_fresh_guard(self):
        second=demo.build(self.art,self.root/"second")
        self.assertEqual(inventory(self.output.parent),inventory(second.parent))
        with self.assertRaises(ValueError):demo.build(self.art,self.output.parent)
        self.assertEqual(inventory(self.art.parent),self.before)

if __name__=="__main__":unittest.main()
