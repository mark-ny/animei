"""Exact scene-scoped cached affine windows and actual retained pixel ledger."""
import json
import math
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from anime_engine.affine import source_window
from anime_engine.core import Scene
from anime_engine.rendering import PatchCache


class CacheAffineWindowTests(unittest.TestCase):
    def art(self,size,rect,seed):
        rng=random.Random(seed)
        w,h=size
        image=Image.frombytes("RGBA",size,rng.randbytes(w*h*4))
        alpha=Image.new("L",size)
        x0,y0,x1,y1=rect
        alpha.paste(Image.frombytes("L",(x1-x0,y1-y0),rng.randbytes((x1-x0)*(y1-y0))),(x0,y0))
        image.putalpha(alpha)
        return image

    def scene(self,root,image,mode):
        image.save(root/"source.png")
        p=root/"scene.json"
        p.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":96,"fps":12,"duration":1},
            "layers":[{"id":"source","asset":"source.png","transform":{"x":-3.25,"y":2.5},
                       "keyframes":[{"t":1,"x":7.25,"y":-1.3,"rotation":10}]}]}))
        with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":mode}):
            s=Scene(p)
        return s,next(iter(s.assets.values()))

    def test_raw_transforms_exact_with_cached_zero_origin_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            scene,source=self.scene(root,self.art((128,192),(13,17,48,58),83),"1")
            box=source_window(source,scene.bboxes[id(source)])
            self.assertIsNotNone(box)
            cache=PatchCache(1);cache.bind(scene)
            rng=random.Random(537)
            transforms=[(1,0,0,0,1,0),(1,0,-10,0,1,4),(1,0,60,0,1,70),
                        (.0001,0,box[2]-.0000000001,0,.0001,box[3]+.0000000001),
                        (1,0,-2**30,0,1,2**30)]
            for n in range(800):
                angle=rng.uniform(-math.pi,math.pi);scale=10**rng.uniform(-3,2)
                a=math.cos(angle)*scale;c=math.sin(angle)*scale
                e,f=rng.uniform(-50,160),rng.uniform(-50,225)
                if n%7==0:e=box[2]+rng.uniform(-5,5);f=box[3]+rng.uniform(-5,5)
                transforms.append((a,c,e,-c,a,f))
            for t in transforms:
                expected=source.transform((21,29),Image.Transform.AFFINE,t,Image.Resampling.BICUBIC)
                got=cache.transform(source,(21,29),t)
                self.assertEqual(got.tobytes(),expected.tobytes())
            stats=cache.stats()
            pixels=box[2]*box[3]
            self.assertEqual(stats["source_misses"],1)
            self.assertEqual(stats["source_hits"],len(transforms)-1)
            self.assertEqual(stats["source_window_conversions"],1)
            self.assertEqual(stats["source_window_hits"],len(transforms)-1)
            self.assertEqual(stats["source_pixels_converted"],pixels)
            self.assertEqual(stats["source_pixels_avoided"],source.width*source.height-pixels)
            self.assertEqual(stats["peak_cached_bytes"],pixels*4)
            self.assertEqual(cache.bytes,pixels*4)
            key=("source",id(source),box)
            self.assertIn(key,cache.entries)

    def test_one_axis_window_preserves_original_border_sampling(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for rect in ((100,0,128,8),(0,160,8,192)):
                scene,source=self.scene(root,self.art((128,192),rect,57),"1")
                box=source_window(source,scene.bboxes[id(source)])
                self.assertIsNotNone(box)
                self.assertTrue(box[2]==source.width or box[3]==source.height)
                cache=PatchCache(1);cache.bind(scene)
                transforms=[(1,0,rect[0]-2,0,1,rect[1]-2),
                            (.81,.23,rect[0]+.49999999,-.2,.9,rect[1]-.49999999),
                            (-1,0,source.width,0,-1,source.height),
                            (1,0,box[2]-3,0,1,box[3]-3)]
                for t in transforms:
                    expected=source.transform((32,29),Image.Transform.AFFINE,t,Image.Resampling.BICUBIC)
                    self.assertEqual(cache.transform(source,(32,29),t).tobytes(),expected.tobytes())
                self.assertEqual(cache.stats()["source_window_conversions"],1)
                self.assertEqual(cache.stats()["source_window_hits"],len(transforms)-1)
                self.assertEqual(cache.bytes,box[2]*box[3]*4)

    def test_budget_reuse_identity_invalidation_and_legacy_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source_image=self.art((1024,1024),(5,5,30,45),17)
            legacy,_=self.scene(root,source_image,"0")
            opt,source=self.scene(root,source_image,"1")
            baseline=PatchCache(1);window=PatchCache(1)
            for frame in range(legacy.frames):
                expected=legacy.frame(frame,patch_cache=baseline).tobytes()
                self.assertEqual(opt.frame(frame,patch_cache=window).tobytes(),expected)
            a,b=baseline.stats(),window.stats()
            self.assertEqual(a["source_hits"],0)
            self.assertGreater(a["source_misses"],1)
            self.assertEqual(a["source_window_conversions"],0)
            self.assertGreater(b["source_window_hits"],0)
            self.assertEqual(b["source_window_conversions"],1)
            self.assertLess(b["source_pixels_converted"],a["source_pixels_converted"])
            self.assertLessEqual(b["peak_cached_bytes"],1024**2)
            box=source_window(source,opt.bboxes[id(source)])
            self.assertIn(("source",id(source),box),window.entries)
            # New source revision with changed pixels and bounds must clear
            # every previous source/patch, not reuse a stale image key.
            changed,changed_source=self.scene(root,self.art((1024,1024),(12,8,55,62),92),"1")
            window.bind(changed)
            self.assertEqual(window.bytes,0)
            self.assertFalse(window.entries)
            expected=changed_source.transform((24,26),Image.Transform.AFFINE,(1,0,0,0,1,0),Image.Resampling.BICUBIC)
            actual=window.transform(changed_source,(24,26),(1,0,0,0,1,0))
            self.assertEqual(actual.tobytes(),expected.tobytes())
            new_box=source_window(changed_source,changed.bboxes[id(changed_source)])
            self.assertIn(("source",id(changed_source),new_box),window.entries)
            self.assertNotIn(("source",id(source),box),window.entries)
            window.bind(None)
            self.assertEqual(window.bytes,0)
            self.assertFalse(window.entries)
            # Direct/unbound callers retain the original full-source behavior.
            t=(.91,.02,1.1,-.02,.91,4.2)
            expected=changed_source.transform((24,26),Image.Transform.AFFINE,t,Image.Resampling.BICUBIC)
            got=window.transform(changed_source,(24,26),t)
            self.assertEqual(got.tobytes(),expected.tobytes())
            self.assertEqual(window.bytes,0) # full 4 MiB source exceeds 1 MiB
            self.assertEqual(window.stats()["source_window_conversions"],2)


if __name__=="__main__":
    unittest.main()
