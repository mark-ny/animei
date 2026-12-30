import json,tempfile,unittest,zipfile,io,hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw
from anime_engine.registered_ora import export,revise
from anime_engine.core import Scene

class RegisteredOraTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/'source';self.source.mkdir()
        for name,color in [('a.png','red'),('b.png','blue')]:
            im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((7,8,20,22),fill=color);im.save(self.source/name)
        self.doc={'version':1,'canvas':{'width':32,'height':32,'fps':12,'duration':1},'layers':[
            {'id':'control','pivot':[12,14],'transform':{'x':12,'y':14}},
            {'id':'eyes','parent':'control','cels':[{'t':0,'asset':'a.png'},{'t':.5,'asset':'b.png'},{'t':.75,'asset':'a.png'}]},
            {'id':'other','asset':'a.png','z':-1}]}
        self.scene=self.source/'scene.json';self.scene.write_text(json.dumps(self.doc))
        self.handoff=self.root/'handoff';export(self.scene,['eyes'],self.handoff)
        self.reg=self.handoff/'registration.json';self.ora=self.handoff/'artwork.ora';self.edited=self.root/'edited.ora'
    def edit(self,fn=None,xml_fn=None):
        with zipfile.ZipFile(self.ora) as src,zipfile.ZipFile(self.edited,'w') as dst:
            xml=ET.fromstring(src.read('stack.xml'))
            node=next(n for n in xml.find('stack') if n.get('name')=='eyes__drawing-001')
            member=node.get('src')
            for info in src.infolist():
                b=src.read(info)
                if info.filename==member and fn:
                    im=Image.open(io.BytesIO(b)).convert('RGBA');im=fn(im);buf=io.BytesIO();im.save(buf,format='PNG');b=buf.getvalue()
                if info.filename=='stack.xml' and xml_fn:xml_fn(xml,node);b=ET.tostring(xml)
                dst.writestr(info.filename,b)
    def test_cel_edit_independent_exact_other(self):
        before={p.name:p.read_bytes() for p in self.source.iterdir()}
        def recolor(im):im.putpixel((10,12),(0,255,0,255));return im
        self.edit(recolor);target=self.root/'rev'
        report=revise(self.scene,self.reg,self.edited,target)
        self.assertEqual(len(report['changed']),1)
        d=json.loads((target/'scene.json').read_text());cels=d['layers'][1]['cels']
        self.assertEqual(cels[0]['asset'],cels[2]['asset']);self.assertEqual(cels[1]['asset'],'b.png')
        self.assertEqual(d['layers'][2]['asset'],'a.png')
        self.assertEqual((target/'a.png').read_bytes(),before['a.png'])
        self.assertEqual((target/'b.png').read_bytes(),before['b.png'])
        self.assertEqual({p.name:p.read_bytes() for p in self.source.iterdir()},before)
        self.assertEqual(Image.open(target/cels[0]['asset']).getpixel((10,12)),(0,255,0,255))
        self.assertEqual(Scene(target/'scene.json').size,(32,32))
        with self.assertRaises(ValueError):revise(self.scene,self.reg,self.edited,target)
    def test_silhouette_rejected_without_output(self):
        def bad(im):im.putpixel((0,0),(1,2,3,255));return im
        self.edit(bad);target=self.root/'rev'
        with self.assertRaisesRegex(ValueError,'silhouette'):revise(self.scene,self.reg,self.edited,target)
        self.assertFalse(target.exists())
    def test_renamed_or_missing_layer_rejected(self):
        self.edit(xml_fn=lambda x,n:n.set('name','something else'))
        with self.assertRaises(ValueError):revise(self.scene,self.reg,self.edited,self.root/'rev')
    def test_source_hash_detects_drift(self):
        (self.source/'a.png').write_bytes((self.source/'b.png').read_bytes())
        with self.assertRaisesRegex(ValueError,'changed'):revise(self.scene,self.reg,self.ora,self.root/'rev')
    def test_unchanged_and_editor_cropped_full_canvas(self):
        def crop(im):return im.crop((7,8,21,23))
        def offset(root,node):node.set('x','7');node.set('y','8')
        self.edit(crop,offset);target=self.root/'rev'
        self.assertEqual(revise(self.scene,self.reg,self.edited,target)['changed'],[])
        self.assertEqual((target/'a.png').read_bytes(),(self.source/'a.png').read_bytes())
    def test_symlink_dependency_refused(self):
        p=self.source/'a.png';p.unlink();p.symlink_to(self.source/'b.png')
        with self.assertRaises(OSError):export(self.scene,['eyes'],self.root/'bad')
    def test_tampered_registration_rejected(self):
        r=json.loads(self.reg.read_text());r['drawings'][0]['asset']='b.png';self.reg.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,'changed'):revise(self.scene,self.reg,self.ora,self.root/'rev')

if __name__=='__main__':unittest.main()
