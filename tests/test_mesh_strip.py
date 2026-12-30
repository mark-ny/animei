"""Author strip meshes with real bind raster coverage and bend safety checks."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image,ImageDraw
from anime_engine.core import Scene,IDENTITY
from anime_engine.mesh_strip import author,_json_pose
from anime_engine.rig import point

try:import numpy
except ImportError:numpy=None


@unittest.skipUnless(numpy is not None,'mesh rendering requires NumPy')
class MeshStripTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        self.scene=self.root/'scene.json';self.spec=self.root/'strip.json'
        im=Image.new('RGBA',(64,64));ImageDraw.Draw(im).rounded_rectangle((22,6,42,56),radius=7,fill='orange');im.save(self.root/'sleeve.png')
        doc={'version':1,'canvas':{'width':64,'height':64,'fps':24,'duration':1},'layers':[
             {'id':'upper','pivot':[32,16],'transform':{'x':32,'y':16}},
             {'id':'lower','parent':'upper','pivot':[32,32],'transform':{'x':32,'y':32}},
             {'id':'wrist','parent':'lower','pivot':[32,48],'transform':{'x':32,'y':48}},
             {'id':'sleeve','asset':'sleeve.png'}]}
        self.write(self.scene,doc)
        weights=[{'upper':1},{'upper':1},{'upper':.5,'lower':.5},{'lower':1},{'lower':1}]
        self.data={'version':1,'layer':'sleeve','columns':5,'sections':[
                   {'left':[18,y],'right':[46,y],'weights':w} for y,w in zip((3,16,32,48,60),weights)],
                   'anchors':[{'id':'shoulder','section':1,'column':2,'control':'upper','point':[32,16]},
                              {'id':'elbow','section':2,'column':2,'control':'lower','point':[32,32]},
                              {'id':'wrist','section':3,'column':2,'control':'wrist','point':[32,48]}],
                   'test_poses':[{'upper':-30,'lower':-45},{'upper':20,'lower':45}]}
        self.write(self.spec,self.data)

    @staticmethod
    def write(path,data):path.write_text(json.dumps(data),encoding='utf-8')

    def test_compile_bind_raster_bend_and_anchor_parity(self):
        previous=(self.root/'sleeve.png').read_bytes();out=self.root/'mesh.json';result=author(self.scene,self.spec,out)
        self.assertEqual((result['vertices'],result['triangles'],result['poses_checked']),(25,32,3))
        self.assertEqual(result['joint_anchor_checks'],9);self.assertLess(result['max_joint_gap_px'],1e-6)
        self.assertLessEqual(result['bind_alpha_max_difference'],2);self.assertGreater(result['min_triangle_area_ratio'],0)
        self.assertEqual((self.root/'sleeve.png').read_bytes(),previous)
        scene=Scene(out);mesh=scene.ids['sleeve']['mesh'];world=_json_pose(scene,{'upper':-30,'lower':-45});dest=mesh.deform(0,'sleeve',world,scene.bind,IDENTITY)
        self.assertAlmostEqual(dest[17][0],point(world['wrist'],32,48)[0],places=8)
        self.assertAlmostEqual(dest[17][1],point(world['wrist'],32,48)[1],places=8)
        patch=mesh.rasterize(dest,scene.size)
        self.assertIsNotNone(patch);self.assertGreater(patch[0].getbbox(alpha_only=True)[2],0)

    def test_reject_bad_weights_reversed_geometry_outside_art(self):
        for mutate,error in [(lambda d:d['sections'][0].update(weights={'upper':.5}),'sum'),
            (lambda d:d['sections'][2].update(left=[46,32],right=[18,32]),'winding'),
            (lambda d:[row.update(left=[30,row['left'][1]],right=[34,row['right'][1]]) for row in d['sections']],'cover source artwork'),
            (lambda d:d['anchors'][0].update(point=[31,16]),'control pivot')]:
            data=copy.deepcopy(self.data);mutate(data);self.write(self.spec,data)
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,error):author(self.scene,self.spec,self.root/'bad.json')
            self.assertFalse((self.root/'bad.json').exists())
        self.assertEqual(list(self.root.glob('.mesh-strip-*')),[])

    def test_bad_pose_foldover_detected(self):
        data=copy.deepcopy(self.data);data['anchors']=[];data['test_poses']=[{'lower':180}];self.write(self.spec,data)
        with self.assertRaisesRegex(ValueError,'foldover'):author(self.scene,self.spec,self.root/'bad.json')

    def test_actual_cli_and_no_overwrite(self):
        output=self.root/'mesh.json';run=subprocess.run([sys.executable,'-m','anime_engine.mesh_strip',str(self.scene),str(self.spec),'--out',str(output)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr);result=json.loads(run.stdout);self.assertTrue(result['valid'])
        old=output.read_bytes()
        with self.assertRaises(ValueError):author(self.scene,self.spec,output)
        self.assertEqual(output.read_bytes(),old)
