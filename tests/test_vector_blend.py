"""Exact optional vector source-over backend against scalar and edge cases."""
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from anime_engine import compositing as comp
from anime_engine.core import Scene
from anime_engine.rendering import PatchCache


class VectorBlendTests(unittest.TestCase):
    def setUp(self):
        try: import numpy
        except ImportError: self.skipTest("optional NumPy unavailable")

    def test_every_alpha_pair_extreme_colors_and_overflow(self):
        # Every possible source/backdrop alpha pair; RGB values include
        # saturated and zero channels, random values, hidden RGB, and
        # the uint32 worst case of fully opaque white in add/screen.
        size=(256,256);a=Image.new("RGBA",size);b=Image.new("RGBA",size)
        r=random.Random(19)
        back=[];front=[]
        for ba in range(256):
            for sa in range(256):
                back.append((255 if ba%2 else 0, r.randrange(256),255,ba))
                front.append((255 if sa%2 else 0,255,r.randrange(256),sa))
        back[-1]=(255,255,255,255);front[-1]=(255,255,255,255)
        a.putdata(back);b.putdata(front)
        source_bytes=b.tobytes();base_bytes=a.tobytes()
        for mode in ("multiply","screen","add"):
            scalar=a.copy();vector=a.copy()
            comp.blend_patch(scalar,(b,(0,0)),mode,backend="python")
            comp.blend_patch(vector,(b,(0,0)),mode,backend="numpy")
            self.assertEqual(vector.tobytes(),scalar.tobytes(),mode)
            self.assertEqual(vector.getpixel((255,255)),(255,255,255,255))
        self.assertEqual(b.tobytes(),source_bytes)
        self.assertEqual(a.tobytes(),base_bytes)

    def test_chunk_cap_nonzero_offset_and_no_numpy_fallback(self):
        rng=random.Random(27)
        base=Image.new("RGBA",(471,290));src=Image.new("RGBA",(450,270))
        base.putdata([tuple(rng.randrange(256) for _ in range(4)) for i in range(471*290)])
        src.putdata([tuple(rng.randrange(256) for _ in range(4)) for i in range(450*270)])
        for mode in ("screen","multiply","add"):
            scalar=base.copy();vector=base.copy();fallback=base.copy();blocks=[]
            original=comp._blend_numpy
            def bounded(front,back,mode,np):
                blocks.append(len(front)//4)
                return original(front,back,mode,np)
            with patch.object(comp,"_blend_numpy",side_effect=bounded):
                comp.blend_patch(vector,(src,(9,12)),mode,backend="numpy")
            comp.blend_patch(scalar,(src,(9,12)),mode,backend="python")
            with patch.object(comp,"_numpy_module",return_value=None):
                comp.blend_patch(fallback,(src,(9,12)),mode)
                with self.assertRaisesRegex(ValueError,"requires optional"):
                    comp.blend_patch(base.copy(),(src,(9,12)),mode,backend="numpy")
            self.assertGreater(len(blocks),1)
            self.assertLessEqual(max(blocks),comp.VECTOR_BLOCK_PIXELS)
            self.assertEqual(vector.tobytes(),scalar.tobytes())
            self.assertEqual(fallback.tobytes(),scalar.tobytes())
        with patch.object(comp,"_numpy_module",side_effect=AssertionError("normal imported numpy")):
            comp.blend_patch(base.copy(),(src,(9,12)),"normal")

    def test_actual_scene_auto_and_unavailable_dependency_same_pixels(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for name, color in (("back",(81,180,240,150)),("front",(210,140,20,128))):
                Image.new("RGBA",(40,37),color).save(root/f"{name}.png")
            path=root/"scene.json"
            path.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,
                      "background":"#00000000"},"layers":[{"id":"back","asset":"back.png","transform":{"x":8,"y":8}},
                      {"id":"front","asset":"front.png","transform":{"x":5,"y":4},
                       "blend_mode":"screen","keyframes":[{"t":0,"x":5},{"t":1,"x":20}]}]}))
            auto=Scene(path); fallback=Scene(path)
            for index in (0,4,11):
                expected=auto.frame(index,patch_cache=PatchCache(1))
                with patch.object(comp,"_numpy_module",return_value=None):
                    actual=fallback.frame(index,patch_cache=PatchCache(1))
                self.assertEqual(actual.tobytes(),expected.tobytes())


class OptionalImportTests(unittest.TestCase):
    def test_failed_optional_import_keeps_scalar_available(self):
        # Clear cached availability, exercise a genuine import failure, then
        # restore the cache so other tests do not depend on execution order.
        comp._numpy_module.cache_clear()
        try:
            with patch.dict(sys.modules, {"numpy":None}):
                self.assertIsNone(comp._numpy_module())
                a=Image.new("RGBA",(1,1),(100,128,250,255));b=Image.new("RGBA",(1,1),(50,255,0,255))
                comp.blend_patch(a,(b,(0,0)),"multiply")
                self.assertEqual(a.getpixel((0,0)),(20,128,0,255))
        finally:
            comp._numpy_module.cache_clear()


if __name__=="__main__":
    unittest.main()
