"""Registered rig joins, manually drawn in-between art and actual scene output."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image,ImageDraw
from anime_engine.rig_parts import RigParts,compile_rig
from anime_engine.core import Scene,IDENTITY
from anime_engine.rig import point


class RigPartsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve();self.path=self.root/'rig.json'
        for name,color,box in [('upper','red',(7,7,29,30)),('lower','blue',(20,20,39,39)),('lower-half','green',(19,20,40,40))]:
            image=Image.new('RGBA',(48,48));ImageDraw.Draw(image).rectangle(box,fill=color);image.save(self.root/f'{name}.png')
        self.data={'version':1,'canvas':{'width':48,'height':48,'fps':29,'frames':12},
          'controls':[{'id':'shoulder','pivot':[10,10]},{'id':'elbow','pivot':[24,24],'parent':'shoulder'}],
          'parts':[{'id':'upper-art','drawing':'upper.png','control':'shoulder','anchors':[{'id':'proximal','point':[10,10],'control':'shoulder'},
                      {'id':'joint-a','point':[24,24],'control':'elbow'}]},
                    {'id':'lower-art','drawing':'lower.png','control':'elbow','anchors':[{'id':'joint-b','point':[24,24],'control':'elbow'}],
                     'variants':[{'id':'half','drawing':'lower-half.png'}]}],
          'draw_order':['upper-art','lower-art']}
        self.write(self.path,self.data)

    @staticmethod
    def write(path,data):path.write_text(json.dumps(data),encoding='utf-8')

    def test_compiled_rest_controls_and_moving_joint_match(self):
        result=compile_rig(self.path,self.root/'scene.json');self.assertEqual(result['rest_identity_controls'],2)
        scene=Scene(result['output']);self.assertEqual(scene.frames,12)
        matrices,_=scene.world_matrices(0,rest=True);self.assertEqual(matrices['shoulder'],IDENTITY);self.assertEqual(matrices['elbow'],IDENTITY)
        self.assertEqual(scene.frame(0).getpixel((25,25)),(0,0,255,255))
        report=RigParts(self.path).summary();anchor=report['parts'][0]['variants']['base']['anchors'][1]
        self.assertEqual(anchor['relationship'],'child');self.assertEqual(anchor['pivot_error_px'],0);self.assertEqual(anchor['alpha'],255)
        # Move both arm controls. The linked proximal/distal joint is the
        # same transformed position even as the individual drawings rotate.
        doc=json.loads((self.root/'scene.json').read_text())
        for row in doc['layers']:
            if row['id']=='shoulder':row['keyframes']=[{'t':0.3,'rotation':-55}]
            if row['id']=='elbow':row['keyframes']=[{'t':0.3,'rotation':35}]
        posed=self.root/'posed.json';self.write(posed,doc);actor=Scene(posed)
        for frame in range(actor.frames):
            matrices,_=actor.world_matrices(frame/29)
            a=point(matrices['upper-art'],24,24);b=point(matrices['lower-art'],24,24)
            self.assertAlmostEqual(a[0],b[0],places=8);self.assertAlmostEqual(a[1],b[1],places=8)

    def test_variant_ticks_and_editable_depth_order(self):
        plan=self.root/'plan.json';self.write(plan,{'version':1,'cels':{'lower-art':[{'frame':0,'variant':'base'},{'frame':4,'variant':'half'},{'frame':9,'variant':'base'}]},'draw_order':['upper-art','lower-art']})
        output=self.root/'variants.json';compile_rig(self.path,output,plan)
        scene=Scene(output)
        for i in range(12):self.assertEqual(scene.frame(i).getpixel((25,25)),(0,128,0,255) if 4<=i<9 else (0,0,255,255))
        reversed_plan=self.root/'reverse.json';self.write(reversed_plan,{'version':1,'draw_order':['lower-art','upper-art']})
        target=self.root/'reversed-scene.json';compile_rig(self.path,target,reversed_plan)
        self.assertEqual(Scene(target).frame(0).getpixel((25,25)),(255,0,0,255))

    def test_bad_anchor_variant_visibility_and_hierarchy_reject(self):
        cases=[(lambda d:d['parts'][1]['variants'][0].update(anchors={'joint-b':[30,24]}),'disagrees'),
               (lambda d:d['parts'][0]['anchors'][0].update(point=[0,0]),'disagrees'),
               (lambda d:d['parts'][1]['anchors'].append({'id':'outside','point':[0,0]}),'visible alpha'),
               (lambda d:d['controls'][0].update(parent='elbow'),'cyclic'),
               (lambda d:d.update(draw_order=['lower-art','lower-art']),'draw_order')]
        for change,error in cases:
            with self.subTest(error=error):
                d=copy.deepcopy(self.data);change(d);self.write(self.path,d)
                with self.assertRaisesRegex(ValueError,error):RigParts(self.path)

    def test_stale_paths_and_non_destructive_output(self):
        old={p:p.read_bytes() for p in self.root.glob('*.png')}
        target=self.root/'scene.json';compile_rig(self.path,target)
        with self.assertRaises(ValueError):compile_rig(self.path,target)
        for p,v in old.items():self.assertEqual(p.read_bytes(),v)
        rig=RigParts(self.path);Image.new('RGBA',(48,48),'navy').save(self.root/'lower.png')
        with self.assertRaisesRegex(ValueError,'changed'):rig.scene_document()
        self.assertFalse(list(self.root.glob('.rig-parts-*')))
        spec=copy.deepcopy(self.data);spec['parts'][0]['drawing']='../outside.png';self.write(self.path,spec)
        with self.assertRaises(ValueError):RigParts(self.path)

    def test_real_cli_and_unknown_variant_reject(self):
        def run(*args):
            return subprocess.run([sys.executable,'-m','anime_engine.rig_parts',*map(str,args)],capture_output=True,text=True)
        checked=run('validate',self.path);self.assertEqual(checked.returncode,0,checked.stderr)
        target=self.root/'scene.json';made=run('compile',self.path,'--out',target);self.assertEqual(made.returncode,0,made.stderr)
        self.assertEqual(json.loads(made.stdout)['layers'],4)
        plan=self.root/'bad.json';self.write(plan,{'version':1,'cels':{'lower-art':[{'frame':0,'variant':'unknown'}]}})
        no=self.root/'no.json';bad=run('compile',self.path,'--plan',plan,'--out',no)
        self.assertEqual(bad.returncode,2);self.assertFalse(no.exists())
