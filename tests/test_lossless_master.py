"""Actual qtrle RGB/ARGB and normalized PCM exact decoded parity."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image,ImageDraw

from anime_engine.audio_mixer import sample_at,write_mix
from anime_engine.lossless_master import export,verify
from anime_engine.timeline import Project


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class LosslessMasterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        im=Image.new('RGBA',(24,24),(80,50,220,0));ImageDraw.Draw(im).rectangle((4,4,18,17),fill=(100,200,60,128));im.save(self.root/'art.png')
        for n,x,bg in [('a',2,'#11223300'),('b',9,'#384557')]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':bg},
                 'layers':[{'id':'art','asset':'art.png','transform':{'x':x,'y':8},'keyframes':[{'t':4/29,'x':x+11}]}]}
            (self.root/f'{n}.json').write_text(json.dumps(doc))
        raw=bytearray(48000)
        # Original nonmusical calibration clicks and unique boundary samples.
        for at in (300,2507,7311,8190,11923,13240,17881):raw[at*2:at*2+2]=(2000-at%517).to_bytes(2,'little',signed=True)
        self.pcm=bytes(raw)
        with wave.open(str(self.root/'click.wav'),'wb') as w:w.setparams((1,2,48000,0,'NONE',''));w.writeframes(raw)
        with wave.open(str(self.root/'second.wav'),'wb') as w:
            w.setparams((2,2,48000,0,'NONE',''));w.writeframes(b''.join(struct.pack('<hh',1000,-1200) if i in (2000,4211,8201) else b'\0'*4 for i in range(24000)))
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':'a','scene':'a.json','start':0,'end':6},
                           {'id':'b','scene':'b.json','start':0,'end':6,'dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio':'click.wav'}
        self.project.write_text(json.dumps(self.doc))
    def decode(self,movie,pixel):
        args=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(movie)]
        video=subprocess.check_output([*args,'-map','0:v:0','-vsync','0','-pix_fmt',pixel,'-f','rawvideo','-'])
        pcm=subprocess.check_output([*args,'-map','0:a:0','-f','s16le','-'])
        return video,pcm

    def test_rgba_hidden_color_and_fractional_pcm_padding_exact(self):
        target=self.root/'alpha'
        result=export(self.project,target,start=3,end=8,pixel_format='rgba')
        self.assertEqual(result['pixel_format'],'RGBA8')
        self.assertEqual(result['authored_nonopaque_frames'],3)
        self.assertEqual(result['verified']['video_time_base'],'1/1392000')
        self.assertEqual(result['verified']['decoded_frames'],5)
        self.assertEqual(result['verified']['decoded_audio_samples'],sample_at(5,29))
        self.assertEqual(result['audio']['relative_tail_adjustment_samples'],1)
        project=Project(self.project)
        expected=b''.join(project.frame(f).tobytes() for f in range(3,8))
        decoded,pcm=self.decode(target/'master.mov','rgba')
        self.assertEqual(decoded,expected)
        self.assertEqual(decoded[:4],bytes([17,34,51,0])) # hidden RGB preserved
        left,right=sample_at(3,29),sample_at(8,29)
        self.assertEqual(pcm,self.pcm[left*2:right*2]+b'\0\0')
        self.assertEqual(hashlib.sha256(pcm).hexdigest(),result['audio']['pcm_sha256'])
        self.assertTrue(verify(self.project,target)['valid'])
        self.assertEqual(set(p.name for p in target.iterdir()),{'master.mov','master.json'})
        with self.assertRaisesRegex(ValueError,'output exists'):export(self.project,target,start=3,end=8,pixel_format='rgba')

    def test_rgb_opaque_and_silent(self):
        del self.doc['audio'];self.project.write_text(json.dumps(self.doc))
        target=self.root/'rgb';result=export(self.project,target,start=6,end=10)
        self.assertEqual(result['authored_nonopaque_frames'],0)
        self.assertIsNone(result['audio']);self.assertIsNone(result['verified']['audio_codec'])
        p=Project(self.project)
        expected=b''.join(p.frame(f).convert('RGB').tobytes() for f in range(6,10))
        actual=subprocess.check_output(['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov',
                                        '-i',str(target/'master.mov'),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'])
        self.assertEqual(actual,expected)
        self.assertTrue(verify(self.project,target)['valid'])

    def test_overlapping_audio_clips_exact_pcm_trim(self):
        del self.doc['audio'];self.doc['audio_clips']=[
            {'id':'x','file':'click.wav','start':0,'end':9,'timeline_start':0,'gain':.4},
            {'id':'y','file':'second.wav','start':1,'end':5,'timeline_start':4,'gain':.3,'fade_in':1,'fade_out':1}]
        self.project.write_text(json.dumps(self.doc));target=self.root/'mix'
        result=export(self.project,target,start=1,end=9,pixel_format='rgba')
        self.assertEqual(result['audio']['kind'],'clips')
        self.assertEqual(result['audio']['channels'],2)
        self.assertEqual(result['audio']['relative_tail_adjustment_samples'],-1)
        p=Project(self.project);mix=self.root/'ordinary.wav'
        write_mix(p,mix,start_sample=sample_at(1,29),end_sample=sample_at(9,29))
        with wave.open(str(mix),'rb') as w:expected_pcm=w.readframes(w.getnframes())[:-4]
        rgb,pcm=self.decode(target/'master.mov','rgba')
        self.assertEqual(pcm,expected_pcm)
        self.assertEqual(rgb,b''.join(p.frame(f).tobytes() for f in range(1,9)))
        self.assertTrue(verify(self.project,target)['valid'])

    def test_reject_alpha_loss_invalid_caps_and_source_drift(self):
        with self.assertRaisesRegex(ValueError,'RGB master refuses'):
            export(self.project,self.root/'bad',start=3,end=8,pixel_format='rgb')
        self.assertFalse((self.root/'bad').exists())
        with self.assertRaises(ValueError):export(self.project,self.root/'bad',start=0,end=11)
        with patch('anime_engine.lossless_master.MAX_PIXELS',1000):
            with self.assertRaisesRegex(ValueError,'million native pixels'):export(self.project,self.root/'bad',start=6,end=8)
        with patch('anime_engine.lossless_master.MAX_MOVIE_BYTES',100):
            with self.assertRaises(ValueError):export(self.project,self.root/'bad',start=6,end=8)
        from anime_engine import lossless_master as mod
        original=mod._transfer_files
        def mutate(*args,**kwargs):
            self.project.write_text(self.project.read_text()+'\n')
            return original(*args,**kwargs)
        with patch.object(mod,'_transfer_files',mutate):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):export(self.project,self.root/'bad',start=6,end=8)
        self.assertFalse((self.root/'bad').exists())
        self.assertFalse(any(self.root.glob('.lossless-master-*')))

    def test_verify_rejects_changed_movie_report_source_and_symlink(self):
        target=self.root/'master';export(self.project,target,start=6,end=8)
        movie=target/'master.mov';before=movie.read_bytes();movie.write_bytes(before+b'x')
        with self.assertRaisesRegex(ValueError,'file hash changed'):verify(self.project,target)
        movie.write_bytes(before)
        original=self.project.read_bytes();self.project.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ValueError,'revision changed'):verify(self.project,target)
        self.project.write_bytes(original)
        movie.unlink();(self.root/'other.mov').write_bytes(before);movie.symlink_to(self.root/'other.mov')
        with self.assertRaises(OSError):verify(self.project,target)
        movie.unlink();movie.write_bytes(before)
        p=target/'master.json';r=json.loads(p.read_text());r['frames'][0]['alpha_extrema']=[1,1]
        p.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,'checksum'):verify(self.project,target)


if __name__=='__main__':unittest.main()
