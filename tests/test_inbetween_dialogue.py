"""Speech-relative artist tangents keep geometry and facial beats in sync."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import wave

from PIL import Image
from anime_engine.acting import compile_acting,compile_file
from anime_engine.core import Scene


class DialogueInbetweenTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        with wave.open(str(self.root/"speech.wav"),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0\0"*16000)
        for n,c in (("neutral","red"),("alert","green"),("mouth","white")):
            Image.new("RGBA",(8,8),c).save(self.root/f"{n}.png")
        (self.root/"cues.json").write_text(json.dumps({"mouthCues":[
            {"start":0,"end":.5,"value":"X"},{"start":.5,"end":1.5,"value":"A"},{"start":1.5,"end":2,"value":"X"}]}))
        self.base={"version":1,"canvas":{"width":40,"height":40,"fps":24,"duration":2},"audio":"speech.wav",
                   "layers":[{"id":"arm"},{"id":"eye","asset":"neutral.png"},
                             {"id":"mouth","mouths":{s:"mouth.png" for s in "ABCDEFGHX"},"cues":"cues.json","transform":{"y":12}}]}
        grid={"sample_rate":8000,"samples":16000,"audio_sha256":hashlib.sha256((self.root/"speech.wav").read_bytes()).hexdigest(),
              "phrases":[{"id":"word","start_sample":4000,"end_sample":10000}]}
        self.recipe={"version":1,"performance":{"dialogue":grid,"states":{"eye":{"alert":"alert.png"}},
            "cues":[{"anchor":{"phrase":"word","edge":"start"},"cels":{"eye":{"state":"alert"}}}]},
            "inbetweens":[{"layer":"arm","channel":"rotation","limits":[-5,25],"max_speed":50,
                "knots":[{"frame":0,"value":0},
                         {"anchor":{"phrase":"word","edge":"start"},"value":12},
                         {"anchor":{"phrase":"word","edge":"end"},"value":20},
                         {"frame":48,"value":20}]}]}

    def file(self,recipe=None,name="out.json"):
        (self.root/"base.json").write_text(json.dumps(self.base))
        (self.root/"recipe.json").write_text(json.dumps(recipe or self.recipe))
        return compile_file(self.root/"base.json",self.root/"recipe.json",self.root/name)

    def test_actual_compiled_arm_and_eye_retime_together(self):
        saved=copy.deepcopy(self.base)
        scene=Scene(self.file())
        self.assertEqual(self.base,saved)
        self.assertAlmostEqual(scene.ids["arm"]["track"].evaluate(12/24)["rotation"],12)
        self.assertEqual(scene.frame(11).getpixel((2,2))[:3],(255,0,0))
        self.assertEqual(scene.frame(12).getpixel((2,2))[:3],(0,128,0))
        retime=copy.deepcopy(self.recipe)
        retime["performance"]["dialogue"]["phrases"][0].update(start_sample=6000,end_sample=12000)
        adjusted=Scene(self.file(retime,"retimed.json"))
        self.assertAlmostEqual(adjusted.ids["arm"]["track"].evaluate(18/24)["rotation"],12)
        self.assertAlmostEqual(adjusted.ids["arm"]["track"].evaluate(36/24)["rotation"],20)
        self.assertEqual(adjusted.frame(17).getpixel((2,2))[:3],(255,0,0))
        self.assertEqual(adjusted.frame(18).getpixel((2,2))[:3],(0,128,0))
        for f in range(48):
            self.assertEqual(scene.ids["mouth"]["cues"].at(f/24),adjusted.ids["mouth"]["cues"].at(f/24))

    def test_anchor_conflicts_and_retiming_recheck_continuous_speed(self):
        for edit,pattern in (
            (lambda r:r["inbetweens"][0]["knots"][1].update(frame=12),"no absolute frame"),
            (lambda r:r["inbetweens"][0]["knots"][2]["anchor"].update(edge="start"),"strictly increase"),
            (lambda r:r["inbetweens"][0]["knots"][1]["anchor"].update(phrase="unknown"),"unknown phrase"),
            (lambda r:r["performance"]["dialogue"]["phrases"][0].update(start_sample=1000),"continuous speed"),
            (lambda r:r.pop("performance"),"requires dialogue metadata"),
        ):
            recipe=copy.deepcopy(self.recipe);edit(recipe)
            with self.subTest(pattern=pattern),self.assertRaisesRegex(ValueError,pattern):
                compile_acting(self.base,recipe)

    def test_actual_audio_binding_preserves_new_output_contract(self):
        audio=self.root/"speech.wav"
        bytes_=bytearray(audio.read_bytes());bytes_[-1]=1;audio.write_bytes(bytes_)
        with self.assertRaisesRegex(ValueError,"hash changed"):
            self.file()
        self.assertFalse((self.root/"out.json").exists())
