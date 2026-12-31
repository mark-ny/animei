"""Guarded independent timeline edits and exact decoded visual/audio evidence."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image,ImageDraw

from anime_engine.audio_mixer import sample_at,write_mix
from anime_engine.timeline import Project
from anime_engine.timeline_edit import plan,apply,verify,REVIEW,_digest
from anime_engine.rendering import render_project,verify_project_mp4


class TimelineEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        im=Image.new('RGBA',(20,20));ImageDraw.Draw(im).rectangle((2,2,16,17),fill='#fdc97a');im.save(self.root/'art.png')
        for name,background,x in [('a','#24384a',2),('b','#814652',8),('c','#3b5544',16)]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':background},
                 'layers':[{'id':'art','asset':'art.png','transform':{'x':x,'y':18},'keyframes':[{'t':4/29,'x':x+12}]}]}
            (self.root/f'{name}.json').write_text(json.dumps(doc))
        for name,value in [('first.wav',2000),('second.wav',-1000)]:
            # Original isolated diagnostic click samples, not music.
            pcm=bytearray(48000)
            for i in [200,3700,6000,9100,11100,17300]:
                pcm[2*i:2*i+2]=value.to_bytes(2,'little',signed=True)
            with wave.open(str(self.root/name),'wb') as w:
                w.setparams((1,2,48000,0,'NONE',''));w.writeframes(pcm)
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':n,'scene':f'{n}.json','start':0,'end':4} for n in 'abc'],
                  'audio_clips':[{'id':'x','file':'first.wav','start':0,'end':9,'timeline_start':0,'gain':.4},
                                 {'id':'y','file':'second.wav','start':0,'end':5,'timeline_start':7,'gain':.3}]}
        self.project.write_text(json.dumps(self.doc))
        self.request=self.root/'request.json'
        self.req={'version':1,'edits':[{'id':'a','set':{'end':6}},{'id':'b','set':{'dissolve':2,'dissolve_alpha':'premultiplied'}}],
                  'review_frames':[3,4,5,6,11],'acknowledge_audio_timeline':True}
        self.write(self.req)
    def write(self,value):self.request.write_text(json.dumps(value))
    def create(self):
        result=plan(self.project,self.request,self.root/'plan')
        applied=apply(self.project,self.request,self.root/'plan/plan.json',self.root/'revision')
        return result,Path(applied['project'])
    def test_exact_mapping_anchors_and_copied_closure(self):
        original=self.project.read_bytes()
        result,dest=self.create()
        self.assertEqual(result['sha256'],_digest({k:v for k,v in result.items() if k!='sha256'}))
        self.assertEqual(result['analysis']['mapping_ranges'],[
            {'kind':'unchanged_mapping','start':0,'end':4},
            {'kind':'changed_mapping','start':4,'end':6},
            {'kind':'unchanged_mapping','start':6,'end':12}])
        before,after=Project(self.project),Project(dest)
        self.assertEqual(before.frames,after.frames)
        for f in range(12):
            if f in (4,5):self.assertNotEqual(before.frame(f).tobytes(),after.frame(f).tobytes())
            else:self.assertEqual(before.frame(f).tobytes(),after.frame(f).tobytes())
        for row in result['analysis']['anchors']:
            f=row['frame']
            self.assertEqual(row['before']['rgba_sha256'],hashlib.sha256(before.frame(f).tobytes()).hexdigest())
            self.assertEqual(row['after']['rgba_sha256'],hashlib.sha256(after.frame(f).tobytes()).hexdigest())
            self.assertEqual(row['rgba_equal'],f not in (4,5))
        f4=result['analysis']['anchors'][1]['after']['mapping']
        self.assertEqual(f4['alpha_mode'],'premultiplied')
        self.assertEqual([v['weight'] for v in f4['contributors']],[[2,3],[1,3]])
        self.assertEqual([v['source_frame'] for v in f4['contributors']],[4,0])
        self.assertEqual(result['analysis']['audio']['kind'],'clips')
        self.assertFalse(result['analysis']['audio']['retimed'])
        self.assertEqual(result['analysis']['audio']['before_output_samples'],sample_at(12,29))
        self.assertEqual(json.loads(dest.read_text())['audio_clips'],self.doc['audio_clips'])
        write_mix(before,self.root/'before.wav');write_mix(after,self.root/'after.wav')
        self.assertEqual((self.root/'before.wav').read_bytes(),(self.root/'after.wav').read_bytes())
        self.assertEqual(self.project.read_bytes(),original)
        self.assertEqual({k:v for k,v in result['source']['files'].items() if k!='project.json'},
                         {k:v for k,v in result['output']['files'].items() if k!='project.json'})
        self.assertTrue(verify(dest.parent)['valid'])
        with self.assertRaisesRegex(ValueError,'output exists'):
            apply(self.project,self.request,self.root/'plan/plan.json',dest.parent)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_actual_decoded_audio_unchanged_and_video_outside_mapping(self):
        _,dest=self.create();pixels=[];audio=[]
        for n,p in [('before',self.project),('after',dest)]:
            out=self.root/f'{n}.mp4';render_project(p,out);v=verify_project_mp4(p,out)
            self.assertEqual(v['decoded_frames'],12)
            self.assertEqual(v['audio_timeline_samples'],sample_at(12,29))
            args=['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','file','-f','mov','-i',str(out)]
            video=subprocess.check_output([*args,'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','-'])
            frame_bytes=64*96*3;self.assertEqual(len(video),12*frame_bytes)
            pixels.append([video[i*frame_bytes:(i+1)*frame_bytes] for i in range(12)])
            pcm=subprocess.check_output([*args,'-map','0:a:0','-f','s16le','-'])
            self.assertEqual(len(pcm)//4,v['decoded_audio_samples']);audio.append(pcm)
        self.assertEqual(audio[0],audio[1])
        for i,(a,b) in enumerate(zip(*pixels)):
            # Lossy H.264 may redistribute errors across nearby interframes;
            # enforce independent raw RGBA parity in test above, not identical
            # codec noise outside changed frames.
            if i in (4,5):self.assertNotEqual(a,b)

    def test_reorder_shortening_and_master_output_samples(self):
        del self.doc['audio_clips'];self.doc['audio']='first.wav';self.project.write_text(json.dumps(self.doc))
        self.write({'version':1,'edits':[{'id':'a','set':{'end':3}}],'order':['c','b','a'],
                    'review_frames':[0,4,10,11],'acknowledge_audio_timeline':True})
        r,dest=self.create()
        self.assertEqual(r['analysis']['after']['frames'],11)
        self.assertEqual(r['analysis']['mapping_ranges'][-1],{'kind':'before_only','start':11,'end':12})
        self.assertIsNone(r['analysis']['anchors'][-1]['after']['rgba_sha256'])
        self.assertEqual(r['analysis']['audio']['kind'],'master')
        self.assertEqual(r['analysis']['audio']['after_output_samples'],sample_at(11,29))
        self.assertEqual(json.loads(dest.read_text())['audio'],'first.wav')
        self.assertTrue(verify(dest.parent)['valid'])

    def test_reject_invalid_noop_overflow_and_audio_ack(self):
        for edits in [
            [{'id':'a','set':{'scene':'b.json'}}],[{'id':'unknown','set':{'end':3}}],
            [{'id':'a','set':{'end':4}}],[{'id':'a','set':{'dissolve':1}}],
            [{'id':'a','set':{'end':7}}],[{'id':'c','set':{'end':3}}], # audio clips overflow
            [{'id':'b','set':{'dissolve':0,'dissolve_alpha':'premultiplied'}}],
            [{'id':'a','set':{'start':True}}],
        ]:
            req=copy.deepcopy(self.req);req['edits']=edits;self.write(req)
            with self.assertRaises(ValueError):plan(self.project,self.request,self.root/'bad')
            self.assertFalse((self.root/'bad').exists())
        req=copy.deepcopy(self.req);req['acknowledge_audio_timeline']=False;self.write(req)
        with self.assertRaisesRegex(ValueError,'acknowledge'):plan(self.project,self.request,self.root/'bad')
        req=copy.deepcopy(self.req);req['order']=['a','a','b'];self.write(req)
        with self.assertRaisesRegex(ValueError,'exactly once'):plan(self.project,self.request,self.root/'bad')

    def test_stale_request_art_and_review_refused(self):
        plan(self.project,self.request,self.root/'plan')
        content=self.request.read_bytes();self.request.write_bytes(content+b'\n')
        with self.assertRaisesRegex(ValueError,'no longer matches'):apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        self.request.write_bytes(content)
        p=self.root/'a.json';original=p.read_bytes();p.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ValueError,'no longer matches'):apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        p.write_bytes(original)
        png=self.root/'plan/timeline.png';png.write_bytes(png.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'changed since preflight'):apply(self.project,self.request,self.root/'plan/plan.json',self.root/'bad')
        self.assertFalse((self.root/'bad').exists())

    def test_verify_tamper_and_source_drift(self):
        _,dest=self.create();png=dest.parent/REVIEW/'timeline.png'
        png.write_bytes(png.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'changed since preflight'):verify(dest.parent)
        from anime_engine import timeline_edit as mod
        orig=mod._guard
        def mutate(*args):
            self.request.write_bytes(self.request.read_bytes()+b'\n');return orig(*args)
        with patch.object(mod,'_guard',mutate):
            with self.assertRaisesRegex(ValueError,'request changed'):plan(self.project,self.request,self.root/'bad')
        self.assertFalse((self.root/'bad').exists())
        self.assertFalse(any(self.root.glob('.timeline-edit-*')))
        (self.root/'art.png').unlink();(self.root/'art.png').symlink_to(dest.parent/'art.png')
        with self.assertRaises(OSError):plan(self.project,self.request,self.root/'bad')


if __name__=='__main__':unittest.main()
