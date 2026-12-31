"""Exact cue-sheet and independently decoded portable editor handoff."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave

from PIL import Image

from anime_engine import editor_handoff as handoff, lossless_master as master
from anime_engine.audio_mixer import sample_at, write_mix
from anime_engine.project_history import _digest
from anime_engine.timeline import Project


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class EditorHandoffTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        Image.new('RGBA',(16,16),(70,200,55,100)).save(self.root/'art.png')
        for name,bg in [('a','#11223300'),('b','#445566'),('c','#667788')]:
            (self.root/f'{name}.json').write_text(json.dumps({'version':1,
                'canvas':{'width':32,'height':48,'fps':29,'duration':6/29,'background':bg},
                'layers':[{'id':'mark','asset':'art.png','transform':{'x':2,'y':5}}]}))
        for name,ch in [('click',1),('second',2)]:
            # Original calibration pulses, not music.
            with wave.open(str(self.root/f'{name}.wav'),'wb') as w:
                w.setparams((ch,2,48000,0,'NONE',''))
                w.writeframes(b''.join((int(1750-i%71).to_bytes(2,'little',signed=True)*ch if i in (1741,5100,8114,9302,14022) else b'\0'*(2*ch)) for i in range(24000)))
        self.source=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':32,'height':48,'fps':29},
                  'shots':[{'id':'first','scene':'a.json','start':1,'end':6},
                           {'id':'second','scene':'b.json','start':0,'end':5,'dissolve':2,'dissolve_alpha':'premultiplied'},
                           {'id':'third','scene':'c.json','start':0,'end':4}],
                  'audio_clips':[{'id':'click','file':'click.wav','start':0,'end':9,'timeline_start':0,'gain':.4},
                                 {'id':'next','file':'second.wav','start':1,'end':5,'timeline_start':4,'gain':.3,'fade_in':1,'fade_out':1}]}
        self.write_source()

    def write_source(self):self.source.write_text(json.dumps(self.doc))

    def test_actual_portable_mapping_fractional_pcm_and_dissolve(self):
        origin=self.root/'master';target=self.root/'handoff'
        report=master.export(self.source,origin,start=1,end=9,pixel_format='rgba')
        result=handoff.export(self.source,origin,target)
        self.assertEqual(result['range']['duration'],[8,29])
        self.assertEqual(result['range']['first_project_time'],[1,29])
        self.assertEqual(result['frames'][2]['contributors'],[
            {'shot_id':'first','source_frame':4,'weight':[2,3]},
            {'shot_id':'second','source_frame':0,'weight':[1,3]}])
        self.assertEqual(result['frames'][3]['contributors'][0]['weight'],[1,3])
        self.assertEqual(result['frames'][2]['dissolve_alpha'],'premultiplied')
        self.assertEqual(result['shots'][0]['selected_source_frames'],[2,6])
        self.assertEqual(result['shots'][2]['selected_movie_frames'],[7,8])
        markers={(m['kind'],m['id'],m['project_frame']) for m in result['markers']}
        self.assertIn(('dissolve_start','second',3),markers)
        self.assertIn(('dissolve_end_exclusive','second',5),markers)
        self.assertIn(('hard_cut','third',8),markers)
        self.assertIn(('range_end_exclusive','range',9),markers)
        self.assertEqual(result['audio']['range_tail_removed_samples'],1)
        self.assertEqual(result['audio']['source_window'],[sample_at(1,29),sample_at(9,29)])
        self.assertEqual(result['audio']['clips'][0]['selected_source_samples'],
                         [sample_at(1,29),sample_at(9,29)-1])
        self.assertEqual(result['audio']['clips'][1]['fade_position_samples'],
                         [0,sample_at(8,29)-sample_at(4,29)])
        self.assertEqual(result['audio']['pcm_sha256'],report['audio']['pcm_sha256'])
        with (target/handoff.FRAMES).open(newline='') as stream:rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),10)
        self.assertEqual([(x['shot_id'],x['source_frame']) for x in rows if x['project_frame']=='3'],
                         [('first','4'),('second','0')])
        self.assertEqual((target/'master/master.mov').read_bytes(),(origin/'master.mov').read_bytes())
        # Actual independent decoder checks exact baked RGB/A and mixed PCM.
        cmd=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(target/'master/master.mov')]
        raw=subprocess.check_output(cmd+['-map','0:v:0','-vsync','0','-pix_fmt','rgba','-f','rawvideo','-'])
        project=Project(self.source)
        self.assertEqual(raw,b''.join(project.frame(f).tobytes() for f in range(1,9)))
        pcm=subprocess.check_output(cmd+['-map','0:a:0','-f','s16le','-'])
        self.assertEqual(len(pcm),sample_at(8,29)*4)
        self.assertEqual(hashlib.sha256(pcm).hexdigest(),result['audio']['pcm_sha256'])
        ordinary=self.root/'mix.wav';write_mix(project,ordinary,start_sample=sample_at(1,29),end_sample=sample_at(9,29))
        with wave.open(str(ordinary),'rb') as w:self.assertEqual(pcm,w.readframes(w.getnframes())[:-4])
        moved=self.root/'moved';target.rename(moved)
        shutil.rmtree(origin)
        self.assertTrue(handoff.verify(self.source,moved)['valid'])

    def test_silent_and_master_audio_and_relative_tail(self):
        del self.doc['audio_clips'];self.write_source()
        m=self.root/'silent';master.export(self.source,m,start=5,end=8)
        r=handoff.export(self.source,m,self.root/'silent-package')
        self.assertIsNone(r['audio']);self.assertEqual(r['media']['verified']['decoded_audio_samples'],None)
        self.doc['audio']='click.wav';self.write_source()
        m=self.root/'audio';master.export(self.source,m,start=3,end=8,pixel_format='rgba')
        r=handoff.export(self.source,m,self.root/'audio-package')
        self.assertEqual(r['audio']['master_file'],'click.wav')
        self.assertEqual(r['audio']['clips'],[])
        self.assertEqual(r['audio']['range_tail_zero_samples'],1)
        self.assertEqual(r['audio']['material_movie_samples'],[0,sample_at(8,29)-sample_at(3,29)])

    def test_fail_closed_for_forged_metadata_csv_corrupt_master_and_source(self):
        origin=self.root/'master';target=self.root/'handoff'
        master.export(self.source,origin,start=5,end=7)
        handoff.export(self.source,origin,target)
        with self.assertRaisesRegex(ValueError,'output exists'):handoff.export(self.source,origin,target)
        csvpath=target/handoff.FRAMES;old=csvpath.read_bytes();csvpath.write_bytes(old+b'bad')
        with self.assertRaisesRegex(ValueError,'CSV changed'):handoff.verify(self.source,target)
        csvpath.unlink();alternative=self.root/'external.csv';alternative.write_bytes(old);csvpath.symlink_to(alternative)
        with self.assertRaises(OSError):handoff.verify(self.source,target)
        csvpath.unlink();csvpath.write_bytes(old)
        path=target/handoff.REPORT;old=path.read_text();doc=json.loads(old)
        doc['frames'][0]['contributors'][0]['source_frame']+=1
        doc['sha256']=_digest({k:v for k,v in doc.items() if k!='sha256'})
        path.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError,'metadata differs'):handoff.verify(self.source,target)
        path.write_text(old)
        old=self.source.read_text();self.source.write_text(old+'\n')
        with self.assertRaisesRegex(ValueError,'revision changed'):handoff.verify(self.source,target)
        self.source.write_text(old)
        movie=origin/master.MOVIE;movie.write_bytes(movie.read_bytes()+b'invalid')
        with self.assertRaisesRegex(ValueError,'file hash changed'):handoff.export(self.source,origin,self.root/'bad')
        self.assertFalse((self.root/'bad').exists())
        self.assertFalse(any(self.root.glob('.editor-handoff-*')))

if __name__=='__main__':unittest.main()
