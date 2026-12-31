"""Guarded speech intake/application with mock recognizer for unit tests only."""
import array
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image,ImageDraw
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine import speech_take as take

class SpeechTakeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.source=self.root/"source";self.source.mkdir()
        self.bank={}
        for i,shape in enumerate("ABCDEFGHX"):
            name=f"mouth-{shape}.png";self.bank[shape]=name
            im=Image.new("RGBA",(16,8),(0,0,0,0));ImageDraw.Draw(im).rectangle((1,1,2+i,5),fill=(255,20*i,10,255));im.save(self.source/name)
        Image.new("RGBA",(32,32),(30,40,50,255)).save(self.source/"head.png")
        self.scene=self.source/"scene.json";self.doc={"version":1,"canvas":{"width":32,"height":32,"fps":12,"duration":1},
            "layers":[{"id":"head","asset":"head.png"},{"id":"mouth","asset":"mouth-X.png","parent":"head","transform":{"x":8,"y":16}}]}
        self.scene.write_text(json.dumps(self.doc))
        self.bankfile=self.root/"bank.json";self.bankfile.write_text(json.dumps(self.bank))
        self.wav=self.root/"take.wav"
        with wave.open(str(self.wav),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
            w.writeframes(array.array("h",[123,-234]*2000).tobytes())
        self.original=self.wav.read_bytes();self.original_scene=self.scene.read_bytes()
    def tearDown(self):self.temp.cleanup()
    @staticmethod
    def fake_recognizer(audio,out,binary,dialog,recognizer):
        # Unit fixture ONLY, not actual recognition or phonetic evidence.
        Path(out).write_text(json.dumps({"mouthCues":[{"start":0,"end":1/12,"value":"C"}]}))
    def prepare(self,**overrides):
        opts={"rhubarb":self.root/"unused","start":3,"bank_path":self.bankfile,**overrides}
        target=self.root/"prepared"
        with patch.object(take,"_binary",return_value=self.root/"unused"),patch.object(take,"lipsync",side_effect=self.fake_recognizer):
            result=take.prepare(self.scene,"mouth",self.wav,target,**opts)
        return target,result
    def review(self,prepared,shape="B"):
        r=json.loads((prepared/"artist-review-template.json").read_text())
        r["corrections"]=[{"start_frame":3,"end_frame":4,"shape":shape}]
        review=self.root/"artist.json";review.write_text(json.dumps(r));return review
    def test_actual_pcm_and_baked_cel_change_and_original_unchanged(self):
        prepared,result=self.prepare();self.assertEqual(result["take_frames"],1)
        review=self.review(prepared)
        reviewed=self.root/"reviewed";report=take.apply(prepared,review,reviewed)
        self.assertEqual(report["changed_frames"],1)
        self.assertEqual(self.wav.read_bytes(),self.original)
        self.assertEqual(self.scene.read_bytes(),self.original_scene)
        self.assertEqual((prepared/"take.wav").read_bytes(),self.original)
        self.assertEqual((reviewed/"take.wav").read_bytes(),self.original)
        self.assertEqual((prepared/"baseline-review"/"audio.wav").read_bytes(),(reviewed/"reviewed-review"/"audio.wav").read_bytes())
        p=Project(reviewed/"project.json");clip,=p.audio_clips
        self.assertEqual((clip.timeline_start_sample,clip.timeline_end_sample),(12000,16000))
        old=Scene(prepared/"scene"/take.BASELINE_SCENE);new=Scene(reviewed/"scene"/take.REVIEWED_SCENE)
        self.assertNotEqual(old.frame(3).tobytes(),new.frame(3).tobytes())
        for f in range(12):
            if f!=3:self.assertEqual(old.frame(f).tobytes(),new.frame(f).tobytes())
        with self.assertRaises(ValueError):take.apply(prepared,review,reviewed)
        with patch.object(take,"_binary") as probe:
            with self.assertRaises(ValueError):take.prepare(self.scene,"mouth",self.wav,prepared,rhubarb="unused",bank_path=self.bankfile)
            probe.assert_not_called()
    def test_reject_missing_bank_outside_clip_mismatched_clock_and_source_audio(self):
        with self.assertRaises(ValueError):self.prepare(bank_path=None)
        self.assertFalse((self.root/"prepared").exists())
        with self.assertRaises(ValueError):self.prepare(start=12)
        odd=self.root/"odd.wav"
        with wave.open(str(odd),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(b"\0\0"*4001)
        with patch.object(take,"_binary",return_value=self.root/"unused"):
            with self.assertRaises(ValueError):take.prepare(self.scene,"mouth",odd,self.root/"odd",rhubarb="unused",bank_path=self.bankfile)
        self.assertFalse((self.root/"odd").exists())
        self.doc["audio"]="embedded.wav";(self.source/"embedded.wav").write_bytes(self.original)
        self.scene.write_text(json.dumps(self.doc))
        with self.assertRaises(ValueError):self.prepare()
    def test_stale_review_and_prepared_mutation_refused(self):
        p,_=self.prepare();review=self.review(p)
        r=json.loads(review.read_text());r["baseline_sha256"]="0"*64;review.write_text(json.dumps(r))
        target=self.root/"reviewed"
        with self.assertRaises(ValueError):take.apply(p,review,target)
        self.assertFalse(target.exists())
        review=self.review(p)
        (p/"take.wav").write_bytes(b"changed")
        with self.assertRaises(ValueError):take.apply(p,review,target)
        self.assertFalse(target.exists())
    def test_declared_silence_cannot_be_fabricated_or_speaking(self):
        p,_=self.prepare();review=self.review(p);r=json.loads(review.read_text())
        r["silence"]=[];review.write_text(json.dumps(r))
        with self.assertRaises(ValueError):take.apply(p,review,self.root/"invalid-1")
        review=self.review(p);r=json.loads(review.read_text());r["corrections"]=[{"start_frame":0,"end_frame":1,"shape":"C"}]
        review.write_text(json.dumps(r))
        with self.assertRaises(ValueError):take.apply(p,review,self.root/"invalid-2")
    def test_explicit_bank_must_match_existing_pose_and_dimensions(self):
        bank=dict(self.bank);bank.pop("H");self.bankfile.write_text(json.dumps(bank))
        with self.assertRaises(ValueError):self.prepare()
        self.bankfile.write_text(json.dumps(self.bank))
        Image.new("RGBA",(17,8),(0,0,0,255)).save(self.source/"mouth-H.png")
        with self.assertRaises(ValueError):self.prepare()
    def test_stereo_take_samples_and_existing_rig_bank(self):
        with wave.open(str(self.wav),"wb") as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000)
            w.writeframes(array.array("h",[123,-456]*4000).tobytes())
        self.original=self.wav.read_bytes()
        row=self.doc["layers"][1];row.pop("asset")
        row.update(mouths=self.bank,cues="old-cues.json")
        (self.source/"old-cues.json").write_text(json.dumps({"mouthCues":[{"start":0,"end":1,"value":"X"}]}))
        self.scene.write_text(json.dumps(self.doc))
        p,_=self.prepare(bank_path=None)
        report=json.loads((p/"speech-report.json").read_text())
        self.assertEqual(report["pcm"]["source_channels"],2)
        self.assertTrue(report["pcm"]["exact_pcm"])
        self.assertEqual(self.wav.read_bytes(),self.original)
        self.assertEqual((p/"scene"/"old-cues.json").read_bytes(),(self.source/"old-cues.json").read_bytes())
    def test_blank_duplicate_bank_and_unsupported_wav_refused(self):
        Image.new("RGBA",(16,8),(0,0,0,0)).save(self.source/"mouth-H.png")
        with self.assertRaises(ValueError):self.prepare()
        (self.source/"mouth-H.png").write_bytes((self.source/"mouth-A.png").read_bytes())
        with self.assertRaises(ValueError):self.prepare()
        with wave.open(str(self.wav),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
            w.writeframes(b"\0\0"*4000)
        with self.assertRaises(ValueError):take._pcm(self.wav.read_bytes())
    def test_precheck_rejects_unselected_audio_before_source_snapshot(self):
        # The embedded WAV deliberately does not exist: source snapshot
        # must never be called or attempt to open it.
        self.doc["audio"]="unselected-embedded.wav"
        self.scene.write_text(json.dumps(self.doc))
        with patch.object(take,"_snapshot",side_effect=AssertionError("must not open source dependencies")) as snapshot:
            with self.assertRaisesRegex(ValueError,"existing audio is never replaced"):
                self.prepare()
            snapshot.assert_not_called()
        self.assertFalse((self.root/"prepared").exists())
        self.assertEqual(self.wav.read_bytes(),self.original)

    def test_plan_byte_limit_before_publication(self):
        # Tighten only the final take-plan budget; generator/audio review
        # paths run normally then the atomic publication must be refused.
        with patch.object(take,"MAX_RECORD_BYTES",100):
            with self.assertRaisesRegex(ValueError,"plan exceeds record byte budget"):
                self.prepare()
        self.assertFalse((self.root/"prepared").exists())
        self.assertEqual(self.wav.read_bytes(),self.original)
        self.assertFalse(any(p.name.startswith(".speech-take-") for p in self.root.iterdir()))

    def test_fractional_rate_boundary_refusal(self):
        # 29fps: source one-frame sample interval is 1655 samples,
        # but a later absolute project interval may be 1656.
        with self.assertRaises(ValueError):take._frame_count(1655,29,2,20)
