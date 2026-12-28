import json, tempfile, unittest, zipfile, shutil
from pathlib import Path
from PIL import Image
from anime_engine.core import Track, MouthCues, Scene, matrix, inverse, multiply
from anime_engine.paint import paint

class EngineTests(unittest.TestCase):
    def test_sparse_keyframes_and_hold(self):
        t=Track({"x":5,"y":20},[{"t":1,"x":15,"ease":"linear"},{"t":2,"y":50,"ease":"hold"}],2)
        self.assertEqual(t.evaluate(.5)["x"],10)
        self.assertEqual(t.evaluate(1.9)["y"],20)
        self.assertEqual(t.evaluate(2)["y"],50)
    def test_cue_boundaries_and_gaps(self):
        m=MouthCues({"mouthCues":[{"start":0.1,"end":.2,"value":"A"},{"start":.2,"end":.4,"value":"D"}]})
        self.assertEqual([m.at(t) for t in (0,.1,.2,.39,.4)],["X","A","D","D","X"])
        with self.assertRaises(ValueError): MouthCues({"mouthCues":[{"start":0,"end":1,"value":"Z"}]})
    def test_parent_motion_and_path_safety(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);Image.new("RGBA",(4,4),"red").save(p/"r.png")
            d={"version":1,"canvas":{"width":32,"height":32,"fps":10,"duration":1,"background":"#000000"},"layers":[{"id":"root","transform":{"x":6,"y":6}},{"id":"sprite","parent":"root","asset":"r.png","transform":{"x":4,"y":4}}]}
            f=p/"scene.json";f.write_text(json.dumps(d));s=Scene(f)
            self.assertEqual(s.frame(0).getpixel((11,11)),(255,0,0,255))
            d["layers"][1]["asset"]="../x.png";f.write_text(json.dumps(d))
            with self.assertRaises(ValueError):Scene(f)
            d["layers"][1]["asset"]="r.png";d["layers"][0]["parent"]="sprite";f.write_text(json.dumps(d))
            with self.assertRaises(ValueError):Scene(f)
    def test_ora_layer_stack(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);doc={"width":32,"height":32,"layers":[{"name":"base","shapes":[{"type":"rect","box":[0,0,31,31],"fill":"#101010"}]},{"name":"eye","shapes":[{"type":"ellipse","box":[8,8,16,16],"fill":"white"}]}]}
            src=p/"art.json";src.write_text(json.dumps(doc));ora=paint(src,p/"out")
            with zipfile.ZipFile(ora) as z:
                self.assertEqual(z.read("mimetype"),b"image/openraster")
                self.assertIn(b'name="eye"',z.read("stack.xml"))
                self.assertEqual(z.namelist()[0],"mimetype")
            with Image.open(p/"out/merged.png") as im:self.assertEqual(im.getpixel((12,12)),(255,255,255,255))
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
    def test_real_h264_render(self):
        from anime_engine.cli import render, probe
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);Image.new("RGBA",(16,16),"red").save(p/"r.png")
            d={"version":1,"canvas":{"width":64,"height":64,"fps":12,"duration":.5,"background":"#101010"},"layers":[{"id":"square","asset":"r.png","keyframes":[{"t":.5,"x":40,"y":40}]}]}
            f=p/"scene.json";f.write_text(json.dumps(d));s=Scene(f)
            result=render(s,p/"proof.mp4")
            self.assertEqual(result["frames"],6)
            v=next(x for x in probe(p/"proof.mp4")["streams"] if x["codec_type"]=="video")
            self.assertEqual((v["codec_name"],v["width"],v["height"],int(v["nb_frames"])),("h264",64,64,6))
            with self.assertRaises(ValueError):render(s,p/"proof.mp4")
if __name__=="__main__":unittest.main()
