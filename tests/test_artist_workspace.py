"""Real guarded artist-workspace workflow and trusted generated JS handlers."""
import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from anime_engine import artist_workspace as workspace, project_cels, shot_replace
from anime_engine.artist_workspace_ui import page, CSS, MODEL, DOM
from anime_engine.project_history import _digest
from anime_engine.timeline import Project

HARNESS = r"""
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const [path,mode,out,input,expected]=process.argv.slice(1), html=fs.readFileSync(path,"utf8");
const dataText=html.match(/<script type="application\/json" id="workspace-data">([\s\S]*?)<\/script>/)[1];
const script=html.match(/<\/script><script>([\s\S]*?)<\/script>/)[1];
assert.equal(crypto.createHash("sha256").update(script).digest("hex"),expected);
const d=JSON.parse(dataText),ids=new Map(),urls=new Map();let download=null;
class Element{
 constructor(tag){this.tagName=tag;this.children=[];this.value="";this.textContent="";this.dataset={};this.events={};this.attrs={};this.checked=false;this.disabled=false;this.hidden=false;}
 append(...children){for(const x of children){this.children.push(x);if(this.tagName==="select"&&!this.value&&x.tagName==="option")this.value=x.value;}}
 replaceChildren(...children){this.children=[];this.append(...children);}
 setAttribute(k,v){this.attrs[k]=v;}
 addEventListener(k,cb){this.events[k]=cb;}
 emit(k){if(this.events[k])this.events[k]({target:this});}
 click(){if(this.tagName==="a"&&this.download){download=urls.get(this.href);return;}if(!this.disabled)this.emit("click");}
}
for(const m of html.matchAll(/<([a-z]+)[^>]* id="([^"]+)"[^>]*>/g))ids.set(m[2],new Element(m[1]));
ids.get("workspace-data").textContent=dataText;
const document={getElementById:id=>{assert(ids.has(id),"missing id "+id);return ids.get(id);},createElement:tag=>new Element(tag)};
const get=id=>document.getElementById(id),walk=(node,pred)=>{const result=[];function visit(n){if(pred(n))result.push(n);for(const child of n.children)visit(child);}visit(node);return result;};
const ctx={document,console,Blob:class{constructor(parts){this.value=parts.join("");}},URL:{createObjectURL:blob=>{urls.set("blob:test",blob.value);return "blob:test";},revokeObjectURL:()=>{}},setTimeout:cb=>cb()};
vm.runInNewContext(script,ctx,{timeout:10000});
if(mode==="review"){
 assert.equal(get("review-mode").hidden,false);assert.equal(get("select-mode").hidden,true);
 const buttons=get("review-nav").children;assert.equal(buttons.length,d.samples.length);
 assert.equal(get("plan-sha").value,d.plan_sha256);
 for(let n=0;n<buttons.length;n++){buttons[n].click();assert.equal(buttons[n].attrs["aria-pressed"],"true");assert(get("frame-label").textContent.includes("F"+d.samples[n].frame));assert.equal(get("before-after").children.length,2);}
 get("toggle").click();assert.equal(get("before-after").children.length,1);
 get("toggle").click();assert.equal(get("before-after").children.length,2);
 get("previous").click();assert(get("frame-label").textContent.includes("F"+d.samples.at(-2).frame));assert.equal(download,null);
 fs.writeFileSync(out,JSON.stringify({frames:d.samples.map(r=>r.frame),changed:d.samples.filter(r=>r.changed).map(r=>r.frame),plan:get("plan-sha").value}));
}else if(mode==="select"){
 const req=JSON.parse(fs.readFileSync(input,"utf8"));get("shot").value=req.shot;get("shot").emit("change");
 get("start").value=String(req.start);get("start").emit("input");get("end").value=String(req.end);get("end").emit("input");
 assert.equal(get("download").disabled,true);
 for(const row of req.layers){
   const card=get("tracks").children.find(c=>walk(c,n=>n.tagName==="span"&&n.textContent.startsWith(row.layer+" · ")).length);
   assert(card,"missing enabled layer "+row.layer);
   const check=walk(card,n=>n.tagName==="input")[0],pins=walk(card,n=>n.tagName==="textarea")[0];
   check.checked=true;check.emit("change");assert.equal(get("download").disabled,true);
   pins.value=row.pins.map(p=>p.id+": "+p.point.join(",")).join("\n");pins.emit("input");
 }
 assert.equal(get("download").disabled,false,get("status").textContent);assert.equal(get("status").dataset.error,"false");
 for(const row of req.layers){
   const card=get("tracks").children.find(c=>walk(c,n=>n.tagName==="span"&&n.textContent.startsWith(row.layer+" · ")).length);
   assert(walk(card,n=>n.tagName==="img"&&n.src?.startsWith("data:image/png;base64,")).length>=2);
 }
 const output=get("result").value;get("download").click();assert.equal(download,output);
 assert.deepEqual(JSON.parse(download).request,req);
 // Invalid interval disables download and clears old request rather than leaving stale content.
 get("end").value=String(req.start);get("end").emit("input");assert.equal(get("download").disabled,true);assert.equal(get("result").value,"");
 get("end").value=String(req.end);get("end").emit("input");assert.equal(get("download").disabled,false);
 // Explicit invalid duplicate pins must also clear the request.
 const card=get("tracks").children.find(c=>walk(c,n=>n.tagName==="textarea").length&&walk(c,n=>n.tagName==="input")[0].checked);
 const pins=walk(card,n=>n.tagName==="textarea")[0],old=pins.value;pins.value=old+"\n"+old;pins.emit("input");assert.equal(get("download").disabled,true);assert.equal(get("result").value,"");
 pins.value=old;pins.emit("input");assert.equal(get("download").disabled,false);
 fs.writeFileSync(out,download);
}else throw Error("unknown mode");
"""


def node_handler(html, mode, out, request=None):
    node = shutil.which("node")
    if node is None:
        raise unittest.SkipTest("Node unavailable")
    if int(subprocess.check_output([node, "--version"], text=True).strip().lstrip("v").split(".")[0]) < 18:
        raise unittest.SkipTest("Node >=18 unavailable")
    subprocess.run([node, "-e", HARNESS, str(html), mode, str(out),
                    str(request or ""), hashlib.sha256((MODEL+DOM).encode()).hexdigest()],
                   check=True, timeout=30)


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False))


def embedded(path):
    return json.loads(re.search(r'<script type="application/json" id="workspace-data">(.*?)</script>',
                                path.read_text(), re.S).group(1))


class ArtistWorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/"source";self.source.mkdir()
        self.drawings = self.root/"drawings";self.drawings.mkdir()
        layers = []
        for i, name in enumerate(("eyes", "brows"), 1):
            for filename, ext in ((self.source/f"{name}-a.png",5),(self.source/f"{name}-b.png",17),
                                  (self.drawings/f"{i:02d}.png",11)):
                im = Image.new("RGBA",(24,24))
                draw = ImageDraw.Draw(im)
                draw.rectangle((3,3,19,17),fill="#bb6633" if i==1 else "#446688")
                draw.rectangle((ext,18,min(22,ext+2),22),fill="#eedd99")
                im.save(filename)
            layers.append({"id":name,"cels":[{"t":0,"asset":name+"-a.png"},{"t":.6,"asset":name+"-b.png"}],
                           "transform":{"x":i*24,"y":i*10}})
        layers.append({"id":"not-cel","asset":"eyes-a.png","transform":{"x":70}})
        self.scene=self.source/"scene.json"
        dump(self.scene,{"version":1,"canvas":{"width":96,"height":80,"fps":10,"duration":1.2},"layers":layers})
        self.project=self.source/"project.json"
        dump(self.project,{"version":1,"canvas":{"width":96,"height":80,"fps":10},"shots":[
            {"id":"first","scene":"scene.json","start":0,"end":7},
            {"id":"edit","scene":"scene.json","start":2,"end":9,"dissolve":2},
            {"id":"last","scene":"scene.json","start":3,"end":10,"dissolve":2}]})
        self.select=self.root/"select"
        self.req={"version":1,"shot":"edit","start":7,"end":9,"layers":[
            {"layer":"eyes","pins":[{"id":"anchor","point":[11,6]}]},
            {"layer":"brows","pins":[{"id":"anchor","point":[11,6]}]}]}
        self.request=self.root/"request.json";dump(self.request,self.req)
        self.envelope=self.root/"exported.json"

    def build(self):
        return workspace.build(self.project,self.select,frames=[6,7,8,9])

    def export_request(self):
        data=embedded(self.select/"index.html")
        dump(self.envelope,{"format":workspace.REQUEST,"source":data["source"],"request":self.req})

    def prepare(self):
        self.build();self.export_request()
        return workspace.prepare(self.project,self.envelope,self.root/"pass")

    def test_native_samples_source_inventory_and_inert_export(self):
        record=self.build();data=embedded(self.select/"index.html")
        self.assertEqual(data["source"],record["source"])
        self.assertEqual(data["thumbnail_count"],4)
        self.assertEqual(data["thumbnail_candidates"],4)
        self.assertNotIn(str(self.root),(self.select/"index.html").read_text())
        self.assertEqual(data["scenes"][0]["shots"],["first","edit","last"])
        self.assertEqual([r["eligible"] for r in data["scenes"][0]["layers"]],[True,True,False])
        original=Project(self.project)
        for row in data["samples"]:
            with Image.open(self.select/row["file"]) as im:
                self.assertEqual(im.tobytes(),original.frame(row["frame"]).tobytes())
                self.assertEqual(hashlib.sha256(im.tobytes()).hexdigest(),row["raw_rgba_sha256"])
        self.assertEqual(record["sha256"],_digest({k:v for k,v in record.items() if k!="sha256"}))
        for p,facts in record["artifacts"].items():
            self.assertEqual(hashlib.sha256((self.select/p).read_bytes()).hexdigest(),facts["sha256"])
        with self.assertRaises(ValueError):self.build()

    def test_actual_download_prepare_plan_viewer_and_apply(self):
        # Real CLI build and actual generated JS event handlers: no browser
        # GUI/layout claim. The downloaded envelope goes directly to the
        # guarded existing project cel workflow.
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable,"-m","anime_engine.artist_workspace",*map(str,args)]))
        cli("build",self.project,"--frame",6,"--frame",7,"--frame",8,"--frame",9,"--out",self.select)
        node_handler(self.select/"index.html","select",self.envelope,self.request)
        r=cli("prepare",self.project,self.envelope,"--out",self.root/"pass")
        folder=self.root/"pass"
        self.assertEqual(r["request"],self.req)
        self.assertEqual(json.loads((folder/"request.json").read_text()),self.req)
        plan=project_cels.plan(self.project,folder/"request.json",folder/"handoff",self.drawings,self.root/"review")
        review=cli("review",self.root/"review","--out",self.root/"viewer")
        self.assertEqual(review["changed"],[7,8])
        self.assertEqual(review["plan_sha256"],plan["sha256"])
        node_handler(self.root/"viewer/index.html","review",self.root/"seen.json")
        self.assertEqual(json.loads((self.root/"seen.json").read_text())["changed"],[7,8])
        self.assertFalse((self.root/"revised").exists())
        project_cels.apply(self.project,folder/"request.json",folder/"handoff",self.drawings,
                           self.root/"review",self.root/"revised",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revised")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revised/project.json")
        for n in range(before.frames):
            self.assertEqual(before.frame(n).tobytes()!=after.frame(n).tobytes(),n in (7,8))
        for row in embedded(self.root/"viewer/index.html")["samples"]:
            for side,p in (("before",before),("after",after)):
                with Image.open(self.root/"viewer"/row[side]["file"]) as im:self.assertEqual(im.tobytes(),p.frame(row["frame"]).tobytes())

    def test_stale_envelope_rejected_and_no_partial_handoff(self):
        self.build();self.export_request()
        self.project.write_bytes(self.project.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"differs from workspace source"):
            workspace.prepare(self.project,self.envelope,self.root/"pass")
        self.assertFalse((self.root/"pass").exists())

    def test_source_mutation_on_build_and_budgets(self):
        orig=workspace._write_page
        def mutate(stage,data):
            out=orig(stage,data);self.project.write_bytes(self.project.read_bytes()+b"\n");return out
        with patch.object(workspace,"_write_page",side_effect=mutate):
            with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.select.exists())
        with patch.object(workspace,"MAX_HTML",100):
            with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.select.exists())

    def test_project_cel_guard_checks_actual_pin_coverage(self):
        self.req["layers"][0]["pins"][0]["point"]=[1,1]
        self.build();self.export_request()
        with self.assertRaisesRegex(ValueError,"solid 3×3"):
            workspace.prepare(self.project,self.envelope,self.root/"pass")
        self.assertFalse((self.root/"pass").exists())

    def test_review_bytes_tamper_and_resigned_false_pixel_hash(self):
        self.prepare();folder=self.root/"pass"
        review=self.root/"review"
        p=project_cels.plan(self.project,folder/"request.json",folder/"handoff",self.drawings,review)
        image=review/"project-review/before-00007.png";old=image.read_bytes();image.write_bytes(old+b"tamper")
        with self.assertRaisesRegex(ValueError,"artwork"):workspace.review(review,self.root/"viewer")
        self.assertFalse((self.root/"viewer").exists())
        image.write_bytes(old)
        p["review_frames"][0]["before"]["raw_rgba_sha256"]="0"*64
        p["sha256"]=_digest({k:v for k,v in p.items() if k!="sha256"})
        dump(review/project_cels.PLAN_NAME,p)
        with self.assertRaisesRegex(ValueError,"pixels differ"):workspace.review(review,self.root/"viewer")
        self.assertFalse((self.root/"viewer").exists())

    def test_containment_and_symlink_review(self):
        self.prepare();folder=self.root/"pass"
        review=self.root/"review"
        project_cels.plan(self.project,folder/"request.json",folder/"handoff",self.drawings,review)
        image=review/"project-review/before-00007.png"
        backup=self.root/"backup.png";backup.write_bytes(image.read_bytes());image.unlink();image.symlink_to(backup)
        with self.assertRaises((OSError,ValueError)):workspace.review(review,self.root/"viewer")
        self.assertFalse((self.root/"viewer").exists())

    def test_hostile_labels_inert_csp_and_controls(self):
        hostile='</script><script>alert(1)</script><img src="https://example.invalid"> & {{JS}}'
        html=page({"source":hostile})
        match=re.search(r'<script type="application/json" id="workspace-data">(.*?)</script>',html,re.S)
        self.assertEqual(json.loads(match.group(1))["source"],hostile)
        self.assertNotIn("</script>",match.group(1))
        script=MODEL+DOM
        self.assertNotRegex(script,r"\b(fetch|WebSocket|XMLHttpRequest|eval|Function)\s*\(")
        self.assertNotIn("innerHTML",script)
        self.assertNotIn("document.write",script)
        class Parse(HTMLParser):
            def __init__(self):
                super().__init__();self.ids=[];self.scripts=[];self.csp=None;self.inline=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if "id" in a:self.ids.append(a["id"])
                if tag=="script":self.scripts.append(a)
                if tag=="meta" and a.get("http-equiv")=="Content-Security-Policy":self.csp=a["content"]
                self.inline.extend(k for k in a if k.startswith("on"))
        p=Parse();p.feed(html)
        self.assertEqual(len(p.scripts),2)
        self.assertEqual(len(p.ids),len(set(p.ids)))
        self.assertFalse(p.inline)
        for name,text in (("script",script),("style",CSS)):
            h=base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
            self.assertIn(f"{name}-src 'sha256-{h}'",p.csp)
        for name in ("connect-src","default-src","form-action","base-uri"):
            self.assertIn(f"{name} 'none'",p.csp)


if __name__=="__main__":
    unittest.main()
