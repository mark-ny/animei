"""Bounded authored story checks; full native proof via documented local CLI."""
import copy
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
from examples import courier_placement_reaction_story as demo


class CourierPlacementReactionStoryTests(unittest.TestCase):
    def fixture(self):
        return {"canvas":{"width":1080,"height":1920,"fps":24,"duration":5},
            "layers":[{"id":"head","pivot":[420,680],"keyframes":[{"t":0,"rotation":1},{"t":5,"rotation":0}]},
                      {"id":"capsule-control","pivot":[800,1316],"keyframes":[{"t":2,"x":800,"y":1316},{"t":5,"x":800,"y":1316}]},
                      {"id":"head-art","cels":[{"t":0,"asset":"head-inspect.png"},{"t":4,"asset":"head-upright.png"}]},
                      {"id":"face-art","cels":[{"t":0,"asset":"face-inspect.png"},{"t":4,"asset":"face-upright.png"}]}],
            "camera":{"keyframes":[{"t":0,"scale":1.04},{"t":5,"scale":1}]}}
    def test_wide_extension_keeps_every_original_control_except_one_new_head_key(self):
        before=self.fixture()
        result=demo.extend_wide(before)
        self.assertEqual(result["canvas"]["duration"],5.25)
        self.assertEqual(result["camera"],before["camera"])
        self.assertEqual(result["layers"][0]["keyframes"][:-1],before["layers"][0]["keyframes"])
        self.assertEqual(result["layers"][0]["keyframes"][-1],{"t":5.25,"rotation":.8,"ease":"smooth"})
        self.assertEqual(result["layers"][1:3],before["layers"][1:3])
        self.assertEqual(result["layers"][3]["cels"][:-1],before["layers"][3]["cels"][:-1])
        self.assertEqual(result["layers"][3]["cels"][-1],{"t":4,"asset":demo.CHECK_FACE})
        self.assertEqual(before,self.fixture())
    def test_rejects_wrong_original_placement_and_reaction(self):
        doc=self.fixture()
        doc["layers"][3]["cels"][-1]["asset"]="changed.png"
        with self.assertRaisesRegex(ValueError,"face-upright"):demo.extend_wide(doc)
        c={"canvas":{"width":1080,"height":1920,"fps":24,"duration":4},
           "layers":[{"id":"head","pivot":[540,950],"keyframes":[{"t":0,"rotation":0},{"t":.5,"rotation":1.8}]}]}
        before=copy.deepcopy(c)
        changed=demo.revise_close(c,.65)
        self.assertEqual(c,before)
        self.assertEqual(changed["layers"][0]["keyframes"][0]["rotation"],.65)
        self.assertEqual(changed["layers"][0]["keyframes"][1:],before["layers"][0]["keyframes"][1:])
        with self.assertRaises(ValueError):demo.revise_close(c,1.0)
    def test_exact_project_cuts_and_uninterrupted_scene_ranges(self):
        doc=demo.project_doc("wide/s.json","insert/s.json","close/s.json")
        self.assertEqual([(x["start"],x["end"]) for x in doc["shots"]],[(0,44),(0,28),(72,126),(0,96)])
        self.assertEqual(sum(x["end"]-x["start"] for x in doc["shots"]),222)
        self.assertEqual(doc["shots"][0]["scene"],doc["shots"][2]["scene"])
        self.assertNotIn("audio",doc)
        self.assertTrue(all("dissolve" not in s for s in doc["shots"]))
    def test_actual_face_alpha_registration_and_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            crops={"eyes":[335,550,750,735],"brows":[335,485,750,645],"mouth":[450,755,715,900]}
            bank={}
            for cat,(x,y,x1,y1) in crops.items():
                im=Image.new("RGBA",(x1-x,y1-y));d=ImageDraw.Draw(im)
                d.rectangle((30,30,70,70),fill="#274650")
                bank[cat+"-art"]=cat+".png";im.save(root/(cat+".png"))
            h=Image.new("RGBA",demo.SIZE);ImageDraw.Draw(h).rectangle((345,420,500,700),fill="white")
            mapped=demo.registered_face(root,bank,crops,h)
            self.assertIsNotNone(mapped.getbbox())
            self.assertEqual(mapped.size,demo.SIZE)
            with self.assertRaisesRegex(ValueError,"leaves registered wide head"):
                demo.registered_face(root,bank,crops,Image.new("RGBA",demo.SIZE))


if __name__=="__main__":unittest.main()
