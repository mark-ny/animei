"""Independently animated alpha mattes with exact screen-space clipping."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image,ImageDraw,ImageChops

from anime_engine.core import Scene
from anime_engine.matte import clip_patch
from anime_engine.rendering import PatchCache,render,verify_mp4
from anime_engine.project_bundle import pack,restore
from anime_engine.timeline import Project


class MattePatchTests(unittest.TestCase):
    def test_exact_positioned_alpha_product_and_cache_immutability(self):
        a=Image.new("RGBA",(5,5),(190,90,40,130))
        m=Image.new("RGBA",(4,4),(255,0,0,128))
        old=a.tobytes();mask_before=m.tobytes()
        result, at=clip_patch((a,(3,2)),(m,(5,1)))
        self.assertEqual(at,(5,2))
        self.assertEqual(result.size,(3,3))
        self.assertEqual(result.getpixel((0,0)),(190,90,40,130*128//255))
        self.assertEqual(a.tobytes(),old);self.assertEqual(m.tobytes(),mask_before)
        self.assertIsNone(clip_patch((a,(0,0)),(m,(100,100))))
        self.assertIsNone(clip_patch((a,(0,0)),None))


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"scene.json"
        light=Image.new("RGBA",(50,50),(230,180,70,160));light.save(self.root/"light.png")
        mask=Image.new("RGBA",(30,30));d=ImageDraw.Draw(mask)
        d.ellipse((1,1,28,28),fill=(30,220,140,128));d.rectangle((9,9,20,20),fill=(20,20,20,255))
        mask.save(self.root/"mask.png")
        mask2=Image.new("RGBA",(30,30));d=ImageDraw.Draw(mask2)
        d.rectangle((3,5,17,23),fill=(50,170,220,200));mask2.save(self.root/"mask2.png")
        self.doc={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,
                  "background":"#00000000"},
                  "camera":{"keyframes":[{"t":0,"x":0,"scale":1},{"t":1,"x":2,"scale":1.03}]},
                  "layers":[{"id":"light","asset":"light.png","transform":{"x":4,"y":6,"opacity":.8},
                            "alpha_matte":"mask"},
                            {"id":"mask","cels":[{"t":0,"asset":"mask.png"},{"t":.5,"asset":"mask2.png"}],
                             "matte_only":True,"transform":{"x":18,"y":12},
                             "keyframes":[{"t":0,"x":18,"rotation":0},
                                         {"t":1,"x":28,"rotation":15}]}]}
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.doc))

    def unmasked(self):
        doc=json.loads(json.dumps(self.doc))
        for row in doc["layers"]:
            row.pop("alpha_matte",None);row.pop("matte_only",None)
        alt=self.root/"plain.json"
        alt.write_text(json.dumps(doc))
        return Scene(alt)


class MatteTests(Fixture):
    def test_independent_transform_cels_opacity_and_subset_exact_alpha(self):
        masked=Scene(self.path);unmasked=self.unmasked();cache=PatchCache(1)
        for i in (0,3,5,6,9,11,2):
            actual=masked.frame(i,patch_cache=cache)
            light=unmasked.frame(i,layer_ids={"light"},transparent=True)
            mask=unmasked.frame(i,layer_ids={"mask"},transparent=True)
            self.assertEqual(actual.getchannel("A").tobytes(),
                             ImageChops.multiply(light.getchannel("A"),mask.getchannel("A")).tobytes())
            # Matte source's colored RGB never appears in the visible target.
            self.assertEqual(actual.tobytes(),masked.frame(i).tobytes())
            self.assertEqual(actual.tobytes(),masked.frame(i,layer_ids={"light"}).tobytes())
            self.assertIsNone(masked.frame(i,layer_ids={"mask"}).getbbox(alpha_only=True))
            for point in ((28,24),(36,20),(0,0)):
                if actual.getpixel(point)[3]:
                    self.assertEqual(actual.getpixel(point)[:3],light.getpixel(point)[:3])
        self.assertLessEqual(cache.stats()["peak_cached_bytes"],1024*1024)

    def test_visible_mask_order_reused_and_zero_opacity(self):
        self.doc["layers"][1]["matte_only"]=False
        self.doc["layers"].append({"id":"second","asset":"light.png",
                                   "transform":{"x":0,"y":0,"opacity":.4},"alpha_matte":"mask","z":3})
        self.write()
        p=Scene(self.path);reference=self.unmasked()
        for i in (0,6,11):
            mask=reference.frame(i,layer_ids={"mask"},transparent=True)
            light=reference.frame(i,layer_ids={"light"},transparent=True)
            second=reference.frame(i,layer_ids={"second"},transparent=True)
            light.putalpha(ImageChops.multiply(light.getchannel("A"),mask.getchannel("A")))
            second.putalpha(ImageChops.multiply(second.getchannel("A"),mask.getchannel("A")))
            out=Image.new("RGBA",p.size);out.alpha_composite(light);out.alpha_composite(mask);out.alpha_composite(second)
            self.assertEqual(p.frame(i).tobytes(),out.tobytes())
        self.doc["layers"][1]["transform"]["opacity"]=0
        self.write()
        self.assertIsNone(Scene(self.path).frame(0).getbbox(alpha_only=True))

    def test_invalid_references_and_budget(self):
        original=json.loads(json.dumps(self.doc))
        for bad in ("missing","light",False,None,""):
            self.doc=json.loads(json.dumps(original));self.doc["layers"][0]["alpha_matte"]=bad;self.write()
            with self.subTest(bad=bad),self.assertRaises(ValueError):Scene(self.path)
        self.doc=json.loads(json.dumps(original));self.doc["layers"][1]["alpha_matte"]="light";self.write()
        with self.assertRaises(ValueError):Scene(self.path)
        self.doc=json.loads(json.dumps(original));self.doc["layers"][1]["matte_only"]="true";self.write()
        with self.assertRaises(ValueError):Scene(self.path)
        self.doc=json.loads(json.dumps(original));self.doc["layers"][0].pop("alpha_matte");self.write()
        with self.assertRaisesRegex(ValueError,"referenced"):Scene(self.path)
        self.doc=original;self.write();scene=Scene(self.path)
        with patch("anime_engine.matte.MAX_MATTE_PIXELS",2),self.assertRaisesRegex(ValueError,"pixel budget"):
            scene.frame(0)

    def test_mesh_matte(self):
        try:import numpy
        except ImportError:self.skipTest("NumPy mesh extra unavailable")
        self.doc["layers"][1].pop("cels")
        self.doc["layers"][1]["asset"]="mask.png"
        self.doc["layers"][1]["mesh"]={"vertices":[[0,0],[30,0],[30,30],[0,30]],
                                     "triangles":[[0,1,2],[0,2,3]],
                                     "morphs":{"bend":[[0,0],[0,0],[4,0],[-3,0]]},
                                     "morph_keys":{"bend":[{"t":0,"value":0},{"t":1,"value":1}]}}
        self.write()
        p=Scene(self.path);ref=self.unmasked()
        for i in (0,5,11):
            frame=p.frame(i)
            mask=ref.frame(i,layer_ids={"mask"},transparent=True)
            light=ref.frame(i,layer_ids={"light"},transparent=True)
            self.assertEqual(frame.getchannel("A").tobytes(),
                             ImageChops.multiply(light.getchannel("A"),mask.getchannel("A")).tobytes())

    def test_bundle_dependency_and_optional_mp4_decode(self):
        manifest=self.root/"project.json"
        manifest.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,"fps":12},
                                       "shots":[{"id":"one","scene":"scene.json","start":1,"end":7}]}))
        archive=self.root/"project.zip";pack(manifest,archive)
        relocated=restore(archive,self.root/"elsewhere")
        p=Project(relocated["project"])
        expected=Project(manifest)
        self.assertEqual(p.frame(3).tobytes(),expected.frame(3).tobytes())
        if shutil.which("ffmpeg") and shutil.which("ffprobe"):
            result=self.root/"matte.mp4"
            report=render(p,result,1)
            self.assertEqual(report["decoded_frames"],6)
            self.assertEqual(verify_mp4(result,p),6)


if __name__=="__main__":
    unittest.main()
