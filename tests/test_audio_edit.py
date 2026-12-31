"""Actual non-destructive audio timing edits, exact mix and guarded closure."""
import copy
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

from PIL import Image, ImageDraw

from anime_engine.audio_edit import plan, apply, verify, main, REVIEW
from anime_engine.audio_mixer import sample_at, write_mix
from anime_engine.project_history import _digest
from anime_engine.rendering import render_project, verify_project_mp4
from anime_engine.timeline import Project


class AudioEditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((4,5,19,20),fill='#d06b43');im.save(self.root/'art.png')
        for n,offset in [('a',0),('b',8)]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':'#172431'},
                 'layers':[{'id':'art','asset':'art.png','transform':{'x':offset,'y':8},'keyframes':[{'t':4/29,'x':offset+7}]}]}
            (self.root/f'{n}.json').write_text(json.dumps(doc))
        for name,channels,values in [('first.wav',1,(1000,)),('second.wav',2,(2000,-1000))]:
            with wave.open(str(self.root/name),'wb') as stream:
                stream.setparams((channels,2,48000,0,'NONE',''));stream.writeframes(struct.pack('<'+'h'*channels,*values)*24000)
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':'a','scene':'a.json'},{'id':'b','scene':'b.json','dissolve':2,'dissolve_alpha':'premultiplied'}],
                  'audio_clips':[{'id':'a','file':'first.wav','start':0,'end':8,'timeline_start':0,'gain':.4},
                                 {'id':'b','file':'second.wav','start':1,'end':5,'timeline_start':4,'gain':.3}]}
        self.project.write_text(json.dumps(self.doc))
        self.request=self.root/'request.json'
        self.edit={'version':1,'edits':[{'id':'b','set':{'start':2,'end':6,'timeline_start':5,'gain':.2,'fade_in':1,'fade_out':1}}],'review_range':[0,10]}
        self.request.write_text(json.dumps(self.edit))
    def request_doc(self,value):
        self.request.write_text(json.dumps(value))
    def create(self):
        result=plan(self.project,self.request,self.root/'plan')
        applied=apply(self.project,self.request,self.root/'plan/plan.json',self.root/'revised')
        return result,applied,Path(applied['project'])
    def test_exact_pcm_portable_closure_and_no_visual_change(self):
        source_hash=hashlib.sha256(self.project.read_bytes()).hexdigest()
        result,applied,dest=self.create()
        self.assertEqual(result['sha256'],_digest({k:v for k,v in result.items() if k!='sha256'}))
        self.assertEqual(result['affected_project_frame_ranges'],[[4,9]])
        self.assertEqual(result['audition']['end_sample'],sample_at(10,29))
        self.assertEqual(result['clip_after'][1]['source_start_sample'],sample_at(2,29))
        self.assertEqual(result['clip_after'][1]['timeline_start_sample'],sample_at(5,29))
        self.assertEqual(result['clip_before'][0],result['clip_after'][0])
        self.assertEqual(hashlib.sha256(self.project.read_bytes()).hexdigest(),source_hash)
        self.assertEqual(json.loads(dest.read_text())['shots'],self.doc['shots'])
        self.assertEqual(json.loads(dest.read_text())['audio_clips'][0],self.doc['audio_clips'][0])
        old,new=Project(self.project),Project(dest)
        self.assertEqual(old.frames,new.frames)
        for frame in range(old.frames):
            self.assertEqual(old.frame(frame).tobytes(),new.frame(frame).tobytes())
        for name,project in [('before',old),('after',new)]:
            saved=self.root/'plan'/f'{name}.wav'
            standalone=self.root/f'{name}-ordinary.wav';write_mix(project,standalone)
            self.assertEqual(saved.read_bytes(),standalone.read_bytes())
            self.assertEqual(saved.read_bytes(),(dest.parent/REVIEW/f'{name}.wav').read_bytes())
            with wave.open(str(saved),'rb') as w:
                self.assertEqual((w.getnchannels(),w.getframerate(),w.getnframes()),(2,48000,sample_at(10,29)))
        # Exact hand-check at full-gain overlap, independent of mixer.
        def at(name,sample):
            with wave.open(str(self.root/'plan'/f'{name}.wav'),'rb') as w:
                w.setpos(sample);return struct.unpack('<hh',w.readframes(1))
        self.assertEqual(at('before',sample_at(6,29)),(1000,100))
        self.assertEqual(at('after',sample_at(6,29)),(800,200))
        self.assertEqual(at('before',sample_at(2,29)),at('after',sample_at(2,29)))
        self.assertEqual(at('after',sample_at(5,29)),(400,400)) # fade starts at zero contribution
        self.assertEqual(at('after',sample_at(9,29)-1),(0,0)) # fade ends at zero
        self.assertTrue(any(r['changed_stereo_sample_pairs'] for r in result['audition']['difference']))
        self.assertTrue(all(r['changed_stereo_sample_pairs']==0 for r in result['audition']['difference'] if r['frame']<4 or r['frame']>=9))
        self.assertTrue(verify(dest.parent)['valid'])
        # Every dependency (art and original PCM) is the exact copied byte set.
        self.assertEqual({k:v for k,v in result['source']['files'].items() if k!='project.json'},
                         {k:v for k,v in result['output']['files'].items() if k!='project.json'})
        for name in result['output']['files']:
            self.assertEqual(hashlib.sha256((dest.parent/name).read_bytes()).hexdigest(),result['output']['files'][name]['sha256'])
        with self.assertRaisesRegex(ValueError,'output exists'):
            apply(self.project,self.request,self.root/'plan/plan.json',dest.parent)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_actual_full_aac_decode_and_identical_decoded_video(self):
        _,_,dest=self.create()
        pixels=[];audio=[]
        for n,path in [('old',self.project),('new',dest)]:
            out=self.root/f'{n}.mp4';render_project(path,out)
            v=verify_project_mp4(path,out)
            self.assertEqual(v['decoded_frames'],10)
            self.assertEqual(v['audio_timeline_samples'],sample_at(10,29))
            args=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(out)]
            pix=subprocess.check_output([*args,'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'])
            self.assertEqual(len(pix),10*64*96*3);pixels.append(pix)
            pcm=subprocess.check_output([*args,'-map','0:a:0','-f','s16le','-'])
            self.assertEqual(len(pcm)//4,v['decoded_audio_samples']);audio.append(pcm)
        self.assertEqual(pixels[0],pixels[1]);self.assertNotEqual(audio[0],audio[1])

    def test_reject_invalid_and_noop_edits(self):
        for edit in [
            {'id':'b','set':{'file':'first.wav'}},{'id':'unknown','set':{'gain':.2}},
            {'id':'b','set':{'gain':.3}},{'id':'b','set':{'gain':.8}},
            {'id':'b','set':{'end':500}},{'id':'b','set':{'timeline_start':9}},
            {'id':'b','set':{'fade_in':4,'fade_out':1}},{'id':'b','set':{'gain':True}},
        ]:
            bad=copy.deepcopy(self.edit);bad['edits']=[edit];self.request_doc(bad)
            with self.assertRaises(ValueError):plan(self.project,self.request,self.root/'bad')
            self.assertFalse((self.root/'bad').exists())
        bad=copy.deepcopy(self.edit);bad['edits']*=2;self.request_doc(bad)
        with self.assertRaisesRegex(ValueError,'unique existing clip'):plan(self.project,self.request,self.root/'bad')
        bad=copy.deepcopy(self.edit);bad['review_range']=[0,11];self.request_doc(bad)
        with self.assertRaises(ValueError):plan(self.project,self.request,self.root/'bad')
        self.request_doc(self.edit)
        del self.doc['audio_clips'];self.doc['audio']='first.wav';self.project.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError,'existing project audio_clips'):plan(self.project,self.request,self.root/'bad')

    def test_stale_request_source_or_audition_refuses(self):
        plan(self.project,self.request,self.root/'plan')
        original=self.request.read_text();self.request.write_text(original+'\n')
        with self.assertRaisesRegex(ValueError,'no longer matches'):
            apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        self.request.write_text(original)
        original_scene=(self.root/'a.json').read_bytes();(self.root/'a.json').write_bytes(original_scene+b'\n')
        with self.assertRaisesRegex(ValueError,'no longer matches'):
            apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        (self.root/'a.json').write_bytes(original_scene)
        wav=self.root/'plan/before.wav';old=wav.read_bytes();wav.write_bytes(old[:-1]+bytes([old[-1]^1]))
        with self.assertRaisesRegex(ValueError,'changed since preflight'):
            apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        self.assertFalse((self.root/'bad').exists())

    def test_verify_tamper_and_containment(self):
        _,_,dest=self.create()
        wav=dest.parent/REVIEW/'after.wav';original=wav.read_bytes();wav.write_bytes(original[:-1]+bytes([original[-1]^1]))
        with self.assertRaisesRegex(ValueError,'changed since preflight'):verify(dest.parent)
        wav.write_bytes(original)
        report=dest.parent/REVIEW/'plan.json';data=json.loads(report.read_text());data['clip_after'][0]['gain']=.1
        report.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'checksum'):verify(dest.parent)
        link=self.root/'link.json';link.symlink_to(self.project)
        with self.assertRaises(ValueError):plan(link,self.request,self.root/'bad')
        (self.root/'art.png').unlink();(self.root/'art.png').symlink_to(dest.parent/'art.png')
        with self.assertRaises(OSError):plan(self.project,self.request,self.root/'bad')

    def test_drift_between_plan_and_publish(self):
        from anime_engine import audio_edit as module
        original=module._guard
        def mutate(*args):
            self.request.write_text(self.request.read_text()+'\n')
            return original(*args)
        with patch.object(module,'_guard',mutate):
            with self.assertRaisesRegex(ValueError,'request changed'):
                plan(self.project,self.request,self.root/'bad')
        self.assertFalse((self.root/'bad').exists())
        self.assertFalse(any(self.root.glob('.audio-edit-*')))


if __name__=='__main__':unittest.main()
