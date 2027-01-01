"""End-to-end native paint pass orchestration; no additional renderer or trust gate."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image, ImageDraw

from anime_engine import artist_pass, artist_workspace, project_cels, shot_replace
from anime_engine.project_history import _digest, _canonical
from anime_engine.timeline import Project
from test_artist_painter import native_handler


class ArtistPassTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.source=self.root/"source";self.source.mkdir()
        for pose,x in (("a",4),("b",17)):
            im=Image.new("RGBA",(24,24));d=ImageDraw.Draw(im)
            d.rounded_rectangle((3,3,20,17),radius=2,fill="#a56644")
            d.rectangle((x,18,x+2,21),fill="#ffd7a4")
            im.putpixel((0,1),(209,33,142,1));im.putpixel((22,3),(88,123,14,0));im.save(self.source/f"eye-{pose}.png")
        (self.source/"scene.json").write_text(json.dumps({"version":1,"canvas":{"width":96,"height":80,"fps":10,"duration":1.2},"layers":[
            {"id":"eye","cels":[{"t":0,"asset":"eye-a.png"},{"t":.6,"asset":"eye-b.png"}],"transform":{"x":10,"y":5}}]}))
        self.project=self.source/"project.json"
        self.project.write_text(json.dumps({"version":1,"canvas":{"width":96,"height":80,"fps":10},"shots":[
             {"id":"first","scene":"scene.json","start":0,"end":7},
             {"id":"edit","scene":"scene.json","start":2,"end":9,"dissolve":2},
             {"id":"last","scene":"scene.json","start":3,"end":10,"dissolve":2}]}))
        self.workspace=self.root/"workspace"; self.request=self.root/"workspace-request.json"
        summary=artist_workspace.build(self.project,self.workspace,frames=[6,7,8,9])
        self.request.write_text(json.dumps({"format":artist_workspace.REQUEST,"source":summary["source"],"request":{
            "version":1,"shot":"edit","start":7,"end":9,"layers":[{"layer":"eye","pins":[{"id":"anchor","point":[11,6]}]}]}}))
        self.prepared=self.root/"pass";self.drawings=self.root/"drawings";self.drawings.mkdir()
        self.review=self.root/"review";self.revised=self.root/"revised"

    def cli(self, action,*args):
        return json.loads(subprocess.check_output([sys.executable,"-m","anime_engine.artist_pass",action,*map(str,args)]))

    def prepare(self):
        return artist_pass.prepare(self.project,self.request,self.prepared)

    def candidate(self, native=False):
        if native:
            native_handler(self.prepared/"painter/01.html",self.drawings/"01.png")
        else:
            with Image.open(self.source/"eye-a.png") as im:
                d=ImageDraw.Draw(im);d.rectangle((9,18,15,21),fill="#90d8ed");im.save(self.drawings/"01.png")

    def build_review(self):
        self.prepare();self.candidate()
        return artist_pass.review(self.project,self.prepared,self.drawings,self.review)

    def test_native_entrypoint_and_frozen_candidate(self):
        before_sources={p.name:p.read_bytes() for p in self.source.iterdir()}
        p=self.cli("prepare",self.project,self.request,"--out",self.prepared)
        self.assertEqual(p["sha256"],_digest({k:v for k,v in p.items() if k!="sha256"}))
        self.assertIn('href="painter/index.html"',(self.prepared/"index.html").read_text())
        self.candidate(native=True)
        with Image.open(self.drawings/"01.png") as im:
            self.assertEqual(im.getpixel((0,1)),(209,33,142,1))
            self.assertEqual(im.getpixel((22,3)),(88,123,14,0))
        review=self.cli("review",self.project,self.prepared,self.drawings,"--out",self.review)
        self.assertEqual(review["changed_project_frames"],[7,8]);self.assertFalse(self.revised.exists())
        self.assertIn('href="visual/index.html"',(self.review/"index.html").read_text())
        self.assertEqual((self.review/"drawings/01.png").read_bytes(),(self.drawings/"01.png").read_bytes())
        (self.drawings/"01.png").unlink()  # apply does not depend on transient browser download
        with self.assertRaisesRegex(ValueError,"exact reviewed project plan SHA"):
            artist_pass.apply(self.project,self.prepared,self.review,self.revised,"0"*64)
        self.assertFalse(self.revised.exists())
        result=self.cli("apply",self.project,self.prepared,self.review,"--accept",review["plan"],"--out",self.revised)
        self.assertEqual(result["plan"],review["plan"])
        self.assertTrue(shot_replace.verify(self.revised)["valid"])
        self.assertEqual(before_sources,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.revised/"project.json")
        self.assertEqual([i for i in range(before.frames) if before.frame(i).tobytes()!=after.frame(i).tobytes()],[7,8])

    def test_stale_project_and_altered_painter(self):
        raw=self.project.read_bytes();self.project.write_bytes(raw+b"\n")
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.prepared.exists());self.project.write_bytes(raw)
        self.prepare();self.candidate();painter=self.prepared/"painter/01.html"
        painter.write_bytes(painter.read_bytes()+b"altered")
        with self.assertRaisesRegex(ValueError,"artifact changed"):
            artist_pass.review(self.project,self.prepared,self.drawings,self.review)
        self.assertFalse(self.review.exists())

    def test_review_tamper_and_source_change(self):
        r=self.build_review(); frozen=self.review/"drawings/01.png";original=frozen.read_bytes()
        frozen.write_bytes(original+b"changed")
        with self.assertRaisesRegex(ValueError,"artifact changed"):
            artist_pass.apply(self.project,self.prepared,self.review,self.revised,r["plan"])
        self.assertFalse(self.revised.exists());frozen.write_bytes(original)
        f=self.review/"visual/before-00007.png";original=f.read_bytes();f.write_bytes(original+b"changed")
        with self.assertRaisesRegex(ValueError,"artifact changed"):
            artist_pass.apply(self.project,self.prepared,self.review,self.revised,r["plan"])
        self.assertFalse(self.revised.exists());f.write_bytes(original)
        raw=self.project.read_bytes();self.project.write_bytes(raw+b"\n")
        with self.assertRaises(ValueError):
            artist_pass.apply(self.project,self.prepared,self.review,self.revised,r["plan"])
        self.assertFalse(self.revised.exists())

    def test_rewritten_viewer_with_self_consistent_receipt_fails(self):
        r=self.build_review();viewer=self.review/"visual/index.html";raw=viewer.read_bytes()+b"\n<!-- changed -->"
        viewer.write_bytes(raw)
        p=self.review/"visual/workspace.json";rec=json.loads(p.read_bytes());rec.pop("sha256")
        rec["artifacts"]["index.html"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        rec["sha256"]=_digest(rec);p.write_bytes(_canonical(rec))
        p=self.review/artist_pass.REVIEW_FILE;review=json.loads(p.read_bytes());review.pop("sha256");review["viewer"]=rec["sha256"]
        review["sha256"]=_digest(review);p.write_bytes(_canonical(review))
        with self.assertRaisesRegex(ValueError,"independently regenerated viewer"):
            artist_pass.apply(self.project,self.prepared,self.review,self.revised,r["plan"])
        self.assertFalse(self.revised.exists())

    def test_batch_numbered_candidate_order(self):
        scene=self.source/"scene.json";doc=json.loads(scene.read_text())
        for pose in ("a","b"):
            with Image.open(self.source/f"eye-{pose}.png") as im:
                transformed=im.copy();d=ImageDraw.Draw(transformed);d.rectangle((10,4,14,5),fill="#5588cc")
                transformed.save(self.source/f"brow-{pose}.png")
        doc["layers"].append({"id":"brow","cels":[{"t":0,"asset":"brow-a.png"},{"t":.6,"asset":"brow-b.png"}],"transform":{"x":35,"y":5}})
        scene.write_text(json.dumps(doc))
        env=json.loads(self.request.read_text());summary=artist_workspace.build(self.project,self.root/"workspace-batch",frames=[6,7,8,9]);env["source"]=summary["source"]
        # Deliberately choose brow before eye; the numbered output follows
        # request order rather than base depth or alphabetical source names.
        env["request"]["layers"].insert(0,{"layer":"brow","pins":[{"id":"anchor","point":[11,6]}]})
        self.request.write_text(json.dumps(env));p=self.prepare();self.assertEqual(p["candidates"],["01.png","02.png"])
        for slot,layer,color in (("01","brow","#90d8ed"),("02","eye","#c879aa")):
            with Image.open(self.source/f"{layer}-a.png") as im:
                d=ImageDraw.Draw(im);d.rectangle((9,18,15,21),fill=color);im.save(self.drawings/f"{slot}.png")
        r=artist_pass.review(self.project,self.prepared,self.drawings,self.review)
        self.assertEqual(r["changed_project_frames"],[7,8]);self.assertEqual(set(r["candidates"]),{"01.png","02.png"})
        actual=artist_pass.apply(self.project,self.prepared,self.review,self.revised,r["plan"])
        self.assertEqual(actual["changed_project_frames"],[7,8]);self.assertTrue(shot_replace.verify(self.revised)["valid"])

    def test_symlink_candidate_and_fresh_output(self):
        self.prepare();self.candidate()
        (self.drawings/"01.png").rename(self.drawings/"target.png")
        (self.drawings/"01.png").symlink_to(self.drawings/"target.png")
        with self.assertRaises((ValueError,OSError)):
            artist_pass.review(self.project,self.prepared,self.drawings,self.review)
        self.assertFalse(self.review.exists())
        with self.assertRaises(ValueError): self.prepare()

if __name__=="__main__": unittest.main()
