"""Exact cached opaque bicubic specialization and conservative fallbacks."""
import json
import math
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
from anime_engine.rendering import PatchCache


class OpaqueAffineRGBTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        rng = random.Random(137)
        im = Image.frombytes("RGBA", (96,80), bytes(
            v for _ in range(96*80) for v in
            (rng.randrange(256),rng.randrange(256),rng.randrange(256),255)))
        im.save(self.root / "full.png")
        partial = im.copy()
        partial.putpixel((1,1),(255,23,80,254))
        partial.putpixel((8,6),(209,101,79,0))
        partial.save(self.root / "partial.png")
        self.path = self.root / "scene.json"
        self.path.write_text(json.dumps({
            "version":1,"canvas":{"width":96,"height":80,"fps":12,"duration":1},
            "camera":{"transform":{"scale":1.06},"keyframes":[
                {"t":.5,"scale":1.15},{"t":1,"scale":1.01}]},
            "layers":[{"id":"bg","asset":"full.png"},
                      {"id":"overlay","asset":"partial.png","transform":{"scale":.25,"opacity":.42,"x":24,"y":20},
                       "keyframes":[{"t":1,"rotation":15,"x":29}]}]}))
        with patch.dict(os.environ, {"ANIMEI_AFFINE_WINDOW":"1"}):
            self.scene = Scene(self.path)
        self.full = self.scene.assets[self.root / "full.png"]
        self.partial = self.scene.assets[self.root / "partial.png"]

    def make_cache(self, enabled="1", *, scan="1", mib=1, scene=True):
        with patch.dict(os.environ,{
            "ANIMEI_OPAQUE_AFFINE_RGB":enabled,"ANIMEI_CACHE_SCAN_RESISTANT":scan}):
            c = PatchCache(mib)
        if scene:
            c.bind(self.scene)
        return c

    def exact(self, cache, source, size, transform):
        result = cache.transform(source,size,transform)
        baseline = source.transform(size,Image.Transform.AFFINE,transform,Image.Resampling.BICUBIC)
        self.assertEqual(result.mode, "RGBA")
        self.assertEqual(result.tobytes(), baseline.tobytes())
        self.assertLessEqual(cache.bytes,cache.budget)
        self.assertEqual(cache.bytes,sum(b for _,b in cache.entries.values()))
        return result

    def test_opaque_random_rotated_scaled_and_reflected_interiors(self):
        # Every map is deliberately safely inside the source, varied with
        # exact ties, fractional centers and edge-extension samples.
        rng = random.Random(859)
        cache = self.make_cache()
        sizes = [(47,39),(1,1),(96,80),(31,35),(96,1)]
        cases = [((96,80),(.999,0.,0.,0.,.999,0.)),
                 ((96,80),(-.999,0.,95.952,0.,-.999,79.96)),
                 ((96,1),(.995,0.,.45,0.,1.,0.)),
                 ((1,1),(1.,0.,-.25,0.,1.,-.25)),
                 ((1,1),(0.5,0.,95.5,0.,.5,79.5))]
        for i in range(100):
            w,h = sizes[i%len(sizes)]
            angle = rng.uniform(-math.pi,math.pi)
            scale = rng.uniform(.08,.39)
            a,b = math.cos(angle)*scale,math.sin(angle)*scale
            c,d = -b,a
            if i % 3 == 0:
                c += rng.uniform(-.04,.04)
            tx = 48-a*w/2-c*h/2
            ty = 40-b*w/2-d*h/2
            cases.append(((w,h),(a,c,tx,b,d,ty)))
        for size,t in cases:
            with self.subTest(size=size,affine=t):
                self.assertTrue(cache._interior_affine(self.full.size,size,t))
                self.exact(cache,self.full,size,t)
        self.assertEqual(cache.opaque_affine_rgb_transforms,len(cases))
        self.assertEqual(cache.opaque_affine_rgb_hits,len(cases)-1)

    def test_outside_near_boundary_transparency_and_unbound_fallback(self):
        cache = self.make_cache()
        inside=(.75,.01,9.2,-.01,.8,7.6)
        outside=(1.01,0.,-5.,0.,1.02,-4.)
        near=(.98,0.,-.4,0.,.98,0.)
        self.assertFalse(cache._interior_affine(self.full.size,(64,64),near))
        self.assertFalse(cache._interior_affine(self.full.size,(64,64),outside))
        result=self.exact(cache,self.full,(64,64),outside)
        self.assertEqual(result.getpixel((0,0)),(0,0,0,0))
        self.exact(cache,self.full,(64,64),near)
        self.exact(cache,self.partial,(64,64),inside)
        self.assertEqual(cache.opaque_affine_rgb_transforms,0)
        self.exact(cache,self.full,(64,64),inside)
        self.assertEqual(cache.opaque_affine_rgb_transforms,1)
        # Distinct cached representations can't be mixed.
        self.assertIn(("source",id(self.full)),cache.entries)
        self.assertIn(("source",id(self.full),"opaque-rgb"),cache.entries)
        cache.bind(Scene(self.path))
        self.assertFalse(cache.entries)
        self.exact(cache,self.full,(64,64),inside)
        self.assertEqual(cache.opaque_affine_rgb_transforms,1)
        raw=self.make_cache(scene=False)
        self.exact(raw,self.full,(64,64),inside)
        self.assertEqual(raw.opaque_affine_rgb_transforms,0)

    def test_integer_crop_stays_existing_path_and_budget_accounting(self):
        cache=self.make_cache()
        self.exact(cache,self.full,(70,50),(1,0,-2,0,1,0))
        self.assertEqual(cache.opaque_crops,1)
        self.assertEqual(cache.opaque_affine_rgb_transforms,0)
        # RGB has the same four-byte stride budget as RGBa in Pillow.
        large=Image.new("RGBA",(700,700),(15,70,4,255))
        large.save(self.root/"large.png")
        document=json.loads(self.path.read_text())
        document["layers"]=[{"id":"bg","asset":"large.png"}]
        self.path.write_text(json.dumps(document))
        scene=Scene(self.path)
        cache.bind(scene)
        im=scene.assets[self.root/"large.png"]
        self.exact(cache,im,(64,64),(.8,0,20,0,.8,20))
        self.assertEqual(cache.opaque_affine_rgb_transforms,1)
        self.assertEqual(cache.bytes,0)

    def test_actual_scene_camera_and_translucent_overlay(self):
        candidate=self.make_cache()
        baseline=self.make_cache(enabled="0")
        for i in range(self.scene.frames):
            self.assertEqual(self.scene.frame(i,patch_cache=baseline).tobytes(),
                             self.scene.frame(i,patch_cache=candidate).tobytes())
        self.assertGreater(candidate.opaque_affine_rgb_transforms,0)
        self.assertEqual(baseline.opaque_affine_rgb_transforms,0)
        self.assertGreater(candidate.opaque_affine_rgb_hits,0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_encoded_two_shots_with_pcm_and_clock(self):
        from anime_engine.rendering import render_project
        from anime_engine.render_equivalence import compare

        # Original calibration impulses (not music), with a measured
        # num-sample clock at a nonintegral samples/frame rate.
        with wave.open(str(self.root/"pulses.wav"),"wb") as w:
            w.setparams((1,2,48000,0,"NONE",""))
            w.writeframes(b"".join((4200 if i in (80,505,3212) else 0)
                                  .to_bytes(2,"little",signed=True) for i in range(12000)))
        doc=json.loads(self.path.read_text())
        doc["canvas"].update(fps=29,duration=1)
        self.path.write_text(json.dumps(doc))
        doc["camera"]["transform"]["scale"]=1.12
        doc["camera"]["keyframes"][0]["scale"]=1.18
        (self.root/"scene2.json").write_text(json.dumps(doc))
        project=self.root/"project.json"
        project.write_text(json.dumps({"version":1,"canvas":{"width":96,"height":80,"fps":29},
            "shots":[{"id":"a","scene":"scene.json","start":2,"end":8},
                     {"id":"b","scene":"scene2.json","start":1,"end":7}],
            "audio":"pulses.wav"}))
        baseline,candidate=self.root/"base.mp4",self.root/"rgb.mp4"
        for opt,out in (("0",baseline),("1",candidate)):
            with patch.dict(os.environ,{"ANIMEI_OPAQUE_AFFINE_RGB":opt,"ANIMEI_FRAME_REUSE":"0"}):
                result=render_project(project,out,cache_mib=1)
            self.assertEqual(result["frames"],12)
        self.assertGreater(result["cache"]["opaque_affine_rgb_transforms"],0)
        receipt=compare(project,baseline,candidate,self.root/"compare.json")
        verdict=receipt["comparison"]
        self.assertTrue(verdict["equivalent"])
        self.assertTrue(verdict["rgb_exact"])
        self.assertTrue(verdict["pcm_exact"])
        self.assertTrue(verdict["exact_track_clock"])

    def test_defaults_and_invalid_option(self):
        with patch.dict(os.environ,{"ANIMEI_OPAQUE_AFFINE_RGB":"0"}):
            self.assertFalse(PatchCache(1).opaque_affine_rgb)
        with patch.dict(os.environ,{"ANIMEI_OPAQUE_AFFINE_RGB":"yes"}):
            with self.assertRaisesRegex(ValueError,"must be 0 or 1"):
                PatchCache(1)


if __name__=="__main__":
    unittest.main()
