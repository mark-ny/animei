import array
import json
from pathlib import Path
import tempfile
import unittest
import wave
from PIL import Image

from anime_engine.timeline import Project
from examples.courier_signal_story_demo import timeline_rows, registered, verify_mix

class CourierSignalStoryTest(unittest.TestCase):
    def test_exact_original_dialogue_clock_and_shot_ranges(self):
        shots,clips=timeline_rows();clip,=clips
        self.assertEqual(sum(s["end"]-s["start"] for s in shots),238)
        self.assertEqual(clip["timeline_start"],96)
        self.assertEqual((clip["start"],clip["end"]),(0,94))
        self.assertEqual(clip["timeline_start"]+clip["end"],190)
        self.assertEqual(clip["gain"],1)
        self.assertEqual((clip["fade_in"],clip["fade_out"]),(0,0))
        self.assertEqual(registered((585,1426)),(540,920))
        self.assertEqual(registered((625,1350)),(660,692))
        self.assertEqual(registered((700,1430)),(885,932))
    def test_real_offset_pcm_mix_preserves_source_and_gaps(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)
            Image.new("RGBA",(16,16),(255,0,0,255)).save(p/"x.png")
            (p/"scene.json").write_text(json.dumps({"version":1,"canvas":{"width":16,"height":16,"fps":24,"duration":.25},
                "layers":[{"id":"x","asset":"x.png"}]}))
            with wave.open(str(p/"voice.wav"),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
                w.writeframes(array.array("h",[123,-456]*2000).tobytes())
            pp=p/"project.json";pp.write_text(json.dumps({"version":1,"canvas":{"width":16,"height":16,"fps":24},
                "shots":[{"id":"s","scene":"scene.json","start":0,"end":6}],
                "audio_clips":[{"id":"v","file":"voice.wav","start":0,"end":2,"timeline_start":2}]}))
            report=verify_mix(Project(pp),p/"voice.wav",p/"mix.wav")
            self.assertEqual(report["matched_source_samples"],4000)
            self.assertEqual(report["silent_leading_samples"],4000)
            self.assertEqual(report["silent_trailing_samples"],4000)
            self.assertTrue(report["exact_pcm"])
