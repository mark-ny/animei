"""Local multi-clip mixer with real decoded AAC, two-shot dissolve and bundle."""
from array import array
from fractions import Fraction
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

from anime_engine.audio_mixer import RATE, sample_at, write_mix
from anime_engine.rendering import render_project, verify_project_mp4
from anime_engine.timeline import Project
from anime_engine.project_history import snapshot, inspect, restore, compare
from anime_engine.project_bundle import pack, restore as restore_bundle


def pcm_file(path, channels, values, rate=RATE):
    values = array("h", values)
    if sys.byteorder == "big":
        values.byteswap()
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(values.tobytes())


def wav_pcm(path):
    with wave.open(str(path), "rb") as wav:
        values = array("h")
        values.frombytes(wav.readframes(wav.getnframes()))
        if sys.byteorder == "big":
            values.byteswap()
        return wav.getnframes(), values


def energy(samples, start, end, channel):
    lo, hi = round(start * RATE) * 2, round(end * RATE) * 2
    data = samples[lo + channel:hi:2]
    return (sum(s*s for s in data) / len(data)) ** .5


class MixFixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = self.root / "project.json"
        self.a = self.root / "a.wav"
        self.b = self.root / "b.wav"
        pcm_file(self.a, 1, [10000] * RATE * 2)
        pcm_file(self.b, 2, [0, 20000] * RATE * 2)
        self.doc = {"version": 1, "canvas": {"width": 64, "height": 64, "fps": 12},
                    "shots": [{"id": "a", "scene": "a.json", "start": 1, "end": 13},
                              {"id": "b", "scene": "b.json", "start": 2, "end": 12, "dissolve": 4}],
                    "audio_clips": [
                        {"id": "voice", "file": "a.wav", "start": 2, "end": 14,
                         "timeline_start": 1, "gain": .5, "fade_in": 2, "fade_out": 3},
                        {"id": "effect", "file": "b.wav", "start": 1, "end": 12,
                         "timeline_start": 7, "gain": .5, "fade_in": 2, "fade_out": 1}]}
        self.write()

    def write(self):
        self.manifest.write_text(json.dumps(self.doc))
        fps = self.doc["canvas"]["fps"]
        for n, color in (("a", "#294876"), ("b", "#994322")):
            (self.root / f"{n}.json").write_text(json.dumps({
                "version":1, "canvas":{"width":64,"height":64,"fps":fps,
                                        "duration":24/fps,"background":color},
                "layers":[{"id":"empty"}]}))


class AudioMixTests(MixFixture):
    def test_exact_pcm_overlap_fades_channel_layout(self):
        p = Project(self.manifest)
        self.assertEqual(p.frames, 18)
        self.assertEqual(len(p.audio_clips), 2)
        mix = self.root / "mix.wav"
        write_mix(p, mix)
        count, values = wav_pcm(mix)
        self.assertEqual(count, 72000)
        # All samples checked against an independent envelope equation,
        # with exact sample positions and distinct mono/stereo inputs.
        for i in range(count):
            a = b = 0.
            if 4000 <= i < 52000:
                a = 5000 * min(1., (i - 4000)/7999, (51999-i)/11999)
            if 28000 <= i < 72000:
                b = 10000 * min(1., (i-28000)/7999, (71999-i)/3999)
            self.assertLessEqual(abs(values[i*2] - round(a)), 1)
            self.assertLessEqual(abs(values[i*2+1] - round(a+b)), 1)
        self.assertEqual(values[:8000],array("h",[0]*8000))
        self.assertEqual(tuple(values[-2:]),(0,0))
        old = mix.read_bytes()
        with self.assertRaises(ValueError):
            write_mix(p,mix)
        self.assertEqual(mix.read_bytes(),old)

    def test_fractional_clock_trim_and_single_sample_pad(self):
        self.doc["canvas"]["fps"] = 29
        self.doc["audio_clips"] = [
            {"id":"short", "file":"a.wav","start":1,"end":2,"timeline_start":2,"gain":1}]
        pcm_file(self.a,1,[1111]*1655+[10000]*1655+[2222]*1000)
        self.write()
        p = Project(self.manifest)
        clip = p.audio_clips[0]
        self.assertEqual(clip.source_start_sample,1655)
        self.assertEqual(clip.source_end_sample,3310)
        self.assertEqual(clip.timeline_end_sample-clip.timeline_start_sample,1656)
        path = self.root / "rounding.wav"
        write_mix(p,path)
        n, v = wav_pcm(path)
        self.assertEqual(n,sample_at(p.frames,29))
        self.assertEqual(v[3310*2],10000)
        self.assertEqual(v[(3310+1654)*2],10000)
        self.assertEqual(v[(3310+1655)*2],0)
        self.assertEqual(v[(3310-1)*2],0)

    def test_invalid_inputs_and_trim_never_discard_audio(self):
        data = json.loads(json.dumps(self.doc))
        for bad in (None,[], "bad", [data["audio_clips"][0]]*9):
            self.doc["audio_clips"] = bad
            self.write()
            with self.assertRaises(ValueError):
                Project(self.manifest)
        for key, val in (("gain",.7),("gain",True),("start",100),("end",100),
                         ("timeline_start",10),("fade_in",13),("file","https://bad/a.wav"),
                         ("file","../a.wav"),("file",str(self.a)),("id","voice")):
            self.doc = json.loads(json.dumps(data))
            self.doc["audio_clips"][1][key]=val
            self.write()
            with self.subTest(key=key,val=val), self.assertRaises(ValueError):
                Project(self.manifest)
        self.doc = data
        self.doc["audio"] = "a.wav"
        self.write()
        with self.assertRaisesRegex(ValueError,"mutually exclusive"):
            Project(self.manifest)
        del self.doc["audio"]
        self.write()
        p=Project(self.manifest)
        target=self.root/"shorter.json"
        with self.assertRaisesRegex(ValueError,"clip exceeds project length"):
            p.write_edited(target,trim=("b",2,11))
        self.assertFalse(target.exists())
        self.b.write_bytes(self.b.read_bytes()[:-10])
        with self.assertRaisesRegex(ValueError,"changed"):
            _ = p.audio
        with self.assertRaisesRegex(ValueError,"truncated"):
            Project(self.manifest)
        pcm_file(self.b,1,[10]*32000,rate=32000)
        with self.assertRaisesRegex(ValueError,"48 kHz"):
            Project(self.manifest)
        pcm_file(self.b,1,[10]*8000)
        with self.assertRaisesRegex(ValueError,"source trim exceeds"):
            Project(self.manifest)
        fake=self.root/"fake.wav"
        fake.write_text("#EXTM3U\nhttps://example.invalid/audio\n")
        self.doc["audio_clips"][1]["file"]="fake.wav"
        self.write()
        with self.assertRaisesRegex(ValueError,"valid uncompressed PCM"):
            Project(self.manifest)
        alias=self.root/"alias.wav"
        alias.symlink_to(self.a)
        self.doc["audio_clips"][1]["file"]="alias.wav"
        self.write()
        with self.assertRaisesRegex(ValueError,"canonical"):
            Project(self.manifest)

    def test_checkpoint_and_bundle_preserve_sources_and_mix(self):
        original = Project(self.manifest)
        checkpoint = self.root / "checkpoint.json"
        snapshot(self.manifest,checkpoint)
        self.assertIn("a.wav",inspect(checkpoint)["dependencies"])
        self.assertIn("b.wav",inspect(checkpoint)["dependencies"])
        restored=self.root/"restored.json"
        restore(checkpoint,restored)
        self.assertEqual(Project(restored).manifest(),original.manifest())
        changed=self.root/"changed.json"
        self.doc["audio_clips"][0]["gain"]=.25
        self.write()
        snapshot(self.manifest,changed)
        self.assertIn("audio_clips",compare(checkpoint,changed)["changed_project_fields"])
        archive = self.root/"portable.zip"
        pack(restored,archive)
        relocated = restore_bundle(archive,self.root/"elsewhere")
        imported = Project(relocated["project"])
        self.assertEqual(imported.manifest(),original.manifest())
        one=self.root/"mix-original.wav"; two=self.root/"mix-restored.wav"
        write_mix(original,one); write_mix(imported,two)
        self.assertEqual(one.read_bytes(),two.read_bytes())


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg absent")
class MixExportTest(MixFixture):
    def test_actual_overlap_fades_and_sync_across_dissolve(self):
        # Original non-musical broadband noise. Right-only secondary track
        # disambiguates audible overlap from merely playing the first clip.
        rng=random.Random(4)
        pcm_file(self.a,1,[rng.randrange(-24000,24000) for _ in range(RATE*2)])
        pcm_file(self.b,2,[v for _ in range(RATE*2) for v in (0,rng.randrange(-24000,24000))])
        p=Project(self.manifest)
        output=self.root/"proof.mp4"
        report=render_project(self.manifest,output,1)
        self.assertEqual(report["decoded_frames"],18)
        self.assertEqual(report["audio_timeline_samples"],72000)
        self.assertEqual(report["dissolves"][0]["timeline_start"],8)
        self.assertEqual(len(report["audio_clips"]),2)
        raw=subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(output),
                            "-map","0:a:0","-ac","2","-f","s16le","-"],
                           capture_output=True,check=True,timeout=30).stdout
        decoded=array("h")
        decoded.frombytes(raw)
        if sys.byteorder=="big": decoded.byteswap()
        self.assertEqual(len(decoded)//2,report["decoded_audio_samples"])
        reference=self.root/"mix.wav"
        write_mix(p,reference)
        _, expected=wav_pcm(reference)
        for lo,hi in ((.11,.14),(.30,.45),(.65,.70),(.80,.90),(.96,1.03),(1.2,1.3),(1.43,1.47)):
            for ch in (0,1):
                before=energy(expected,lo,hi,ch)
                after=energy(decoded,lo,hi,ch)
                self.assertLess(abs(after-before),max(400,before*.3))
        self.assertLess(energy(decoded,0,.06,0),100)
        self.assertGreater(energy(decoded,.8,.9,1),energy(decoded,.8,.9,0)*1.25)
        self.assertGreater(energy(decoded,.3,.4,0),energy(decoded,.11,.14,0)*3)
        self.assertLess(energy(decoded,1.46,1.48,1),energy(decoded,1.2,1.3,1)*.5)
        self.assertEqual(verify_project_mp4(self.manifest,output)["decoded_audio_samples"],len(decoded)//2)


if __name__ == "__main__":
    unittest.main()
