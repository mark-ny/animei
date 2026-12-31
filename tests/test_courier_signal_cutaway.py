"""Source-only light cue and exact original close reaction continuity."""
import copy
import unittest

from PIL import Image, ImageDraw
from examples import courier_signal_cutaway as demo
from examples import courier_placement_reaction_story as story


class CourierSignalCutawayTests(unittest.TestCase):
    def test_signal_registered_diamond_mask(self):
        image=Image.new("RGBA",(480,640))
        ImageDraw.Draw(image).polygon([(240,306),(294,360),(240,414),(186,360)],fill=(216,185,128,255))
        light=demo.emission_mask(image)
        self.assertGreater(light.getpixel((240,360))[3],200)
        self.assertEqual(light.getpixel((240,420))[3],0)
        self.assertEqual(light.getpixel((200,320))[3],0)
        with self.assertRaises(ValueError):
            demo.emission_mask(Image.new("RGBA",(480,640)))

    def test_reflection_retains_local_lower_right_skin_only(self):
        im=Image.new("RGBA",demo.SIZE)
        d=ImageDraw.Draw(im)
        d.rectangle((500,630,720,940),fill=(210,155,120,255))
        d.rectangle((680,800,690,820),fill=(42,69,82,255))
        out=demo.cheek_light(im)
        self.assertGreater(out.getpixel((710,930))[3],out.getpixel((515,650))[3])
        self.assertEqual(out.getpixel((685,810))[3],0)
        self.assertEqual(out.getpixel((740,920))[3],0)
        self.assertEqual(out.getpixel((300,850))[3],0)

    def test_terminal_prop_and_existing_art_registration_unchanged(self):
        fixture={"version":1,"canvas":{"width":1080,"height":1920,"fps":24,"duration":28/24},
            "layers":[{"id":"background","asset":"bg.png"},{"id":"ledge","asset":"ledge.png"},
                      {"id":"seated-light","keyframes":[demo.key(0,0),demo.key(28,.7808325)]},
                      {"id":"capsule-control","pivot":[240,370],"keyframes":[{"t":28/24,"x":540,"y":900,"rotation":0}]},
                      {"id":"capsule-art","parent":"capsule-control","asset":"capsule.png"},
                      {"id":"right-hand","asset":"hand.png"}]}
        before=copy.deepcopy(fixture)
        new=demo.signal_scene(fixture);r=demo.rows(new)
        self.assertEqual(fixture,before)
        self.assertEqual(new["canvas"]["duration"],1)
        self.assertNotIn("right-hand",r)
        self.assertEqual(r["capsule-control"]["transform"],{"x":540,"y":900,"rotation":0})
        self.assertEqual(r["capsule-art"],demo.rows(fixture)["capsule-art"])
        self.assertEqual(r["signal-glyph"]["parent"],"capsule-control")
        self.assertEqual(r["signal-glyph"]["keyframes"][2]["opacity"],1)
        fixture["layers"][3]["keyframes"][-1]["x"]=541
        with self.assertRaises(ValueError):demo.signal_scene(fixture)

    def test_exact_cut_and_complete_close_timing(self):
        doc=story.project_doc("wide/s.json","insert/s.json","close/s.json")
        before=copy.deepcopy(doc);new=demo.revised_project(doc,"insert/signal.json","close/lit.json")
        self.assertEqual(doc,before)
        self.assertEqual(new["shots"][:3],doc["shots"][:3])
        self.assertEqual([(r["start"],r["end"]) for r in new["shots"][3:]],[(0,36),(0,24),(36,96)])
        self.assertEqual(sum(r["end"]-r["start"] for r in new["shots"]),246)

    def test_light_only_new_head_linked_layer(self):
        cels=[{"t":i/24,"asset":a} for i,a in enumerate(sorted(demo.CLOSE_ASSETS))]
        original={"layers":[{"id":"head-art","cels":cels},{"id":"other","asset":"other.png"}]}
        before=copy.deepcopy(original);revised=demo.lit_close(original)
        self.assertEqual(original,before)
        self.assertEqual(revised["layers"][:-1],original["layers"])
        light=revised["layers"][-1]
        self.assertEqual(light["parent"],"head")
        self.assertEqual([c["t"] for c in light["cels"]],[c["t"] for c in cels])
        self.assertEqual([c["asset"] for c in light["cels"]],["signal-light-"+c["asset"] for c in cels])
        self.assertEqual(light["keyframes"][0]["opacity"],0)

if __name__=="__main__":unittest.main()
