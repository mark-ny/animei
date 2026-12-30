"""Exact opt-in source-over blend modes and legacy scene compositing."""
from fractions import Fraction
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image,ImageDraw

from anime_engine.compositing import blend_patch
from anime_engine.core import Scene
from anime_engine.rendering import PatchCache,render,verify_mp4
from anime_engine.project_bundle import pack,restore
from anime_engine.timeline import Project


def pixels(image):
    return zip(*[iter(image.tobytes())]*4)


def half_up(value):
    return (2*value.numerator+value.denominator)//(2*value.denominator)


def reference(cb,cs,mode):
    ab,alpha=Fraction(cb[3],255),Fraction(cs[3],255)
    if not alpha:return cb
    if not ab:return cs
    ao=alpha+ab*(1-alpha)
    color=[]
    for b,s in zip(cb[:3],cs[:3]):
        if mode=="multiply":blend=Fraction(b*s,255)
        elif mode=="screen":blend=b+s-Fraction(b*s,255)
        else:blend=min(255,b+s)
        value=((1-alpha)*ab*b+(1-ab)*alpha*s+alpha*ab*blend)/ao
        color.append(half_up(value))
    return tuple(color)+(half_up(255*ao),)


class BlendMathTests(unittest.TestCase):
    def test_explicit_opaque_and_transparent_identities(self):
        base=Image.new("RGBA",(1,1),(100,128,250,255))
        source=Image.new("RGBA",(1,1),(50,255,0,255))
        for mode,wanted in (("multiply",(20,128,0,255)),("screen",(130,255,250,255)),
                            ("add",(150,255,250,255))):
            canvas=base.copy()
            blend_patch(canvas,(source,(0,0)),mode)
            self.assertEqual(canvas.getpixel((0,0)),wanted)
        for hidden,front in (((91,32,170,0),(90,220,180,128)),
                             ((70,180,20,120),(255,255,0,0)),
                             ((4,5,6,0),(8,9,10,0))):
            for mode in ("multiply","screen","add"):
                canvas=Image.new("RGBA",(1,1),hidden)
                s=Image.new("RGBA",(1,1),front)
                blend_patch(canvas,(s,(0,0)),mode)
                self.assertEqual(canvas.getpixel((0,0)),reference(hidden,front,mode))
        canvas=base.copy()
        with self.assertRaises(ValueError):blend_patch(canvas,(source,(1,0)),"screen")
        with self.assertRaises(ValueError):blend_patch(canvas,(source,(0,0)),"overlay")

    def test_random_exact_reference_multiple_rows_no_source_mutation(self):
        rng=random.Random(42)
        size=(29,135)
        back=[tuple(rng.randrange(256) for _ in range(4)) for _ in range(size[0]*size[1])]
        front=[tuple(rng.randrange(256) for _ in range(4)) for _ in range(len(back))]
        base=Image.new("RGBA",size);base.putdata(back)
        source=Image.new("RGBA",size);source.putdata(front)
        srcbytes=source.tobytes()
        for mode in ("multiply","screen","add"):
            canvas=base.copy()
            blend_patch(canvas,(source,(0,0)),mode)
            self.assertEqual(list(pixels(canvas)),[reference(cb,cs,mode) for cb,cs in zip(back,front)])
            self.assertEqual(source.tobytes(),srcbytes)
        canvas=base.copy();expected=base.copy()
        blend_patch(canvas,(source,(0,0)),"normal")
        expected.alpha_composite(source)
        self.assertEqual(canvas.tobytes(),expected.tobytes())


class BlendSceneTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.path=self.root/"scene.json"
        for name,color in (("body",(80,130,200,190)),("shadow",(70,60,90,150)),
                           ("light",(255,180,40,140))):
            image=Image.new("RGBA",(32,32))
            ImageDraw.Draw(image).ellipse((2,2,30,30),fill=color)
            image.save(self.root/f"{name}.png")
        self.doc={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,
                                        "background":"#31404A70"},
                  "camera":{"keyframes":[{"t":0,"x":0},{"t":1,"x":4,"scale":1.05}]},
                  "layers":[{"id":"body","asset":"body.png","transform":{"x":12,"y":14}},
                            {"id":"silhouette","asset":"body.png","transform":{"x":12,"y":14},
                             "matte_only":True},
                            {"id":"shadow","asset":"shadow.png","alpha_matte":"silhouette",
                             "blend_mode":"multiply","transform":{"x":18,"y":16,"opacity":.8}},
                            {"id":"light","asset":"light.png","alpha_matte":"silhouette",
                             "blend_mode":"screen","transform":{"x":5,"y":9},
                             "keyframes":[{"t":0,"x":5},{"t":1,"x":27}]}]}
        self.write()

    def write(self):self.path.write_text(json.dumps(self.doc))

    def test_layer_order_mattes_transform_and_default_parity(self):
        enabled=Scene(self.path)
        plain=json.loads(json.dumps(self.doc))
        for row in plain["layers"]:row.pop("blend_mode",None)
        path=self.root/"plain.json";path.write_text(json.dumps(plain));normal=Scene(path)
        explicit=json.loads(json.dumps(plain))
        for row in explicit["layers"]:row["blend_mode"]="normal"
        path2=self.root/"explicit.json";path2.write_text(json.dumps(explicit));normal2=Scene(path2)
        cache=PatchCache(1)
        for i in (0,4,11):
            back=normal.frame(i,layer_ids={"body"})
            for name,mode in (("shadow","multiply"),("light","screen")):
                front=normal.frame(i,layer_ids={name},transparent=True)
                values=[reference(cb,cs,mode) for cb,cs in zip(pixels(back),pixels(front))]
                back.putdata(values)
            actual=enabled.frame(i,patch_cache=cache)
            self.assertEqual(actual.tobytes(),back.tobytes())
            self.assertEqual(actual.tobytes(),enabled.frame(i).tobytes())
            self.assertEqual(normal.frame(i).tobytes(),normal2.frame(i).tobytes())
            # On a transparent backing, a selected nonnormal layer remains
            # unchanged first source, including its independently evaluated matte.
            self.assertEqual(enabled.frame(i,layer_ids={"light"},transparent=True).tobytes(),
                             normal.frame(i,layer_ids={"light"},transparent=True).tobytes())

    def test_invalid_modes_and_budgets(self):
        saved=json.loads(json.dumps(self.doc))
        for invalid in (None,True,[], "overlay",""):
            self.doc=json.loads(json.dumps(saved));self.doc["layers"][2]["blend_mode"]=invalid;self.write()
            with self.assertRaises(ValueError):Scene(self.path)
        self.doc=json.loads(json.dumps(saved));self.doc["layers"][1]["blend_mode"]="add";self.write()
        with self.assertRaisesRegex(ValueError,"visible drawable"):Scene(self.path)
        self.doc=json.loads(json.dumps(saved));self.doc["layers"].append({"id":"pivot","blend_mode":"screen"});self.write()
        with self.assertRaisesRegex(ValueError,"visible drawable"):Scene(self.path)
        self.doc=json.loads(json.dumps(saved))
        for i in range(17):self.doc["layers"].append({"id":f"extra-{i}","asset":"body.png","blend_mode":"screen"})
        self.write()
        with self.assertRaisesRegex(ValueError,"count exceeds"):Scene(self.path)
        self.doc=saved;self.write();p=Scene(self.path)
        with patch("anime_engine.compositing.MAX_BLEND_PIXELS",1):
            with self.assertRaisesRegex(ValueError,"pixel budget"):p.frame(0)

    def test_bundle_preserves_blend_and_decode(self):
        p=self.root/"project.json"
        p.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,"fps":12},
                                "shots":[{"id":"s","scene":"scene.json","start":1,"end":7}]}))
        archive=self.root/"project.zip"
        pack(p,archive);relocated=restore(archive,self.root/"relocated")
        new=Project(relocated["project"]);base=Project(p)
        self.assertEqual(new.frame(3).tobytes(),base.frame(3).tobytes())
        if shutil.which("ffmpeg") and shutil.which("ffprobe"):
            output=self.root/"blend.mp4"
            report=render(new,output,1)
            self.assertEqual(report["decoded_frames"],6)
            self.assertEqual(verify_mp4(output,new),6)


if __name__=="__main__":
    unittest.main()
