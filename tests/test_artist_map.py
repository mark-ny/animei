import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
from anime_engine import artist_map
from anime_engine.timeline import Project
from anime_engine.project_history import _digest


def dump(path,data):
    path.write_text(json.dumps(data),encoding='utf-8')


def picture(path,color,size=(40,32)):
    im=Image.new('RGBA',size);ImageDraw.Draw(im).rectangle((2,2,16,15),fill=color)
    im.save(path)


def fixture(root):
    for name,color in [('a.png','#fa2244'),('b.png','#33af66'),('c.png','#6639c9'),('terminal.png','#edce3a')]:
        picture(root/name,color)
    shutil.copyfile(root/'b.png',root/'b-copy.png')
    dump(root/'cues.json',{'mouthCues':[{'start':.2,'end':.4,'value':'A'}, {'start':.4,'end':.6,'value':'B'}]})
    canvas={'width':40,'height':32,'fps':10,'duration':1.2,'background':'#172331'}
    mouth={k:('a.png' if k=='A' else 'b-copy.png' if k=='B' else 'c.png') for k in 'ABCDEFGHX'}
    layers=[{'id':'draw','cels':[{'t':.5,'asset':'b.png'},{'t':0,'asset':'a.png'},{'t':.3,'asset':'b.png'},
                              {'t':.7,'asset':'c.png'},{'t':1.2,'asset':'terminal.png'}]},
            {'id':'sub-frame','cels':[{'t':0,'asset':'a.png'},{'t':.25,'asset':'b.png'}],'transform':{'opacity':.2}},
            {'id':'mouth','mouths':mouth,'cues':'cues.json','cue_offset':.1,'transform':{'x':3}},
            {'id':'matte','cels':[{'t':0,'asset':'a.png'},{'t':.4,'asset':'b.png'}],'matte_only':True},
            {'id':'clipped','asset':'b.png','alpha_matte':'matte'},
            {'id':'bone'}]
    dump(root/'first.json',{'version':1,'canvas':canvas,'layers':layers})
    dump(root/'second.json',{'version':1,'canvas':canvas,'layers':[{'id':'same','asset':'a.png'},{'id':'copy','asset':'b-copy.png'}]})
    dump(root/'project.json',{'version':1,'canvas':{'width':40,'height':32,'fps':10},'shots':[
        {'id':'first','scene':'first.json','start':2,'end':7},
        {'id':'other','scene':'second.json','start':0,'end':4,'dissolve':2,'dissolve_alpha':'premultiplied'},
        {'id':'return','scene':'first.json','start':6,'end':10}]})
    return root/'project.json'


class ArtistMapTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.src=self.root/'src';self.src.mkdir()
        self.project=fixture(self.src)
    def tearDown(self):self.temp.cleanup()
    def output(self,name='review'):return self.root/name
    def test_exact_trim_exposures_shared_and_actual_native_dissolve(self):
        before={p.name:p.read_bytes() for p in self.src.iterdir()}
        out=self.output();report=artist_map.export(self.project,out,shot='first',layer='draw',frames=[0,1,2,3,4])
        self.assertEqual(report['frames'],11)
        self.assertEqual(report['counts']['scenes'],2)
        self.assertEqual(report['counts']['shots'],3)
        by_shot={s['id']:s for s in report['shots']}
        first={t['layer']:t for t in by_shot['first']['tracks']}
        self.assertEqual(first['draw']['spans'],[
            {'source':[2,3],'timeline':[0,1],'asset':'a.png'},
            {'source':[3,7],'timeline':[1,5],'asset':'b.png'}])
        self.assertEqual(first['sub-frame']['spans'][0]['source'],[2,3])
        self.assertEqual(first['sub-frame']['spans'][1]['source'],[3,7])
        # Offset sampling uses actual floating point semantics of Scene; verify
        # each reported mouth against the runtime cue selection, not guessed rounding.
        p=Project(self.project);scene=p._load_source(self.src/'first.json')
        for span in first['mouth']['spans']:
            for f in range(*span['source']):
                self.assertEqual(span['shape'],scene.ids['mouth']['cues'].at(f/10-.1))
        self.assertTrue(report['assets']['terminal.png']['unused_in_timeline'])
        self.assertTrue(report['assets']['a.png']['shared_across_shots'])
        self.assertTrue(report['assets']['b.png']['shared_across_declared_tracks'])
        self.assertIn({'sha256':hashlib.sha256((self.src/'b.png').read_bytes()).hexdigest(),'paths':['b-copy.png','b.png']},report['byte_identical_distinct_paths'])
        self.assertEqual(next(t for t in by_shot['return']['tracks'] if t['layer']=='draw')['spans'],[
            {'source':[6,7],'timeline':[7,8],'asset':'b.png'}, {'source':[7,10],'timeline':[8,11],'asset':'c.png'}])
        self.assertEqual(report['review_frames'][3]['contributors'],[
            {'shot':'first','scene':'first.json','frame':5,'weight':[2,3]},
            {'shot':'other','scene':'second.json','frame':0,'weight':[1,3]}])
        for sample in report['review_frames']:
            expected=p.frame(sample['frame']).tobytes()
            with Image.open(out/sample['file']) as im:
                self.assertEqual(im.tobytes(),expected)
            self.assertEqual(sample['raw_rgba_sha256'],hashlib.sha256(expected).hexdigest())
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.src.iterdir()})
        layer_rows={x['id']:x for x in report['scenes'][0]['layers']}
        self.assertIn('anime_engine.cel_edit',layer_rows['draw']['route']['tools'])
        self.assertNotIn('anime_engine.cel_edit',layer_rows['sub-frame']['route']['tools'])
        self.assertNotIn('anime_engine.cel_edit',layer_rows['matte']['route']['tools'])
        self.assertIn('anime_engine.speech_take',layer_rows['mouth']['route']['tools'])
        self.assertEqual(layer_rows['bone']['kind'],'control')
        self.assertEqual(layer_rows['matte']['matte_for'],['clipped'])
        self.assertEqual(report['sha256'],_digest({k:v for k,v in report.items() if k!='sha256'}))
        for n,facts in report['artifacts'].items():
            data=(out/n).read_bytes();self.assertEqual(facts,{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    def test_cli_and_deterministic_no_overwrite(self):
        args=[sys.executable,'-m','anime_engine.artist_map',str(self.project),'--out',str(self.output()),'--shot','first','--layer','draw']
        first=subprocess.run(args,capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(first.stdout)['status'],'read_only_artist_map_ready')
        r=json.loads((self.output()/'artist-map.json').read_bytes())
        second=artist_map.export(self.project,self.output('other'),shot='first',layer='draw')
        self.assertEqual(r,second)
        for p in self.output().iterdir():self.assertEqual(p.read_bytes(),(self.output('other')/p.name).read_bytes())
        failure=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(failure.returncode,2)
        self.assertIn('output exists',failure.stderr)
    def test_invalid_focus_and_bounds_no_partial_publication(self):
        for kwargs in ({'layer':'draw'},{'shot':'not-there'}, {'shot':'first','layer':'bone'},
                       {'shot':'first','frames':[5]}, {'frames':[0,0]}, {'frames':[True]}, {'frames':[11]}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                artist_map.export(self.project,self.output(),**kwargs)
            self.assertFalse(self.output().exists())
        for name,value in [('MAX_REVIEW_PIXELS',100),('MAX_SPANS',1),('MAX_DYNAMIC_SAMPLES',1),('MAX_RECORD_BYTES',100),('MAX_NATIVE_BYTES',1),('MAX_DECLARATIONS',1)]:
            with self.subTest(limit=name),patch.object(artist_map,name,value),self.assertRaises(ValueError):
                artist_map.export(self.project,self.output())
            self.assertFalse(self.output().exists())
    def test_index_only_uses_full_inventory_without_rendering(self):
        with patch.object(artist_map,'_review',side_effect=AssertionError('render should not run')):
            r=artist_map.export(self.project,self.output(),shot='first',layer='draw',index_only=True)
        self.assertEqual(r['counts']['shots'],3)
        self.assertEqual(r['focus']['selection'],'index-only')
        self.assertEqual(r['review_frames'],[])
        self.assertEqual(set(p.name for p in self.output().iterdir()),{'artist-map.json','START-HERE.txt'})
        guide=(self.output()/'START-HERE.txt').read_text()
        self.assertIn('This same source scene also supplies: return',guide)
        self.assertIn('b.png: also selected by',guide)
        with self.assertRaises(ValueError):artist_map.export(self.project,self.output('bad'),frames=[0],index_only=True)
        self.assertFalse(self.output('bad').exists())
    def test_nested_file_paths_are_not_conflated(self):
        # Distinct scenes can declare exactly the same local filename while
        # the project-level paths and artwork differ.
        (self.src/'nested').mkdir()
        picture(self.src/'nested'/'a.png','#11eeaa')
        dump(self.src/'nested'/'second.json',{'version':1,'canvas':{'width':40,'height':32,'fps':10,'duration':1.2},'layers':[{'id':'same','asset':'a.png'}]})
        project=json.loads(self.project.read_text());project['shots'][1]['scene']='nested/second.json';dump(self.project,project)
        r=artist_map.export(self.project,self.output(),index_only=True)
        self.assertNotEqual(r['assets']['a.png']['sha256'],r['assets']['nested/a.png']['sha256'])
        self.assertEqual(r['assets']['nested/a.png']['used_in'],[{'shot':'other','layer':'same','span_indices':[0]}])
    def test_project_containment(self):
        outside=self.root/'outside.png';picture(outside,'#ff00ff')
        (self.src/'a.png').unlink();(self.src/'a.png').symlink_to(outside)
        with self.assertRaises((OSError,ValueError)):
            artist_map.export(self.project,self.output())
        self.assertFalse(self.output().exists())
    def test_source_change_during_review_refuses_publication(self):
        original=artist_map._review
        def mutation(*args):
            r=original(*args);picture(self.src/'a.png','#123456');return r
        with patch.object(artist_map,'_review',side_effect=mutation),self.assertRaises(ValueError):
            artist_map.export(self.project,self.output())
        self.assertFalse(self.output().exists())
    def test_automatic_sampling_endpoint_and_budget(self):
        # Test real bounded auto choices, plus stricter explicit review rejection.
        with patch.object(artist_map,'MAX_REVIEW_PIXELS',40*32*2):
            r=artist_map.export(self.project,self.output(),shot='first',layer='draw')
            self.assertEqual(r['focus']['frames'],[0,4]);self.assertTrue(r['focus']['sampled'])
            with self.assertRaises(ValueError):artist_map.export(self.project,self.output('failure'),frames=[0,1,2])
            self.assertFalse(self.output('failure').exists())


if __name__=='__main__':unittest.main()
