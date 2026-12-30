"""Range previews retain original scene/clip clocks and exact decode lengths."""
from array import array
import json
import shutil
import subprocess
from pathlib import Path
import sys
import unittest

from PIL import Image

from anime_engine.audio_mixer import write_mix, sample_at
from anime_engine.preview import PreviewRange, render_preview, verify_preview
from anime_engine.rendering import audio_samples
from anime_engine.timeline import Project
from test_project_audio_mix import MixFixture, pcm_file, wav_pcm, energy
from test_audio_timing import calibration


def decoded_audio(path, channels=2):
    data = subprocess.run(["ffmpeg","-v","error","-xerror","-nostdin","-i",str(path),
                           "-map","0:a:0","-ac",str(channels),"-f","s16le","-"],
                          capture_output=True,check=True,timeout=30).stdout
    samples = array("h")
    samples.frombytes(data)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


class PreviewRangeTests(MixFixture):
    def test_frames_and_original_transition_weights(self):
        p = Project(self.manifest)
        preview = PreviewRange(p, 9, 15, 2)
        self.assertEqual(preview.size,(32,32))
        self.assertEqual(preview.frames,6)
        self.assertEqual(preview.report()["dissolves"][0]["preview_start"],0)
        self.assertEqual(preview.report()["dissolves"][0]["preview_end"],3)
        self.assertEqual(preview.report()["dissolves"][0]["frames"],4)
        for i in range(preview.frames):
            expected = p.frame(i+9).resize((32,32),Image.Resampling.LANCZOS)
            self.assertEqual(preview.frame(i).tobytes(),expected.tobytes())
        self.assertEqual(PreviewRange(p,9,15,1).frame(0).tobytes(),p.frame(9).tobytes())
        for start,end,divisor in ((-1,3,2),(0,0,2),(2,19,2),(3,2,2),(0,2,3),(True,2,2)):
            with self.subTest(start=start,end=end,divisor=divisor), self.assertRaises(ValueError):
                PreviewRange(p,start,end,divisor)

    def test_clip_range_mix_matches_exact_absolute_sample_slice(self):
        p=Project(self.manifest)
        full=self.root/"full.wav"; partial=self.root/"partial.wav"
        write_mix(p,full)
        start,end=sample_at(7,p.fps),sample_at(13,p.fps)
        write_mix(p,partial,start_sample=start,end_sample=end)
        n, samples=wav_pcm(partial)
        self.assertEqual(n,end-start)
        self.assertEqual(samples,wav_pcm(full)[1][start*2:end*2])
        self.assertFalse(all(x==0 for x in samples[:50]))
        for a,b in ((-1,100),(0,0),(10,9),(0,72001)):
            with self.assertRaises(ValueError):
                write_mix(p,self.root/"invalid.wav",start_sample=a,end_sample=b)
            self.assertFalse((self.root/"invalid.wav").exists())

    def test_fractional_rounding_report_and_bounds(self):
        self.doc["canvas"]["fps"]=29
        self.doc["audio_clips"]=[{"id":"clip","file":"a.wav","start":0,"end":8,
                                 "timeline_start":1,"gain":.5}]
        self.write()
        p=Project(self.manifest)
        for start,end in ((2,3),(2,9),(4,9)):
            preview=PreviewRange(p,start,end,4)
            report=preview.report()["source_audio_window"]
            self.assertEqual(report["start_sample"],sample_at(start,29))
            self.assertEqual(report["end_sample"],sample_at(end,29))
            self.assertLessEqual(abs(report["end_sample"]-report["start_sample"]-audio_samples(preview)),1)
        # Enforce the preview duration bound even for otherwise valid projects.
        class Large:
            frames=600;fps=30;size=(64,64)
        with self.assertRaisesRegex(ValueError,"exceeds"):
            PreviewRange(Large(),0,301,1)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
class PreviewExportTests(MixFixture):
    def test_actual_preview_clip_fades_and_video_frames(self):
        import random
        rng=random.Random(27)
        pcm_file(self.a,1,[rng.randrange(-24000,24000) for _ in range(96000)])
        pcm_file(self.b,2,[x for _ in range(96000) for x in (0,rng.randrange(-24000,24000))])
        p=Project(self.manifest)
        path=self.root/"preview.mp4"
        result=render_preview(self.manifest,path,start=6,end=14,divisor=2,cache_mib=1)
        self.assertEqual(result["decoded_frames"],8)
        self.assertEqual(result["size"],[32,32])
        self.assertEqual(result["audio_timeline_samples"],32000)
        self.assertEqual(result["source_audio_window"],{"start_sample":24000,
                          "end_sample":56000,"output_samples":32000})
        checked=verify_preview(self.manifest,path,start=6,end=14,divisor=2)
        self.assertEqual(checked["decoded_frames"],8)
        expected=PreviewRange(p,6,14,2)
        raw=subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),
                           "-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],
                         capture_output=True,check=True,timeout=30).stdout
        stride=32*32*3
        self.assertEqual(len(raw),8*stride)
        for i in range(8):
            pixel=expected.frame(i).getpixel((16,16))[:3]
            pos=i*stride+(16*32+16)*3
            self.assertTrue(all(abs(a-b)<8 for a,b in zip(raw[pos:pos+3],pixel)))
        pcm=decoded_audio(path)
        self.assertEqual(len(pcm)//2,result["decoded_audio_samples"])
        full=self.root/"full.wav"
        write_mix(p,full)
        source=wav_pcm(full)[1][24000*2:56000*2]
        for lo,hi in ((.025,.05),(.16,.19),(.36,.41),(.58,.63)):
            for ch in (0,1):
                a=energy(source,lo,hi,ch); b=energy(pcm,lo,hi,ch)
                self.assertLess(abs(a-b),max(400,a*.3))
        self.assertGreater(energy(pcm,.025,.05,0),3000) # no reset fade at preview start
        with self.assertRaises(ValueError):
            verify_preview(self.manifest,path,start=6,end=13,divisor=2)
        old=path.read_bytes()
        with self.assertRaises(ValueError):
            render_preview(self.manifest,path,start=6,end=14,divisor=2)
        self.assertEqual(path.read_bytes(),old)

    def test_fractional_single_frame_preview_and_gap(self):
        self.doc["canvas"]["fps"] = 29
        self.doc["audio_clips"] = [
            {"id":"clip","file":"a.wav","start":1,"end":8,"timeline_start":2,"gain":.5}]
        self.write()
        path=self.root/"one-frame.mp4"
        result=render_preview(self.manifest,path,start=2,end=3,divisor=4)
        self.assertEqual(result["decoded_frames"],1)
        self.assertEqual(result["source_audio_window"]["end_sample"]-
                         result["source_audio_window"]["start_sample"],1656)
        self.assertEqual(result["audio_timeline_samples"],1655)
        self.assertTrue(1655<=result["decoded_audio_samples"]<=2678)
        self.assertEqual(verify_preview(self.manifest,path,start=2,end=3,divisor=4)["decoded_frames"],1)
        gap=self.root/"gap.mp4"
        report=render_preview(self.manifest,gap,start=0,end=1,divisor=4)
        self.assertTrue(report["audio"])
        self.assertEqual(max(abs(value) for value in decoded_audio(gap)),0)

    def test_master_slice_resample_padding_and_silent_preview(self):
        del self.doc["audio_clips"]
        self.doc["audio"]="master.wav"
        calibration(self.root/"master.wav",44100,.82,[(.1,.15),(.45,.53),(.70,.75)])
        self.write()
        path=self.root/"master-preview.mp4"
        result=render_preview(self.manifest,path,start=5,end=14,divisor=4)
        self.assertEqual(result["audio_timeline_samples"],36000)
        pcm=decoded_audio(path)
        # Absolute pulse .45-.53 moves to relative .0333-.1133, not .45-.53.
        self.assertGreater(energy(pcm,.05,.09,0),2500)
        self.assertGreater(energy(pcm,.30,.32,0),2500)
        self.assertLess(energy(pcm,.45,.70,0),100)
        self.assertEqual(verify_preview(self.manifest,path,start=5,end=14,divisor=4)["decoded_frames"],9)
        del self.doc["audio"]; self.write()
        silent=self.root/"silent-preview.mp4"
        report=render_preview(self.manifest,silent,start=7,end=10,divisor=2)
        self.assertFalse(report["audio"])
        self.assertIsNone(report["decoded_audio_samples"])


if __name__=="__main__":
    unittest.main()
