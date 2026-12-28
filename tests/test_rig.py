import json, math, tempfile, unittest, importlib.util
from pathlib import Path
from PIL import Image
from anime_engine.core import Scene
from anime_engine.rig import ik_angles, point, Mesh, cross

HAS_NUMPY=importlib.util.find_spec("numpy") is not None
def endpoint(origin,a,b,angles):
    r,s=map(math.radians,angles)
    return (origin[0]+a*math.cos(r)+b*math.cos(r+s),origin[1]+a*math.sin(r)+b*math.sin(r+s))

class RigTests(unittest.TestCase):
    def test_ik_reach_and_bend(self):
        for bend in (-1,1):
            angles=ik_angles((2,5),(10,12),7,7,bend)
            self.assertGreater(angles[1]*bend,0)
            x,y=endpoint((2,5),7,7,angles)
            self.assertAlmostEqual(x,10,places=6);self.assertAlmostEqual(y,12,places=6)
    def test_ik_clamps_without_stretch(self):
        x,y=endpoint((0,0),8,5,ik_angles((0,0),(30,0),8,5))
        self.assertAlmostEqual(x,13,places=4);self.assertAlmostEqual(y,0,places=5)
        x,y=endpoint((0,0),8,5,ik_angles((0,0),(0,0),8,5))
        self.assertAlmostEqual(math.hypot(x,y),3,places=4)
    @unittest.skipUnless(HAS_NUMPY,"optional mesh dependency missing")
    def test_mesh_identity_no_diagonal_seam(self):
        im=Image.new("RGBA",(12,12),(220,20,40,180))
        verts=[[0,0],[12,0],[0,12],[12,12]]
        m=Mesh({"vertices":verts,"triangles":[[0,1,3],[0,3,2]]},im,{},1)
        pic,origin=m.rasterize(verts,(12,12))
        self.assertEqual(origin,(0,0));self.assertEqual(pic.tobytes(),im.tobytes())
        with self.assertRaises(ValueError):m.rasterize([[0,0],[0,12],[12,0],[12,12]],(12,12))
    def test_skin_and_expression(self):
        I=(1,0,0,1,0,0);moved=(1,0,0,1,10,4)
        im=Image.new("RGBA",(10,10),"red")
        d={"vertices":[[0,0],[10,0],[0,10]],"triangles":[[0,1,2]],"weights":[{"a":1},{"b":1},{"a":.5,"b":.5}],"morphs":{"smile":[[0,0],[0,0],[2,-2]]},"morph_keys":{"smile":[{"t":1,"value":1}]}}
        m=Mesh(d,im,{"a":{},"b":{}},1)
        dest=m.deform(1,"mesh",{"a":I,"b":moved,"mesh":I},{"a":I,"b":I,"mesh":I},I)
        self.assertEqual(dest,[(0,0),(20,4),(7,10)])
        d["weights"]=[{"a":.4},{"b":1},{"a":1}]
        with self.assertRaises(ValueError): Mesh(d,im,{"a":{},"b":{}},1)
    @unittest.skipUnless(HAS_NUMPY,"optional mesh dependency missing")
    def test_full_scene_ik_mesh(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);Image.new("RGBA",(20,8),"red").save(root/"s.png")
            d={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,"background":"#000"},"layers":[
                {"id":"upper","transform":{"x":20,"y":20}},
                {"id":"lower","parent":"upper","transform":{"x":10}},
                {"id":"target","transform":{"x":32,"y":32}},
                {"id":"sleeve","asset":"s.png","transform":{"x":20,"y":16},"mesh":{"vertices":[[0,0],[20,0],[0,8],[20,8]],"triangles":[[0,1,3],[0,3,2]],"weights":[{"upper":1},{"lower":1},{"upper":1},{"lower":1}]}}
                ],"ik":[{"upper":"upper","lower":"lower","target":"target","upper_length":10,"lower_length":10}]}
            f=root/"scene.json";f.write_text(json.dumps(d));s=Scene(f)
            world,_=s.world_matrices(0)
            self.assertAlmostEqual(point(world["lower"],10,0)[0],32,places=6)
            self.assertAlmostEqual(point(world["lower"],10,0)[1],32,places=6)
            im=s.frame(0);self.assertIn(bytes((255,0,0,255)),im.tobytes())
    def test_ora_roundtrip_visible_and_hidden(self):
        from anime_engine.paint import paint
        from anime_engine.ora import import_ora
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);doc={"width":32,"height":32,"layers":[{"name":"base","shapes":[{"type":"rect","box":[0,0,31,31],"fill":"#00ff00"}]},{"name":"hidden","visible":False,"shapes":[{"type":"rect","box":[0,0,31,31],"fill":"#ff0000"}]}]}
            f=p/"doc.json";f.write_text(json.dumps(doc));ora=paint(f,p/"paint")
            result=import_ora(ora,p/"import")
            self.assertEqual(result["layers"],2)
            self.assertEqual(Image.open(p/"paint/merged.png").tobytes(),Image.open(p/"import/merged.png").tobytes())
            data=json.loads((p/"import/layers.json").read_text());self.assertFalse(data["layers"][1]["visible"])
if __name__=="__main__":unittest.main()
