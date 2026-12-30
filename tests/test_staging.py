"""Stage depth and artwork are editable without modifying character controls."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image,ImageDraw
from anime_engine.staging import stage_scene
from anime_engine.core import Scene


class StagingTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        def art(name,box,color):
            image=Image.new('RGBA',(64,64));ImageDraw.Draw(image).rectangle(box,fill=color);image.save(self.root/name)
        art('old.png',(0,0,63,63),'black');art('character.png',(20,12,43,52),'blue')
        art('far.png',(0,0,63,63),'red');art('prop.png',(35,35,55,47),'green');art('desk.png',(0,48,63,63),'orange')
        self.source=self.root/'source.json';self.spec=self.root/'stage.json'
        self.doc={'version':1,'canvas':{'width':64,'height':64,'fps':24,'duration':1},'layers':[
             {'id':'background','asset':'old.png','z':-10},{'id':'torso','pivot':[32,32],'transform':{'x':32,'y':32}},
             {'id':'actor','asset':'character.png','parent':'torso','z':2}]}
        self.data={'version':1,'remove':['background'],'groups':[{'id':'far-depth'},{'id':'desk-depth','keyframes':[{'t':.5,'x':2}]}],
              'layers':[{'id':'far','asset':'far.png','group':'far-depth','z':-20},
                        {'id':'prop','asset':'prop.png','group':'desk-depth','z':1},
                        {'id':'desk','asset':'desk.png','group':'desk-depth','z':10}],
              'camera':{'transform':{'scale':1,'x':0,'y':0}}}
        self.write(self.source,self.doc);self.write(self.spec,self.data)

    @staticmethod
    def write(path,data):path.write_text(json.dumps(data),encoding='utf-8')

    def test_preserves_rig_layers_and_actual_depth(self):
        old=self.source.read_bytes();target=self.root/'staged.json';report=stage_scene(self.source,self.spec,target)
        self.assertEqual(report['retained_rig_nodes'],2);self.assertEqual(report['stage_groups'],['far-depth','desk-depth'])
        result=json.loads(target.read_text())
        self.assertEqual([l for l in result['layers'] if l['id'] in ('torso','actor')],self.doc['layers'][1:])
        self.assertEqual(self.source.read_bytes(),old)
        scene=Scene(target);frame=scene.frame(0)
        self.assertEqual(frame.getpixel((5,5)),(255,0,0,255))
        self.assertEqual(frame.getpixel((40,40)),(0,0,255,255))  # actor in front of prop
        self.assertEqual(frame.getpixel((48,40)),(0,128,0,255))
        self.assertEqual(frame.getpixel((28,50)),(255,165,0,255)) # desk foreground
        self.assertEqual(scene.frame(12).getpixel((56,40)),(0,128,0,255))
        self.assertEqual(scene.frame(12).getpixel((25,35)),(0,0,255,255)) # independent actor

    def test_invalid_group_or_remove_control_preserves_original(self):
        for change,text in [(lambda d:d.update(remove=['torso']),'independent artwork'),
                            (lambda d:d['layers'][1].update(group='unknown'),'unknown stage'),
                            (lambda d:d['groups'][0].update(id='actor'),'duplicate'),
                            (lambda d:d['layers'][1].update(asset='../external.png'),'relative paths')]:
            data=copy.deepcopy(self.data);change(data);self.write(self.spec,data)
            with self.subTest(text=text),self.assertRaisesRegex(ValueError,text):stage_scene(self.source,self.spec,self.root/'bad.json')
            self.assertFalse((self.root/'bad.json').exists())
        self.assertEqual(json.loads(self.source.read_text()),self.doc)

    def test_camera_explicit_framing_and_no_overwrite(self):
        data=copy.deepcopy(self.data);data['camera']['transform']['scale']=1.25;data['camera']['transform']['y']=4
        self.write(self.spec,data);target=self.root/'staged.json';stage_scene(self.source,self.spec,target)
        result=json.loads(target.read_text());self.assertEqual(result['camera'],data['camera'])
        scene=Scene(target);self.assertEqual((scene.frames,scene.fps,scene.size),(24,24,(64,64)))
        previous=target.read_bytes()
        with self.assertRaises(ValueError):stage_scene(self.source,self.spec,target)
        self.assertEqual(target.read_bytes(),previous);self.assertFalse(list(self.root.glob('.stage-*')))

    def test_cli_and_strict_art_registration(self):
        target=self.root/'cli.json';run=subprocess.run([sys.executable,'-m','anime_engine.staging',str(self.source),str(self.spec),'--out',str(target)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr);self.assertTrue(json.loads(run.stdout)['valid'])
        Image.new('RGBA',(32,32),'purple').save(self.root/'wrong.png');data=copy.deepcopy(self.data);data['layers'][0]['asset']='wrong.png';self.write(self.spec,data)
        with self.assertRaisesRegex(ValueError,'canvas registration'):stage_scene(self.source,self.spec,self.root/'wrong-scene.json')
