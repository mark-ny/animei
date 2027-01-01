"""Exact native checkpoint assembly and single-pass full-project delivery."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image, ImageDraw

from anime_engine import frame_delivery as delivery, frame_job
from anime_engine.rendering import render_project, verify_project_mp4
from anime_engine.timeline import Project


@unittest.skipUnless(os.name=="posix", "local POSIX frame-job locks and atomic rename required")
class FrameDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root/"project.json"
        art = Image.new("RGBA", (32, 32))
        ImageDraw.Draw(art).ellipse((4, 1, 28, 30), fill=(116, 204, 229, 170))
        art.save(self.root/"art.png")
        for name, color, x in (("left", "#284055", 10), ("right", "#00000000", 28)):
            (self.root/(name+".json")).write_text(json.dumps({
                "version": 1, "canvas": {"width":64, "height":96, "fps":29,
                                         "duration":7/29, "background":color},
                "layers":[{"id":"drawing","asset":"art.png",
                           "transform":{"x":x,"y":32},
                           "keyframes":[{"t":6/29,"x":x+3,"y":22}]}]}))
        signal = bytearray(48000)
        for at in (12,300,8137,11559,17811):
            signal[at*2:at*2+2]=(8192).to_bytes(2, "little", signed=True)
        with wave.open(str(self.root/"click.wav"),"wb") as wav:
            wav.setparams((1,2,48000,0,"NONE",""));wav.writeframes(signal)
        self.manifest = {"version":1,"canvas":{"width":64,"height":96,"fps":29},
                         "shots":[{"id":"left","scene":"left.json"},
                                  {"id":"right","scene":"right.json","dissolve":3,
                                   "dissolve_alpha":"premultiplied"}],
                         "audio":"click.wav"}
        self.write_manifest()
        self.jobs = [self.root/name for name in ("a","b","c")]

    def write_manifest(self):
        self.source.write_text(json.dumps(self.manifest))

    def prepare(self, ranges=((0,5),(5,11)), *, max_new=300, divisor=1,max_mib=2):
        for path,(a,b) in zip(self.jobs,ranges):
            frame_job.start(self.source,path,start_frame=a,end_frame=b,divisor=divisor,
                            max_new=max_new,max_mib=max_mib)
        return self.jobs[:len(ranges)]

    def test_plan_uses_absolute_frames_and_budget(self):
        plan=delivery.plan(self.source,frames_per_job=5)
        self.assertEqual(plan["ranges"],[[0,5],[5,10],[10,11]])
        self.assertEqual(plan["suggested_max_mib_per_job"],1024)
        self.assertFalse(plan["single_job"])
        self.assertEqual(delivery.plan(self.source)["ranges"],[[0,11]])
        self.assertTrue(delivery.plan(self.source)["single_job"])
        with self.assertRaisesRegex(ValueError,"more than six"):
            delivery.plan(self.source,frames_per_job=1)
        with patch.object(delivery,"MAX_NATIVE_PIXELS",64*96*11-1):
            with self.assertRaisesRegex(ValueError,"two billion"):delivery.plan(self.source)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_exact_full_master_audio_no_recomposition(self):
        roots=self.prepare()
        initial=[(p/"frame_000000/record.json").read_bytes() for p in roots]
        report=delivery.verify(self.source,roots,recompute=True)
        self.assertEqual(report["verified_frames"],11)
        self.assertEqual(report["recomputed_frames"],11)
        self.assertEqual([j["range"] for j in report["jobs"]],[[0,5],[5,11]])
        # The seam cuts through an actual premultiplied dissolve (frames4–6).
        first=json.loads((roots[1]/"frame_000000/record.json").read_text())
        self.assertEqual(first["timeline_frame"],5)
        self.assertEqual([s["weight"] for s in first["sources"]],[[1,2],[1,2]])
        baseline=self.root/"baseline.mp4";render_project(self.source,baseline)
        output=self.root/"combined.mp4"
        with patch.object(Project,"frame",side_effect=AssertionError("must not recompose cached video")):
            result=delivery.export(self.source,roots,output)
        self.assertEqual(result["prepared_frames_used"],11)
        self.assertEqual(result["audio_timeline_samples"],18207)
        self.assertEqual(output.read_bytes(),baseline.read_bytes())
        self.assertEqual(result["output_sha256"],hashlib.sha256(output.read_bytes()).hexdigest())
        self.assertEqual(verify_project_mp4(self.source,output)["decoded_frames"],11)
        self.assertEqual([p.joinpath("frame_000000/record.json").read_bytes() for p in roots],initial)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_exact_full_clip_mixer_fractional_clock(self):
        del self.manifest["audio"]
        self.manifest["audio_clips"]=[
            {"id":"cue","file":"click.wav","timeline_start":2,"start":0,"end":8,
             "gain":0.8,"fade_in":1,"fade_out":2}]
        self.write_manifest()
        roots=self.prepare(((0,5),(5,8),(8,11)))
        baseline=self.root/"baseline.mp4";render_project(self.source,baseline)
        output=self.root/"combined.mp4";result=delivery.export(self.source,roots,output)
        self.assertEqual(result["audio_timeline_samples"],18207)
        self.assertEqual(output.read_bytes(),baseline.read_bytes())
        self.assertEqual(result["audio_clips"][0]["id"],"cue")

    def test_order_incomplete_mixed_resolution_and_stale_refused(self):
        roots=self.prepare(max_new=1)
        with self.assertRaisesRegex(ValueError,"incomplete"):delivery.verify(self.source,roots)
        with self.assertRaisesRegex(ValueError,"contiguous"):delivery.verify(self.source,list(reversed(roots)))
        with self.assertRaisesRegex(ValueError,"duplicate"):delivery.verify(self.source,[roots[0],roots[0]])
        for path in roots:frame_job.resume(self.source,path)
        base=self.source.read_bytes();self.source.write_bytes(base+b"\n")
        with self.assertRaisesRegex(ValueError,"stale"):delivery.verify(self.source,roots)
        self.source.write_bytes(base)
        with patch.dict(os.environ,{"ANIMEI_OPAQUE_AFFINE_RGB":"1" if os.environ.get("ANIMEI_OPAQUE_AFFINE_RGB","0")=="0" else "0"}):
            with self.assertRaisesRegex(ValueError,"stale"):delivery.verify(self.source,roots)
        shutil.rmtree(roots[1])
        frame_job.start(self.source,roots[1],start_frame=5,end_frame=11,divisor=2,max_mib=2)
        with self.assertRaisesRegex(ValueError,"native-size"):delivery.verify(self.source,roots)

    def test_seam_gap_overlap_partial_total_and_declared_budget_refused(self):
        roots=self.prepare(((0,5),(6,11)))
        with self.assertRaisesRegex(ValueError,"contiguous"):delivery.verify(self.source,roots)
        shutil.rmtree(roots[1]);frame_job.start(self.source,roots[1],start_frame=4,end_frame=11,divisor=1,max_mib=2)
        with self.assertRaisesRegex(ValueError,"contiguous"):delivery.verify(self.source,roots)
        shutil.rmtree(roots[1]);frame_job.start(self.source,roots[1],start_frame=5,end_frame=10,divisor=1,max_mib=2)
        with self.assertRaisesRegex(ValueError,"entire project"):delivery.verify(self.source,roots)
        with patch.object(delivery,"MAX_DECLARED_BYTES",3*1024**2):
            with self.assertRaisesRegex(ValueError,"declared job budgets"):delivery.verify(self.source,roots)

    def test_lock_conflict_symlink_wrong_target_and_cache_corruption(self):
        roots=self.prepare()
        with frame_job._lock(roots[1]):
            with self.assertRaisesRegex(ValueError,"already in use"):delivery.verify(self.source,roots)
        alias=self.root/"alias";alias.symlink_to(roots[0],target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"canonical"):delivery.verify(self.source,[alias,roots[1]])
        outside=self.root/"outside";outside.write_bytes(b"keep")
        output=self.root/"out.mp4";output.symlink_to(outside)
        with self.assertRaisesRegex(ValueError,"fresh MP4"):delivery.export(self.source,roots,output)
        self.assertEqual(outside.read_bytes(),b"keep")
        with self.assertRaisesRegex(ValueError,"outside all"):delivery.export(self.source,roots,roots[1]/"bad.mp4")
        p=roots[1]/"frame_000000/pixels.png"
        old=p.read_bytes();p.write_bytes(old[:-1]+bytes([old[-1]^1]))
        output.unlink()
        with self.assertRaises((ValueError,OSError,EOFError)):
            delivery.export(self.source,roots,output)
        self.assertFalse(output.exists())
        p.write_bytes(old)
        self.assertTrue(delivery.verify(self.source,roots)["valid"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_preflight_claims_in_later_job_must_be_decoded_before_publish(self):
        roots=self.prepare()
        output=self.root/"out.mp4"
        row=roots[1]/"frame_000000/record.json";original=row.read_bytes()
        doc=json.loads(original);doc["png"]["rgba_sha256"]="0"*64
        doc["sha256"]=frame_job._digest({k:v for k,v in doc.items() if k!="sha256"})
        row.write_bytes(frame_job._canonical(doc))
        with self.assertRaisesRegex(ValueError,"pixels changed"):
            delivery.export(self.source,roots,output)
        self.assertFalse(output.exists());row.write_bytes(original)
        def short_encode(view,movie,**kw):
            for i in range(5):view.frame(i)
            movie.write_bytes(b"private output")
            return {}
        with patch.object(delivery,"render",short_encode):
            with self.assertRaisesRegex(ValueError,"did not decode every"):
                delivery.export(self.source,roots,output)
        self.assertFalse(output.exists())
        def wrong_order(view,movie,**kw):view.frame(5)
        with patch.object(delivery,"render",wrong_order):
            with self.assertRaisesRegex(ValueError,"exactly once in order"):
                delivery.export(self.source,roots,output)
        self.assertFalse(output.exists())
        self.assertEqual(delivery.export(self.source,roots,output)["decoded_frames"],11)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_recheck_rejects_mid_export_mutation_and_never_publishes(self):
        roots=self.prepare()
        row=roots[1]/"frame_000000/record.json"
        original=row.read_bytes()
        actual=delivery.render
        def mutate(*a,**kw):
            value=actual(*a,**kw)
            row.write_bytes(original+b" ")
            return value
        # _scan includes exact byte counts even if JSON parses identically.
        with patch.object(delivery,"render",mutate):
            with self.assertRaisesRegex(ValueError,"changed during delivery"):
                delivery.export(self.source,roots,self.root/"out.mp4")
        self.assertFalse((self.root/"out.mp4").exists())
        row.write_bytes(original)
        self.assertTrue(delivery.verify(self.source,roots)["valid"])


if __name__=="__main__":
    unittest.main()
