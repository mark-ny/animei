"""Direct native path drawing and coordinate-registration helpers."""
from __future__ import annotations
import copy
from pathlib import Path
import tempfile
import types
import unittest
from PIL import Image
from anime_engine.native_ink import NativeInk


class NativeInkTests(unittest.TestCase):
    def test_path_rasterization_native_coordinates(self):
        ink=NativeInk(120,160,2.0,(10,20),2)
        image=ink.canvas();self.assertEqual(image.size,(240,320))
        ink.shape(image,[(10,10),(30,10),(30,40),(10,40)],'orange')
        ink.stroke(image,[(20,20),(20,30)],'blue',2)
        ink.oval(image,(35,15,45,25),'green')
        result=ink.finish(image);self.assertEqual(result.size,(120,160))
        self.assertEqual(result.getpixel((35,45)),(255,165,0,255))
        blue=result.getpixel((50,70));self.assertGreater(blue[2],240);self.assertLess(blue[0],20);self.assertEqual(blue[3],255)
        self.assertEqual(result.getpixel((90,60)),(0,128,0,255))
        self.assertEqual(result.getpixel((5,5))[3],0)
        self.assertEqual(ink.point([20,30]),[50,80]);self.assertEqual(ink.vector([20,30]),[40,60])

    def test_bind_trusted_recipe_and_restore_even_on_failure(self):
        old_canvas=lambda: 'old canvas';old_shape=lambda *args:'old shape'
        module=types.SimpleNamespace(canvas=old_canvas,shape=old_shape)
        ink=NativeInk(64,64,1,(0,0),1)
        with self.assertRaises(RuntimeError):
            with ink.bind(module):
                image=module.canvas();module.shape(image,[(10,10),(20,10),(20,20),(10,20)],'red')
                self.assertEqual(image.getpixel((15,15)),(255,0,0,255));raise RuntimeError('artist error')
        self.assertIs(module.canvas,old_canvas);self.assertIs(module.shape,old_shape)

    def test_map_strip_preserves_weights_and_anchor_transform(self):
        ink=NativeInk(1080,1920,2.4,(-228,120),2)
        spec={'version':1,'layer':'sleeve','columns':5,'sections':[{'left':[380,280],'right':[400,280],'weights':{'upper':1}},
              {'left':[420,365],'right':[438,365],'weights':{'upper':.5,'lower':.5}}],
              'anchors':[{'point':[429,365],'id':'elbow','section':1,'column':2,'control':'lower'}],
              'test_poses':[{'upper':-45,'lower':35}]}
        before=copy.deepcopy(spec);mapped=ink.map_strip(spec)
        self.assertEqual(spec,before);self.assertAlmostEqual(mapped['anchors'][0]['point'][0],801.6);self.assertEqual(mapped['anchors'][0]['point'][1],996.0)
        self.assertEqual(mapped['sections'][1]['weights'],{'upper':.5,'lower':.5});self.assertEqual(mapped['test_poses'],spec['test_poses'])
        self.assertEqual(ink.point([435,450]),[816,1200])

    def test_image_budget_and_non_destructive_save(self):
        with self.assertRaisesRegex(ValueError,'pixel budget'):NativeInk(3840,3840,1,(0,0),2)
        ink=NativeInk(64,64,1,(0,0),2)
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'native.png';image=ink.canvas();ink.oval(image,(20,20,40,40),'gold');ink.save(image,target)
            with Image.open(target) as result:self.assertEqual(result.size,(64,64))
            old=target.read_bytes()
            with self.assertRaises(FileExistsError):ink.save(image,target)
            self.assertEqual(target.read_bytes(),old)
