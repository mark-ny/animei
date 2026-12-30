import json
import math
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from anime_engine.affine import source_window, transform_window
from anime_engine.core import Scene
from anime_engine.rendering import make_cache


class AffineWindowTests(unittest.TestCase):
    def art(self,size,rect,seed=111):
        rng=random.Random(seed)
        width,height=size
        source=Image.frombytes("RGBA",size,rng.randbytes(width*height*4))
        a=Image.new("L",size)
        if rect:
            x0,y0,x1,y1=rect
            a.paste(Image.frombytes("L",(x1-x0,y1-y0),
                                    rng.randbytes((x1-x0)*(y1-y0))),(x0,y0))
        source.putalpha(a)
        return source

    def parity(self,source,args,size=(19,23)):
        bounds=source.getbbox(alpha_only=True)
        expected=source.transform(size,Image.Transform.AFFINE,args,Image.Resampling.BICUBIC)
        actual=transform_window(source,size,args,bounds)
        self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_random_raw_affines_hidden_rgb_and_fractional_edges(self):
        source=self.art((64,80),(11,19,28,42))
        box=source_window(source,source.getbbox(alpha_only=True))
        self.assertEqual(box,(0,0,32,46))
        before=source.tobytes()
        rng=random.Random(735)
        for n in range(1000):
            angle=rng.uniform(-math.pi,math.pi)
            scale=10**rng.uniform(-3,2)
            a,d=math.cos(angle)*scale,math.cos(angle)*scale
            c=math.sin(angle)*scale;b=-c
            if n%4==0:a=d=scale;c=b=0.
            e,f=rng.uniform(-50,100),rng.uniform(-50,100)
            if n%8==0:e=box[2]+rng.uniform(-5,5);f=box[3]+rng.uniform(-5,5)
            self.parity(source,(a,c,e,b,d,f))
        self.assertEqual(source.tobytes(),before)

    def test_transparent_small_partial_border_and_extreme_inverse(self):
        fixtures=[
            self.art((1,1),(0,0,1,1)),
            self.art((3,30),(0,0,3,4)),
            self.art((30,3),(0,0,4,3)),
            self.art((64,100),(60,0,64,5)),  # touches right, trim bottom only
            self.art((100,64),(0,60,5,64)), # touches bottom, trim right only
            self.art((64,64),None),  # all alpha=0, hidden RGB
            self.art((64,64),(0,0,64,64)), # no suffix
            self.art((64,64),(0,0,1,1)), # shortened both axes + partial alpha
        ]
        transforms=[
            (1,0,0,0,1,0),(1,0,-2,0,1,-2),(1,0,.5,0,1,.5),
            (-1,0,64,0,-1,64),
            (.0001,0,10.000000000001,0,.0001,5.999999999999),
            (10**6,.3,-10**6,.3,10**6,10**6),
            (1,0,-2**30,0,1,2**30),
            (0,1,11.999999999999,-1,0,7.000000000001),
        ]
        for source in fixtures:
            for args in transforms:
                self.parity(source,args,(24,27))
        self.assertIsNone(source_window(fixtures[0],fixtures[0].getbbox(alpha_only=True)))
        self.assertIsNone(source_window(fixtures[5],None))
        right=source_window(fixtures[3],fixtures[3].getbbox(alpha_only=True))
        bottom=source_window(fixtures[4],fixtures[4].getbbox(alpha_only=True))
        self.assertEqual(right[2],64)
        self.assertEqual(bottom[3],64)

    def test_real_scene_cels_mattes_blend_and_cache_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(3):
                self.art((128,192),(20+i,20,45+i,55),seed=10+i).save(root/f"{i}.png")
            spec={"version":1,"canvas":{"width":128,"height":192,"fps":12,"duration":1,
                    "background":"#2583a5"},
                  "camera":{"transform":{"scale":1.07},"keyframes":[{"t":1,"x":3.5,"y":-2.75,"scale":.93,"rotation":2}]},
                  "layers":[
                      {"id":"mask","asset":"0.png","matte_only":True,
                       "transform":{"x":.75,"rotation":5}},
                      {"id":"moving","asset":"1.png","alpha_matte":"mask","blend_mode":"screen",
                       "transform":{"x":1.2,"opacity":.73},"keyframes":[{"t":1,"x":-2.7,"y":4.1,"rotation":8}]},
                      {"id":"cel","cels":[{"t":0,"asset":"1.png"},{"t":.5,"asset":"2.png"}],
                       "transform":{"x":-1.3,"y":4.5,"opacity":.64}},
                  ]}
            path=root/"scene.json";path.write_text(json.dumps(spec))
            with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":"0"}):
                legacy=Scene(path)
            with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":"1"}):
                window=Scene(path)
            cache=make_cache(1)
            for frame in range(legacy.frames):
                for transparent in (False,True):
                    expected=legacy.frame(frame,transparent=transparent).tobytes()
                    self.assertEqual(window.frame(frame,transparent=transparent).tobytes(),expected)
                    self.assertEqual(window.frame(frame,transparent=transparent,patch_cache=cache).tobytes(),expected)
            for mode in ("0","1"):
                with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":mode}):
                    self.assertEqual(Scene(path)._affine_window,mode=="1")
            with patch.dict(os.environ,{"ANIMEI_AFFINE_WINDOW":"bad"}):
                with self.assertRaisesRegex(ValueError,"must be 0 or 1"):
                    Scene(path)


if __name__=="__main__":
    unittest.main()
