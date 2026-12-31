import copy
import math
import unittest
from examples.courier_matched_story_demo import (FPS,EDIT_START,CUT_WIDE,roll_weight,
    revise_wide,revise_portrait,chosen,wide_landmarks,portrait_landmarks,angle,difference,rotated)

class StaticMatrices:
    def __init__(self,matrices):self.matrices=matrices
    def world_matrices(self,t):return self.matrices,{}

class CourierMatchedCutTest(unittest.TestCase):
    def test_head_wrist_roll_starts_after_protected_frame(self):
        self.assertEqual(roll_weight(EDIT_START-1),0)
        self.assertEqual(roll_weight(EDIT_START),0)
        self.assertEqual(roll_weight(CUT_WIDE),1)
        self.assertEqual(roll_weight(CUT_WIDE+1),1)
        self.assertEqual(sorted(roll_weight(f) for f in range(94,104)),[roll_weight(f) for f in range(94,104)])
    def test_portrait_only_first_five_frames_change(self):
        base={"layers":[{"id":"eyes-art","cels":[{"t":0,"asset":"eyes-attentive-open.png"},{"t":5/FPS,"asset":"eyes-attentive-down.png"},{"t":10/FPS,"asset":"eyes-front-open.png"}]},
             {"id":"brows-art","cels":[{"t":0,"asset":"brows-attentive-neutral.png"},{"t":5/FPS,"asset":"brows-attentive-concern.png"},{"t":10/FPS,"asset":"brows-front-resolve.png"}]},
             {"id":"mouth-art","cels":[{"t":0,"asset":"mouth-attentive-X.png"},{"t":18/FPS,"asset":"mouth-attentive-B.png"}]},
             {"id":"right-hand","keyframes":[{"t":f/FPS,"rotation":0.} for f in range(121)]},
             {"id":"capsule-control","parent":"right-hand","pivot":[585,1426],"transform":{"x":585,"y":1426}}]}
        original=copy.deepcopy(base);result=revise_portrait(base)
        self.assertEqual(base,original)
        for old,new in zip(base["layers"][:3],result["layers"][:3]):
            for f in range(120):
                if old["id"]=="mouth-art" or f>=5:self.assertEqual(chosen(old,f),chosen(new,f))
        self.assertEqual(chosen(result["layers"][0],0),"eyes-attentive-down.png")
        self.assertEqual(result["layers"][3]["keyframes"][0]["rotation"],-18.)
        self.assertEqual(result["layers"][3]["keyframes"][12:],base["layers"][3]["keyframes"][12:])
        for k in result["layers"][4]["keyframes"]:
            v=rotated((40,-76),k["rotation"])
            self.assertAlmostEqual(k["x"]+v[0],625.)
            self.assertAlmostEqual(k["y"]+v[1],1350.)
        with self.assertRaises(ValueError):revise_portrait(result)
    def test_prop_axis_geometry_and_blink_revision(self):
        # Actual prior wide fixture's evaluated example matrices at f103.
        wide=StaticMatrices({"right-hand":(.7071067811865475,.7071067811865474,-.7071067811865474,.7071067811865475,919.5919032189627,-262.5709892484748),
            "capsule-control":(.8191520442889919,.5735764363510459,-.5735764363510459,.8191520442889919,639.7871480274923,-467.33647915511153),
            "head":(1,0,0,1,0,0)})
        portrait=StaticMatrices({k:(1,0,0,1,0,0) for k in ("right-hand","capsule-control","head")})
        keys=[{"t":f/FPS,"rotation":0.,"ease":"linear"} for f in range(109)]
        capsule=[{"t":f/FPS,"x":0.,"y":0.,"rotation":0.,"ease":"linear"} for f in range(109)]
        base={"layers":[{"id":"right-hand","keyframes":copy.deepcopy(keys)},
              {"id":"head","keyframes":copy.deepcopy(keys)},
              {"id":"capsule-control","keyframes":capsule},
              {"id":"face-art","cels":[{"t":0,"asset":"face-upright.png"},
               {"t":73/FPS,"asset":"face-inspect.png"},{"t":101/FPS,"asset":"face-inspect-blink.png"},
               {"t":104/FPS,"asset":"face-inspect.png"}]}]}
        result,report=revise_wide(base,wide,portrait)
        for i in range(3):self.assertEqual(result["layers"][i]["keyframes"][:95],base["layers"][i]["keyframes"][:95])
        self.assertEqual(chosen(result["layers"][3],96),"face-inspect-blink.png")
        self.assertEqual(chosen(result["layers"][3],103),"face-inspect.png")
        self.assertAlmostEqual(report["roll_delta_degrees"],-7.24145939894)
        w=wide_landmarks(wide,103);p=portrait_landmarks(portrait,0)
        v=rotated((w["center"][0]-w["grip"][0],w["center"][1]-w["grip"][1]),report["roll_delta_degrees"])
        self.assertAlmostEqual(difference(angle((0,0),v),angle(p["grip"],p["center"])),0)
