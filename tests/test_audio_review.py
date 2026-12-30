from array import array
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from anime_engine import audio_review as review
from anime_engine.audio_mixer import RATE,sample_at,write_mix
from anime_engine.core import SHAPES
from anime_engine.preview import render_preview,verify_preview
from anime_engine.studio import _revision
from anime_engine.timeline import Project


class AudioReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.fps=29
        Image.new("RGBA",(16,16),"#39b7a2").save(self.root/"neutral.png")
        Image.new("RGBA",(16,16),"#d8ac63").save(self.root/"open.png")
        (self.root/"cues.json").write_text(json.dumps({"mouthCues":[
            {"start":0,"end":6/self.fps,"value":"A"},
            {"start":6/self.fps,"end":10/self.fps,"value":"D"},
            {"start":10/self.fps,"end":1,"value":"X"}]}))
        canvas={"width":32,"height":64,"fps":self.fps,"duration":1}
        (self.root/"a.json").write_text(json.dumps({"version":1,"canvas":canvas,
          "layers":[{"id":"mouth-art","mouths":{s:"neutral.png" for s in SHAPES},"cues":"cues.json"}]}))
        (self.root/"b.json").write_text(json.dumps({"version":1,"canvas":canvas,
          "layers":[{"id":"mouth-art","cels":[{"t":0,"asset":"neutral.png"},{"t":5/self.fps,"asset":"open.png"}]}]}))
        self.write_pcm("left.wav",48000,1,18000,11)
        self.write_pcm("stereo.wav",48000,2,18000,27)
        self.write_pcm("master.wav",8000,1,1900,17) # padded near project end
        self.spec={"version":1,"canvas":{"width":32,"height":64,"fps":self.fps},
                   "shots":[{"id":"a","scene":"a.json","start":2,"end":9},
                            {"id":"b","scene":"b.json","start":3,"end":10,"dissolve":2}],
                   "audio_clips":[
                       {"id":"first","file":"left.wav","start":1,"end":8,"timeline_start":0,
                        "gain":.5,"fade_in":1,"fade_out":1},
                       {"id":"second","file":"stereo.wav","start":2,"end":9,"timeline_start":5,
                        "gain":.5,"fade_in":1,"fade_out":1}]}
        self.project=self.write_json("project.json",self.spec)

    def write_pcm(self,name,rate,channels,count,seed):
        values=array("h",[((n*seed+c*431)%4001)-2000 if n%11 else 0
                          for n in range(count) for c in range(channels)])
        if sys.byteorder=="big":values.byteswap()
        with wave.open(str(self.root/name),"wb") as stream:
            stream.setparams((channels,2,rate,0,"NONE","not compressed"));stream.writeframes(values.tobytes())

    def write_json(self,name,data):
        p=self.root/name;p.write_text(json.dumps(data));return p

    def pcm(self,path):
        with wave.open(str(path),"rb") as stream:
            return stream.getnchannels(),stream.getframerate(),stream.readframes(stream.getnframes())

    def test_exact_clip_mix_non_integer_frame_clock_and_context(self):
        _,revision,_=_revision(self.project)
        self.write_json("phrases.json",{"version":1,"project_revision":revision,"phrases":[
            {"id":"instant","start_sample":sample_at(5,self.fps),"end_sample":sample_at(5,self.fps)+1},
            {"id":"across-cut","start_sample":sample_at(5,self.fps)+2,"end_sample":sample_at(8,self.fps)}]})
        target=self.root/"review"
        result=review.export(self.project,target,start=5,end=8,
                             mouth_layers=[["a","mouth-art"],["b","mouth-art"]],phrases="phrases.json")
        data=json.loads((target/"review.json").read_text())
        self.assertEqual(result["revision"],revision)
        self.assertEqual(data["pcm_samples"],4965)
        self.assertEqual(data["preview_relative_samples"],4966)
        self.assertEqual(data["preview_tail_adjustment_samples"],1)
        self.assertNotEqual(data["pcm_samples"],sample_at(3,self.fps))
        reference=self.root/"reference.wav"
        write_mix(Project(self.project),reference,start_sample=sample_at(5,self.fps),end_sample=sample_at(8,self.fps))
        self.assertEqual((target/"audio.wav").read_bytes(),reference.read_bytes())
        self.assertEqual(data["audio_sha256"],hashlib.sha256(reference.read_bytes()).hexdigest())
        self.assertEqual(len(data["audio_sources"]),2)
        self.assertEqual(data["phrase_annotations"]["sha256"],hashlib.sha256((self.root/"phrases.json").read_bytes()).hexdigest())
        row=data["frames"][0]
        self.assertEqual([(s["shot"],s["source_frame"],s["weight"]) for s in row["sources"]],
                         [("a",7,[2,3]),("b",3,[1,3])])
        self.assertEqual(row["sources"][0]["mouths"][0]["shape"],"D")
        self.assertEqual(row["sources"][1]["mouths"][0]["asset"],"neutral.png")
        self.assertNotIn("shape",row["sources"][1]["mouths"][0])
        self.assertEqual(data["frames"][1]["sources"][1]["weight"],[2,3])
        self.assertEqual(data["frames"][2]["sources"][0]["mouths"][0]["asset"],"open.png")
        channels,rate,raw=self.pcm(reference)
        self.assertEqual((channels,rate),(2,RATE))
        arr=array("h");arr.frombytes(raw)
        if sys.byteorder=="big":arr.byteswap()
        offset=0
        for row in data["frames"]:
            count=row["end_sample"]-row["start_sample"]
            for c in range(2):
                v=arr[offset*2+c:(offset+count)*2:2]
                expected={"min":min(v),"max":max(v),"rms_floor":math.isqrt(sum(n*n for n in v)//count),
                          "nonzero_samples":sum(n!=0 for n in v)}
                self.assertEqual(row["channels"][c],expected)
            offset+=count
        with Image.open(target/"waveform.png") as im:
            self.assertLess(im.width*im.height,2_000_000)
            self.assertEqual(im.format,"PNG")
        with self.assertRaisesRegex(ValueError,"output exists"):
            review.export(self.project,target,start=5,end=8)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"local FFmpeg required")
    def test_master_pcm_window_and_real_preview_sample_clock(self):
        spec=dict(self.spec);spec.pop("audio_clips");spec["audio"]="master.wav"
        project=self.write_json("master-project.json",spec)
        target=self.root/"master-review"
        review.export(project,target,start=5,end=8)
        data=json.loads((target/"review.json").read_text())
        self.assertEqual(data["channels"],1)
        self.assertEqual(data["mouth_tracks"],[{"id":"a:mouth-art","shot":"a","layer":"mouth-art","kind":"authored_mouth_cues"}])
        # Independent full master normalization then PCM seek/slice.
        total=sample_at(Project(project).frames,self.fps)
        full=self.root/"normalized.wav"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-f","wav","-i",str(self.root/"master.wav"),
                        "-af",f"aresample=48000,asetpts=N/SR/TB,apad=whole_len={total},atrim=end_sample={total}",
                        "-c:a","pcm_s16le","-f","wav",str(full)],check=True,timeout=20)
        with wave.open(str(full),"rb") as stream:
            stream.setpos(data["start_sample"]);expected=stream.readframes(data["pcm_samples"])
        self.assertEqual(self.pcm(target/"audio.wav")[2],expected)
        video=self.root/"preview.mp4"
        render_preview(project,video,start=5,end=8,divisor=1)
        checked=verify_preview(project,video,start=5,end=8,divisor=1)
        self.assertEqual(checked["decoded_frames"],3)
        self.assertEqual(checked["source_audio_window"]["start_sample"],data["start_sample"])
        self.assertEqual(checked["source_audio_window"]["end_sample"],data["end_sample"])
        # Existing preview resizes its final tail to the relative encoded
        # duration; the review represents the exact absolute sample window.
        self.assertEqual(checked["audio_timeline_samples"],4966)
        self.assertEqual(data["pcm_samples"],4965)
        self.assertEqual(data["preview_relative_samples"],checked["audio_timeline_samples"])
        self.assertEqual(data["preview_tail_adjustment_samples"],1)

    @unittest.skipUnless(shutil.which("ffmpeg"),"local FFmpeg required")
    def test_verified_master_dialogue_grid_reuse(self):
        spec=dict(self.spec);spec.pop("audio_clips");spec["audio"]="left.wav"
        master=self.write_json("master-grid-project.json",spec)
        digest=hashlib.sha256((self.root/"left.wav").read_bytes()).hexdigest()
        grid={"sample_rate":48000,"samples":18000,"audio_sha256":digest,
              "phrases":[{"id":"artist-label","start_sample":8000,"end_sample":13000}]}
        self.write_json("dialogue-grid.json",grid)
        target=self.root/"grid-review"
        review.export(master,target,start=5,end=8,phrases="dialogue-grid.json")
        report=json.loads((target/"review.json").read_text())
        self.assertEqual(report["phrase_annotations"]["binding"],"master_audio_sha256")
        self.assertEqual(report["phrases"],grid["phrases"])
        with self.assertRaisesRegex(ValueError,"unchanged 48 kHz project master"):
            review.export(self.project,self.root/"clip-grid",start=5,end=8,phrases="dialogue-grid.json")
        grid["audio_sha256"]="0"*64
        self.write_json("dialogue-grid.json",grid)
        with self.assertRaisesRegex(ValueError,"hash changed"):
            review.export(master,self.root/"bad-grid",start=5,end=8,phrases="dialogue-grid.json")
        self.assertFalse((self.root/"clip-grid").exists())
        self.assertFalse((self.root/"bad-grid").exists())

    def test_range_annotation_alias_and_concurrent_annotation_change(self):
        data=json.loads((self.root/"a.json").read_text())
        data["canvas"]["duration"]=20
        self.write_json("long.json",data)
        long=self.write_json("long-project.json",{
            "version":1,"canvas":{"width":32,"height":64,"fps":self.fps},
            "shots":[{"id":"long","scene":"long.json","start":0,"end":580}],
            "audio":"left.wav"})
        with self.assertRaisesRegex(ValueError,"exceeds 300"):
            review.export(long,self.root/"oversize",start=0,end=301)
        _,revision,_=_revision(self.project)
        annotations={"version":1,"project_revision":revision,
                     "phrases":[{"id":"first","start_sample":0,"end_sample":2}]}
        self.write_json("phrases.json",annotations)
        (self.root/"alias.json").symlink_to("phrases.json")
        with self.assertRaisesRegex(ValueError,"canonical"):
            review.export(self.project,self.root/"aliased",start=0,end=2,phrases="alias.json")
        original=review._waveform
        def changed(report,path):
            original(report,path)
            self.write_json("phrases.json",{"version":1,"project_revision":revision,"phrases":[]})
        with patch.object(review,"_waveform",side_effect=changed):
            with self.assertRaisesRegex(ValueError,"annotations changed"):
                review.export(self.project,self.root/"annotation-changed",start=0,end=2,phrases="phrases.json")
        for name in ("oversize","aliased","annotation-changed"):
            self.assertFalse((self.root/name).exists())

    def test_reject_unsafe_paths_bad_revision_and_source_change(self):
        _,revision,_=_revision(self.project)
        self.write_json("bad.json",{"version":1,"project_revision":"0"*64,"phrases":[]})
        with self.assertRaisesRegex(ValueError,"revision"):
            review.export(self.project,self.root/"bad-revision",start=0,end=2,phrases="bad.json")
        self.write_json("phrases.json",{"version":1,"project_revision":revision,"phrases":[]})
        with self.assertRaises(ValueError):
            review.export(self.project,self.root/"unsafe",start=0,end=2,phrases="../phrases.json")
        with self.assertRaisesRegex(ValueError,"unknown selected"):
            review.export(self.project,self.root/"unknown",start=0,end=2,mouth_layers=[["a","not-present"]])
        spec=dict(self.spec);spec.pop("audio_clips")
        silent=self.write_json("silent.json",spec)
        with self.assertRaisesRegex(ValueError,"no registered"):
            review.export(silent,self.root/"silent-review",start=0,end=2)
        original=review.write_mix
        def changed(*args,**kwargs):
            result=original(*args,**kwargs)
            self.write_pcm("left.wav",48000,1,18000,31)
            return result
        with patch.object(review,"write_mix",side_effect=changed):
            with self.assertRaisesRegex(ValueError,"changed"):
                review.export(self.project,self.root/"changed",start=0,end=2)
        for name in ("changed","unsafe","bad-revision","unknown","silent-review"):
            self.assertFalse((self.root/name).exists())
        self.assertFalse(list(self.root.glob(".audio-review-*")))


if __name__=="__main__":
    unittest.main()
