"""Full independent local MP4 RGB and PCM equivalence, including mismatch."""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine import render_equivalence as eq
from anime_engine.audio_mixer import sample_at
from anime_engine.rendering import render_project


class RenderEquivalenceBoundsTests(unittest.TestCase):
    def test_native_story_and_exact_inclusive_caps(self):
        for frames,fps,width,height in ((238,24,1080,1920), (360,24,1080,1920),
                                        (150,10,100,100), (300,24,1600,1600)):
            with self.subTest(frames=frames,fps=fps,width=width,height=height):
                eq._bounds(SimpleNamespace(frames=frames,fps=fps,width=width,height=height))

    def test_each_cap_rejects_without_decoder(self):
        for frames,fps,width,height in ((361,30,32,32), (151,10,32,32),
                                        (300,24,1600,1601)):
            with self.subTest(frames=frames,fps=fps,width=width,height=height):
                with self.assertRaisesRegex(ValueError,'360 frames, 15 seconds or 768 million'):
                    eq._bounds(SimpleNamespace(frames=frames,fps=fps,width=width,height=height))


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class RenderEquivalenceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.src=self.root/'source';self.src.mkdir()
        Image.new('RGBA',(12,12),(30,190,90,200)).save(self.src/'art.png')
        for name,bg in [('a','#243955'),('b','#526648')]:
            (self.src/f'{name}.json').write_text(json.dumps({'version':1,
                'canvas':{'width':48,'height':64,'fps':29,'duration':6/29,'background':bg},
                'layers':[{'id':'art','asset':'art.png','transform':{'x':3,'y':6},
                           'keyframes':[{'t':3/29,'x':14.4}]}]}))
        self._wav(self.src/'click.wav',2200)
        self.project=self.src/'project.json'
        self.doc={'version':1,'canvas':{'width':48,'height':64,'fps':29},
                  'shots':[{'id':'a','scene':'a.json','start':1,'end':6},
                           {'id':'b','scene':'b.json','start':0,'end':6,'dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio':'click.wav'}
        self.project.write_text(json.dumps(self.doc))

    def _wav(self,path,amplitude):
        # Local original nonmusical calibration transients.
        with wave.open(str(path),'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''))
            w.writeframes(b''.join(int(amplitude-i%300).to_bytes(2,'little',signed=True) if i in (1205,4004,6305,8110,11921) else b'\0\0' for i in range(24000)))

    def _render_pair(self):
        a=self.root/'a.mp4';b=self.root/'b.mp4'
        render_project(self.project,a,cache_mib=0)
        with patch.dict(os.environ,{'ANIMEI_AFFINE_WINDOW':'1','ANIMEI_CACHE_SCAN_RESISTANT':'1',
                                    'ANIMEI_MESH_TEXTURE_WINDOW':'1','ANIMEI_FRAME_REUSE':'0'}):
            render_project(self.project,b,cache_mib=2)
        return a,b

    def test_full_exact_rgb_pcm_clock_independent_encoded_pair(self):
        a,b=self._render_pair()
        target=self.root/'comparison.json'
        result=eq.compare(self.project,a,b,target)
        c=result['comparison'];self.assertTrue(c['equivalent']);self.assertTrue(c['pcm_exact'])
        self.assertTrue(c['exact_track_clock']);self.assertEqual(c['different_video_frames'],[])
        self.assertEqual(result['baseline']['frames'],9)
        self.assertEqual(result['baseline']['pcm']['presentation_samples'],sample_at(9,29))
        cmd=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(a)]
        rgb=subprocess.check_output(cmd+['-map','0:v:0','-vsync','0','-pix_fmt','rgb24','-f','rawvideo','-'])
        pcm=subprocess.check_output(cmd+['-map','0:a:0','-f','s16le','-'])
        actual=result['baseline']
        self.assertEqual(len(rgb),9*48*64*3)
        self.assertEqual(actual['rgb']['sha256'],hashlib.sha256(rgb).hexdigest())
        self.assertEqual(actual['rgb']['frames'],[hashlib.sha256(rgb[i:i+48*64*3]).hexdigest() for i in range(0,len(rgb),48*64*3)])
        self.assertEqual(actual['pcm']['sha256'],hashlib.sha256(pcm).hexdigest())
        self.assertEqual(actual['pcm']['presentation_sha256'],hashlib.sha256(pcm[:sample_at(9,29)*2]).hexdigest())
        self.assertEqual(actual['pcm']['codec_padding_samples'],len(pcm)//2-sample_at(9,29))
        self.assertEqual(json.loads(target.read_text()),result)

    def test_valid_different_visual_and_audio_report_negative_equivalence(self):
        a=self.root/'baseline.mp4';render_project(self.project,a)
        other=self.root/'other';shutil.copytree(self.src,other)
        scene=other/'b.json';doc=json.loads(scene.read_text());doc['canvas']['background']='#ff3300';scene.write_text(json.dumps(doc))
        b=self.root/'visual.mp4';render_project(other/'project.json',b)
        r=eq.compare(self.project,a,b,self.root/'visual.json')['comparison']
        self.assertFalse(r['equivalent']);self.assertFalse(r['rgb_exact'])
        self.assertTrue(r['pcm_exact']);self.assertTrue(r['exact_track_clock'])
        self.assertTrue(set(range(3,9))<=set(r['different_video_frames']))
        scene.write_bytes((self.src/'b.json').read_bytes());self._wav(other/'click.wav',-2100)
        audio=self.root/'audio.mp4';render_project(other/'project.json',audio)
        r=eq.compare(self.project,a,audio,self.root/'audio.json')['comparison']
        self.assertFalse(r['equivalent']);self.assertTrue(r['rgb_exact'])
        self.assertFalse(r['pcm_exact']);self.assertFalse(r['presentation_pcm_exact'])
        cli=subprocess.run([os.sys.executable,'-m','anime_engine.render_equivalence',str(self.project),
                            '--baseline',str(a),'--candidate',str(audio),'--out',str(self.root/'cli.json')],
                           capture_output=True,text=True)
        self.assertEqual(cli.returncode,3);self.assertFalse(json.loads(cli.stdout)['equivalent'])

    def test_silent_caps_symlink_same_input_and_drift_fail_closed(self):
        del self.doc['audio'];self.project.write_text(json.dumps(self.doc))
        a,b=self._render_pair();target=self.root/'silence.json'
        r=eq.compare(self.project,a,b,target)
        self.assertTrue(r['comparison']['equivalent']);self.assertIsNone(r['comparison']['pcm_exact'])
        self.assertIsNone(r['baseline']['pcm'])
        with self.assertRaises(ValueError):eq.compare(self.project,a,b,target)
        bad=self.root/'bad.json'
        with self.assertRaisesRegex(ValueError,'same inode'):eq.compare(self.project,a,a,bad)
        link=self.root/'link.mp4';link.symlink_to(b)
        with self.assertRaises(ValueError):eq.compare(self.project,a,link,bad)
        with patch.object(eq,'MAX_PIXELS',1):
            with self.assertRaisesRegex(ValueError,'768 million'):eq.compare(self.project,a,b,bad)
        with patch.object(eq,'MAX_MP4_BYTES',1):
            with self.assertRaisesRegex(ValueError,'byte cap'):eq.compare(self.project,a,b,bad)
        original=eq._transfer_files
        def drift(*args,**kwargs):
            self.project.write_text(self.project.read_text()+'\n')
            return original(*args,**kwargs)
        with patch.object(eq,'_transfer_files',drift):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):eq.compare(self.project,a,b,bad)
        self.assertFalse(bad.exists());self.assertFalse(any(self.root.glob('.render-equivalence-*')))


if __name__=='__main__':unittest.main()
