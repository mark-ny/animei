"""Lossless RGBA sequence exchange, authored alpha, timing and path safety."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image, ImageDraw

from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.png_sequence import export_sequence, verify_sequence, _rename_noreplace


class SequenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a=self.root/"a.json";self.b=self.root/"b.json"
        for name,color in (("a",(50,180,210,170)),("b",(220,70,40,150))):
            image=Image.new("RGBA",(38,38))
            d=ImageDraw.Draw(image)
            d.ellipse((4,4,34,34),fill=color)
            d.rectangle((10,10,26,26),fill=color[:3]+(255,))
            image.save(self.root/f"{name}.png")
            scene={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":1,
                    "background":"#00000000"},
                   "layers":[{"id":"art","asset":f"{name}.png",
                              "transform":{"x":8,"y":10},
                              "keyframes":[{"t":0,"rotation":0},{"t":1,"rotation":20,"x":14}]}]}
            (self.root/f"{name}.json").write_text(json.dumps(scene))
        self.project=self.root/"project.json"
        self.project.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,"fps":12},
            "shots":[{"id":"a","scene":"a.json","start":1,"end":7},
                     {"id":"b","scene":"b.json","start":2,"end":8,"dissolve":2},
                     {"id":"return","scene":"a.json","start":8,"end":11}]}))

    def index(self,target):
        return json.loads((target/"sequence.json").read_text())

    def test_scene_transparency_opaque_canvas_and_audio_notice(self):
        scene=json.loads(self.a.read_text())
        scene["canvas"]["background"]="#303030"
        with wave.open(str(self.root/"audio.wav"),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(bytes(9600))
        scene["audio"]="audio.wav"
        self.a.write_text(json.dumps(scene))
        p=Scene(self.a)
        authored=self.root/"authored"
        export_sequence(self.a,authored,scope="scene",start=2,end=5)
        self.assertEqual(self.index(authored)["frames"][0]["alpha_extrema"],[255,255])
        transparent=self.root/"transparent"
        report=export_sequence(self.a,transparent,scope="scene",start=2,end=5,
                               transparent_canvas=True,cache_mib=1)
        self.assertTrue(report["source_audio_present"])
        self.assertFalse(report["audio_exported"])
        self.assertEqual(report["transparent_frames"],3)
        for index in range(3):
            with Image.open(transparent/f"frame_{index:06d}.png") as actual:
                expected=p.frame(index+2,transparent=True)
                self.assertEqual(actual.mode,"RGBA")
                self.assertEqual(actual.tobytes(),expected.tobytes())
                self.assertEqual(actual.getextrema()[3],(0,255))
                # Verify straight-alpha edges on both dark/light backgrounds.
                for color in ("#101820","#F3E9D4"):
                    bg=Image.new("RGBA",p.size,color)
                    self.assertEqual(Image.alpha_composite(bg,actual).tobytes(),
                                     Image.alpha_composite(bg,expected).tobytes())
        self.assertTrue(verify_sequence(self.a,transparent,scope="scene",start=2,end=5,
                                       transparent_canvas=True)["valid"])
        # Removing the canvas fill is explicit, not inferred segmentation:
        # a full opaque raster stays opaque even with the flag.
        Image.new("RGBA",(64,64),(11,22,33,255)).save(self.root/"opaque.png")
        scene["layers"]=[{"id":"opaque","asset":"opaque.png"}]
        self.a.write_text(json.dumps(scene))
        opaque=self.root/"opaque-export"
        report=export_sequence(self.a,opaque,scope="scene",start=0,end=1,transparent_canvas=True)
        self.assertEqual(report["transparent_frames"],0)

    def test_project_dissolve_weights_and_hard_cut_preserve_rgba(self):
        with wave.open(str(self.root/"master.wav"),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(bytes(9600))
        data=json.loads(self.project.read_text());data["audio"]="master.wav"
        self.project.write_text(json.dumps(data))
        p=Project(self.project);target=self.root/"project-sequence"
        report=export_sequence(self.project,target,scope="project",start=4,end=12,cache_mib=1)
        self.assertEqual(report["decoded_frames"],8)
        self.assertTrue(report["source_audio_present"])
        self.assertFalse(report["audio_exported"])
        manifest=self.index(target)
        self.assertEqual(manifest["frames"][0]["sources"],[
            {"shot_id":"a","scene":"a.json","source_frame":5,"weight":"2/3"},
            {"shot_id":"b","scene":"b.json","source_frame":2,"weight":"1/3"}])
        self.assertEqual(manifest["frames"][6]["sources"][0]["shot_id"],"return")
        for i in range(8):
            with Image.open(target/f"frame_{i:06d}.png") as actual:
                self.assertEqual(actual.tobytes(),p.frame(4+i).tobytes())
        self.assertTrue(verify_sequence(self.project,target,scope="project",start=4,end=12)["valid"])
        with self.assertRaisesRegex(ValueError,"scene-only"):
            export_sequence(self.project,self.root/"bad",scope="project",start=0,end=1,
                            transparent_canvas=True)
        self.assertFalse((self.root/"bad").exists())

    def test_capacity_and_atomic_no_overwrite(self):
        output=self.root/"output"
        for budget,val in (("MAX_PIXELS",4095),("MAX_BYTES",30),("MAX_FRAMES",1)):
            with patch("anime_engine.png_sequence."+budget,val), self.assertRaises(ValueError):
                export_sequence(self.a,output,scope="scene",start=0,end=2)
            self.assertFalse(output.exists())
            self.assertFalse(list(self.root.glob(".pngseq-*")))
        def collision(stage,target):
            target.mkdir()
            (target/"keep.txt").write_text("keep")
            return _rename_noreplace(stage,target)
        with patch("anime_engine.png_sequence._rename_noreplace",collision), self.assertRaises(OSError):
            export_sequence(self.a,output,scope="scene",start=0,end=1)
        self.assertEqual((output/"keep.txt").read_text(),"keep")
        self.assertFalse(list(self.root.glob(".pngseq-*")))
        with self.assertRaises(ValueError):
            export_sequence(self.a,output,scope="scene",start=0,end=1)
        self.assertEqual((output/"keep.txt").read_text(),"keep")

    def test_symlinks_extra_files_malformed_index_tampered_frame(self):
        alias=self.root/"alias.json";alias.symlink_to(self.a)
        with self.assertRaises(ValueError):
            export_sequence(alias,self.root/"invalid",scope="scene",start=0,end=1)
        parent=self.root/"parent";parent.mkdir()
        directory_alias=self.root/"alias-dir";directory_alias.symlink_to(parent,target_is_directory=True)
        with self.assertRaises(ValueError):
            export_sequence(self.a,directory_alias/"invalid",scope="scene",start=0,end=1)
        dangling=self.root/"dangling";dangling.symlink_to(self.root/"not-there")
        with self.assertRaises(ValueError):
            export_sequence(self.a,dangling,scope="scene",start=0,end=1)
        target=self.root/"verify"
        export_sequence(self.a,target,scope="scene",start=0,end=2)
        file=target/"frame_000000.png"
        original=file.read_bytes()
        file.unlink();file.symlink_to(target/"frame_000001.png")
        with self.assertRaises(OSError):
            verify_sequence(self.a,target,scope="scene",start=0,end=2)
        file.unlink();file.write_bytes(original)
        extra=target/"extra.txt";extra.write_text("no")
        with self.assertRaisesRegex(ValueError,"unexpected"):
            verify_sequence(self.a,target,scope="scene",start=0,end=2)
        extra.unlink()
        manifest=target/"sequence.json"; data=self.index(target)
        data["frames"][0]["file"]="../a.png"
        old=manifest.read_bytes();manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,"record differs"):
            verify_sequence(self.a,target,scope="scene",start=0,end=2)
        manifest.write_bytes(old)
        Image.new("RGBA",(64,64),(1,2,3,4)).save(file)
        with self.assertRaisesRegex(ValueError,"differs from source"):
            verify_sequence(self.a,target,scope="scene",start=0,end=2)


if __name__=="__main__":
    unittest.main()
