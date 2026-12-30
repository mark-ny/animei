"""Exact rational alpha interpolation and scoped transition compatibility."""
from fractions import Fraction
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from PIL import Image

from anime_engine.compositing import premultiplied_dissolve
from anime_engine.core import Scene
from anime_engine.timeline import Project, preview
from anime_engine.preview import PreviewRange, render_preview, verify_preview
from anime_engine.png_sequence import export_sequence, verify_sequence
from anime_engine.project_history import snapshot, compare, restore, inspect
from anime_engine.project_bundle import pack, restore as restore_bundle


def pixels(image):
    return zip(*[iter(image.tobytes())]*4)


def half_up(value):
    return (2*value.numerator + value.denominator)//(2*value.denominator)


def reference(a,b,w):
    alpha=Fraction(a[3])*(1-w)+Fraction(b[3])*w
    aq=half_up(alpha)
    if aq==0:return (0,0,0,0)
    return tuple(half_up((Fraction(a[i]*a[3])*(1-w)+Fraction(b[i]*b[3])*w)/alpha)
                 for i in range(3))+(aq,)


class PremultipliedMathTests(unittest.TestCase):
    def test_exact_explicit_values_and_hidden_color(self):
        first=Image.new("RGBA",(1,1),(255,0,0,255))
        second=Image.new("RGBA",(1,1),(0,255,255,0))
        self.assertEqual(premultiplied_dissolve(first,second,Fraction(1,2)).getpixel((0,0)),
                         (255,0,0,128))
        self.assertEqual(premultiplied_dissolve(first,second,Fraction(3,4)).getpixel((0,0)),
                         (255,0,0,64))
        self.assertEqual(premultiplied_dissolve(second,first,Fraction(1,4)).getpixel((0,0)),
                         (255,0,0,64))
        a,b=(20,100,230,45),(200,24,50,182)
        self.assertEqual(premultiplied_dissolve(Image.new("RGBA",(1,1),a),
            Image.new("RGBA",(1,1),b),Fraction(2,5)).getpixel((0,0)),reference(a,b,Fraction(2,5)))
        self.assertEqual(premultiplied_dissolve(Image.new("RGBA",(1,1),(255,255,255,1)),
            second,Fraction(120,121)).getpixel((0,0)),(0,0,0,0))
        with self.assertRaises(ValueError):
            premultiplied_dissolve(first,second,Fraction(1,122))
        with self.assertRaises(ValueError):
            premultiplied_dissolve(first,Image.new("RGB",(1,1)),Fraction(1,2))

    def test_random_reference_multiple_chunks_and_bg_composite(self):
        rng=random.Random(61)
        size=(35,135)
        left=[tuple(rng.randrange(256) for _ in range(4)) for i in range(size[0]*size[1])]
        right=[tuple(rng.randrange(256) for _ in range(4)) for i in range(len(left))]
        a,b=Image.new("RGBA",size),Image.new("RGBA",size)
        a.putdata(left);b.putdata(right)
        originals=(a.tobytes(),b.tobytes())
        for w in (Fraction(1,2),Fraction(1,5),Fraction(120,121),Fraction(2,3)):
            result=premultiplied_dissolve(a,b,w)
            self.assertEqual(list(pixels(result)),[reference(x,y,w) for x,y in zip(left,right)])
            for color in ((0,0,0),(255,255,255),(43,130,180)):
                actual=Image.alpha_composite(Image.new("RGBA",size,color+(255,)),result)
                expected=[]
                for x,y in zip(left,right):
                    alpha=Fraction(x[3])*(1-w)+Fraction(y[3])*w
                    expected.append(tuple(half_up((Fraction(x[k]*x[3])*(1-w)+
                         Fraction(y[k]*y[3])*w+(255-alpha)*color[k])/255) for k in range(3)))
                self.assertLessEqual(max(abs(v-e) for pixel,target in zip(pixels(actual),expected)
                                         for v,e in zip(pixel[:3],target)),1)
        self.assertEqual((a.tobytes(),b.tobytes()),originals)


class PremultipliedProjectTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.manifest=self.root/"project.json"
        for name,color in (("a","#FF000080"),("b","#00FF0020")):
            (self.root/f"{name}.json").write_text(json.dumps({"version":1,"canvas":{"width":32,"height":32,
                "fps":12,"duration":1,"background":color},"layers":[{"id":"empty"}]}))
        self.doc={"version":1,"canvas":{"width":32,"height":32,"fps":12},
                  "shots":[{"id":"a","scene":"a.json","start":1,"end":7},
                           {"id":"b","scene":"b.json","start":2,"end":8,"dissolve":2}]}
        self.manifest.write_text(json.dumps(self.doc))

    def test_legacy_parity_mode_edit_and_exact_png_preview_mapping(self):
        original=Project(self.manifest)
        first=Scene(self.root/"a.json").frame(5)
        second=Scene(self.root/"b.json").frame(2)
        self.assertEqual(original.frame(4).tobytes(),
                         Image.blend(first,second,1/3).tobytes())
        edited=self.root/"alpha.json"
        original.write_edited(edited,dissolve=("b",2),dissolve_alpha="premultiplied")
        p=Project(edited)
        self.assertEqual(p.frames,original.frames)
        self.assertEqual(p.frame_sources(4)[0][2],Fraction(2,3))
        self.assertEqual(p.frame(4).getpixel((0,0)),reference(first.getpixel((0,0)),second.getpixel((0,0)),Fraction(1,3)))
        self.assertNotEqual(p.frame(4).tobytes(),original.frame(4).tobytes())
        for frame in (0,3,6,9):
            self.assertEqual(p.frame(frame).tobytes(),original.frame(frame).tobytes())
        report=p.summary()["dissolves"][0]
        self.assertEqual(report["alpha_mode"],"premultiplied")
        shot_preview=preview(p,4,self.root/"blend.png")
        self.assertEqual(shot_preview["dissolve_alpha"],"premultiplied")
        view=PreviewRange(p,4,8,1)
        self.assertEqual(view.frame(0).tobytes(),p.frame(4).tobytes())
        self.assertEqual(view.report()["dissolves"][0]["alpha_mode"],"premultiplied")
        seq=self.root/"sequence"
        export_sequence(edited,seq,scope="project",start=4,end=8)
        self.assertTrue(verify_sequence(edited,seq,scope="project",start=4,end=8)["valid"])
        index=json.loads((seq/"sequence.json").read_text())
        self.assertEqual(index["frames"][0]["dissolve_alpha"],"premultiplied")
        self.assertNotIn("dissolve_alpha",index["frames"][2])
        with Image.open(seq/"frame_000000.png") as im:
            self.assertEqual(im.tobytes(),p.frame(4).tobytes())
        straight=self.root/"straight.json"
        p.write_edited(straight,dissolve=("b",2),dissolve_alpha="straight")
        self.assertEqual(Project(straight).manifest(),original.manifest())
        zero=self.root/"zero.json"
        p.write_edited(zero,dissolve=("b",0))
        self.assertNotIn("dissolve_alpha",Project(zero).manifest()["shots"][1])

    def test_schema_invalid_and_checkpoint_bundle(self):
        for invalid in (False, None, "bad", ["premultiplied"]):
            self.doc["shots"][1]["dissolve_alpha"]=invalid
            self.manifest.write_text(json.dumps(self.doc))
            with self.assertRaises(ValueError):
                Project(self.manifest)
        self.doc["shots"][1]["dissolve_alpha"]="premultiplied"
        self.doc["shots"][1]["dissolve"]=0
        self.manifest.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError,"positive dissolve"):
            Project(self.manifest)
        self.doc["shots"][1]["dissolve"]=2
        self.manifest.write_text(json.dumps(self.doc))
        p=Project(self.manifest)
        initial=self.root/"alpha-checkpoint.json"
        snapshot(self.manifest,initial)
        self.assertEqual(inspect(initial)["manifest"]["shots"][1]["dissolve_alpha"],"premultiplied")
        restored=self.root/"restored.json"
        restore(initial,restored)
        self.assertEqual(Project(restored).manifest(),p.manifest())
        straight=self.root/"straight.json"
        p.write_edited(straight,dissolve=("b",2),dissolve_alpha="straight")
        later=self.root/"straight-checkpoint.json";snapshot(straight,later)
        difference=compare(initial,later)
        self.assertEqual(difference["before_frames"],difference["after_frames"])
        self.assertEqual(difference["changed_shots"][0]["id"],"b")
        archive=self.root/"project.zip";pack(self.manifest,archive)
        relocated=restore_bundle(archive,self.root/"relocated")
        recovered=Project(relocated["project"])
        self.assertEqual(recovered.manifest(),p.manifest())
        self.assertEqual(recovered.frame(4).tobytes(),p.frame(4).tobytes())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
    def test_actual_preview_decodes_and_reports_mode(self):
        self.doc["shots"][1]["dissolve_alpha"]="premultiplied"
        self.manifest.write_text(json.dumps(self.doc))
        path=self.root/"preview.mp4"
        report=render_preview(self.manifest,path,start=4,end=8,divisor=1)
        self.assertEqual(report["decoded_frames"],4)
        self.assertEqual(report["dissolves"][0]["alpha_mode"],"premultiplied")
        self.assertEqual(verify_preview(self.manifest,path,start=4,end=8,divisor=1)["decoded_frames"],4)


if __name__=="__main__":
    unittest.main()
