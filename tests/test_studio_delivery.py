"""One source revision, independently checked native, review and optional backup."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine import studio_delivery as delivery
from anime_engine.audio_mixer import sample_at,write_mix
from anime_engine.preview import render_preview
from anime_engine.project_bundle import restore
from anime_engine.project_history import _digest
from anime_engine.timeline import Project


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class StudioDeliveryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.src=self.root/'original';self.src.mkdir()
        Image.new('RGBA',(16,16),(60,220,150,128)).save(self.src/'art.png')
        for name,bg in [('a','#243955'),('b','#739658')]:
            (self.src/f'{name}.json').write_text(json.dumps({'version':1,
                'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':bg},
                'layers':[{'id':'shape','asset':'art.png','transform':{'x':8,'y':12},
                           'keyframes':[{'t':4/29,'x':20}]}]}))
        for name,ch in [('click',1),('second',2)]:
            with wave.open(str(self.src/f'{name}.wav'),'wb') as w:
                w.setparams((ch,2,48000,0,'NONE',''))
                # Original irregular calibration pulses; not music.
                w.writeframes(b''.join((int(3000-i%517).to_bytes(2,'little',signed=True)*ch if i in (400,5130,8192,13573) else b'\0'*(2*ch)) for i in range(24000)))
        self.project=self.src/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':'a','scene':'a.json','start':0,'end':6},
                           {'id':'b','scene':'b.json','start':0,'end':6,'dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio_clips':[{'id':'a','file':'click.wav','start':0,'end':8,'timeline_start':0,'gain':.4},
                                 {'id':'b','file':'second.wav','start':1,'end':5,'timeline_start':4,'gain':.3,'fade_in':1,'fade_out':1}]}
        self.project.write_text(json.dumps(self.doc))

    def test_portable_backup_exact_fractional_native_and_review_decode(self):
        target=self.root/'delivery'
        result=delivery.export(self.project,target,start=1,end=9,divisor=2,include_source=True)
        self.assertEqual(result['range']['duration'],[8,29])
        self.assertEqual(result['range']['size'],[64,96])
        p=result['preview']['verification'];self.assertEqual(p['size'],[32,48])
        self.assertEqual(p['decoded_frames'],8)
        self.assertEqual(p['audio_timeline_samples'],sample_at(8,29))
        self.assertEqual(result['editor']['verified']['decoded_audio_samples'],sample_at(8,29))
        self.assertEqual(result['backup']['files'],6)
        project=Project(self.project)
        native=target/'editor/master/master.mov'
        cmd=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(native)]
        rgb=subprocess.check_output(cmd+['-map','0:v:0','-vsync','0','-pix_fmt','rgb24','-f','rawvideo','-'])
        self.assertEqual(rgb,b''.join(project.frame(f).convert('RGB').tobytes() for f in range(1,9)))
        pcm=subprocess.check_output(cmd+['-map','0:a:0','-f','s16le','-'])
        ordinary=self.root/'mix.wav';write_mix(project,ordinary,start_sample=sample_at(1,29),end_sample=sample_at(9,29))
        with wave.open(str(ordinary),'rb') as w:self.assertEqual(pcm,w.readframes(w.getnframes())[:-4])
        self.assertEqual(len(pcm),sample_at(8,29)*4)
        moved=self.root/'moved';target.rename(moved)
        self.src.rename(self.root/'source-removed')
        check=delivery.verify(moved)
        self.assertTrue(check['valid']);self.assertTrue(check['preview_reproduced_decoded_bytes'])
        restored=self.root/'restored-original';restore(moved/'source.zip',restored)
        for name,meta in result['source']['files'].items():
            self.assertEqual(hashlib.sha256((restored/name).read_bytes()).hexdigest(),meta['sha256'])
        self.assertTrue(delivery.verify(moved,source=restored/'project.json')['valid'])

    def test_no_backup_explicit_source_rgba_silent_and_stale_rejection(self):
        del self.doc['audio_clips'];self.project.write_text(json.dumps(self.doc))
        path=self.src/'a.json';data=json.loads(path.read_text());data['canvas']['background']='#24395500';path.write_text(json.dumps(data))
        target=self.root/'alpha'
        r=delivery.export(self.project,target,start=0,end=3,divisor=4,pixel_format='rgba')
        self.assertFalse((target/'source.zip').exists());self.assertIsNone(r['backup'])
        self.assertEqual(r['editor']['alpha_mode'],'straight_authored')
        self.assertIsNone(r['preview']['decoded_pcm16'])
        self.assertTrue(delivery.verify(target,source=self.project)['valid'])
        with self.assertRaisesRegex(ValueError,'explicit project'):delivery.verify(target)
        self.project.write_text(self.project.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'source revision changed'):delivery.verify(target,source=self.project)

    def test_forged_same_duration_preview_and_integrity_rejected(self):
        target=self.root/'delivery';delivery.export(self.project,target,start=3,end=6,divisor=2)
        with self.assertRaisesRegex(ValueError,'output exists'):delivery.export(self.project,target,start=3,end=6)
        # A substituted valid same-clock MP4, coherently rehashed in report,
        # must still fail independent decoded preview reproduction.
        other=self.root/'other';shutil.copytree(self.src,other)
        path=other/'a.json';doc=json.loads(path.read_text());doc['canvas']['background']='#ff3333';path.write_text(json.dumps(doc))
        wrong=self.root/'wrong.mp4';render_preview(other/'project.json',wrong,start=3,end=6,divisor=2)
        movie=target/'preview.mp4';old=movie.read_bytes();movie.write_bytes(wrong.read_bytes())
        report=target/'delivery.json';original=report.read_bytes();r=json.loads(original)
        r['files']['preview.mp4']={'bytes':movie.stat().st_size,'sha256':hashlib.sha256(movie.read_bytes()).hexdigest()}
        r['preview']=delivery._preview(other/'project.json',movie,3,6,2)
        r['sha256']=_digest({k:v for k,v in r.items() if k!='sha256'})
        report.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,'preview decoded content differs'):delivery.verify(target,source=self.project)
        report.write_bytes(original)
        with self.assertRaisesRegex(ValueError,'artifact bytes changed'):delivery.verify(target,source=self.project)
        movie.unlink();p=self.root/'outside.mp4';p.write_bytes(old);movie.symlink_to(p)
        with self.assertRaises(OSError):delivery.verify(target,source=self.project)

    def test_atomic_failure_caps_and_source_change(self):
        target=self.root/'bad'
        with patch('anime_engine.studio_delivery.MAX_PREVIEW_BYTES',50):
            with self.assertRaisesRegex(ValueError,'byte cap'):delivery.export(self.project,target,start=0,end=3)
        self.assertFalse(target.exists())
        with patch('anime_engine.lossless_master.MAX_PIXELS',50):
            with self.assertRaisesRegex(ValueError,'million native pixels'):delivery.export(self.project,target,start=0,end=3)
        self.assertFalse(target.exists())
        # Change the original after successful independent rendering from the
        # private snapshot. Final source guard must refuse publication.
        original=delivery._transfer_files
        def stale(*a,**kw):
            if a[0]==self.src:self.project.write_text(self.project.read_text()+'\n')
            return original(*a,**kw)
        with patch('anime_engine.studio_delivery._transfer_files',stale):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):delivery.export(self.project,target,start=0,end=3)
        self.assertFalse(target.exists());self.assertFalse(any(self.root.glob('.studio-delivery-*')))

if __name__=='__main__':unittest.main()
