"""Real local media, revision binding, safe escaping and bounded static bundles."""
import base64,hashlib,json,re,shutil,subprocess,tempfile,unittest,wave
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from anime_engine.project_history import _digest
from anime_engine.rendering import render_project
from anime_engine.studio import review as studio_review
from anime_engine.workbench import build,verify
from anime_engine.workbench_ui import page


def _node18():
    """Optional JS test only: the workbench's installed runtime is Python/browser."""
    executable=shutil.which('node')
    if executable is None:return None
    try:
        result=subprocess.run([executable,'--version'],capture_output=True,text=True,check=True,timeout=3)
        match=re.fullmatch(r'v(\d+)\.\d+\.\d+(?:[-+].*)?',result.stdout.strip())
        return executable if match and int(match.group(1))>=18 else None
    except (OSError,subprocess.SubprocessError):return None


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.addCleanup(self.temp.cleanup)
        p=self.root/'art.png';image=Image.new('RGBA',(32,48));ImageDraw.Draw(image).ellipse((4,10,25,32),fill='#82e0d0');image.save(p)
        for name,bg in [('first','#122639'),('second','#723b27')]:
            (self.root/f'{name}.json').write_text(json.dumps({'version':1,'canvas':{'width':32,'height':48,'fps':4,'duration':1,'background':bg},'layers':[{'id':'art','asset':'art.png'}]}))
        audio=self.root/'voice.wav'
        with wave.open(str(audio),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(48000);wav.writeframes(bytes(168000))
        self.project=self.root/'project.json';self.project.write_text(json.dumps({'version':1,'canvas':{'width':32,'height':48,'fps':4},'shots':[{'id':'setup','scene':'first.json','start':0,'end':4},{'id':'payoff','scene':'second.json','start':0,'end':4,'dissolve':1}],'audio':'voice.wav'}))
        self.artifact=self.root/'note.json';self.artifact.write_text(json.dumps({'note':'</script><img src="https://example.invalid/x" onerror="evil()">'}))

    def test_real_range_safe_artifacts_and_integrity(self):
        target=self.root/'wb';label='</script><img src=x onerror=evil()>'
        result=build(self.project,target,frame_range=[1,6],divisor=1,artifacts=[(label,self.artifact),('Art',self.root/'art.png')]);self.assertEqual(result['range'],{'start':1,'end':6})
        manifest=json.loads((target/'workbench.json').read_text());self.assertEqual(manifest['source_kind'],'rendered-range');self.assertTrue(manifest['human_visual_review_required']);self.assertEqual(manifest['verification']['decoded_frames'],5);self.assertEqual(manifest['verification']['audio_timeline_samples'],60000)
        self.assertEqual(manifest['shots'][1]['timeline_start'],3);self.assertEqual(manifest['shots'][1]['dissolve'],1)
        html=(target/'index.html').read_text();self.assertIn('Content-Security-Policy',html);self.assertNotIn(label,html);embedded=re.search(r'<script type="application/json" id="workbench-data">(.*?)</script>',html,re.S).group(1)
        self.assertEqual(json.loads(embedded)['artifacts'][0]['label'],label);self.assertNotIn(str(self.root),html)
        self.assertEqual(json.loads((target/'artifact-01.json').read_text()),json.loads(self.artifact.read_text()))
        with Image.open(target/'artifact-02.png') as image:self.assertEqual(image.size,(32,48))
        self.assertEqual(verify(target)['files'],4)
        if node:=_node18():
            smoke=subprocess.run([node,str(Path(__file__).with_name('workbench_ui_smoke.js')),str(target/'index.html')],capture_output=True,text=True,check=True,timeout=10)
            self.assertTrue(json.loads(smoke.stdout)['ok'])
        with self.assertRaises(ValueError):build(self.project,target,frame_range=[1,6])
        (target/'artifact-01.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'bytes changed'):verify(target)

    def test_full_mp4_operator_selection_with_timing_verification(self):
        mp4=self.root/'full.mp4';render_project(self.project,mp4);target=self.root/'wb'
        build(self.project,target,video=mp4);d=json.loads((target/'workbench.json').read_text())
        self.assertEqual(d['range'],{'start':0,'end':7});self.assertEqual(d['verification']['decoded_frames'],7);self.assertEqual(d['source_kind'],'selected-full-mp4');self.assertIn('pixel identity is not established',d['provenance'])
        self.assertEqual(hashlib.sha256(mp4.read_bytes()).digest(),hashlib.sha256((target/'review.mp4').read_bytes()).digest());self.assertTrue(verify(target)['valid'])

    def test_revision_bound_existing_studio_review(self):
        prior=self.root/'prior';studio_review(self.project,prior,start=1,end=6,divisor=1,page_size=4)
        target=self.root/'wb';build(self.project,target,review_dir=prior);d=json.loads((target/'workbench.json').read_text());self.assertEqual(d['source_kind'],'studio-review');self.assertEqual(len(d['artifacts']),3);self.assertEqual(d['verification']['decoded_frames'],5)
        self.assertEqual(d['revision'],json.loads((prior/'review.json').read_text())['revision']);self.assertTrue(verify(target)['valid'])
        data=json.loads(self.project.read_text());data['shots'][0]['end']=3;self.project.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'current project revision'):build(self.project,self.root/'stale',review_dir=prior)

    def test_reject_untrusted_artifacts_and_unsafe_selection(self):
        from anime_engine import workbench as mod
        html=self.root/'evil.html';html.write_text('<script>evil()</script>')
        for bad in (html,self.root/'missing.png'):
            with self.assertRaises((ValueError,OSError)):mod._copy_artifact('file',bad,self.root,1)
        sym=self.root/'link.png';sym.symlink_to(self.root/'art.png')
        with self.assertRaisesRegex(ValueError,'not a symlink'):mod._copy_artifact('file',sym,self.root,1)
        with patch('anime_engine.workbench.MAX_ASSET_BYTES',4):
            with self.assertRaisesRegex(ValueError,'size limit'):mod._copy_artifact('file',self.artifact,self.root,1)
        with patch('anime_engine.workbench.MAX_IMAGE_PIXELS',8):
            with self.assertRaisesRegex(ValueError,'four million'):mod._copy_artifact('file',self.root/'art.png',self.root,1)
        with self.assertRaisesRegex(ValueError,'choose one'):build(self.project,self.root/'conflict',video=self.root/'missing.mp4',frame_range=[0,3])
        self.assertFalse((self.root/'conflict').exists())

    def test_fail_closed_on_concurrent_revision_and_inventory_escape(self):
        from anime_engine import workbench as mod
        original=mod.page
        def change(data):
            doc=json.loads(self.project.read_text());doc['shots'][0]['end']=3;self.project.write_text(json.dumps(doc));return original(data)
        with patch('anime_engine.workbench.page',side_effect=change):
            with self.assertRaisesRegex(ValueError,'manifest changed'):build(self.project,self.root/'changed',frame_range=[0,2],divisor=1)
        self.assertFalse((self.root/'changed').exists());self.assertFalse(any(self.root.glob('.animei-workbench-*')))
        target=self.root/'valid';build(self.project,target,frame_range=[0,2],divisor=1,artifacts=[('note',self.artifact)])
        manifest=json.loads((target/'workbench.json').read_text());manifest.pop('bundle_sha256');manifest['artifacts'][0]['file']='../outside.json';manifest['bundle_sha256']=_digest(manifest);(target/'workbench.json').write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'invalid local artifact name'):verify(target)

    def test_optional_node_runtime_gate(self):
        with patch('shutil.which',return_value=None):self.assertIsNone(_node18())
        with patch('shutil.which',return_value='/usr/bin/node'):
            for version,expected in [('v16.20.2',None),('v18.0.0','/usr/bin/node'),('v24.1.0','/usr/bin/node'),('unknown',None)]:
                with patch('subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout=version,stderr='')):
                    self.assertEqual(_node18(),expected)
            with patch('subprocess.run',side_effect=OSError):self.assertIsNone(_node18())

    def test_static_accessibility_and_csp_structure(self):
        class Inspect(HTMLParser):
            def __init__(self):super().__init__();self.ids=[];self.labels=[];self.scripts=[];self.links=[];self.video=None;self.csp=None
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id' in a:self.ids.append(a['id'])
                if tag=='label':self.labels.append(a.get('for'))
                if tag=='script':self.scripts.append(a)
                if tag=='a':self.links.append(a.get('href'))
                if tag=='video':self.video=a
                if tag=='meta' and a.get('http-equiv')=='Content-Security-Policy':self.csp=a['content']
        html=page({'project':'test'});parsed=Inspect();parsed.feed(html)
        self.assertEqual(len(parsed.ids),len(set(parsed.ids)));self.assertTrue(set(parsed.labels)<=set(parsed.ids))
        self.assertEqual(set(parsed.labels),{'scrub','note-text'});self.assertEqual(len(parsed.scripts),2)
        self.assertTrue(all('src' not in s for s in parsed.scripts));self.assertTrue(all(x in ('#main','workbench.json','review.mp4') for x in parsed.links))
        self.assertIn('controls',parsed.video);self.assertEqual(parsed.video['aria-label'],'Local review video')
        from anime_engine.workbench_ui import JS,CSS
        digest=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-"+digest+"'",parsed.csp);self.assertIn("connect-src 'none'",parsed.csp)
        self.assertNotRegex(JS,r'\b(fetch|WebSocket|XMLHttpRequest)\s*\(')
        self.assertIn('@media(max-width:580px)',CSS);self.assertIn('minmax(0,1fr)',CSS);self.assertIn(':focus-visible',CSS)

    def test_template_literal_data_not_replaced_after_escape(self):
        test={'label':'a\\npython </script> {{JS}} \u2028 & <'}
        html=page(test);embedded=re.search(r'<script type="application/json" id="workbench-data">(.*?)</script>',html,re.S).group(1)
        self.assertEqual(json.loads(embedded),test);self.assertNotIn('</script>',embedded)

if __name__=='__main__':unittest.main()
