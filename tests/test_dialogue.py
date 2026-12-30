"""Artist sample-annotated dialogue cues and immutable speech rig tracks."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import wave

from PIL import Image
from anime_engine.acting import compile_acting, compile_file
from anime_engine.core import Scene
from anime_engine.dialogue import dialogue_grid, anchor_frame


class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.audio=self.root/"voice.wav"
        with wave.open(str(self.audio),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0\0"*16000)
        for name,color in (("eye","red"),("look","green"),("mouth","blue")):
            Image.new("RGBA",(8,8),color).save(self.root/f"{name}.png")
        (self.root/"cues.json").write_text(json.dumps({"mouthCues":[
            {"start":0,"end":.5,"value":"X"},{"start":.5,"end":1.5,"value":"A"},{"start":1.5,"end":2,"value":"X"}]}))
        self.base={"version":1,"canvas":{"width":40,"height":40,"fps":24,"duration":2},"audio":"voice.wav",
            "layers":[{"id":"head"},{"id":"eye","asset":"eye.png","transform":{"x":4}},
                      {"id":"mouth","mouths":{s:"mouth.png" for s in "ABCDEFGHX"},"cues":"cues.json","transform":{"y":12}}]}
        self.grid={"sample_rate":8000,"samples":16000,
                   "audio_sha256":hashlib.sha256(self.audio.read_bytes()).hexdigest(),
                   "phrases":[{"id":"one","start_sample":4000,"end_sample":8000},
                              {"id":"two","start_sample":10000,"end_sample":14000}]}
        self.recipe={"version":1,"poses":{"lean":{"head":{"rotation":12}}},
                     "performance":{"dialogue":self.grid,"states":{"eye":{"center":"eye.png","look":"look.png"}},
                         "cues":[{"anchor":{"phrase":"one","edge":"start","offset_frames":-2},
                                  "cels":{"eye":{"state":"look"}}},
                                 {"anchor":{"phrase":"one","edge":"mid"},
                                  "pose":"lean","blend_frames":6},
                                 {"anchor":{"phrase":"two","edge":"start","offset_frames":1},
                                  "cels":{"eye":{"state":"center"}}}]}}

    def compile(self,recipe=None, output="compiled.json"):
        (self.root/"base.json").write_text(json.dumps(self.base))
        (self.root/"recipe.json").write_text(json.dumps(recipe or self.recipe))
        return compile_file(self.root/"base.json",self.root/"recipe.json",self.root/output)

    def test_resolution_and_actual_rendered_frames(self):
        original=copy.deepcopy(self.base)
        out=self.compile()
        data=json.loads(out.read_text())
        self.assertEqual(self.base,original)
        self.assertEqual(data["audio"],original["audio"])
        self.assertEqual(data["layers"][2],original["layers"][2])
        scene=Scene(out)
        for i in range(48):
            self.assertEqual(scene.frame(i).getpixel((5,2))[:3],(0,128,0) if 10<=i<31 else (255,0,0))
        self.assertAlmostEqual(scene.ids["head"]["track"].evaluate(12/24)["rotation"],0)
        self.assertAlmostEqual(scene.ids["head"]["track"].evaluate(18/24)["rotation"],12)
        # Update annotated phrase boundaries only; all attached cue timing shifts.
        shifted=copy.deepcopy(self.recipe)
        shifted["performance"]["dialogue"]["phrases"][0].update(start_sample=6000,end_sample=10000)
        retimed=Scene(self.compile(shifted,"retimed.json"))
        self.assertEqual(retimed.frame(15).getpixel((5,2))[:3],(255,0,0))
        self.assertEqual(retimed.frame(16).getpixel((5,2))[:3],(0,128,0))
        self.assertAlmostEqual(retimed.ids["head"]["track"].evaluate(24/24)["rotation"],12)

    def test_exact_nearest_frame_ties_and_bad_anchors(self):
        metadata=self.grid|{"phrases":[{"id":"test","start_sample":500,"end_sample":1500}]}
        g=dialogue_grid(metadata,24,48)
        # 500 *24/8000=1.5, nearest tie to later frame.
        self.assertEqual(anchor_frame({"phrase":"test","edge":"start"},g,24,48),2)
        self.assertEqual(anchor_frame({"phrase":"test","edge":"mid"},g,24,48),3)
        self.assertEqual(anchor_frame({"phrase":"test","edge":"end"},g,24,48),5)
        edits=[
            lambda p:p["dialogue"]["phrases"][1].update(start_sample=7000),
            lambda p:p["dialogue"]["phrases"][0].update(id="two"),
            lambda p:p["dialogue"].update(sample_rate=True),
            lambda p:p["dialogue"].update(samples=16001),
            lambda p:p["cues"][0]["anchor"].update(phrase="unknown"),
            lambda p:p["cues"][0]["anchor"].update(edge="invalid"),
            lambda p:p["cues"][0]["anchor"].update(offset_frames=-13),
            lambda p:p["cues"][0].update(frame=10),
            lambda p:p["cues"][1]["anchor"].update(edge="start",offset_frames=-2),
        ]
        for edit in edits:
            recipe=copy.deepcopy(self.recipe);edit(recipe["performance"])
            with self.subTest(recipe=recipe),self.assertRaises(ValueError):
                compile_acting(self.base,recipe)

    def test_file_compiler_rejects_changed_audio_even_same_samples(self):
        data=bytearray(self.audio.read_bytes());data[-1]=1;self.audio.write_bytes(data)
        with self.assertRaisesRegex(ValueError,"hash changed"):
            self.compile()
        self.assertFalse((self.root/"compiled.json").exists())
        with wave.open(str(self.audio),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0\0"*15999)
        with self.assertRaisesRegex(ValueError,"sample rate/count changed"):
            self.compile()
        self.assertFalse((self.root/"compiled.json").exists())
