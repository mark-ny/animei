"""Explicit exposure timing and fail-closed native release art registration."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageDraw
from examples import courier_release_exposures as demo

def inventory(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}

class ReleaseBankValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        # Synthetic validation fixtures only: these small diagnostic shapes
        # test rejection logic and are never rendered as character art.
        self.states={}
        for n,s in enumerate(("pinch","loosen-1","loosen-2","loosen-3","open")):
            im=Image.new("RGBA",(640,610));d=ImageDraw.Draw(im)
            d.rectangle((285,60,315,105),fill=(255,100,20,255))
            if n<2:d.ellipse((360,400,380,420),fill=(255,100+n,20,255))
            d.rectangle((40+n*6,60,50+n*6,70),fill=(255,100,20,255))
            name=s+".png";im.save(self.root/name);self.states[s]=name
        self.model={"size":[640,610],"wrist":[300,85],"grip":[370,410],"states":self.states.copy()}
        self.model_path=self.root/"model.json";self.write()

    def write(self):self.model_path.write_text(json.dumps(self.model))

    def test_explicit_schedule_boundary(self):
        self.assertEqual([demo.selected_state(f) for f in (44,54,55,56,57,58,59,60,61,71)],
                         ["pinch","pinch","loosen-1","loosen-1","loosen-2","loosen-2","loosen-3","loosen-3","open","open"])
        for f in (43,72):
            with self.assertRaises(ValueError):demo.selected_state(f)

    def test_registered_five_state_bank_and_source_immutable(self):
        before=inventory(self.root)
        _,blobs,images,pins=demo.load_bank(self.model_path)
        self.assertEqual(set(blobs),set(self.states));self.assertEqual(len(images),5)
        self.assertEqual(pins["loosen-1"]["grip"],255)
        self.assertEqual(pins["loosen-2"]["grip"],0)
        self.assertEqual(before,inventory(self.root))

    def test_reject_bad_registration_and_duplicate_art(self):
        self.model["wrist"]=[300,84];self.write()
        with self.assertRaises(ValueError):demo.load_bank(self.model_path)
        self.model["wrist"]=[300,85];self.model["states"]["loosen-1"]=self.states["pinch"];self.write()
        with self.assertRaises(ValueError):demo.load_bank(self.model_path)
        self.model["states"]=self.states.copy();self.write()
        (self.root/self.states["loosen-1"]).write_bytes((self.root/self.states["pinch"]).read_bytes())
        with self.assertRaises(ValueError):demo.load_bank(self.model_path)

    def test_reject_incorrect_contact_and_empty_wrist(self):
        with Image.open(self.root/"loosen-2.png") as src:im=src.convert("RGBA")
        im.putpixel((370,410),(255,100,20,255));im.save(self.root/"loosen-2.png")
        with self.assertRaises(ValueError):demo.load_bank(self.model_path)
        im.putpixel((370,410),(0,0,0,0));im.putpixel((300,85),(0,0,0,0));im.save(self.root/"loosen-2.png")
        with self.assertRaises(ValueError):demo.load_bank(self.model_path)

import importlib.util
from anime_engine.timeline import Project
from anime_engine.core import Scene
from examples import courier_pickup_demo as pickup,courier_refinement_demo as refinement
from examples import courier_identity_reink as identity,courier_balanced_place_demo as action,courier_observatory_stage as stage
from examples import courier_placement_insert_demo as placement

@unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
class ActualReleaseCompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from examples import courier_placement_hand_bank as art
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)
        p=pickup.make(cls.root/"pickup",ss=1)
        r=refinement.make(p,cls.root/"refined",ss=1)
        i=identity.make(r,cls.root/"identity",ss=1)
        a=action.build(i,cls.root/"action")
        stage.build(a.parent/"place-scene.json",cls.root/"stage",ss=1,frames=(48,))
        cls.source=placement.build(cls.root/"stage"/"observatory-place-scene.json",cls.root/"previous",ss=1)
        art.generate(cls.root/"bank",ss=1)
        cls.model=cls.root/"bank"/"hand-bank-model.json"
        cls.before=inventory(cls.source.parent)
        cls.art_before=inventory(cls.model.parent)
        cls.output=demo.build(cls.source,cls.model,cls.root/"new")
        cls.report=json.loads((cls.output.parent/"release-report.json").read_text())

    def test_actual_registered_exposures_and_contact(self):
        p=Project(self.output);r=self.report
        self.assertEqual((p.frames,p.fps,p.size),(120,24,(1080,1920)))
        self.assertEqual(r["cut_frames"],[44,72]);self.assertEqual(r["changed_layer_ids"],["hand-art"])
        self.assertEqual(len(r["contact"]),28)
        for row in r["contact"]:
            self.assertGreaterEqual(row["handle_alpha"],128)
            if row["frame"]<=56:
                self.assertGreaterEqual(row["hand_at_handle_alpha"],128)
                self.assertLess(row["nominal_grip_gap_px"],1e-6)
            else:self.assertLess(row["hand_at_handle_alpha"],128)
            if row["wrist_hand_alpha"] is not None:
                self.assertGreaterEqual(min(row["wrist_hand_alpha"],row["wrist_sleeve_alpha"]),128)
        self.assertEqual(r["max_seated_drift_px"],0)
        self.assertEqual(r["max_light_opacity_error"],0)
        self.assertEqual(r["unchanged_world_and_opacity_checks"],319)
        self.assertEqual([z["state"] for z in r["contact"][10:18]],
                         ["pinch","loosen-1","loosen-1","loosen-2","loosen-2","loosen-3","loosen-3","open"])

    def test_exact_source_and_timing_preserved(self):
        p=Project(self.output);old=Project(self.source)
        self.assertEqual((self.output.parent/"project.json").read_bytes(),self.source.read_bytes())
        before=json.loads((self.source.parent/"insert"/"insert-scene.json").read_text())
        after=json.loads((self.output.parent/"insert"/"insert-scene.json").read_text())
        b=next(l for l in before["layers"] if l["id"]=="hand-art")
        a=next(l for l in after["layers"] if l["id"]=="hand-art")
        a["cels"]=b["cels"]
        self.assertEqual(before,after)
        for f in (43,72):
            self.assertEqual(old.frame(f).tobytes(),p.frame(f).tobytes())
        self.assertNotEqual(old.frame(56).tobytes(),p.frame(56).tobytes())
        self.assertEqual(inventory(self.source.parent),self.before)
        self.assertEqual(inventory(self.model.parent),self.art_before)
        with self.assertRaises(ValueError):demo.build(self.source,self.model,self.output.parent)

if __name__=="__main__":unittest.main()
