import copy
import unittest
from anime_engine.acting import compile_acting
from anime_engine.core import Track


class ActingTests(unittest.TestCase):
    def setUp(self):
        self.scene = {"version":1, "canvas":{"width":64,"height":64,"duration":4,"fps":24},
                      "layers":[{"id":"body","transform":{"x":20,"y":10},"keyframes":[{"t":4,"x":40}]},
                                {"id":"arm","parent":"body","transform":{"rotation":20}}]}
        self.recipe = {"version":1, "poses":{"wave":{"arm":{"rotation":80}},
                                            "settle":{"arm":{"rotation":20}}},
                       "beats":[{"at":1,"pose":"wave","blend":.5},{"at":3,"pose":"settle","blend":1}]}

    def track(self, result, name):
        layer = next(l for l in result["layers"] if l["id"] == name)
        return Track(layer.get("transform"),layer.get("keyframes"),4)

    def test_pose_timing_and_no_source_mutation(self):
        original=copy.deepcopy(self.scene)
        result=compile_acting(self.scene,self.recipe)
        self.assertEqual(original,self.scene)
        self.assertEqual(original["layers"][0],result["layers"][0])
        track=self.track(result,"arm")
        self.assertEqual(track.evaluate(.25)["rotation"],20)
        self.assertAlmostEqual(track.evaluate(.75)["rotation"],50)
        self.assertEqual(track.evaluate(1.9)["rotation"],80)
        self.assertAlmostEqual(track.evaluate(2.5)["rotation"],50)
        self.assertEqual(track.evaluate(4)["rotation"],20)

    def test_secondary_adds_to_authored_motion_and_leaves_other_tracks(self):
        self.recipe["secondary"]=[{"layer":"body","channel":"x","amplitude":4,"period":1,"fade":.5}]
        result=compile_acting(self.scene,self.recipe)
        track=self.track(result,"body")
        self.assertEqual(track.evaluate(0)["x"],20)
        authored=self.track(self.scene,"body")
        self.assertAlmostEqual(track.evaluate(1.25)["x"],authored.evaluate(1.25)["x"]+4)
        self.assertAlmostEqual(track.evaluate(4)["x"],40)
        self.assertEqual(track.evaluate(1.75)["y"],10)
        self.assertEqual(result,compile_acting(self.scene,self.recipe))

    def test_secondary_adds_on_pose(self):
        self.recipe["secondary"]=[{"layer":"arm","channel":"rotation","amplitude":2,"period":1}]
        track=self.track(compile_acting(self.scene,self.recipe),"arm")
        self.assertAlmostEqual(track.evaluate(1.25)["rotation"],82)

    def test_refuse_authored_channel_conflict(self):
        self.recipe["poses"]["wave"]["body"]={"x":42}
        with self.assertRaisesRegex(ValueError,"authored"):
            compile_acting(self.scene,self.recipe)

    def test_refuse_overlapping_blends(self):
        self.recipe["beats"][1]={"at":1.1,"pose":"settle","blend":.5}
        with self.assertRaisesRegex(ValueError,"overlapping"):
            compile_acting(self.scene,self.recipe)

    def test_refuse_ik_override(self):
        self.scene["ik"]=[{"upper":"body","lower":"arm"}]
        with self.assertRaisesRegex(ValueError,"IK target"):
            compile_acting(self.scene,self.recipe)

    def test_sparse_pose_carry_and_instant_hold(self):
        self.recipe["beats"]=[{"at":0,"pose":"wave"},{"at":2,"pose":"settle"}]
        track=self.track(compile_acting(self.scene,self.recipe),"arm")
        self.assertEqual(track.evaluate(1.999)["rotation"],80)
        self.assertEqual(track.evaluate(2)["rotation"],20)

    def test_secondary_invalid_transform(self):
        self.recipe["secondary"]=[{"layer":"body","channel":"opacity","amplitude":2,"period":1}]
        with self.assertRaisesRegex(ValueError,"opacity"):
            compile_acting(self.scene,self.recipe)

    def test_compiler_refuses_existing_output_and_symlink(self):
        import tempfile, json
        from pathlib import Path
        from anime_engine.acting import compile_file
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base.json"; recipe=Path(tmp)/"recipe.json"
            out=Path(tmp)/"new.json"
            base.write_text(json.dumps(self.scene));recipe.write_text(json.dumps(self.recipe))
            compile_file(base,recipe,out)
            prior=out.read_bytes()
            with self.assertRaises(ValueError):compile_file(base,recipe,out)
            self.assertEqual(prior,out.read_bytes())
            link=Path(tmp)/"link.json";link.symlink_to(Path(tmp)/"absent.json")
            with self.assertRaises(ValueError):compile_file(base,recipe,link)
            self.assertFalse((Path(tmp)/"absent.json").exists())
