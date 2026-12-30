"""Cross-shot review uses real Scene camera and world transforms."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image,ImageDraw
from anime_engine.shot_match import compare,review


class ShotMatchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        for name,positions,camera in [('wide',[(10,10),(30,10),(10,30)],{'scale':.9,'x':4,'y':2}),
                                      ('close',[(15,15),(45,15),(15,45)],{'scale':1,'x':0,'y':0})]:
            folder=self.root/name;folder.mkdir();image=Image.new('RGBA',(64,64));d=ImageDraw.Draw(image)
            for x,y in positions:d.ellipse((x-3,y-3,x+3,y+3),fill='orange')
            image.save(folder/'art.png')
            doc={'version':1,'canvas':{'width':64,'height':64,'fps':24,'duration':1},'camera':{'transform':camera},
                 'layers':[{'id':'control','transform':{'x':0,'y':0}},{'id':'art','parent':'control','asset':'art.png'}]}
            self.write(folder/'scene.json',doc)
        self.spec=self.root/'match.json';self.data={'version':1,'outgoing':{'scene':'wide/scene.json','frame':4},
            'incoming':{'scene':'close/scene.json','frame':0},'max_error_px':.05,'anchors':[
             {'id':i,'outgoing':{'layer':'art','point':a},'incoming':{'layer':'control','point':b}}
              for i,a,b in [('a',[10,10],[15,15]),('b',[30,10],[45,15]),('c',[10,30],[15,45])]]}
        self.write(self.spec,self.data)

    @staticmethod
    def write(path,data):path.write_text(json.dumps(data),encoding='utf-8')

    def test_exact_camera_projected_fit(self):
        report,_=compare(self.spec)
        self.assertAlmostEqual(report['screen_scale'],1.5/.9,places=8)
        self.assertAlmostEqual(report['screen_rotation_degrees'],0,places=8)
        self.assertLess(report['max_error_px'],1e-8)
        projected=report['outgoing']['anchors']['a']['screen_point']
        self.assertAlmostEqual(projected[0],16.2);self.assertAlmostEqual(projected[1],14.2)
        self.assertEqual(report['incoming']['anchors']['b']['screen_point'],[45,15])

    def test_bad_contact_and_collinear_points_fail(self):
        data=copy.deepcopy(self.data);data['anchors'][2]['incoming']['point']=[15,41];self.write(self.spec,data)
        with self.assertRaisesRegex(ValueError,'residual'):compare(self.spec)
        data=copy.deepcopy(self.data)
        data['anchors'][2]['outgoing']['point']=[20,10];data['anchors'][2]['incoming']['point']=[30,15];self.write(self.spec,data)
        with self.assertRaisesRegex(ValueError,'non-collinear'):compare(self.spec)

    def test_reject_path_duplicate_and_outside_frame(self):
        for mutate,error in [(lambda d:d['outgoing'].update(scene='../outside.json'),'normalized local relative'),
                             (lambda d:d['anchors'][1].update(id='a'),'unique ID'),
                             (lambda d:d['anchors'][0]['outgoing'].update(point=[64,64]),'expected finite number')]:
            data=copy.deepcopy(self.data);mutate(data);self.write(self.spec,data)
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,error):compare(self.spec)

    def test_projected_outside_frame_fails(self):
        path=self.root/'wide/scene.json';doc=json.loads(path.read_text());doc['camera']['transform']['x']=40;self.write(path,doc)
        with self.assertRaisesRegex(ValueError,'outside frame'):compare(self.spec)

    def test_real_cli_review_and_no_overwrite(self):
        before={p:p.read_bytes() for p in [self.spec,*self.root.glob('*/scene.json')]}
        target=self.root/'review'
        run=subprocess.run([sys.executable,'-m','anime_engine.shot_match','review',str(self.spec),'--out',str(target)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr);self.assertTrue((target/'match.png').is_file())
        report=json.loads((target/'match.json').read_text());self.assertLess(report['max_error_px'],1e-8)
        with self.assertRaisesRegex(ValueError,'fresh output'):review(self.spec,target)
        for path,data in before.items():self.assertEqual(path.read_bytes(),data)
        self.assertFalse(list(self.root.glob('.shot-match-*')))
