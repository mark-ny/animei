"""Explicit held-cell overlays on an articulated, cropped native drawing bank."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageDraw
from anime_engine.core import Scene
from anime_engine import cel_edit as c
from anime_engine.project_history import _canonical,_digest

def write(p,d):p.write_bytes(_canonical(d))
def inv(root):return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in root.rglob("*") if p.is_file()}

class CelEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/"src";self.src.mkdir()
        for i,name in enumerate(("pose-a.png","pose-b.png","pose-c.png")):
            im=Image.new("RGBA",(24,30));d=ImageDraw.Draw(im)
            d.rectangle((7,5,13,13),fill=(200,150,80,255))
            d.rectangle((5+i*5,14,12+i*5,26),fill=(80+i*50,30,100,255));im.save(self.src/name)
        Image.new("RGBA",(16,16),(40,100,180,255)).save(self.src/"other.png")
        self.doc={"version":1,"canvas":{"width":96,"height":100,"fps":10,"duration":1.2},
          "camera":{"transform":{"scale":1},"keyframes":[{"t":0,"scale":1},{"t":1.2,"scale":1.1}]},
          "layers":[{"id":"arm","pivot":[10,8],"transform":{"x":40,"y":30},
                     "keyframes":[{"t":0,"rotation":0},{"t":1.2,"rotation":30}]},
                    {"id":"hand","parent":"arm","z":1,"cels":[{"t":0,"asset":"pose-a.png"},
                        {"t":.3,"asset":"pose-b.png"},{"t":.5,"asset":"pose-b.png"},
                        {"t":.7,"asset":"pose-c.png"},{"t":1.2,"asset":"pose-a.png"}]},
                    {"id":"other","asset":"other.png","transform":{"x":50,"y":50},"z":2}]}
        self.scene=self.src/"scene.json";write(self.scene,self.doc)
        self.req={"version":1,"layer":"hand","intervals":[{"start":2,"end":4,"asset":"pose-c.png"},
                   {"start":7,"end":9,"asset":"pose-b.png"}],
                   "pins":[{"id":"wrist","point":[10,8]}],"preview_frames":[1,2,4,7,9,11]}
        self.request=self.root/"request.json";write(self.request,self.req)

    def test_actual_overlay_keeps_world_and_unedited_pixels(self):
        before=inv(self.src);planpath=self.root/"plan.json"
        p=c.create_plan(self.scene,self.request,planpath)
        self.assertEqual(p["exposure"]["changed_ranges"],[[2,4],[7,9]])
        self.assertEqual(p["exposure"]["unchanged_frame_count"],8)
        result=c.apply(self.scene,planpath,self.root/"new")
        a=Scene(self.scene);b=Scene(result["scene"])
        for f in range(12):
            self.assertEqual(a.world_matrices(f/10),b.world_matrices(f/10))
            self.assertEqual(a.camera.evaluate(f/10),b.camera.evaluate(f/10))
            self.assertEqual(a.frame(f).tobytes()==b.frame(f).tobytes(),f not in (2,3,7,8))
        r=json.loads(Path(result["scene"]).read_text());hand=r["layers"][1]["cels"]
        self.assertIn({"t":.5,"asset":"pose-b.png"},hand) # redundant untouched original
        self.assertIn({"t":1.2,"asset":"pose-a.png"},hand) # original terminal
        self.assertEqual(inv(self.src),before)
        self.assertEqual(inv(self.root/"new")["pose-a.png"],before["pose-a.png"])
        with self.assertRaises(ValueError):c.apply(self.scene,planpath,self.root/"new")

    def test_adjacent_intervals_and_end_terminal_restore(self):
        self.doc["layers"][1]["cels"].pop();write(self.scene,self.doc)
        self.req["intervals"]=[{"start":0,"end":2,"asset":"pose-b.png"},
                               {"start":2,"end":4,"asset":"pose-c.png"},
                               {"start":10,"end":12,"asset":"pose-a.png"}]
        self.req["preview_frames"]=[0,2,4,11];write(self.request,self.req)
        p=c.create_plan(self.scene,self.request,self.root/"plan.json")
        self.assertEqual(p["exposure"]["before_terminal_asset"],"pose-c.png")
        self.assertEqual(p["exposure"]["after_terminal_asset"],"pose-c.png")
        self.assertEqual(p["exposure"]["changed_ranges"],[[0,4],[10,12]])

    def test_reject_bad_interval_and_pin_and_unselected_name(self):
        invalid=[{"start":1,"end":4,"asset":"pose-b.png"},{"start":3,"end":5,"asset":"pose-c.png"}]
        self.req["intervals"]=invalid;write(self.request,self.req)
        with self.assertRaises(ValueError):c.create_plan(self.scene,self.request,self.root/"plan.json")
        self.req["intervals"]=[{"start":0,"end":1,"asset":"other.png"}];write(self.request,self.req)
        with self.assertRaises(ValueError):c.create_plan(self.scene,self.request,self.root/"plan.json")
        self.req["intervals"]=[{"start":0,"end":1,"asset":"../outside.png"}];write(self.request,self.req)
        with self.assertRaises(ValueError):c.create_plan(self.scene,self.request,self.root/"plan.json")
        self.req["intervals"]=[{"start":0,"end":1,"asset":"pose-b.png"}]
        self.req["pins"]=[{"id":"bad","point":[20,7]}];self.req["preview_frames"]=[0];write(self.request,self.req)
        with self.assertRaises(ValueError):c.create_plan(self.scene,self.request,self.root/"plan.json")
        self.req["pins"]=[{"id":"wrist","point":[10,8]}];self.req["intervals"]=[{"start":0,"end":1,"asset":"pose-a.png"}]
        write(self.request,self.req)
        with self.assertRaises(ValueError):c.create_plan(self.scene,self.request,self.root/"plan.json")

    def test_reject_subframe_and_wrong_size_and_matte_source(self):
        self.doc["layers"][1]["cels"][1]["t"]=.31;write(self.scene,self.doc)
        with self.assertRaises(ValueError):c.inspect(self.scene,"hand")
        self.doc["layers"][1]["cels"][1]["t"]=.3;write(self.scene,self.doc)
        Image.new("RGBA",(25,30),(255,255,255,255)).save(self.src/"pose-c.png")
        with self.assertRaises(ValueError):c.inspect(self.scene,"hand")
        Image.new("RGBA",(24,30),(255,255,255,255)).save(self.src/"pose-c.png")
        self.doc["layers"][2]["alpha_matte"]="hand";write(self.scene,self.doc)
        with self.assertRaises(ValueError):c.inspect(self.scene,"hand")

    def test_plan_tamper_and_stale_source_refused(self):
        path=self.root/"plan.json";p=c.create_plan(self.scene,self.request,path)
        self.assertEqual(p["sha256"],_digest({k:v for k,v in p.items() if k!="sha256"}))
        p["exposure"]["changed_frame_count"]=999
        bad=self.root/"tampered.json";write(bad,p)
        with self.assertRaises(ValueError):c.apply(self.scene,bad,self.root/"bad")
        self.assertFalse((self.root/"bad").exists())
        Image.new("RGBA",(24,30),(255,255,255,255)).save(self.src/"pose-a.png")
        with self.assertRaises(ValueError):c.apply(self.scene,path,self.root/"stale")
        self.assertFalse((self.root/"stale").exists())

    def test_contained_dependency_and_request_symlink(self):
        target=self.root/"external.png";(self.src/"pose-a.png").rename(target)
        (self.src/"pose-a.png").symlink_to(target)
        with self.assertRaises((OSError,ValueError)):c.inspect(self.scene,"hand")
        link=self.root/"linked-request.json";link.symlink_to(self.request)
        with self.assertRaises(ValueError):c.create_plan(self.scene,link,self.root/"plan.json")

if __name__=="__main__":unittest.main()
