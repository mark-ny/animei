"""Local adapter tests; fake executable fixtures never perform recognition."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from PIL import Image

from anime_engine.core import Scene


@unittest.skipUnless(shutil.which("ffmpeg"), "local FFmpeg required")
class RecognizerAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.audio=self.root/"input.wav"
        with wave.open(str(self.audio),"wb") as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(8000)
            # An original non-speech diagnostic pulse, no voice or music.
            w.writeframes((b"\x00\x04\x00\xfc"*80+b"\x00\x00\x00\x00"*80)*25)
        self.dialog=self.root/"dialog.txt"
        self.dialog.write_text("Diagnostic fixture only. Not transcribed speech.",encoding="utf-8")

    def fake(self, response=None, tail=""):
        """Write an executable pretending to be Rhubarb's CLI for tests only."""
        exe=self.root/"FAKE-recognizer-test-only"
        exe.write_text(f"#!{sys.executable}\n"+'''
import json, sys, pathlib, wave, time
args=sys.argv[1:]
assert args[:4] == ["-r", "phonetic", "-f", "json"]
out=pathlib.Path(args[args.index("-o")+1])
with wave.open(args[-1],"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()) == (1,2,16000,8000)
    assert len(w.readframes(8000)) == 16000
if "-d" in args:
    d=pathlib.Path(args[args.index("-d")+1])
    assert d.parent == out.parent
    assert d.read_text() == "Diagnostic fixture only. Not transcribed speech."
'''+tail+f"\nout.write_text({response!r},encoding='utf-8')\n",encoding="utf-8")
        exe.chmod(0o700)
        return exe

    def cli(self, exe, out="cues.json", audio=None, dialog=None, timeout=5):
        return subprocess.run([sys.executable,"-m","anime_engine","lipsync",
            str(audio or self.audio),"--out",str(self.root/out),"--rhubarb",str(exe),
            "--recognizer","phonetic","--dialog",str(dialog or self.dialog),"--timeout",str(timeout)],
            capture_output=True,text=True,timeout=15)

    @staticmethod
    def valid():
        return {"metadata":{"duration":0.5,"soundFile":"/private/path/not-to-copy.wav"},
                "mouthCues":[{"start":0,"end":.2,"value":"X"},
                             {"start":.2,"end":.3,"value":"A"},
                             {"start":.3,"end":.5,"value":"C"}]}

    def test_actual_cli_pcm_dialog_and_editable_bake(self):
        fake=self.fake(json.dumps(self.valid()))
        result=self.cli(fake)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["samples"],8000)
        data=json.loads((self.root/"cues.json").read_text())
        self.assertEqual(data["metadata"]["duration"],.5)
        self.assertNotIn("soundFile",data["metadata"])
        self.assertEqual(data["mouthCues"],self.valid()["mouthCues"])
        # This exercises the actual downstream mouth rig and editable bake.
        for name in "ABCDEFGHX":
            Image.new("RGBA",(8,8),{"A":"red","C":"blue","X":"white"}.get(name,"black")).save(self.root/f"{name}.png")
        scene={"version":1,"canvas":{"width":16,"height":16,"fps":24,"duration":.5},
               "layers":[{"id":"mouth","mouths":{n:f"{n}.png" for n in "ABCDEFGHX"},"cues":"cues.json"}]}
        (self.root/"base.json").write_text(json.dumps(scene))
        baked=subprocess.run([sys.executable,"-m","anime_engine.lip_bake",str(self.root/"base.json"),
                              "--layer","mouth","--out",str(self.root/"baked.json")],capture_output=True,text=True)
        self.assertEqual(baked.returncode,0,baked.stderr)
        v=Scene(self.root/"baked.json")
        self.assertIn("cels",v.ids["mouth"])
        colors=(v.frame(i).getpixel((2,2))[:3] for i in range(12))
        self.assertEqual(set(colors),{(255,0,0),(0,0,255),(255,255,255)})
        previous=(self.root/"cues.json").read_bytes()
        self.assertNotEqual(self.cli(fake).returncode,0)
        self.assertEqual((self.root/"cues.json").read_bytes(),previous)
        self.assertFalse(list(self.root.glob(".anime-lipsync-*")))

    def test_rejects_malformed_incomplete_and_inaccurate_outputs(self):
        variants=["not json",'{"metadata":{"duration":0.5,"duration":0.5},"mouthCues":[]}',"{}"]
        for mutate in (
                lambda d:d["metadata"].update(duration=.7),
                lambda d:d["mouthCues"][0].update(value="Z"),
                lambda d:d["mouthCues"][0].update(end=.18),
                lambda d:d["mouthCues"][1].update(start=.15),
                lambda d:d["mouthCues"][-1].update(end=.7),
                lambda d:d["mouthCues"][-1].update(end=.4),
                lambda d:d["mouthCues"].clear()):
            d=self.valid();mutate(d);variants.append(json.dumps(d))
        for raw in variants:
            with self.subTest(raw=raw):
                failure=self.cli(self.fake(raw))
                self.assertEqual(failure.returncode,2,failure.stderr)
                self.assertFalse((self.root/"cues.json").exists())
                self.assertFalse(list(self.root.glob(".anime-lipsync-*")))

    def test_timeout_process_failure_input_and_symlink(self):
        result=self.cli(self.fake("{}",tail="time.sleep(5)"),timeout=1)
        self.assertEqual(result.returncode,2)
        self.assertIn("timed out",result.stderr)
        result=self.cli(self.fake("{}",tail="sys.exit(7)"))
        self.assertIn("exit 7",result.stderr)
        self.assertFalse((self.root/"cues.json").exists())
        self.dialog.write_bytes(b"\xff\xff")
        self.assertIn("UTF-8",self.cli(self.fake("{}")).stderr)
        self.dialog.write_text("Diagnostic fixture only. Not transcribed speech.")
        playlist=self.root/"source.m3u"
        playlist.write_text("https://example.invalid/voice.wav")
        self.assertIn("not playlists",self.cli(self.fake("{}"),audio=playlist).stderr)
        bogus=self.root/"bogus.wav";bogus.write_bytes(b"not audio")
        self.assertIn("audio normalization failed",self.cli(self.fake("{}"),audio=bogus).stderr)
        target=self.root/"missing.json"
        (self.root/"cues.json").symlink_to(target)
        self.assertIn("symlinks refused",self.cli(self.fake("{}")).stderr)
        self.assertFalse(target.exists())
        self.assertFalse(list(self.root.glob(".anime-lipsync-*")))

    def test_sample_budget_dialog_budget_and_publication_race(self):
        too_long=self.root/"long.wav"
        with wave.open(str(too_long),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
            for _ in range(301): w.writeframes(b"\x00\x00"*8000)
        result=self.cli(self.fake("{}"),audio=too_long)
        self.assertIn("at most 300 seconds",result.stderr)
        self.dialog.write_text("x"*65537)
        self.assertIn("at most 64 KiB",self.cli(self.fake("{}")).stderr)
        self.dialog.write_text("Diagnostic fixture only. Not transcribed speech.")
        output=self.root/"cues.json"
        fake=self.fake(json.dumps(self.valid()),tail=f"pathlib.Path({str(output)!r}).write_text('concurrent writer')")
        self.assertNotEqual(self.cli(fake).returncode,0)
        self.assertEqual(output.read_text(),"concurrent writer")
        self.assertFalse(list(self.root.glob(".anime-lipsync-*")))
