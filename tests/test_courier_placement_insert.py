"""Native source-derived insert preserves actual motion and wide source bytes."""
import hashlib
import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.rig import point
from examples import courier_pickup_demo as pickup,courier_refinement_demo as refinement
from examples import courier_identity_reink as identity,courier_balanced_place_demo as action,courier_observatory_stage as stage
from examples import courier_placement_insert_demo as demo

def inventory(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}

@unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
class CourierPlacementInsertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        p=pickup.make(cls.root/"pickup",ss=1)
        r=refinement.make(p,cls.root/"refined",ss=1)
        i=identity.make(r,cls.root/"identity",ss=1)
        a=action.build(i,cls.root/"action")
        stage.build(a.parent/"place-scene.json",cls.root/"stage",ss=1,frames=(48,))
        cls.source=cls.root/"stage"/"observatory-place-scene.json"
        cls.before=inventory(cls.source.parent)
        cls.project=demo.build(cls.source,cls.root/"story",ss=1)
        cls.report=json.loads((cls.project.parent/"story-report.json").read_text())

    def test_native_art_pins_and_exact_skin(self):
        r=self.report
        self.assertEqual(r["landmark_checks"],145)
        self.assertEqual(r["mapped_mesh_vertices"],1595)
        self.assertEqual(r["mesh_triangles_checked"],2320)
        self.assertEqual(r["grip_checks"],13)
        self.assertEqual(len(r["pin_alpha"]),7)
        self.assertTrue(all(min(v["source_alpha"],v["insert_alpha"])>=128 for v in r["pin_alpha"]))
        self.assertGreaterEqual(r["ledge_alpha"],128)
        for k in ("max_landmark_error_px","max_mesh_vertex_error_px","max_grip_gap_px","max_seated_drift_px","max_light_opacity_error"):
            self.assertLess(r[k],1e-6)
        self.assertGreater(r["final_released_gap_px"],500)
        for c in r["cuts"]:
            self.assertLess(c["normalized_same_frame_projection_max_error_px"],1e-6)
            self.assertLess(c["max_normalized_velocity_error_px_per_frame"],1e-6)

    def test_no_clock_or_wide_frame_changes(self):
        p=Project(self.project)
        self.assertEqual((p.frames,p.fps,p.size),(120,24,(1080,1920)))
        self.assertEqual([(s.start,s.end) for s in p.shots],[(0,44),(0,28),(72,120)])
        src=Scene(self.source)
        for f in (0,43,72,119):
            self.assertEqual(p.frame(f).tobytes(),src.frame(f).tobytes())
        self.assertNotEqual(p.frame(48).tobytes(),src.frame(48).tobytes())
        # Opening/seat/release and reaction are actual different rendered frames.
        a,b,c=[p.frame(f).tobytes() for f in (44,48,64)]
        self.assertNotEqual(a,b);self.assertNotEqual(b,c)

    def test_source_read_only_regeneration_and_safe_target(self):
        root=self.project.parent
        self.assertEqual((root/"wide"/"observatory-place-scene.json").read_bytes(),self.source.read_bytes())
        for p in (root/"wide").glob("*.png"):
            self.assertEqual(p.read_bytes(),(self.source.parent/p.name).read_bytes())
        again=demo.build(self.source,self.root/"again",ss=1)
        self.assertEqual(inventory(root),inventory(again.parent))
        with self.assertRaises(ValueError):demo.build(self.source,root,ss=1)
        self.assertEqual(inventory(self.source.parent),self.before)

if __name__=="__main__":unittest.main()
