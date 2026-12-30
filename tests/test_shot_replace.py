"""Portable one-shot replacement: exact timeline, source integrity and decoded media."""
import hashlib,json,subprocess,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
from array import array
from PIL import Image,ImageDraw
from anime_engine.timeline import Project
from anime_engine.rendering import render_project,verify_project_mp4
from anime_engine.shot_replace import plan,apply,verify
from anime_engine.project_history import _digest


class ShotReplaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.original=self.root/'original';self.original.mkdir();self.replacement=self.root/'replacement';self.replacement.mkdir()
        self.scene(self.original/'animei-shot-revision',color=(34,210,150,255),duration=1)
        self.alt=self.scene(self.replacement,color=(245,100,45,255),duration=1.5)
        self.project=self.original/'movie.json';self.audio=self.original/'audio.wav'
        vals=array('h',[0])*84000;vals[0]=16000;vals[36000]=-13000;vals[60000]=17000
        with wave.open(str(self.audio),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(48000);wav.writeframes(vals.tobytes())
        raw={'version':1,'canvas':{'width':32,'height':48,'fps':4},'shots':[
            {'id':'setup','scene':'animei-shot-revision/scene.json','start':0,'end':3},
            {'id':'insert','scene':'animei-shot-revision/scene.json','start':1,'dissolve':1,'dissolve_alpha':'premultiplied'},
            {'id':'reaction','scene':'animei-shot-revision/scene.json','start':0,'end':3,'dissolve':1,'dissolve_alpha':'straight'}], 'audio':'audio.wav'}
        self.project.write_text(json.dumps(raw,indent=2));(self.original/'private-unused.txt').write_text('not a project dependency');(self.replacement/'private-unused.txt').write_text('not a scene dependency')
        self.plan=self.root/'plan.json';self.dest=self.root/'revision'

    def scene(self,folder,color,duration):
        folder.mkdir(parents=True,exist_ok=True);(folder/'assets').mkdir(exist_ok=True)
        image=Image.new('RGBA',(32,48));ImageDraw.Draw(image).ellipse((5,10,23,32),fill=color);image.save(folder/'assets'/'draw.png')
        p=folder/'scene.json';p.write_text(json.dumps({'version':1,'canvas':{'width':32,'height':48,'fps':4,'duration':duration,'background':'#132334'},'layers':[{'id':'art','asset':'assets/draw.png'}]}));return p

    def sources(self):
        return {p.relative_to(self.root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for parent in (self.original,self.replacement) for p in parent.rglob('*') if p.is_file()}

    def create(self):
        result=plan(self.project,'insert',self.alt,self.plan)
        applied=apply(self.project,'insert',self.alt,self.plan,self.dest)
        return result,applied

    def test_exact_portable_timeline_closure_and_audio(self):
        old_bytes=self.sources();result,applied=self.create();new_path=Path(applied['project']);checked=verify(self.dest)
        self.assertTrue(checked['valid']);self.assertEqual(result['sha256'],applied['plan_sha256']);self.assertEqual(result['output']['replacement_scene'],'animei-shot-revision-2/scene.json')
        self.assertEqual(result['affected_project_range'],[2,5]);self.assertEqual(result['unaffected_project_ranges'],[[0,2],[5,7]])
        raw=json.loads(self.project.read_text());new=json.loads(new_path.read_text());expected=json.loads(self.project.read_text());expected['shots'][1].update(scene='animei-shot-revision-2/scene.json',end=4)
        self.assertEqual(new,expected);self.assertEqual(new['shots'][0],raw['shots'][0]);self.assertEqual(new['shots'][2],raw['shots'][2])
        self.assertEqual((self.dest/'audio.wav').read_bytes(),self.audio.read_bytes());self.assertEqual(self.sources(),old_bytes)
        self.assertEqual((self.dest/'animei-shot-revision/assets/draw.png').read_bytes(),(self.original/'animei-shot-revision/assets/draw.png').read_bytes())
        self.assertEqual((self.dest/'animei-shot-revision-2/assets/draw.png').read_bytes(),(self.replacement/'assets/draw.png').read_bytes())
        self.assertFalse(any(self.dest.rglob('private-unused.txt')))
        a,b=Project(self.project),Project(new_path);self.assertEqual(a.frames,b.frames);self.assertEqual(a.transition_report(),b.transition_report())
        for f in range(a.frames):
            x,y=a.frame(f).tobytes(),b.frame(f).tobytes()
            if f in range(2,5):self.assertNotEqual(x,y)
            else:self.assertEqual(x,y)
        # Actual full video decode and unchanged AAC sample stream; original
        # input PCM uses isolated diagnostic clicks, not music.
        first=self.root/'old.mp4';second=self.root/'new.mp4';render_project(self.project,first);render_project(new_path,second)
        va,vb=verify_project_mp4(self.project,first),verify_project_mp4(new_path,second)
        self.assertEqual(va['decoded_frames'],vb['decoded_frames']);self.assertEqual(va['audio_timeline_samples'],vb['audio_timeline_samples']);self.assertEqual(va['decoded_audio_samples'],vb['decoded_audio_samples'])
        def pcm(path):return subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-f','s16le','-'])
        self.assertEqual(pcm(first),pcm(second))

    def test_audio_clips_preserved_and_unused_old_shot_removed(self):
        distinct=self.scene(self.original/'only-insert',color=(200,30,80,255),duration=1)
        doc=json.loads(self.project.read_text());doc['shots'][1]['scene']='only-insert/scene.json';doc.pop('audio');doc['audio_clips']=[{'id':'beat','file':'audio.wav','start':0,'end':7,'timeline_start':0,'gain':0.6}];self.project.write_text(json.dumps(doc))
        result,applied=self.create();self.assertIn('only-insert/scene.json',result['removed_unused_dependencies']);self.assertFalse((self.dest/'only-insert').exists())
        self.assertEqual(json.loads(Path(applied['project']).read_text())['audio_clips'],doc['audio_clips'])
        a,b=Project(self.project),Project(applied['project']);self.assertEqual([c.summary() for c in a.audio_clips],[c.summary() for c in b.audio_clips]);self.assertTrue(verify(self.dest)['valid'])

    def test_stale_plan_checksum_and_no_overwrite(self):
        p=plan(self.project,'insert',self.alt,self.plan)
        with self.assertRaisesRegex(ValueError,'output exists'):plan(self.project,'insert',self.alt,self.plan)
        tampered=dict(p);tampered['shot']='setup';self.plan.write_text(json.dumps(tampered))
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):apply(self.project,'insert',self.alt,self.plan,self.dest)
        self.plan.write_text(json.dumps(p));art=self.replacement/'assets/draw.png';Image.new('RGBA',(32,48),(100,0,0,255)).save(art)
        with self.assertRaisesRegex(ValueError,'no longer matches'):apply(self.project,'insert',self.alt,self.plan,self.dest)
        self.assertFalse(self.dest.exists());self.assertFalse(any(self.root.glob('.shot-replace-apply-*')))

    def test_reject_wrong_canvas_fps_short_trim_or_scene_audio(self):
        original=json.loads(self.alt.read_text())
        for changes,match in [({'width':40},'same canvas'),({'fps':5},'same canvas'),({'duration':0.5},'cannot cover')]:
            doc=json.loads(json.dumps(original));doc['canvas'].update(changes);self.alt.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,match):plan(self.project,'insert',self.alt,self.plan)
            self.assertFalse(self.plan.exists())
        doc=original;doc['audio']='voice.wav';(self.replacement/'voice.wav').write_bytes(self.audio.read_bytes());self.alt.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError,'must not contain scene audio'):plan(self.project,'insert',self.alt,self.plan)

    def test_reject_symlink_traversal_case_collisions(self):
        p=self.original/'alias.json';p.symlink_to(self.original/'animei-shot-revision/scene.json');doc=json.loads(self.project.read_text());doc['shots'][0]['scene']='alias.json';self.project.write_text(json.dumps(doc))
        with self.assertRaises(OSError):plan(self.project,'insert',self.alt,self.plan)
        doc['shots'][0]['scene']='animei-shot-revision/scene.json';self.project.write_text(json.dumps(doc));replacement=json.loads(self.alt.read_text());replacement['layers'][0]['asset']='../outside.png';self.alt.write_text(json.dumps(replacement))
        with self.assertRaisesRegex(ValueError,'relative paths'):plan(self.project,'insert',self.alt,self.plan)
        replacement['layers'][0]['asset']='assets/draw.png';replacement['layers'].append({'id':'two','asset':'assets/Draw.png'});(self.replacement/'assets/Draw.png').write_bytes((self.replacement/'assets/draw.png').read_bytes());self.alt.write_text(json.dumps(replacement))
        with self.assertRaisesRegex(ValueError,'case-insensitive'):plan(self.project,'insert',self.alt,self.plan)

    def test_concurrent_source_guard_and_revised_verification(self):
        from anime_engine import shot_replace as mod
        p=plan(self.project,'insert',self.alt,self.plan)
        original=mod._candidate
        def mutate(*args):
            result=original(*args);self.project.write_text(self.project.read_text()+'\n');return result
        with patch('anime_engine.shot_replace._candidate',side_effect=mutate):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):apply(self.project,'insert',self.alt,self.plan,self.dest)
        self.assertFalse(self.dest.exists())
        self.plan.unlink();p,applied=self.create();self.assertTrue(verify(self.dest)['valid'])
        with self.assertRaises(ValueError):apply(self.project,'insert',self.alt,self.plan,self.dest)
        copied=self.dest/'animei-shot-revision-2/assets/draw.png';Image.new('RGBA',(32,48),(1,2,3,255)).save(copied)
        with self.assertRaisesRegex(ValueError,'differ from recorded'):verify(self.dest)

if __name__=='__main__':unittest.main()
