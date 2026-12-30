"""Exact held-state reuse: transform/cel/mouth/mesh/transition invalidation."""
import gc,json,os,shutil,tempfile,unittest,wave,weakref
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from anime_engine.core import Scene
from anime_engine.frame_reuse import FrameReuse,make_frame_reuse,_exact_state,MAX_RETAINED_BYTES
from anime_engine.rendering import PatchCache,profile,render,render_project,verify_project_mp4
from anime_engine.preview import PreviewRange
from anime_engine.timeline import Project

try:import numpy as np
except ImportError:np=None


class FrameReuseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for name,color in [('a',(50,120,220,190)),('b',(210,40,75,240)),('mask',(255,255,255,150)),('mouth',(255,220,70,210))]:
            im=Image.new('RGBA',(32,32),(180,0,0,0));ImageDraw.Draw(im).rectangle((1,2,22,23),fill=color);im.save(self.root/f'{name}.png')
        (self.root/'cues.json').write_text(json.dumps({'mouthCues':[{'start':1,'end':1.125,'value':'A'}]}))

    def scene(self,name='scene.json',layers=None,**changes):
        d={'version':1,'canvas':{'width':64,'height':64,'fps':8,'duration':2,'background':'#152330'},
           'layers':layers if layers is not None else [{'id':'art','asset':'a.png'}]};d.update(changes)
        path=self.root/name;path.write_text(json.dumps(d));return Scene(path)

    def parity(self,scene,cache=None,indices=None):
        reuse=FrameReuse(scene,cache);indices=list(range(scene.frames)) if indices is None else indices
        for n in indices:self.assertEqual(reuse.frame(n).tobytes(),scene.frame(n).tobytes(),n)
        self.assertEqual(reuse.requests,reuse.reused+reuse.rendered);self.assertLessEqual(reuse.peak_retained_bytes,MAX_RETAINED_BYTES)
        return reuse

    def test_exact_events_cel_mouth_opacity_camera_matte_blend(self):
        mouths={k:'a.png' for k in 'ABCDEFGHX'};mouths['A']='mouth.png'
        scene=self.scene(layers=[{'id':'root','keyframes':[{'t':.5,'x':3.5,'ease':'hold'},{'t':1.25,'opacity':.4,'ease':'hold'}]},
              {'id':'cel','parent':'root','cels':[{'t':0,'asset':'a.png'},{'t':.75,'asset':'b.png'}],
               'alpha_matte':'mask','blend_mode':'screen'},
              {'id':'mouth','mouths':mouths,'cues':'cues.json','transform':{'x':20,'y':20}},
              {'id':'mask','asset':'mask.png','matte_only':True,'keyframes':[{'t':1.75,'opacity':.5,'ease':'hold'}]}],
              camera={'keyframes':[{'t':1.5,'rotation':1,'ease':'hold'}]})
        r=self.parity(scene,PatchCache(1));self.assertEqual(r.stats()['reused'],8);self.assertEqual(r.stats()['rendered'],8)
        self.assertEqual(r.stats()['signature_checks'],16);self.assertEqual(r.peak_retained_bytes,64*64*4)
        # Playback misses if even a tiny render-affecting evaluated state
        # differs, regardless of whether rounded output pixels look alike.
        tiny=self.scene('tiny.json',layers=[{'id':'a','asset':'a.png','keyframes':[{'t':.125,'x':1e-12,'ease':'hold'}]}]);r=FrameReuse(tiny);r.frame(0);r.frame(1);self.assertEqual(r.reused,0)

    @unittest.skipIf(np is None,'optional NumPy required for mesh rendering')
    def test_ik_and_morph_hold_state_changes(self):
        scene=self.scene(layers=[{'id':'upper','transform':{'x':10,'y':12}},
            {'id':'lower','parent':'upper','transform':{'x':10},'asset':'a.png'},
            {'id':'target','transform':{'x':24,'y':14},'keyframes':[{'t':.75,'x':20,'y':18,'ease':'hold'}]},
            {'id':'mesh','asset':'b.png','transform':{'x':20,'y':10},'mesh':{'vertices':[[2,2],[22,2],[22,22],[2,22]],'triangles':[[0,1,2],[0,2,3]],
            'morphs':{'lean':[[0,0],[1,0],[3,2],[0,1]]},'morph_keys':{'lean':[{'t':.5,'value':1,'ease':'hold'},{'t':1.25,'value':0,'ease':'hold'}]}}}],
            ik=[{'upper':'upper','lower':'lower','target':'target','upper_length':10,'lower_length':10}])
        r=self.parity(scene);self.assertEqual(r.rendered,4);self.assertEqual(r.reused,12)
        self.assertNotEqual(scene.frame(3).tobytes(),scene.frame(4).tobytes())  # morph-only state
        self.assertNotEqual(scene.frame(5).tobytes(),scene.frame(6).tobytes())  # IK target state

    def project(self):
        self.scene('a-scene.json');self.scene('b-scene.json',layers=[{'id':'b','asset':'b.png'}])
        p=self.root/'project.json';p.write_text(json.dumps({'version':1,'canvas':{'width':64,'height':64,'fps':8},'shots':[
          {'id':'first','scene':'a-scene.json','start':0,'end':4},{'id':'repeat','scene':'a-scene.json','start':0,'end':4},
          {'id':'last','scene':'b-scene.json','start':0,'end':4,'dissolve':2,'dissolve_alpha':'premultiplied'}]}));return p

    def test_project_epoch_dissolve_bypass_preview_and_weak_identity(self):
        p=self.project();r=self.parity(Project(p));self.assertEqual(r.reused,5);self.assertEqual(r.rendered,5);self.assertEqual(r.bypassed,2)
        preview=PreviewRange(Project(p),2,10,2);r=self.parity(preview,PatchCache(1));self.assertEqual(r.bypassed,2);self.assertEqual(r.peak_retained_bytes,32*32*4)
        project=Project(p);r=FrameReuse(project,PatchCache(1));r.frame(0);old=weakref.ref(project._active_scene);r.frame(6);r.frame(8);gc.collect();self.assertIsNone(old());self.assertEqual(r.last_scene(),project._active_scene)

    def test_project_source_stamp_checks_not_skipped_on_held_frame(self):
        p=self.project();r=FrameReuse(Project(p));r.frame(0);source=self.root/'a-scene.json';source.write_text(source.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'scene changed'):r.frame(1)
        p=self.project();r=FrameReuse(Project(p));r.frame(0);Image.new('RGBA',(32,32),(55,33,99,255)).save(self.root/'b.png')
        with self.assertRaisesRegex(ValueError,'asset changed'):r.frame(8)

    def test_ineligible_unknown_and_over_limit_and_default(self):
        s=self.scene()
        with patch('anime_engine.frame_reuse.MAX_RETAINED_BYTES',20):
            r=self.parity(s);self.assertEqual(r.bypassed,s.frames);self.assertEqual(r.reused,0);self.assertIsNone(r.last_image)
        class Wrapper:
            size=s.size
            def frame(self,index,*,patch_cache=None):return s.frame(index,patch_cache=patch_cache)
        r=FrameReuse(Wrapper());r.frame(0);r.frame(1);self.assertEqual(r.bypassed,2);self.assertEqual(r.reused,0)
        with patch.dict(os.environ,{'ANIMEI_FRAME_REUSE':'bad'}):
            with self.assertRaisesRegex(ValueError,'must be 0 or 1'):make_frame_reuse(s,None)
        with patch.dict(os.environ,{'ANIMEI_FRAME_REUSE':'0'}):
            self.assertIsNone(make_frame_reuse(s,None));base=profile(s)
        with patch.dict(os.environ,{'ANIMEI_FRAME_REUSE':'1'}):opt=profile(s)
        self.assertNotIn('frame_reuse',base);self.assertEqual(base['rgba_sha256'],opt['rgba_sha256']);self.assertEqual(opt['frame_reuse']['reused'],s.frames-1)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg absent')
    def test_actual_mp4_video_and_audio_exact(self):
        p=self.project();doc=json.loads(p.read_text());doc['audio']='diagnostic.wav';p.write_text(json.dumps(doc))
        with wave.open(str(self.root/'diagnostic.wav'),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(48000);wav.writeframes(b'\x00\x00'*60000)
        first=self.root/'first.mp4';second=self.root/'second.mp4'
        with patch.dict(os.environ,{'ANIMEI_FRAME_REUSE':'0'}):base=render_project(p,first)
        with patch.dict(os.environ,{'ANIMEI_FRAME_REUSE':'1'}):opt=render_project(p,second)
        self.assertNotIn('frame_reuse',base);self.assertEqual(opt['frame_reuse']['reused'],5)
        self.assertEqual(first.read_bytes(),second.read_bytes())
        self.assertEqual(verify_project_mp4(p,first),verify_project_mp4(p,second))

if __name__=='__main__':unittest.main()
