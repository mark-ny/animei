"""Artist-pivot second hand follows an independently mounted moving prop."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from anime_engine.acting import compile_acting,compile_file
from anime_engine.core import Scene
from anime_engine.rig import point


class FKGripTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        Image.new("RGBA",(8,8),"red").save(self.root/"prop.png")
        def control(name,pivot,parent=None):
            row={"id":name,"pivot":list(pivot),"transform":{"x":pivot[0],"y":pivot[1]}}
            if parent:row["parent"]=parent
            return row
        self.base={"version":1,"canvas":{"width":100,"height":100,"fps":24,"duration":1.5},
            "layers":[control("torso",(20,20)),
                      control("upper",(20,20),"torso"),control("lower",(20,40),"upper"),
                      control("hand",(20,60),"lower"),
                      control("driver",(45,40)),
                      {**control("prop",(45,40)),"asset":"prop.png"}]}
        self.base["layers"][0]["keyframes"]=[{"t":1.5,"x":22,"rotation":3,"scale":1.05}]
        self.base["layers"][4]["keyframes"]=[{"t":1.5,"x":48,"y":43,"rotation":15}]
        self.base["layers"][1]["keyframes"]=[{"t":1.5,"rotation":-5}]
        self.mount={"layer":"prop","driver":"driver","start_frame":0,"end_frame":36,
                    "driver_point":[45,40],"payload_point":[45,40],"tolerance":.001}
        self.grip={"upper":"upper","lower":"lower","hand":"hand","follow":{"layer":"prop","point":[45,40]},
                   "hand_point":[20,65],"orientation_offset":0,"bend":1,
                   "start_frame":4,"end_frame":32,"fade_in_frames":4,"fade_out_frames":4,
                   "joint_limits":{"upper":[-180,180],"lower":[-180,180],"hand":[-180,180]}}

    def test_actual_locked_hand_point_orientation_and_fades_with_mount(self):
        original=copy.deepcopy(self.base)
        base=self.root/"base.json";base.write_text(json.dumps(self.base))
        recipe=self.root/"recipe.json";recipe.write_text(json.dumps({"version":1,"grip_mounts":[self.mount],"fk_grips":[self.grip]}))
        output=compile_file(base,recipe,self.root/"compiled.json")
        scene=Scene(output);source=Scene(base)
        self.assertEqual(original,self.base)
        for f in range(37):
            w=scene.world_matrices(f/24)[0]
            if 8<=f<=28:
                self.assertLess(math.dist(point(w["hand"],20,65),point(w["prop"],45,40)),1e-6)
                angle=lambda m:math.atan2(m[1],m[0])
                self.assertAlmostEqual(math.remainder(angle(w["hand"])-angle(w["prop"]),2*math.pi),0)
            if f<=4 or f>=32:
                self.assertAlmostEqual(scene.ids["upper"]["track"].evaluate(f/24)["rotation"],
                                       source.ids["upper"]["track"].evaluate(f/24)["rotation"])
            # Rigid artist pivot joints retain their actual segment lengths
            # under the torso's independent uniform scale.
            a=point(w["upper"],20,20);b=point(w["lower"],20,40);c=point(w["hand"],20,60)
            scale=math.hypot(w["torso"][0],w["torso"][1])
            self.assertAlmostEqual(math.dist(a,b),20*scale)
            self.assertAlmostEqual(math.dist(b,c),20*scale)

    def test_bad_targets_cycle_limit_and_invalid_rig_fail(self):
        variants=[
            {"follow":{"layer":"hand","point":[0,0]}},
            {"follow":{"layer":"prop","point":[500,500]}},
            {"joint_limits":{"upper":[0,0],"lower":[0,0],"hand":[0,0]}},
            {"end_frame":10,"fade_in_frames":4,"fade_out_frames":4},
            {"fade_in_frames":0},{"bend":0},
        ]
        for change in variants:
            with self.subTest(change=change),self.assertRaises(ValueError):
                compile_acting(self.base,{"version":1,"grip_mounts":[self.mount],
                                          "fk_grips":[self.grip|change]})
        with self.assertRaisesRegex(ValueError,"already baked grip mount"):
            compile_acting(self.base,{"version":1,
                "grip_mounts":[self.mount|{"driver":"hand"}],"fk_grips":[self.grip]})
        bad=copy.deepcopy(self.base);bad["layers"][2]["transform"]["x"]=21
        with self.assertRaisesRegex(ValueError,"fixed bind"):
            compile_acting(bad,{"version":1,"fk_grips":[self.grip]})
