"""Generated offline timeline builder; actual trusted DOM and CLI parity."""
import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine.timeline_editor import build
from anime_engine.timeline_editor_ui import page,JS,CSS
from anime_engine.timeline_edit import plan,apply,verify
from anime_engine.timeline import Project
from anime_engine.audio_mixer import write_mix


class TimelineEditorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        Image.new('RGBA',(32,32),(30,120,160,255)).save(self.root/'art.png')
        for n,x in [('a',0),('b',6),('c',10)]:
            doc={'version':1,'canvas':{'width':64,'height':96,'fps':29,'duration':6/29,'background':'#192539'},
                 'layers':[{'id':'art','asset':'art.png','transform':{'x':x,'y':8},'keyframes':[{'t':4/29,'x':x+10}]}]}
            (self.root/f'{n}.json').write_text(json.dumps(doc))
        # One nonmusical calibration sample per irregular source position.
        for n,v in [('first.wav',1000),('second.wav',-1800)]:
            raw=bytearray(48000)
            for i in (250,2900,9901,17208):raw[2*i:2*i+2]=v.to_bytes(2,'little',signed=True)
            with wave.open(str(self.root/n),'wb') as w:
                w.setparams((1,2,48000,0,'NONE',''));w.writeframes(raw)
        self.project=self.root/'project.json'
        self.doc={'version':1,'canvas':{'width':64,'height':96,'fps':29},
                  'shots':[{'id':n,'scene':f'{n}.json','start':0,'end':4} for n in 'abc'],
                  'audio_clips':[{'id':'x','file':'first.wav','start':0,'end':9,'timeline_start':0,'gain':.4},
                                 {'id':'y','file':'second.wav','start':0,'end':5,'timeline_start':7,'gain':.3}]}
        self.project.write_text(json.dumps(self.doc))

    def data(self,html):
        return json.loads(re.search(r'<script type="application/json" id="editor-data">(.*?)</script>',html,re.S).group(1))

    def test_snapshot_and_no_private_paths_no_overwrite(self):
        original={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.iterdir()}
        out=self.root/'editor.html';result=build(self.project,out)
        html=out.read_text();data=self.data(html)
        self.assertEqual(data['source'],'project.json')
        self.assertEqual(data['source_sha256'],original['project.json'])
        self.assertEqual(data['source_revision_sha256'],result['source_revision_sha256'])
        self.assertEqual(data['frames'],12)
        self.assertEqual([s['source_frames'] for s in data['shots']],[6,6,6])
        self.assertEqual(data['audio'],{'kind':'clips','clips':[{'id':'x','timeline_start':0,'timeline_end':9},{'id':'y','timeline_start':7,'timeline_end':12}]})
        self.assertNotIn(str(self.root),html);self.assertNotIn('first.wav',html);self.assertNotIn('art.png',html)
        self.assertEqual({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.iterdir() if p!=out},original)
        with self.assertRaisesRegex(ValueError,'fresh local HTML'):build(self.project,out)
        with self.assertRaises(ValueError):build(self.project,self.root/'output.json')

    def test_stale_source_and_path_guards(self):
        alias=self.root/'alias.json';alias.symlink_to(self.project)
        with self.assertRaises(ValueError):build(alias,self.root/'bad.html')
        output=self.root/'output.html';output.symlink_to(self.project)
        with self.assertRaises(ValueError):build(self.project,output)
        original=page
        def mutate(data):
            html=original(data);self.project.write_bytes(self.project.read_bytes()+b'\n');return html
        with patch('anime_engine.timeline_editor.page',mutate):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):build(self.project,self.root/'stale.html')
        self.assertFalse((self.root/'stale.html').exists())
        self.assertFalse(any(self.root.glob('.timeline-editor-*.html')))
        target=self.root/'art.png';target.unlink();target.symlink_to(self.project)
        with self.assertRaises(OSError):build(self.project,self.root/'symlink-art.html')

    def test_static_security_accessibility_inert_hostile_labels(self):
        hostile='</script><script>alert(1)</script> {{JS}} {{CSS}} & <'
        html=page({'source':hostile,'shots':[{'scene':hostile}]})
        self.assertEqual(self.data(html)['source'],hostile)
        inert=re.search(r'<script type="application/json" id="editor-data">(.*?)</script>',html,re.S).group(1)
        self.assertNotIn('</script>',inert)
        class Parse(HTMLParser):
            def __init__(self):super().__init__();self.ids=[];self.labels=[];self.scripts=[];self.csp=None
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id' in a:self.ids.append(a['id'])
                if tag=='label':self.labels.append(a.get('for'))
                if tag=='script':self.scripts.append(a)
                if tag=='meta' and a.get('http-equiv')=='Content-Security-Policy':self.csp=a['content']
                if any(k.startswith('on') for k in a):raise AssertionError('inline event attributes')
        html_parser=Parse();html_parser.feed(html)
        self.assertEqual(len(html_parser.ids),len(set(html_parser.ids)))
        self.assertTrue(set(html_parser.labels)<=set(html_parser.ids))
        self.assertEqual(len(html_parser.scripts),2)
        self.assertTrue(all('src' not in s for s in html_parser.scripts))
        for key in ['connect-src','default-src','form-action','base-uri']:
            self.assertIn(f"{key} 'none'",html_parser.csp)
        for name,value in [('script',JS),('style',CSS)]:
            hash_=base64.b64encode(hashlib.sha256(value.encode()).digest()).decode()
            self.assertIn(f"{name}-src 'sha256-{hash_}'",html_parser.csp)
        self.assertNotRegex(JS,r'\b(fetch|WebSocket|XMLHttpRequest|eval|Function)\s*\(')
        self.assertNotIn('innerHTML',JS);self.assertNotIn('document.write',JS)
        self.assertIn('aria-live',html);self.assertIn(':focus-visible',CSS);self.assertIn('@media(max-width:850px)',CSS)

    def test_actual_generated_handlers_and_guarded_cli_parity(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node >=18 unavailable')
        if int(subprocess.check_output([node,'--version'],text=True).strip().lstrip('v').split('.')[0])<18:
            self.skipTest('Node >=18 unavailable')
        html=self.root/'editor.html';build(self.project,html)
        harness=Path(__file__).parent/'fixtures/timeline_editor_harness.js'
        original=Project(self.project)
        hostile_data=self.data(html.read_text())
        hostile='</script><script>alert(1)</script> {{JS}} & <'
        hostile_data['source']=hostile;hostile_data['shots'][0]['scene']=hostile
        hostile_file=self.root/'hostile.html';hostile_file.write_text(page(hostile_data))
        subprocess.run([node,str(harness),str(hostile_file),'hostile',str(self.root/'unused.json'),
                        hashlib.sha256(JS.encode()).hexdigest()],check=True)
        self.assertFalse((self.root/'unused.json').exists())
        for mode in ('fixture','fixture-reorder'):
            req=self.root/(mode+'.json');expect=self.root/(mode+'-expected.json')
            subprocess.run([node,str(harness),str(html),mode,str(req),hashlib.sha256(JS.encode()).hexdigest(),str(expect)],check=True)
            downloaded=json.loads(req.read_text())
            self.assertEqual(downloaded['acknowledge_audio_timeline'],True)
            self.assertEqual(downloaded['review_frames'],[3,4,5,6,11])
            if mode=='fixture-reorder':self.assertEqual(downloaded['order'],['a','c','b'])
            else:self.assertNotIn('order',downloaded)
            result=plan(self.project,req,self.root/(mode+'-plan'))
            expected=json.loads(expect.read_text());actual=result['analysis']
            self.assertEqual(expected['mapping_ranges'],actual['mapping_ranges'])
            self.assertEqual(expected['anchors'],[{'frame':r['frame'],'before':r['before']['mapping'],'after':r['after']['mapping']} for r in actual['anchors']])
            self.assertEqual(expected['before_frames'],actual['before']['frames'])
            self.assertEqual(expected['after_frames'],actual['after']['frames'])
            self.assertEqual(expected['before_samples'],actual['audio']['before_output_samples'])
            self.assertEqual(expected['after_samples'],actual['audio']['after_output_samples'])
            revised=apply(self.project,req,self.root/(mode+'-plan')/'plan.json',self.root/(mode+'-revised'))
            self.assertTrue(verify(Path(revised['project']).parent)['valid'])
            after=Project(revised['project'])
            self.assertEqual(original.audio_clips[0].summary(),after.audio_clips[0].summary())
            self.assertEqual(original.audio_clips[1].summary(),after.audio_clips[1].summary())
            self.assertEqual(original.frames,after.frames)
            write_mix(original,self.root/(mode+'-before.wav'));write_mix(after,self.root/(mode+'-after.wav'))
            self.assertEqual((self.root/(mode+'-before.wav')).read_bytes(),(self.root/(mode+'-after.wav')).read_bytes())
            self.assertEqual(after.shots[0].end,6)
            self.assertEqual(next(s for s in after.shots if s.id=='b').dissolve_alpha,'premultiplied')


if __name__=='__main__':unittest.main()
