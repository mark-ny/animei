"""Actual source-preserving revised courier action versus previous timing."""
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
from examples import courier_identity_reink as identity, courier_place_release_demo as prior
from examples import courier_balanced_place_demo as demo

def inventory(root, suffix=None):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and (suffix is None or p.suffix==suffix)}

@unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
class BalancedPlaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        p=pickup.make(cls.root/"pickup",ss=1)
        refined=refinement.make(p,cls.root/"refined",ss=1)
        cls.art=identity.make(refined,cls.root/"identity",ss=1)
        cls.art_before=inventory(cls.art.parent)
        cls.old=prior.build(cls.art,cls.root/"old")
        cls.new=demo.build(cls.art,cls.root/"new")
        cls.a=Scene(cls.old.parent/"place-scene.json")
        cls.b=Scene(cls.new.parent/"place-scene.json")
        cls.report=json.loads((cls.new.parent/"place-report.json").read_text())

    def test_exact_art_camera_and_output_clock(self):
        self.assertEqual(inventory(self.old.parent,".png"),inventory(self.new.parent,".png"))
        a=json.loads((self.old.parent/"place-scene.json").read_text())
        b=json.loads((self.new.parent/"place-scene.json").read_text())
        self.assertEqual(a["camera"],b["camera"])
        self.assertEqual(a["canvas"],b["canvas"])
        self.assertEqual((Project(self.new).frames,Project(self.new).fps,Project(self.new).size),
                         (120,24,(1080,1920)))
        self.assertEqual(inventory(self.art.parent),self.art_before)
        with self.assertRaises(ValueError):demo.build(self.art,self.new.parent)

    def test_actual_contact_and_registered_artwork(self):
        report=self.report
        self.assertEqual(report["grip_checks"],57)
        self.assertEqual(report["seated_checks"],73)
        self.assertEqual(report["planted_checks"],207)
        for n in ("max_grip_gap_px","max_seated_drift_px","max_planted_drift_px","max_joint_gap_px"):
            self.assertLess(report[n],1e-6)
        self.assertLessEqual(report["max_boot_ink_depth_px"],.501)
        self.assertLessEqual(report["max_capsule_ink_depth_px"],report["bind_capsule_ink_depth_px"]+.01)
        for f in range(120):
            m=self.b.world_matrices(f/24)[0]
            if f<=56:
                hand,prop=m["right-hand"],m["capsule-control"]
                alpha=math.degrees(math.atan2(hand[1],hand[0])-math.atan2(prop[1],prop[0]))
                self.assertLess(abs(math.remainder(alpha-10,360)),1e-7)
            if f>=48:
                self.assertEqual(m["capsule-control"],self.a.world_matrices(f/24)[0]["capsule-control"])
        m=self.b.world_matrices(119/24)[0]
        self.assertGreater(math.dist(point(m["right-hand"],*demo.HAND),demo.HANDLE),150)

    def test_real_revised_pose_and_retreat_width(self):
        def measure(s,f):
            w=s.world_matrices(f/24)[0]
            k=[abs(s.ids[z+"-shin"]["track"].evaluate(f/24)["rotation"]) for z in ("left","right")]
            elbows=[]
            for z in ("left","right"):
                a=point(w[z+"-upper"],*demo.PIVOTS[z+"-upper"])
                b=point(w[z+"-lower"],*demo.PIVOTS[z+"-lower"])
                elbows.append((b[0]-a[0])*(1 if z=="right" else -1))
            width=point(w["right-foot"],*demo.SOLE["right"])[0]-point(w["left-foot"],*demo.SOLE["left"])[0]
            return [*k,*elbows,width]
        a=measure(self.a,48);b=measure(self.b,48)
        self.assertLess(b[0],a[0]*.6);self.assertLess(b[1],a[1]*.6)
        self.assertLess(b[2],a[2]*.7);self.assertLess(b[3],a[3]*.3)
        old_width=max(measure(self.a,f)[4] for f in range(72,117))
        new_width=max(measure(self.b,f)[4] for f in range(72,117))
        self.assertLess(new_width,old_width*.8)
        self.assertEqual(self.a.frame(0).tobytes(),self.b.frame(0).tobytes())
        self.assertNotEqual(self.a.frame(48).tobytes(),self.b.frame(48).tobytes())

    def test_linked_exposures_and_exact_regeneration(self):
        j=json.loads((self.new.parent/"place-scene.json").read_text())
        cels={l["id"]:l["cels"] for l in j["layers"] if "cels" in l}
        def asset(layer,f):
            return next(row["asset"] for row in reversed(cels[layer]) if row["t"]<=f/24+1e-9)
        self.assertEqual(asset("hand-art",56),"hand-pinch.png")
        self.assertEqual(asset("hand-art",57),"hand-open.png")
        self.assertEqual(asset("face-art",64),"face-bend-blink.png")
        self.assertEqual(asset("face-art",66),"face-bend.png")
        for f,pose in ((0,"inspect"),(24,"anticipate"),(48,"bend"),(96,"upright")):
            self.assertEqual([asset(l,f) for l in ("torso-art","head-art","face-art")],
                             [f"{l}-{pose}.png" for l in ("torso","head","face")])
        other=demo.build(self.art,self.root/"repeat")
        self.assertEqual(inventory(self.new.parent),inventory(other.parent))
        self.assertEqual(inventory(self.art.parent),self.art_before)

if __name__=="__main__":unittest.main()
