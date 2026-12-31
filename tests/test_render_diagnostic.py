"""Actual bounded Linux preview and process-group stop diagnostics."""
import hashlib
import json
import os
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

from anime_engine.project_history import _digest
from anime_engine.render_config import FLAGS
from anime_engine.preview import render_preview, verify_preview
from anime_engine.render_diagnostic import diagnostic, _monitor, _stat_values

LINUX=sys.platform.startswith('linux') and Path('/proc/self/stat').is_file()
MEDIA=LINUX and shutil.which('ffmpeg') and shutil.which('ffprobe')


class StatTests(unittest.TestCase):
    def test_comm_parenthesis_and_space(self):
        tail=['S']+['0']*21
        tail[2]='124';tail[3]='125';tail[21]='17'
        self.assertEqual(_stat_values('123 (a b ) c) '+ ' '.join(tail)),(123,124,125,17))
        tail[21]='-1'
        self.assertEqual(_stat_values('123 (ffmpeg) '+ ' '.join(tail)),(123,124,125,0))
        with self.assertRaises(ValueError):_stat_values('invalid')


@unittest.skipUnless(LINUX,'Linux procfs required')
class MonitorTests(unittest.TestCase):
    def test_real_group_timeout_stops_worker_and_descendant(self):
        with tempfile.TemporaryDirectory() as td:
            marker=Path(td)/'pid'
            # Fixed test-owned worker and fixed child, no source instructions.
            code=("import subprocess,sys,time,pathlib;"
                  "c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
                  "pathlib.Path(sys.argv[1]).write_text(str(c.pid));time.sleep(60)")
            p=subprocess.Popen([sys.executable,'-c',code,str(marker)],start_new_session=True)
            start=time.monotonic()
            try:
                reason,observed=_monitor(p,1.5,None)
                self.assertEqual(reason,'wall_timeout')
                self.assertIsNotNone(p.returncode)
                self.assertLess(time.monotonic()-start,5)
                self.assertGreaterEqual(observed['max_observed_processes'],2)
                self.assertGreater(observed['peak_sampled_descendant_rss_bytes'],0)
                cid=int(marker.read_text())
                # On minimal container init, killed children may be unreaped
                # zombies; assert they are absent or dead, never running.
                for _ in range(20):
                    try:
                        state=Path(f'/proc/{cid}/stat').read_text().rsplit(')',1)[1].split()[0]
                    except (FileNotFoundError, ProcessLookupError):
                        # Linux procfs can disappear after open but before read.
                        break
                    if state in ('Z','X'):
                        break
                    time.sleep(.05)
                else:
                    self.fail('test descendant remains running')
            finally:
                if p.poll() is None:
                    os.killpg(p.pid,9);p.wait()


@unittest.skipUnless(MEDIA,'Linux FFmpeg required')
class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((4,4,14,20),fill='#317dbb');im.save(self.root/'art.png')
        for n,offset in [('a',0),('b',7)]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':12,'duration':0.5,'background':'#14232c'},
                'layers':[{'id':'art','asset':'art.png','transform':{'x':offset,'y':8},
                           'keyframes':[{'t':0.25,'x':offset+12}]}]}
            (self.root/f'{n}.json').write_text(json.dumps(doc))
        samples=bytearray(48000)
        # Original calibration impulses, not music.
        for at in (200,4000,8000,12000,16000,20000):
            samples[at*2:at*2+2]=(2000).to_bytes(2,'little',signed=True)
        with wave.open(str(self.root/'click.wav'),'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''));w.writeframes(samples)
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':12},
                  'shots':[{'id':'a','scene':'a.json','end':5},
                           {'id':'b','scene':'b.json','end':5,'dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio':'click.wav'}
        self.project.write_text(json.dumps(self.doc))

    def test_actual_render_decode_and_observed_accounting(self):
        with patch.dict(os.environ,dict.fromkeys(FLAGS,'1')):
            res=diagnostic(self.project,self.root/'review',start=2,end=7,divisor=2,timeout=30)
        self.assertEqual(res['engine_flags'],dict.fromkeys(FLAGS,'1'))
        self.assertEqual(res['status'],'verified')
        observed=res['observed']
        self.assertGreater(observed['sample_count'],0)
        self.assertGreater(observed['peak_sampled_worker_rss_bytes'],0)
        self.assertEqual(observed['peak_sampled_aggregate_rss_bytes'],max(r['aggregate_rss_bytes'] for r in observed['samples']))
        for row in observed['samples']:
            self.assertEqual(row['aggregate_rss_bytes'],row['worker_rss_bytes']+row['descendant_rss_bytes'])
            self.assertGreaterEqual(row['processes_observed'],1)
        self.assertGreater(res['cpu_accounting']['aggregate_cpu_seconds'],0)
        self.assertGreater(res['cpu_accounting']['waited_children_user_seconds'],0)
        self.assertEqual(res['preview']['decoded_frames'],5)
        self.assertEqual(res['preview']['audio_timeline_samples'],20000)
        self.assertEqual(res['preview']['source_audio_window'],{'start_sample':8000,'end_sample':28000,'output_samples':20000})
        self.assertEqual(res['preview']['size'],[32,48])
        video=self.root/'review/preview.mp4'
        verified=verify_preview(self.project,video,start=2,end=7,divisor=2)
        self.assertEqual(verified['decoded_frames'],5)
        self.assertEqual(verified['audio_timeline_samples'],20000)
        direct=self.root/'direct.mp4'
        render_preview(self.project,direct,start=2,end=7,divisor=2)
        self.assertEqual(video.read_bytes(),direct.read_bytes())
        self.assertEqual(res['preview_file']['sha256'],hashlib.sha256(video.read_bytes()).hexdigest())
        self.assertEqual(res['diagnostic_sha256'],_digest({k:v for k,v in res.items() if k!='diagnostic_sha256'}))
        self.assertEqual(json.loads((self.root/'review/diagnostic.json').read_text()),res)
        self.assertEqual(set(p.name for p in (self.root/'review').iterdir()),{'diagnostic.json','preview.mp4'})
        with self.assertRaisesRegex(ValueError,'output exists'):
            diagnostic(self.project,self.root/'review',start=2,end=7)

    def test_worker_source_change_rejected_after_real_render(self):
        from anime_engine import rendering
        from anime_engine.render_diagnostic import _worker
        stage=self.root/'private-stage';stage.mkdir()
        actual=rendering.render
        def edit_after_render(*args,**kwargs):
            result=actual(*args,**kwargs)
            self.project.write_text(self.project.read_text()+'\n')
            return result
        # Exercise worker's real rendering and drift validation without
        # changing this unittest process's filesystem-size limit.
        with patch.object(rendering,'render',edit_after_render),patch('anime_engine.render_diagnostic.resource.setrlimit'):
            _worker(self.project,stage,0,3,2,0)
        result=json.loads((stage/'worker.json').read_text())
        self.assertEqual(result['status'],'blocked')
        self.assertIn('source changed',result['reason'])
        # Private staged output is never returned or published by diagnostic.
        self.assertNotIn('preview',result)

    def test_sampled_rss_guard_no_partial_artifact(self):
        res=diagnostic(self.project,self.root/'blocked',start=1,end=7,max_sampled_mib=1,timeout=30)
        self.assertEqual(res['status'],'blocked')
        self.assertEqual(res['reason'],'sampled_rss_exceeded')
        self.assertGreater(res['observed']['peak_sampled_aggregate_rss_bytes'],1024**2)
        self.assertNotIn('preview',res)
        self.assertFalse((self.root/'blocked').exists())
        self.assertFalse(any(self.root.glob('.render-diagnostic-*')))

    def test_validation_and_invalid_local_project(self):
        for kwargs in [dict(start=True,end=2),dict(start=0,end=121),dict(start=0,end=2,divisor=3),
                       dict(start=0,end=2,timeout=0),dict(start=0,end=2,max_sampled_mib=0)]:
            with self.assertRaises(ValueError):diagnostic(self.project,self.root/'bad',**kwargs)
        self.doc['shots'][0]['scene']='https://example.com/remote.json'
        self.project.write_text(json.dumps(self.doc))
        result=diagnostic(self.project,self.root/'bad',start=0,end=2)
        self.assertEqual(result['status'],'blocked')
        self.assertIn('relative',result['reason'])
        self.assertFalse((self.root/'bad').exists())
        link=self.root/'link.json';link.symlink_to(self.project)
        with self.assertRaises(ValueError):diagnostic(link,self.root/'bad',start=0,end=2)


if __name__=='__main__':unittest.main()
