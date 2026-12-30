"""Rigid artist prop acquisition, rotation/translation and world hold release."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from anime_engine.acting import compile_acting,compile_file
from anime_engine.core import Scene,multiply
from anime_engine.rig import point,inv_affine


class GripMountTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        Image.new("RGBA",(6,6),"red").save(self.root/"prop.png")
        self.base={"version":1,"canvas":{"width":96,"height":96,"fps":24,"duration":1.5},
            "layers":[
                {"id":"hand","transform":{"x":20,"y":20},
                 "keyframes":[{"t":.25,"x":20,"y":20,"rotation":0},
                              {"t":.75,"x":40,"y":30,"rotation":35},
                              {"t":1.5,"x":55,"y":50,"rotation":70}]},
                {"id":"table","transform":{"x":5,"y":5},
                 "keyframes":[{"t":.25,"x":5,"y":5,"rotation":0,"scale":1},
                              {"t":.75,"x":8,"y":10,"rotation":-20,"scale":1.2},
                              {"t":1.5,"x":10,"y":18,"rotation":-40,"scale":.9}]},
                {"id":"prop","parent":"table","asset":"prop.png","transform":{"x":15,"y":15,"rotation":175},
                 "keyframes":[{"t":1,"opacity":.7}]},
                {"id":"needle","parent":"prop","transform":{"rotation":10},
                 "keyframes":[{"t":1,"rotation":85}]},
            ]}
        self.job={"layer":"prop","driver":"hand","start_frame":6,"end_frame":18,
                  "driver_point":[0,0],"payload_point":[0,0],"tolerance":.001}

    def test_captured_pose_follows_translation_orientation_and_world_release(self):
        original=copy.deepcopy(self.base)
        (self.root/"base.json").write_text(json.dumps(self.base))
        recipe={"version":1,"grip_mounts":[self.job]}
        (self.root/"recipe.json").write_text(json.dumps(recipe))
        compiled=compile_file(self.root/"base.json",self.root/"recipe.json",self.root/"compiled.json")
        source=Scene(self.root/"base.json");after=Scene(compiled)
        result=json.loads(compiled.read_text())
        self.assertEqual(original,self.base)
        self.assertEqual(result["layers"][3],original["layers"][3])
        acquire=source.world_matrices(6/24)[0]
        relative=multiply(inv_affine(acquire["hand"]),acquire["prop"])
        expected_hold=None
        for i in range(37):
            old=source.world_matrices(i/24)[0];new=after.world_matrices(i/24)[0]
            if i<6: expected=old["prop"]
            elif i<=18:
                expected=multiply(new["hand"],relative)
                self.assertLess(math.dist(point(new["hand"],0,0),point(new["prop"],0,0)),1e-8)
                if i==18:expected_hold=expected
            else:expected=expected_hold
            self.assertLess(max(abs(a-b) for a,b in zip(new["prop"],expected)),1e-8)
            self.assertEqual(new["table"],old["table"])
            self.assertEqual(after.ids["prop"]["track"].evaluate(i/24)["opacity"],
                             source.ids["prop"]["track"].evaluate(i/24)["opacity"])
        # No 360-degree wrap when the independently parented prop turns.
        angles=[after.ids["prop"]["track"].evaluate(i/24)["rotation"] for i in range(37)]
        self.assertGreater(max(angles),200)
        self.assertLess(max(abs(a-b) for a,b in zip(angles,angles[1:])),30)

    def test_mount_follows_actual_ik_after_contact_bake(self):
        from test_contacts import scene_fixture,load_scene
        base=scene_fixture()
        raw=load_scene(base,self.root,"ik-base.json")
        hand=raw.world_matrices(0)[0]["tip"]
        p=point(hand,0,0)
        base["layers"].append({"id":"mounted","transform":{"x":p[0],"y":p[1]}})
        recipe={"version":1,"contacts":[{"target":"target","start":1,"end":3}],
                "grip_mounts":[{"layer":"mounted","driver":"tip","start_frame":0,
                    "end_frame":48,"driver_point":[0,0],"payload_point":[0,0],"tolerance":.001}]}
        result=load_scene(compile_acting(base,recipe),self.root,"ik-mounted.json")
        initial=result.world_matrices(0)[0]
        relative=multiply(inv_affine(initial["tip"]),initial["mounted"])
        for f in range(49):
            w=result.world_matrices(f/12)[0]
            expected=multiply(w["tip"],relative)
            self.assertLess(max(abs(a-b) for a,b in zip(w["mounted"],expected)),1e-8)
            self.assertLess(math.dist(point(w["tip"],0,0),point(w["mounted"],0,0)),1e-8)

    def test_refuses_bad_acquisition_cycles_and_authored_overwrite(self):
        for change in ({"driver_point":[10,0]}, {"driver":"prop"},
                       {"start_frame":18,"end_frame":6},{"driver":"needle"},
                       {"tolerance":-1}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                compile_acting(self.base,{"version":1,"grip_mounts":[self.job|change]})
        base=copy.deepcopy(self.base)
        base["layers"][2]["keyframes"].append({"t":1,"rotation":20})
        with self.assertRaisesRegex(ValueError,"replace authored"):
            compile_acting(base,{"version":1,"grip_mounts":[self.job]})
        with self.assertRaises(ValueError):
            compile_acting(self.base,{"version":1,"grip_mounts":[self.job,self.job]})
