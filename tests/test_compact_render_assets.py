"""Rendering-only compact immutable source storage: exact frames, original limits."""
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.rendering import PatchCache, render_project
from anime_engine.render_equivalence import compare

try:
    import numpy as np
except ImportError:
    np = None


class CompactRenderAssetsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.art("a.png", (96, 128), (8, 9, 22, 29), 14)
        self.art("b.png", (96, 128), (0, 2, 15, 24), 24)
        self.art("mask.png", (96, 128), (1, 1, 30, 35), 34)
        self.art("edge.png", (96, 128), (70, 0, 96, 5), 44)
        self.art("different.png", (97, 128), (8, 9, 22, 29), 54)
        self.art("opaque.png", (96, 128), (0, 0, 96, 128), 64, opaque=True)
        self.json("cue.json", {"mouthCues":[{"start":.25,"end":.5,"value":"A"}]})

    def art(self, name, size, rect, seed, opaque=False):
        rng = random.Random(seed)
        w,h = size
        im = Image.frombytes("RGBA", size, rng.randbytes(w*h*4))
        alpha = Image.new("L", size, 0)
        x0,y0,x1,y1 = rect
        rw,rh = x1-x0,y1-y0
        alpha.paste(Image.new("L",(rw,rh),255) if opaque else
                    Image.frombytes("L",(rw,rh),rng.randbytes(rw*rh)),(x0,y0))
        im.putalpha(alpha)
        im.save(self.root/name)

    def json(self, name, doc):
        path = self.root/name
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def scene(self, name="scene.json", layers=None, camera=None):
        mouth_bank={k:"a.png" for k in "ABCDEFGHX"}
        mouth_bank["A"]="b.png"
        if layers is None:
            layers=[
                {"id":"plate","asset":"opaque.png"},
                {"id":"parent","keyframes":[{"t":1,"x":13.25,"y":-3.3,"rotation":-22,"opacity":.75}]},
                {"id":"cel","parent":"parent","cels":[{"t":0,"asset":"a.png"},{"t":.5,"asset":"b.png"}],
                 "alpha_matte":"mask","blend_mode":"screen"},
                {"id":"mouth","mouths":mouth_bank,"cues":"cue.json","transform":{"x":10,"y":20}},
                {"id":"edge","asset":"edge.png","transform":{"x":0,"rotation":36,"scale":.35}},
                {"id":"mask","asset":"mask.png","matte_only":True,"keyframes":[{"t":1,"opacity":.5}]}
            ]
        return self.json(name, {"version":1,"canvas":{"width":64,"height":64,"fps":8,"duration":1},
            "camera":camera if camera is not None else {"keyframes":[{"t":1,"scale":1.2,"rotation":-5}]},
            "layers":layers})

    def project(self, a="scene.json", b="other.json", audio=False):
        doc={"version":1,"canvas":{"width":64,"height":64,"fps":8},
             "shots":[{"id":"first","scene":a,"start":0,"end":8},
                      {"id":"second","scene":b,"start":0,"end":8,"dissolve":2,"dissolve_alpha":"premultiplied"}]}
        if audio:
            doc["audio"]="speech.wav"
            with wave.open(str(self.root/"speech.wav"),"wb") as out:
                out.setnchannels(2);out.setsampwidth(2);out.setframerate(48000)
                # Non-music diagnostic signal, with distinct stereo channels.
                samples=bytearray()
                for n in range(84000):
                    samples.extend((n%400-200).to_bytes(2,"little",signed=True))
                    samples.extend((200-n%400).to_bytes(2,"little",signed=True))
                out.writeframes(samples)
        return self.json("project.json",doc)

    def test_exact_rgba_camera_cels_matte_blend_and_both_cache_paths(self):
        path=self.scene()
        with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":"0"}):
            full=Scene(path)
        self.assertEqual(full.assets[self.root/"a.png"].size,(96,128))
        original=full.total_pixels
        for mode in ("0","1"):
            with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":mode}):
                compact=Scene(path,_render_compact=True)
            self.assertEqual(full.total_pixels,compact.total_pixels)
            self.assertEqual(compact._original_sizes[id(compact.assets[self.root/"a.png"])],(96,128))
            self.assertLess(compact.assets[self.root/"a.png"].width,96)
            self.assertEqual(compact.assets[self.root/"opaque.png"].size,(96,128))
            self.assertNotEqual(compact.assets[self.root/"a.png"].size,compact.assets[self.root/"b.png"].size)
            report=compact._source_storage_report()
            self.assertEqual(report["original_rgba_bytes"],original*4)
            self.assertLess(report["retained_rgba_bytes"],report["original_rgba_bytes"]//2)
            self.assertEqual(report["compacted_assets"],4)
            for caching in (False,True):
                ca,cb=(PatchCache(1),PatchCache(1)) if caching else (None,None)
                for i in (0,1,3,4,7,2,0):
                    self.assertEqual(full.frame(i,patch_cache=ca).tobytes(),
                                     compact.frame(i,patch_cache=cb).tobytes(),(mode,i))
                    self.assertEqual(full.frame(i,["mask"],True,show_matte_only=True).tobytes(),
                                     compact.frame(i,["mask"],True,show_matte_only=True).tobytes(),(mode,i))

    def test_original_bounds_and_mouth_registration_do_not_shrink_validation(self):
        path=self.scene(layers=[{"id":"one","asset":"a.png"},{"id":"two","asset":"b.png"}])
        with patch("anime_engine.core.MAX_TOTAL_PIXELS", 13000):
            for mode in (False,True):
                with self.assertRaisesRegex(ValueError,"decoded asset pixel budget exceeded"):
                    Scene(path,_render_compact=mode)
        mouths={k:"a.png" for k in "ABCDEFGHX"};mouths["A"]="different.png"
        path=self.scene(layers=[{"id":"mouth","mouths":mouths,"cues":"cue.json"}])
        for mode in (False,True):
            with self.assertRaisesRegex(ValueError,"matching dimensions"):
                Scene(path,_render_compact=mode)
        path=self.scene(layers=[{"id":"plate","asset":"../external.png"}])
        with self.assertRaisesRegex(ValueError,"out-of-project"):
            Scene(path,_render_compact=True)

    @unittest.skipIf(np is None,"optional NumPy required for mesh parity")
    def test_mesh_source_alias_is_full_regardless_of_load_order(self):
        path=self.scene(layers=[
            {"id":"early","asset":"a.png"},
            {"id":"mesh","asset":"./a.png","mesh":{"vertices":[[4,4],[26,4],[26,32],[4,32]],"triangles":[[0,1,2],[0,2,3]]}},
            {"id":"other","asset":"b.png"}
        ])
        a,b=Scene(path),Scene(path,_render_compact=True)
        self.assertIs(b.ids["early"]["asset"],b.ids["mesh"]["asset"])
        self.assertEqual(b.ids["mesh"]["asset"].size,(96,128))
        self.assertEqual(b._source_storage_report()["compacted_assets"],1)
        for n in (0,2,5,7):
            self.assertEqual(a.frame(n).tobytes(),b.frame(n).tobytes())

    def test_project_cut_dissolve_source_stamp_and_inert_flag(self):
        self.scene()
        self.scene("other.json",layers=[{"id":"art","asset":"b.png"}],camera={})
        path=self.project()
        with patch.dict(os.environ,{"ANIMEI_COMPACT_RENDER_ASSETS":"1"}):
            # Even an environment opt-in must not change public artist loaders.
            full=Project(path)
            self.assertFalse(full._render_compact)
            self.assertFalse(Scene(self.root/"scene.json")._render_compact)
        compact=Project(path,_render_compact=True)
        self.assertEqual(full.frames,compact.frames)
        self.assertEqual(full._source_stamps,compact._source_stamps)
        ca,cb=PatchCache(1),PatchCache(1)
        for n in range(full.frames):
            self.assertEqual(full.frame(n,patch_cache=ca).tobytes(),
                             compact.frame(n,patch_cache=cb).tobytes(),n)
        self.assertLess(compact._source_storage[self.root/"scene.json"]["retained_rgba_bytes"],
                        compact._source_storage[self.root/"scene.json"]["original_rgba_bytes"])
        self.art("a.png",(96,128),(1,1,10,12),777)
        with self.assertRaisesRegex(ValueError,"changed after validation"):
            compact.frame(0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires local FFmpeg")
    def test_actual_cli_render_exact_rgb_pcm_and_validation(self):
        self.scene()
        self.scene("other.json",layers=[{"id":"art","asset":"b.png"}],camera={})
        path=self.project(audio=True)
        baseline=self.root/"baseline.mp4"; compact=self.root/"compact.mp4"
        inputs={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.iterdir()}
        with patch.dict(os.environ,{"ANIMEI_COMPACT_RENDER_ASSETS":"0"}):
            a=render_project(path,baseline,cache_mib=1)
        with patch.dict(os.environ,{"ANIMEI_COMPACT_RENDER_ASSETS":"1"}):
            b=render_project(path,compact,cache_mib=1)
        self.assertNotIn("compact_render_assets",a)
        self.assertLess(b["compact_render_assets"]["max_retained_scene_rgba_bytes"],
                        b["compact_render_assets"]["max_original_scene_rgba_bytes"])
        result=compare(path,baseline,compact,self.root/"comparison.json")
        self.assertTrue(result["comparison"]["equivalent"])
        self.assertTrue(result["comparison"]["pcm_exact"])
        self.assertTrue(result["comparison"]["rgb_exact"])
        self.assertEqual(inputs,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
        with patch.dict(os.environ,{"ANIMEI_COMPACT_RENDER_ASSETS":"yes"}):
            with self.assertRaisesRegex(ValueError,"must be 0 or 1"):
                render_project(path,self.root/"invalid.mp4")
        self.assertFalse((self.root/"invalid.mp4").exists())


if __name__ == "__main__":
    unittest.main()
