"""Actual interrupted/restarted RGBA preparation and exact bounded MP4 export."""
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import wave

from PIL import Image,ImageDraw

from anime_engine import frame_job
from anime_engine.render_config import FLAGS,environment_flags
from anime_engine.frame_job import start,resume,verify,export
from anime_engine.preview import PreviewRange,render_preview,verify_preview
from anime_engine.timeline import Project

LINUX=sys.platform.startswith('linux')


@unittest.skipUnless(LINUX,'Linux atomic job directory and file lock required')
class FrameJobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((4,3,17,21),fill=(60,120,200,180));im.save(self.root/'art.png')
        for n,x,color in [('a',2,'#00000000'),('b',9,'#384557')]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':color},
                 'layers':[{'id':'art','asset':'art.png','transform':{'x':x,'y':8},'keyframes':[{'t':4/29,'x':x+11}]}]}
            (self.root/f'{n}.json').write_text(json.dumps(doc))
        raw=bytearray(48000)
        for at in (300,2507,7311,11923,17881):raw[at*2:at*2+2]=(2000).to_bytes(2,'little',signed=True)
        with wave.open(str(self.root/'click.wav'),'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''));w.writeframes(raw)
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':'a','scene':'a.json','start':0,'end':6},
                           {'id':'b','scene':'b.json','start':0,'end':6,'dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio':'click.wav'}
        self.project.write_text(json.dumps(self.doc))
        self.job=self.root/'job'
    def begin(self,count=2):
        return start(self.project,self.job,start_frame=1,end_frame=9,divisor=2,max_new=count,max_mib=8)

    def test_resume_reuses_exact_prefix_and_recompute(self):
        first=self.begin()
        self.assertEqual(first['verified_frames'],2);self.assertFalse(first['complete'])
        self.assertEqual(verify(self.project,self.job)['verified_frames'],2)
        self.assertTrue((self.job/'frame_000000/pixels.png').is_file())
        receipt=(self.job/'frame_000000/record.json').read_bytes()
        im=(self.job/'frame_000000/pixels.png').read_bytes()
        indices=[];orig=PreviewRange.frame
        def tracked(self,index,*,patch_cache=None):
            indices.append(index);return orig(self,index,patch_cache=patch_cache)
        with patch.object(PreviewRange,'frame',tracked):
            second=resume(self.project,self.job,max_new=2)
            final=resume(self.project,self.job)
        self.assertEqual(indices,list(range(2,8)))
        self.assertEqual(second['new_frames'],2);self.assertEqual(final['new_frames'],4)
        self.assertEqual(final['verified_frames'],8);self.assertTrue(final['complete'])
        self.assertEqual((self.job/'frame_000000/pixels.png').read_bytes(),im)
        self.assertEqual((self.job/'frame_000000/record.json').read_bytes(),receipt)
        self.assertEqual(final['job_bytes'],sum(p.stat().st_size for p in self.job.rglob('*') if p.is_file()))
        self.assertLessEqual(final['job_bytes'],8*1024**2)
        self.assertEqual(verify(self.project,self.job,recompute=True)['recomputed_frames'],8)
        self.assertEqual(resume(self.project,self.job)['new_frames'],0)
        # Premultiplied incoming overlap at absolute project frames4,5.
        row=json.loads((self.job/'frame_000003/record.json').read_text())
        self.assertEqual(row['timeline_frame'],4)
        self.assertEqual(row['dissolve_alpha'],'premultiplied')
        self.assertEqual([v['weight'] for v in row['sources']],[[2,3],[1,3]])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_complete_export_no_scene_recomposition_exact_audio_video(self):
        self.begin()
        with self.assertRaisesRegex(ValueError,'incomplete'):
            export(self.project,self.job,self.root/'partial.mp4')
        self.assertFalse((self.root/'partial.mp4').exists())
        resume(self.project,self.job)
        baseline=self.root/'baseline.mp4'
        render_preview(self.project,baseline,start=1,end=9,divisor=2)
        output=self.root/'cached.mp4'
        with patch.object(PreviewRange,'frame',side_effect=AssertionError('must not recompose cached video')):
            result=export(self.project,self.job,output)
        self.assertEqual(result['prepared_frames_used'],8)
        self.assertEqual(result['decoded_frames'],8)
        self.assertEqual(output.read_bytes(),baseline.read_bytes())
        actual=verify_preview(self.project,output,start=1,end=9,divisor=2)
        self.assertEqual(actual['decoded_frames'],8)
        self.assertEqual(actual['audio_timeline_samples'],13241)
        with self.assertRaisesRegex(ValueError,'fresh MP4'):export(self.project,self.job,output)
        with self.assertRaisesRegex(ValueError,'outside the frame job'):export(self.project,self.job,self.job/'internal.mp4')

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_export_preflight_deferred_actual_decode_and_complete_coverage(self):
        self.begin(8)
        output=self.root/'cached.mp4'
        # A hypothetical future renderer returning early must never make the
        # preflight claims into a published, supposedly verified export.
        def short_encode(view,movie,**kw):
            view.frame(0)
            movie.write_bytes(b'private output')
            return {}
        with patch.object(frame_job,'render',short_encode):
            with self.assertRaisesRegex(ValueError,'did not decode every'):
                export(self.project,self.job,output)
        self.assertFalse(output.exists())
        def out_of_order(view,movie,**kw):
            view.frame(1)
        with patch.object(frame_job,'render',out_of_order):
            with self.assertRaisesRegex(ValueError,'exactly once in order'):
                export(self.project,self.job,output)
        self.assertFalse(output.exists())
        with patch.object(frame_job,'_decoded_png',wraps=frame_job._decoded_png) as decode, \
             patch.object(frame_job,'_same_encoded_png',wraps=frame_job._same_encoded_png) as check, \
             patch.object(frame_job.PreparedRange,'frame',autospec=True,side_effect=frame_job.PreparedRange.frame) as encoded:
            self.assertEqual(export(self.project,self.job,output)['decoded_frames'],8)
            self.assertEqual((decode.call_count,check.call_count,encoded.call_count),(0,16,8))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_export_refuses_forged_png_claims_and_predecode_mutation(self):
        self.begin(8)
        folder=self.job/'frame_000000';png=folder/'pixels.png';receipt=folder/'record.json'
        before=png.stat();raw=png.read_bytes();original=receipt.read_bytes()
        output=self.root/'cached.mp4'
        def save_claim(field,value):
            row=json.loads(original);row['png'][field]=value
            row['sha256']=frame_job._digest({k:v for k,v in row.items() if k!='sha256'})
            receipt.write_bytes(frame_job._canonical(row))
        for field,value in [('bytes',True),('bytes',2**60),('alpha_extrema',[0,256]),
                            ('alpha_extrema',[False,255]),('rgba_sha256','bad')]:
            with self.subTest(field=field,value=value):
                save_claim(field,value)
                with patch.object(frame_job,'render',side_effect=AssertionError('invalid receipt reached renderer')):
                    with self.assertRaisesRegex(ValueError,'PNG receipt'):
                        export(self.project,self.job,output)
                self.assertFalse(output.exists())
        # Syntactically valid pixel claims can pass encoded preflight, but
        # actual RGBA must establish the claimed pixels AND alpha extrema.
        for field,value in [('rgba_sha256','0'*64),('alpha_extrema',[5,7])]:
            with self.subTest(field=field):
                save_claim(field,value)
                with self.assertRaisesRegex(ValueError,'pixels changed'):
                    export(self.project,self.job,output)
                self.assertFalse(output.exists())
        # A coherent replacement encoded hash alone must never make an RGB
        # image or a PNG of the wrong dimensions eligible for export.
        for bad_image in (Image.new('RGB',(32,48)),Image.new('RGBA',(2,2))):
            bad_image.save(png)
            bad=png.read_bytes();row=json.loads(original)
            row['png']['bytes']=len(bad)
            row['png']['png_sha256']=hashlib.sha256(bad).hexdigest()
            row['sha256']=frame_job._digest({k:v for k,v in row.items() if k!='sha256'})
            receipt.write_bytes(frame_job._canonical(row))
            with self.assertRaisesRegex(ValueError,'format changed'):
                export(self.project,self.job,output)
            self.assertFalse(output.exists())
        png.write_bytes(raw);receipt.write_bytes(original)
        actual=frame_job.render
        def replace_during_encoding(*a,**kw):
            # Same length, restored mtime, different encoded bytes; fail
            # even if the bytes are restored before outer final recheck.
            png.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            os.utime(png,ns=(before.st_atime_ns,before.st_mtime_ns))
            try:return actual(*a,**kw)
            finally:
                png.write_bytes(raw)
                os.utime(png,ns=(before.st_atime_ns,before.st_mtime_ns))
        with patch.object(frame_job,'render',replace_during_encoding):
            with self.assertRaisesRegex(ValueError,'PNG changed during export'):
                export(self.project,self.job,output)
        self.assertFalse(output.exists())
        # Replace the path with another inode, or alias it via a symlink,
        # then restore the original path before final recheck. Publication
        # must still fail because the actual encoder did not validate it.
        original_path=self.root/'original.png'
        for symlink in (False,True):
            def transient_replacement(*a,**kw):
                png.rename(original_path)
                if symlink:png.symlink_to(original_path)
                else:
                    png.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
                    os.utime(png,ns=(before.st_atime_ns,before.st_mtime_ns))
                try:return actual(*a,**kw)
                finally:
                    png.unlink();original_path.rename(png)
            with self.subTest(symlink=symlink),patch.object(frame_job,'render',transient_replacement):
                with self.assertRaises((OSError,ValueError)):
                    export(self.project,self.job,output)
                self.assertFalse(output.exists())
        self.assertEqual(export(self.project,self.job,output)['decoded_frames'],8)

    def test_final_encoded_recheck_prevents_same_size_restamped_mutation(self):
        self.begin(2)
        png=self.job/'frame_000000/pixels.png';before=png.stat();raw=png.read_bytes()
        old_scan=frame_job._scan
        def mutate_after_initial(*a,**kw):
            result=old_scan(*a,**kw)
            if kw.get('validated') is None:
                png.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
                os.utime(png,ns=(before.st_atime_ns,before.st_mtime_ns))
                after=png.stat()
                self.assertEqual((before.st_size,before.st_mtime_ns,before.st_ino),
                                 (after.st_size,after.st_mtime_ns,after.st_ino))
            return result
        with patch.object(frame_job,'_scan',mutate_after_initial):
            with self.assertRaisesRegex(ValueError,'byte hash changed'):
                verify(self.project,self.job)
        png.write_bytes(raw);os.utime(png,ns=(before.st_atime_ns,before.st_mtime_ns))
        with patch.object(frame_job,'_decoded_png',wraps=frame_job._decoded_png) as decode, \
             patch.object(frame_job,'_same_encoded_png',wraps=frame_job._same_encoded_png) as check:
            self.assertEqual(verify(self.project,self.job,recompute=True)['recomputed_frames'],2)
            self.assertEqual((decode.call_count,check.call_count),(2,2))

    def test_abrupt_killed_worker_then_resume(self):
        marker=self.root/'committed'
        # Test-owned subprocess stops after one real atomic frame commit;
        # parent kills it while lock is held, then actual resume continues.
        code=("import sys,time,pathlib;from anime_engine import frame_job as m;"
              "original=m._commit_frame;"
              "exec('def stop(*a,**kw):\\n result=original(*a,**kw)\\n pathlib.Path(sys.argv[3]).write_text(\"committed\")\\n time.sleep(60)\\n return result');"
              "m._commit_frame=stop;m.start(sys.argv[1],sys.argv[2],start_frame=1,end_frame=9,divisor=2,max_mib=8)")
        env=os.environ.copy();env['PYTHONPATH']=str(Path(frame_job.__file__).resolve().parent.parent)
        child=subprocess.Popen([sys.executable,'-c',code,str(self.project),str(self.job),str(marker)],env=env,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+20
            while not marker.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.05)
            self.assertTrue(marker.exists(),'test worker never published first frame')
            self.assertTrue((self.job/'frame_000000/record.json').is_file())
            with self.assertRaisesRegex(ValueError,'already in use'):resume(self.project,self.job)
            child.kill();child.wait(timeout=5)
            self.assertNotEqual(child.returncode,0)
            partial=verify(self.project,self.job)
            self.assertEqual(partial['verified_frames'],1);self.assertFalse(partial['complete'])
            final=resume(self.project,self.job)
            self.assertEqual(final['new_frames'],7);self.assertTrue(final['complete'])
            self.assertEqual(verify(self.project,self.job,recompute=True)['recomputed_frames'],8)
        finally:
            if child.poll() is None:child.kill();child.wait()

    def test_corruption_staleness_and_holes_fail_closed(self):
        self.begin(3)
        p=self.job/'frame_000001/pixels.png';old=p.read_bytes();p.write_bytes(old[:-1]+bytes([old[-1]^1]))
        with self.assertRaises((ValueError,OSError,EOFError)):resume(self.project,self.job)
        self.assertFalse((self.job/'frame_000003').exists());p.write_bytes(old)
        record=self.job/'frame_000000/record.json';before=record.read_bytes()
        row=json.loads(before);row['timeline_frame']=99;record.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError,'receipt'):verify(self.project,self.job)
        record.write_bytes(before)
        original=self.project.read_bytes();self.project.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ValueError,'stale frame job'):resume(self.project,self.job)
        self.project.write_bytes(original)
        oldflag=os.environ.get('ANIMEI_AFFINE_WINDOW','0')
        with patch.dict(os.environ,{'ANIMEI_AFFINE_WINDOW':'1' if oldflag=='0' else '0'}):
            with self.assertRaisesRegex(ValueError,'stale frame job'):resume(self.project,self.job)
        shutil.rmtree(self.job/'frame_000001')
        with self.assertRaisesRegex(ValueError,'missing middle'):resume(self.project,self.job)

    def test_complete_renderer_context_stale_for_each_flag(self):
        self.begin(1)
        header=json.loads((self.job/'job.json').read_text())
        expected={'ANIMEI_AFFINE_WINDOW','ANIMEI_CACHE_SCAN_RESISTANT',
                  'ANIMEI_MESH_TEXTURE_WINDOW','ANIMEI_FRAME_REUSE',
                  'ANIMEI_COMPACT_RENDER_ASSETS','ANIMEI_VECTOR_DISSOLVE',
                  'ANIMEI_MESH_RASTER_TILES','ANIMEI_OPAQUE_AFFINE_RGB'}
        self.assertEqual(set(FLAGS),expected)
        self.assertEqual(header['context']['flags'],environment_flags())
        old=(self.job/'frame_000000/record.json').read_bytes()
        for flag in FLAGS:
            with self.subTest(flag=flag),patch.dict(os.environ,{flag:'1' if header['context']['flags'][flag]=='0' else '0'}):
                with self.assertRaisesRegex(ValueError,'stale frame job'):
                    resume(self.project,self.job,max_new=1)
                self.assertFalse((self.job/'frame_000001').exists())
        self.assertEqual((self.job/'frame_000000/record.json').read_bytes(),old)
        with patch.dict(os.environ,{'ANIMEI_OPAQUE_AFFINE_RGB':'invalid'}):
            with self.assertRaisesRegex(ValueError,'ANIMEI_OPAQUE_AFFINE_RGB must be 0 or 1'):
                environment_flags()

    def test_native_long_job_bounds_and_explicit_disk_budget(self):
        # Actual native composition with a modest fixture. Only one frame
        # prepared in suite; long full encoded proof is documented separately.
        scene={'version':1,'canvas':{'width':1080,'height':1920,'fps':24,
                                     'duration':12.5,'background':'#384557'},
               'layers':[{'id':'art','asset':'art.png',
                          'transform':{'x':500,'y':900}}]}
        p=self.root/'native-scene.json';p.write_text(json.dumps(scene))
        project=self.root/'native-project.json'
        project.write_text(json.dumps({'version':1,'canvas':{'width':1080,'height':1920,'fps':24},
                                       'shots':[{'id':'scene','scene':p.name,'start':0,'end':300}]}))
        # 300 x 1080 x 1920 > old 256M native evaluated pixel cap.
        self.assertEqual(300*1080*1920,622080000)
        r=start(project,self.job,start_frame=0,end_frame=300,divisor=1,max_new=1,max_mib=1024)
        self.assertEqual((r['frames'],r['size'],r['job_max_bytes'],r['verified_frames']),
                         (300,[1080,1920],1024**3,1))
        self.assertFalse(r['complete'])
        self.assertEqual(verify(project,self.job)['verified_frames'],1)
        with self.assertRaisesRegex(ValueError,'job MiB budget'):
            start(project,self.root/'bad',start_frame=0,end_frame=300,divisor=1,max_mib=1025,max_new=1)
        self.assertFalse((self.root/'bad').exists())
        # Native evaluated cap still counts original source dimensions even
        # with preview downsampling; patch cap only to exercise boundary.
        with patch.object(frame_job,'MAX_JOB_PIXELS',622079999):
            with self.assertRaisesRegex(ValueError,'650 million'):
                start(project,self.root/'bad',start_frame=0,end_frame=300,divisor=4,max_new=1)
        self.assertFalse((self.root/'bad').exists())

    def test_symlinks_extras_and_forged_receipt_recompute(self):
        self.begin(1)
        p=self.job/'frame_000000/pixels.png'
        original=p.read_bytes();p.unlink();outside=self.root/'outside.png';outside.write_bytes(original);p.symlink_to(outside)
        with self.assertRaises(OSError):verify(self.project,self.job)
        p.unlink();p.write_bytes(original)
        extra=self.job/'extra';extra.write_text('unexpected')
        with self.assertRaisesRegex(ValueError,'unexpected'):resume(self.project,self.job)
        extra.unlink()
        # A locally coherent deliberate rewrite of both pixels and receipt
        # is not authenticated. Explicit recompute detects the forged pixels.
        Image.new('RGBA',(32,48),(255,2,3,255)).save(p)
        header=json.loads((self.job/'job.json').read_text());view=PreviewRange(Project(self.project),1,9,2)
        decoded=frame_job._decoded_png(self.job/'frame_000000','pixels.png',view.size,32*1024**2)
        (self.job/'frame_000000/record.json').write_bytes(frame_job._canonical(frame_job._receipt(header,view,0,decoded)))
        self.assertTrue(verify(self.project,self.job)['valid'])
        with self.assertRaisesRegex(ValueError,'independent source evaluation'):
            verify(self.project,self.job,recompute=True)

    def test_hard_accumulated_frame_disk_cap(self):
        # Original deterministic noisy raster forces one PNG beyond 1 MiB.
        im=Image.frombytes('RGB',(640,640),random.Random(5).randbytes(640*640*3))
        im.save(self.root/'noisy.png')
        scene={'version':1,'canvas':{'width':640,'height':640,'fps':4,'duration':1},
               'layers':[{'id':'noise','asset':'noisy.png'}]}
        (self.root/'noisy-scene.json').write_text(json.dumps(scene))
        project=self.root/'noisy-project.json'
        project.write_text(json.dumps({'version':1,'canvas':{'width':640,'height':640,'fps':4},
                                       'shots':[{'id':'s','scene':'noisy-scene.json'}]}))
        with self.assertRaisesRegex(ValueError,'byte budget'):
            start(project,self.job,start_frame=0,end_frame=2,divisor=1,max_mib=1)
        self.assertEqual({p.name for p in self.job.iterdir()},{'job.json','job.lock'})
        self.assertLessEqual(sum(p.stat().st_size for p in self.job.iterdir()),1024**2)
        self.assertEqual(verify(project,self.job)['verified_frames'],0)
        with self.assertRaisesRegex(ValueError,'fresh output directory'):
            start(project,self.job,start_frame=0,end_frame=2,divisor=1,max_mib=2)


if __name__=='__main__':unittest.main()
