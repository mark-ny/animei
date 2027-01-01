"""Real bounded cross-job preparation, interrupted recovery and final delivery."""
import hashlib
import json
import os
import random
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import wave

from PIL import Image, ImageDraw

from anime_engine import frame_delivery, frame_job, render_batch as batch
from anime_engine.preview import PreviewRange
from anime_engine.project_history import _canonical, _digest
from anime_engine.rendering import render_project, verify_project_mp4
from anime_engine.timeline import Project


@unittest.skipUnless(sys.platform.startswith("linux"),"local Linux exclusive rename and locks required")
class RenderBatchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.project=self.root/"project.json";self.directory=self.root/"batch"
        image=Image.new("RGBA",(32,32));ImageDraw.Draw(image).ellipse((2,4,30,26),fill=(71,201,224,172));image.save(self.root/"art.png")
        for name,color,x in (("left","#121b32",3),("right","#00000000",21)):
            (self.root/(name+".json")).write_text(json.dumps({"version":1,"canvas":{
                "width":64,"height":96,"fps":29,"duration":7/29,"background":color},
                "layers":[{"id":"art","asset":"art.png","transform":{"x":x,"y":13},
                           "keyframes":[{"t":6/29,"x":x+12,"y":44}]}]}))
        pcm=bytearray(48000)
        for i in (5,300,5100,8137,17700):pcm[i*2:i*2+2]=(4096).to_bytes(2,"little",signed=True)
        with wave.open(str(self.root/"click.wav"),"wb") as w:
            w.setparams((1,2,48000,0,"NONE",""));w.writeframes(pcm)
        self.doc={"version":1,"canvas":{"width":64,"height":96,"fps":29},
                  "shots":[{"id":"left","scene":"left.json"},{"id":"right","scene":"right.json",
                    "dissolve":3,"dissolve_alpha":"premultiplied"}],
                  "audio_clips":[{"id":"diagnostic","file":"click.wav","start":0,"end":11,
                                  "timeline_start":0,"gain":0.8,"fade_in":1,"fade_out":2}]}
        self.project.write_text(json.dumps(self.doc))

    def create(self,frames=6,total=5):
        return batch.create(self.project,self.directory,frames_per_job=frames,total_mib=total)

    def prefix(self):
        return {p.relative_to(self.directory).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.directory.rglob("*") if p.is_file()}

    def test_balanced_plan_and_bounded_cross_job_resume(self):
        p=self.create();self.assertEqual([r["range"] for r in p["jobs"]],[[0,5],[5,11]])
        self.assertEqual([r["job_max_bytes"] for r in p["jobs"]],[3*1024**2,2*1024**2]);self.assertEqual(p["verified_frames"],0)
        self.assertEqual(p["next_frame"],0);self.assertFalse(p["complete"])
        with self.assertRaisesRegex(ValueError,"fresh output"):self.create()
        first=batch.prepare(self.project,self.directory,max_new=3);prefix=self.prefix()
        self.assertEqual(first["new_frames"],3);self.assertEqual(first["next_frame"],3)
        seen=[];orig=PreviewRange.frame
        def track(view,index,*,patch_cache=None):
            seen.append(view.start+index);return orig(view,index,patch_cache=patch_cache)
        with patch.object(PreviewRange,"frame",track):
            second=batch.prepare(self.project,self.directory,max_new=4)
            final=batch.prepare(self.project,self.directory,max_new=11)
            done=batch.prepare(self.project,self.directory,max_new=1)
        self.assertEqual(seen,list(range(3,11)))
        self.assertEqual([j["verified_frames"] for j in second["jobs"]],[5,2]);self.assertEqual(second["new_frames"],4)
        self.assertTrue(final["complete"]);self.assertIsNone(final["next_frame"]);self.assertEqual(done["new_frames"],0)
        self.assertEqual({k:self.prefix()[k] for k in prefix},prefix)
        self.assertEqual(batch.status(self.project,self.directory,recompute=True)["recomputed_frames"],11)
        proof=json.loads((self.directory/"job-02/frame_000000/record.json").read_text())
        self.assertEqual(proof["timeline_frame"],5);self.assertEqual([s["weight"] for s in proof["sources"]],[[1,2],[1,2]])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_full_project_one_and_many_jobs_exact_audio_video(self):
        baseline=self.root/"baseline.mp4";render_project(self.project,baseline)
        for n,folder in ((6,self.directory),(20,self.root/"single")):
            created=batch.create(self.project,folder,frames_per_job=n,total_mib=4)
            self.assertEqual(len(created["jobs"]),2 if n==6 else 1)
            out=self.root/f"movie{n}.mp4"
            with self.assertRaisesRegex(ValueError,"incomplete"):batch.export(self.project,folder,out)
            self.assertFalse(out.exists())
            batch.prepare(self.project,folder,max_new=11)
            with patch.object(Project,"frame",side_effect=AssertionError("must not recompose cached video")):
                r=batch.export(self.project,folder,out)
            self.assertEqual(r["batch_sha256"],created["batch_sha256"])
            self.assertEqual(r["prepared_frames_used"],11);self.assertEqual(r["audio_timeline_samples"],18207)
            self.assertEqual(r["audio_clips"][0]["id"],"diagnostic")
            self.assertEqual(out.read_bytes(),baseline.read_bytes())
            self.assertEqual(verify_project_mp4(self.project,out)["decoded_frames"],11)
            with self.assertRaisesRegex(ValueError,"outside the render batch"):batch.export(self.project,folder,folder/"bad.mp4")
            with self.assertRaisesRegex(ValueError,"fresh MP4"):batch.export(self.project,folder,out)

    def test_real_killed_worker_recovery_and_lock_conflicts(self):
        self.create()
        marker=self.root/"committed"
        code='''import pathlib,sys,time
from anime_engine import frame_job as j,render_batch as b
original=j._commit_frame
def stop(*a,**kw):
 result=original(*a,**kw)
 if a[0].name=="job-02":
  pathlib.Path(sys.argv[3]).write_text("committed")
  time.sleep(60)
 return result
j._commit_frame=stop
b.prepare(sys.argv[1],sys.argv[2],max_new=11)
'''
        child=subprocess.Popen([sys.executable,"-c",code,str(self.project),str(self.directory),str(marker)],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+15
            while not marker.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.025)
            self.assertTrue(marker.exists(),"worker did not finish the first frame of job two")
            prefix=self.prefix()
            with self.assertRaisesRegex(ValueError,"already in use"):batch.status(self.project,self.directory)
        finally:
            if child.poll() is None:child.kill()
            child.wait(timeout=10)
        self.assertEqual(batch.status(self.project,self.directory)["verified_frames"],6)
        self.assertEqual(batch.prepare(self.project,self.directory,max_new=11)["new_frames"],5)
        self.assertEqual({k:self.prefix()[k] for k in prefix},prefix)
        # Actual manually opened job lock is respected too.
        with frame_job._lock(self.directory/"job-02"):
            with self.assertRaisesRegex(ValueError,"already in use"):batch.prepare(self.project,self.directory)

    def test_stale_binding_coherent_manifest_tamper_and_source_change(self):
        self.create();batch.prepare(self.project,self.directory,max_new=2);before=self.prefix()
        old=self.project.read_bytes();self.project.write_bytes(old+b"\n")
        with self.assertRaisesRegex(ValueError,"stale"):batch.status(self.project,self.directory)
        self.project.write_bytes(old)
        path=self.directory/batch.MANIFEST;original=path.read_bytes();doc=json.loads(original)
        doc["jobs"][0]["range"]=[0,4];doc["sha256"]=_digest({k:v for k,v in doc.items() if k!="sha256"})
        path.write_bytes(_canonical(doc))
        with self.assertRaisesRegex(ValueError,"stale"):batch.prepare(self.project,self.directory)
        path.write_bytes(original+b" ")
        with self.assertRaisesRegex(ValueError,"manifest"):batch.prepare(self.project,self.directory)
        path.write_bytes(original)
        key="ANIMEI_OPAQUE_AFFINE_RGB"
        with patch.dict(os.environ,{key:"1" if os.environ.get(key,"0")=="0" else "0"}):
            with self.assertRaisesRegex(ValueError,"stale"):batch.status(self.project,self.directory)
        self.assertEqual(self.prefix(),before)

    def test_actual_module_bytes_bind_batch_and_renderer(self):
        self.create();batch.prepare(self.project,self.directory)
        # A fresh process with a copied actual package, one altered source
        # module, and unchanged settings/cache must reject old data.
        package=Path(batch.__file__).resolve().parent
        expected=_digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(package.glob("*.py"))})
        self.assertEqual(frame_job._context()["engine_sha256"],expected)
        altered=self.root/"altered";altered.mkdir();dest=altered/"anime_engine";dest.mkdir()
        for p in package.glob("*.py"):shutil.copyfile(p,dest/p.name)
        env={**os.environ,"PYTHONPATH":str(altered)}
        for name in ("render_batch.py","frame_delivery.py"):
            q=dest/name;raw=q.read_bytes();q.write_bytes(raw+b"\n# changed source identity\n")
            out=self.root/"stale.mp4"
            result=subprocess.run([sys.executable,"-m","anime_engine.render_batch","export",str(self.project),
                str(self.directory),"--out",str(out)],cwd=altered,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,2);self.assertIn("stale frame job",result.stderr)
            self.assertFalse(out.exists());q.write_bytes(raw)

    def test_out_of_order_symlinks_extra_members_and_corrupt_receipt_refused(self):
        self.create();first=self.directory/"job-01";second=self.directory/"job-02"
        frame_job.resume(self.project,second,max_new=1)
        with self.assertRaisesRegex(ValueError,"out-of-order"):batch.prepare(self.project,self.directory)
        # The test owns this extra last-range frame, remove it to return the
        # fixture to the empty state; production coordinator never repairs it.
        shutil.rmtree(second/"frame_000000")
        alias=self.root/"alias";alias.symlink_to(self.directory,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"canonical"):batch.status(self.project,alias)
        spare=self.root/"spare";second.rename(spare);second.symlink_to(spare,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"canonical"):batch.status(self.project,self.directory)
        second.unlink();spare.rename(second)
        junk=self.directory/"junk";junk.write_text("unchanged")
        with self.assertRaisesRegex(ValueError,"member"):batch.status(self.project,self.directory)
        junk.unlink();batch.prepare(self.project,self.directory,max_new=1)
        row=first/"frame_000000/record.json";old=row.read_bytes();row.write_text("{}")
        with self.assertRaisesRegex(ValueError,"receipt"):batch.prepare(self.project,self.directory)
        row.write_bytes(old)
        self.assertEqual(batch.status(self.project,self.directory)["verified_frames"],1)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_mid_encode_plan_mutation_prevents_publication(self):
        self.create();batch.prepare(self.project,self.directory);manifest=self.directory/batch.MANIFEST;raw=manifest.read_bytes()
        actual=frame_delivery.render
        def mutate(*a,**kw):
            r=actual(*a,**kw);manifest.write_bytes(raw+b"\n");return r
        out=self.root/"movie.mp4"
        with patch.object(frame_delivery,"render",mutate):
            with self.assertRaisesRegex(ValueError,"manifest"):batch.export(self.project,self.directory,out)
        self.assertFalse(out.exists());manifest.write_bytes(raw)
        self.assertEqual(batch.export(self.project,self.directory,out)["decoded_frames"],11)

    def test_one_full_decode_per_frame_and_complete_hash_recheck(self):
        self.create()
        first=batch.prepare(self.project,self.directory,max_new=3)
        original=frame_job._decoded_png
        same=frame_job._same_encoded_png
        with patch.object(frame_job,"_decoded_png",wraps=original) as decode, \
             patch.object(frame_job,"_same_encoded_png",wraps=same) as bytecheck:
            status=batch.prepare(self.project,self.directory,max_new=99)
            # Decode 3 existing plus every 8 newly committed frame; each
            # gets a second byte hash check, not a second full decode.
            self.assertEqual(decode.call_count,11)
            self.assertEqual(bytecheck.call_count,11)
            self.assertEqual(status["new_frames"],8)
        with patch.object(frame_job,"_decoded_png",wraps=original) as decode, \
             patch.object(frame_job,"_same_encoded_png",wraps=same) as bytecheck:
            status=batch.status(self.project,self.directory,recompute=True)
            self.assertEqual(decode.call_count,11)
            self.assertEqual(bytecheck.call_count,11)
            self.assertEqual(status["recomputed_frames"],11)
        self.assertEqual(first["verified_frames"],3)

    @staticmethod
    def _same_size_stamp_mutation(path):
        before=path.stat();original=path.read_bytes()
        # A fully readable same-length modification, even if only the PNG
        # trailing bytes changed, must be refused before reporting/publish.
        altered=original[:-1]+bytes([original[-1]^1]);path.write_bytes(altered)
        os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
        after=path.stat()
        assert (before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)
        return original,before

    def test_final_hash_recheck_rejects_same_size_and_mtime_mutation(self):
        self.create();batch.prepare(self.project,self.directory,max_new=3)
        png=self.directory/"job-01/frame_000001/pixels.png"
        actual=batch._scan_all;old=[]
        def change_after_initial(*args,**kwargs):
            result=actual(*args,**kwargs)
            if kwargs.get("validated") is None:old.extend(self._same_size_stamp_mutation(png))
            return result
        with patch.object(batch,"_scan_all",change_after_initial):
            with self.assertRaisesRegex(ValueError,"byte hash changed"):
                batch.status(self.project,self.directory)
        png.write_bytes(old[0]);os.utime(png,ns=(old[1].st_atime_ns,old[1].st_mtime_ns))
        self.assertEqual(batch.status(self.project,self.directory)["verified_frames"],3)
        # A valid new-frame commit is also protected during final rescan.
        target=self.directory/"job-01/frame_000003/pixels.png"
        commit=frame_job._commit_frame;changed=[]
        def mutate_new(*a,**kw):
            result=commit(*a,**kw)
            if target.exists() and not changed:changed.extend(self._same_size_stamp_mutation(target))
            return result
        with patch.object(frame_job,"_commit_frame",mutate_new):
            with self.assertRaisesRegex(ValueError,"byte hash changed"):
                batch.prepare(self.project,self.directory,max_new=1)
        target.write_bytes(changed[0]);os.utime(target,ns=(changed[1].st_atime_ns,changed[1].st_mtime_ns))
        self.assertEqual(batch.status(self.project,self.directory)["verified_frames"],4)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_final_hash_recheck_refuses_post_encode_mutation(self):
        self.create();batch.prepare(self.project,self.directory)
        png=self.directory/"job-02/frame_000001/pixels.png";actual=frame_delivery.render;old=[]
        def mutate(*a,**kw):
            result=actual(*a,**kw);old.extend(self._same_size_stamp_mutation(png));return result
        out=self.root/"movie.mp4"
        with patch.object(frame_delivery,"render",mutate):
            with self.assertRaisesRegex(ValueError,"byte hash changed"):
                batch.export(self.project,self.directory,out)
        self.assertFalse(out.exists())
        png.write_bytes(old[0]);os.utime(png,ns=(old[1].st_atime_ns,old[1].st_mtime_ns))
        with patch.object(frame_job,"_decoded_png",wraps=frame_job._decoded_png) as decode, \
             patch.object(frame_job,"_same_encoded_png",wraps=frame_job._same_encoded_png) as check, \
             patch.object(frame_job.PreparedRange,"frame",autospec=True,side_effect=frame_job.PreparedRange.frame) as encode:
            self.assertEqual(batch.export(self.project,self.directory,out)["decoded_frames"],11)
            self.assertEqual(decode.call_count,0);self.assertEqual(check.call_count,22)
            # Encoded preflight and final full hash recheck bracket exactly
            # one actual decode of each frame during encoding.
            self.assertEqual(encode.call_count,11)

    def test_actual_budget_exhaustion_preserves_committed_prefix(self):
        # Original high-entropy diagnostic RGB values force native PNG
        # compression to consume the small cap, not a mocked disk failure.
        width,height=320,240
        rng=random.Random(1251)
        rgb=bytes(rng.randrange(256) for _ in range(width*height*3))
        Image.frombytes("RGB",(width,height),rgb).convert("RGBA").save(self.root/"dense.png")
        (self.root/"dense.json").write_text(json.dumps({"version":1,"canvas":{"width":width,
            "height":height,"fps":29,"duration":9/29,"background":"#000000"},
            "layers":[{"id":"dense","asset":"dense.png"}]}))
        self.project.write_text(json.dumps({"version":1,"canvas":{"width":width,"height":height,"fps":29},
            "shots":[{"id":"dense","scene":"dense.json"}]}))
        self.create(20,1)
        batch.prepare(self.project,self.directory,max_new=2);initial=self.prefix()
        with self.assertRaisesRegex(ValueError,"budget"):
            batch.prepare(self.project,self.directory,max_new=9)
        partial=batch.status(self.project,self.directory)
        self.assertGreaterEqual(partial["verified_frames"],2);self.assertLess(partial["verified_frames"],9)
        self.assertLessEqual(partial["job_bytes"],1024**2)
        self.assertEqual({k:self.prefix()[k] for k in initial},initial)
        prefix=self.prefix()
        with self.assertRaisesRegex(ValueError,"budget"):
            batch.prepare(self.project,self.directory,max_new=9)
        self.assertEqual(self.prefix(),prefix)

    def test_preflight_and_byte_budget_bounds_do_not_create_failed_plan(self):
        for frames,mib,match in ((1,5,"six jobs"),(6,1,"one MiB"),(6,3073,"MiB budget")):
            with self.assertRaisesRegex(ValueError,match):self.create(frames,mib)
            self.assertFalse(self.directory.exists())
        create=self.create(20,3072);self.assertEqual(create["job_max_bytes"],1024**3)
        self.assertEqual(create["requested_total_mib"],3072)
        with self.assertRaisesRegex(ValueError,"maximum new frames"):batch.prepare(self.project,self.directory,max_new=901)
        self.assertEqual(batch.status(self.project,self.directory)["verified_frames"],0)


if __name__=="__main__":unittest.main()
