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

from PIL import Image

from anime_engine.core import Scene
from anime_engine.keyframe_editor import build
from anime_engine.keyframe_editor_ui import page,JS,CSS
from anime_engine.keyframe_edit import create_plan,apply


class KeyframeEditorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.scene=self.root/"scene.json"
        Image.new("RGBA",(64,64),(30,80,160,255)).save(self.root/"art.png")
        self.data={"version":1,"canvas":{"width":64,"height":64,"fps":8,"duration":1.5},
            "layers":[{"id":"control","pivot":[0,0],"keyframes":[
                {"t":0,"x":0,"y":0,"ease":"hold"},{"t":3/8,"x":8,"y":2,"ease":"ease-in"},
                {"t":.45,"y":9,"ease":"linear"},{"t":6/8,"x":12,"rotation":10,"ease":"smooth"},
                {"t":11/8,"x":2,"y":3,"ease":"hold"}]},
                {"id":"body","asset":"art.png","parent":"control"}]}
        self.scene.write_text(json.dumps(self.data))

    def test_real_snapshot_and_no_overwrite(self):
        before=self.scene.read_bytes();art=(self.root/"art.png").read_bytes()
        path=self.root/"editor.html"
        r=build(self.scene,path,[("control","x"),("control","y")])
        self.assertEqual(r["explicit_keys"],8);self.assertEqual(r["source_sha256"],hashlib.sha256(before).hexdigest())
        d=json.loads(re.search(r'<script type="application/json" id="editor-data">(.*?)</script>',path.read_text(),re.S).group(1))
        self.assertEqual(d["tracks"][1]["keys"][2]["frame"],None)
        self.assertEqual(d["tracks"][0]["keys"][1]["ease"],"ease-in")
        self.assertEqual(d["source"],"scene.json");self.assertNotIn(str(self.root),path.read_text())
        self.assertEqual(before,self.scene.read_bytes());self.assertEqual(art,(self.root/"art.png").read_bytes())
        with self.assertRaises(ValueError):build(self.scene,path)
        auto=build(self.scene,self.root/"all.html");self.assertEqual(auto["tracks"],3)

    def test_guarded_paths_and_stale_source(self):
        with self.assertRaises(ValueError):build(self.scene,self.root/"editor.json")
        with self.assertRaises(ValueError):build(self.scene,self.root/"duplicate.html",[("control","x"),("control","x")])
        with self.assertRaises(ValueError):build(self.scene,self.root/"missing.html",[("body","scale")])
        with self.assertRaises(ValueError):build(self.scene,self.root/"unknown.html",[("unknown","x")])
        alias=self.root/"alias.json";alias.symlink_to(self.scene)
        with self.assertRaises(ValueError):build(alias,self.root/"source-link.html")
        out=self.root/"link.html";out.symlink_to(self.scene)
        with self.assertRaises(ValueError):build(self.scene,out)
        original=page
        def mutate(data):
            html=original(data)
            self.scene.write_text(self.scene.read_text()+"\n")
            return html
        with patch("anime_engine.keyframe_editor.page",mutate):
            with self.assertRaisesRegex(ValueError,"source changed"):
                build(self.scene,self.root/"stale.html")
        self.assertFalse((self.root/"stale.html").exists())
        self.assertFalse(any(self.root.glob(".keyframe-editor-*.html")))

    def test_static_security_and_accessibility(self):
        hostile='</script><script>alert(1)</script> {{JS}} & <'
        html=page({"source":hostile})
        m=re.search(r'<script type="application/json" id="editor-data">(.*?)</script>',html,re.S)
        self.assertEqual(json.loads(m.group(1))["source"],hostile)
        self.assertNotIn("</script>",m.group(1))
        class Parse(HTMLParser):
            ids=[];labels=[];scripts=[];csp=None
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id' in a:self.ids.append(a['id'])
                if tag=='label':self.labels.append(a.get('for'))
                if tag=='script':self.scripts.append(a)
                if tag=='meta' and a.get('http-equiv')=='Content-Security-Policy':self.csp=a['content']
                if any(x.startswith("on") for x in a):raise AssertionError("event handler attribute")
        p=Parse();p.feed(html)
        self.assertEqual(len(p.ids),len(set(p.ids)));self.assertTrue(set(p.labels)<=set(p.ids))
        self.assertEqual(len(p.scripts),2);self.assertTrue(all("src" not in x for x in p.scripts))
        self.assertIn("connect-src 'none'",p.csp);self.assertIn("default-src 'none'",p.csp)
        for kind,value in (("script",JS),("style",CSS)):
            digest=base64.b64encode(hashlib.sha256(value.encode()).digest()).decode()
            self.assertIn(f"{kind}-src 'sha256-{digest}'",p.csp)
        self.assertNotRegex(JS,r"\b(fetch|WebSocket|XMLHttpRequest|eval|Function)\s*\(")
        self.assertNotIn("innerHTML",JS);self.assertIn("aria-live",html);self.assertIn(":focus-visible",CSS)
        self.assertIn('@media(max-width:800px)',CSS)

    def test_actual_generated_dom_harness_to_guarded_plan(self):
        node=shutil.which("node")
        if not node:self.skipTest("Node >=18 unavailable")
        version=subprocess.check_output([node,"--version"],text=True).strip()
        if int(version.lstrip("v").split(".")[0])<18:self.skipTest("Node >=18 unavailable")
        html=self.root/"editor.html";build(self.scene,html,[("control","x"),("control","y")])
        request=self.root/"download.json"
        harness=Path(__file__).parent/"fixtures/keyframe_editor_harness.js"
        subprocess.run([node,str(harness),str(html),"fixture",str(request),hashlib.sha256(JS.encode()).hexdigest()],check=True)
        plan=self.root/"plan.json";create_plan(self.scene,request,plan)
        out=self.root/"result";apply(self.scene,plan,out)
        old=Scene(self.scene).ids["control"]["track"];new=Scene(out/"scene.json").ids["control"]["track"]
        self.assertEqual(new.evaluate(3/8)["x"],12);self.assertEqual(new.evaluate(6/8)["x"],8)
        for i in range(193):
            self.assertEqual(new.evaluate(i/128)["y"],old.evaluate(i/128)["y"])
            self.assertEqual(new.evaluate(i/128)["rotation"],old.evaluate(i/128)["rotation"])

if __name__=="__main__":unittest.main()
