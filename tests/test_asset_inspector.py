"""Local inspector's actual frame, registered drawing selection and fail-closed output."""
import hashlib
import io
import importlib.util
import json
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageChops
from anime_engine import asset_inspector as ins
from anime_engine.core import Scene
from anime_engine.registered_ora import revise

class AssetInspectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/'source';self.src.mkdir()
        for name,color in [('a.png','red'),('b.png','blue')]:
            im=Image.new('RGBA',(40,40));ImageDraw.Draw(im).rectangle((7,8,20,22),fill=color);im.save(self.src/name)
        im=Image.new('RGBA',(12,18));ImageDraw.Draw(im).rectangle((3,3,8,14),fill='gold');im.save(self.src/'cropped.png')
        self.doc={'version':1,'canvas':{'width':40,'height':40,'fps':12,'duration':1},
                  'camera':{'transform':{'x':3,'y':-2}},'layers':[
            {'id':'control','pivot':[12,14],'transform':{'x':12,'y':14},
             'keyframes':[{'t':.5,'x':20}]},
            {'id':'eyes','parent':'control','cels':[{'t':.75,'asset':'a.png'},{'t':0,'asset':'a.png'},{'t':.5,'asset':'b.png'}]},
            {'id':'cropped','asset':'cropped.png','transform':{'x':5,'y':6}},
            {'id':'other','asset':'a.png','z':-1}]}
        self.scene=self.src/'scene.json';self.scene.write_text(json.dumps(self.doc))
        self.anchors=self.root/'anchors.json';self.anchors.write_text(json.dumps({'version':1,'anchors':[
            {'id':'opaque','layer':'eyes','point':[10,12]},{'id':'weak','layer':'eyes','point':[0,0]},
            {'id':'crop-pin','layer':'cropped','point':[4,5]}]}))
    def fingerprint(self):
        return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.src.iterdir()}
    def test_actual_active_pose_source_and_anchor_metadata(self):
        before=self.fingerprint();target=self.root/'inspect'
        rep=ins.inspect(self.scene,['eyes','cropped'],target,frame=6,anchors=self.anchors,handoff_layers=['eyes'])
        self.assertEqual(rep['source_sha256'],before);self.assertEqual(rep['source_revision_sha256'],ins._digest(before))
        self.assertEqual(rep['format'],'animei-asset-inspector-1')
        self.assertEqual(rep['image']['sha256'],hashlib.sha256((target/'inspector.png').read_bytes()).hexdigest())
        self.assertEqual(rep['record_sha256'],ins._digest({k:v for k,v in rep.items() if k!='record_sha256'}))
        self.assertEqual(json.loads((target/'inspector.json').read_text()),rep)
        rows={r['id']:r for r in rep['layers']};self.assertEqual(rows['eyes']['active_asset'],'b.png')
        self.assertEqual(rows['eyes']['active_slot'],['cels',2]);self.assertEqual(len(rows['eyes']['drawings']),2)
        self.assertEqual(rows['eyes']['drawings'][0]['slots'],[['cels',0],['cels',1]])
        self.assertEqual(rows['cropped']['size'],[12,18]);self.assertEqual(rows['cropped']['alpha_bounds'],[3,3,9,15])
        pins={r['id']:r for r in rep['anchors']}
        self.assertEqual(pins['opaque']['bind_scene_point'],[10,12]);self.assertEqual(pins['opaque']['posed_screen_point'],[21,10])
        self.assertEqual(pins['opaque']['center_alpha'],255);self.assertTrue(pins['opaque']['solid_3x3'])
        self.assertEqual(pins['opaque']['posed_center_alpha'],255);self.assertTrue(pins['opaque']['posed_pixel_in_canvas'])
        self.assertEqual(rows['eyes']['posed_alpha_bounds'],[18,6,32,21])
        self.assertFalse(pins['weak']['solid_3x3']);self.assertEqual(pins['weak']['center_alpha'],0)
        self.assertEqual(pins['crop-pin']['posed_screen_point'],[12,9])
        self.assertEqual(rows['eyes']['review_pivots'][0]['point'],[12,14])
        self.assertEqual(rep['controls'][0]['posed_pivot'],[23,12])
        reg=json.loads((target/'handoff/registration.json').read_text());self.assertEqual(reg['source_sha256'],before)
        self.assertEqual(reg['layer_ids'],['eyes']);self.assertEqual(self.fingerprint(),before)
        self.assertEqual(set(p.name for p in target.iterdir()),{'inspector.json','inspector.png','handoff'})
        with Image.open(target/'inspector.png') as im:
            self.assertEqual(list(im.size),rep['image']['size'])
            self.assertLessEqual(im.width*im.height,ins.MAX_SHEET_PIXELS)
            self.assertGreater(len(im.convert('RGB').getcolors(maxcolors=1000000)),100)
    def test_inspector_handoff_actual_edit_and_reinspection(self):
        before=self.fingerprint();target=self.root/'inspect'
        old=ins.inspect(self.scene,['eyes'],target,frame=6,handoff_layers=True)
        hand=target/'handoff';edited=self.root/'edited.ora'
        with zipfile.ZipFile(hand/'artwork.ora') as src,zipfile.ZipFile(edited,'x') as dst:
            stack=ET.fromstring(src.read('stack.xml')).find('stack')
            node=next(n for n in stack if n.get('name')=='eyes__drawing-002')
            for item in src.infolist():
                raw=src.read(item)
                if item.filename==node.get('src'):
                    im=Image.open(io.BytesIO(raw)).convert('RGBA');im.putpixel((10,12),(0,255,0,255))
                    buf=io.BytesIO();im.save(buf,format='PNG');raw=buf.getvalue()
                dst.writestr(item.filename,raw)
        revision=self.root/'revision';report=revise(self.scene,hand/'registration.json',edited,revision)
        self.assertEqual(report['registered_alpha'],'exact');self.assertEqual(len(report['changed']),1)
        after=self.root/'inspect-revised';new=ins.inspect(revision/'scene.json',['eyes'],after,frame=6)
        self.assertNotEqual(old['source_revision_sha256'],new['source_revision_sha256'])
        self.assertEqual(new['layers'][0]['active_slot'],['cels',2])
        self.assertNotEqual(new['layers'][0]['active_asset'],'b.png')
        a=Scene(self.scene).frame(6).convert('RGB');b=Scene(revision/'scene.json').frame(6).convert('RGB')
        self.assertIsNotNone(ImageChops.difference(a,b).getbbox());self.assertEqual(self.fingerprint(),before)
        self.assertEqual((revision/'a.png').read_bytes(),(self.src/'a.png').read_bytes())
    def test_fail_closed_on_limits_invalid_pins_and_handoff(self):
        before=self.fingerprint()
        for i,(layers,kwargs) in enumerate([
            (['missing'],{}), (['control'],{}), (['eyes','eyes'],{}),
            (['eyes'],{'frame':12}), (['eyes'],{'frame':True}),
            (['eyes'],{'anchors':self.anchors}), # includes unselected crop
            (['eyes'],{'handoff_layers':['other']}),
            (['eyes','cropped'],{'handoff_layers':True}), # cropped art cannot be ORA-exported
        ]):
            dest=self.root/f'bad-{i}'
            with self.subTest(i=i),self.assertRaises((ValueError,TypeError,KeyError)):
                ins.inspect(self.scene,layers,dest,**kwargs)
            self.assertFalse(dest.exists())
        self.assertEqual(self.fingerprint(),before)
        self.anchors.write_text(json.dumps({'version':1,'anchors':[{'id':'off','layer':'eyes','point':[100,1]}]}))
        with self.assertRaises(ValueError):ins.inspect(self.scene,['eyes'],self.root/'badpin',anchors=self.anchors)
        self.assertFalse((self.root/'badpin').exists())
    def test_mouth_active_shape_and_blank_pose_pass(self):
        doc=self.doc
        cues=self.src/'mouth-cues.json';cues.write_text(json.dumps({'mouthCues':[{'start':.2,'end':.8,'value':'D'}]}))
        doc['layers'].append({'id':'mouth','mouths':{k:'b.png' if k=='D' else 'a.png' for k in 'ABCDEFGHX'},
                              'cues':cues.name,'transform':{'opacity':0}})
        self.scene.write_text(json.dumps(doc))
        target=self.root/'mouth-inspect'
        r=ins.inspect(self.scene,['mouth'],target,frame=6)
        self.assertEqual(r['layers'][0]['active_slot'],['mouths','D'])
        self.assertEqual(r['layers'][0]['active_asset'],'b.png')
        self.assertEqual(r['layers'][0]['opacity'],0)
        self.assertEqual(len(r['layers'][0]['drawings']),2)
        self.assertIn(cues.name,r['source_sha256'])
    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional mesh dependency missing")
    def test_mesh_pins_explicitly_bind_only_not_false_rigid_projection(self):
        self.doc['layers'].append({'id':'skin','asset':'a.png','mesh':{
            'vertices':[[0,0],[40,0],[0,40],[40,40]],'triangles':[[0,1,3],[0,3,2]],
            'weights':[{'control':1}]*4}})
        self.scene.write_text(json.dumps(self.doc))
        self.anchors.write_text(json.dumps({'version':1,'anchors':[{'id':'mesh-pin','layer':'skin','point':[10,12]}]}))
        r=ins.inspect(self.scene,['skin'],self.root/'mesh-inspect',frame=6,anchors=self.anchors)
        a=r['anchors'][0];self.assertEqual(a['bind_scene_point'],[10,12])
        self.assertIsNone(a['posed_screen_point']);self.assertEqual(a['projection'],'bind-only-mesh')
        self.assertIsNone(a['posed_center_alpha']);self.assertIsNone(a['posed_pixel_in_canvas'])
        self.assertIsNotNone(r['layers'][0]['posed_alpha_bounds'])
        self.assertTrue(r['layers'][0]['mesh']);self.assertEqual(r['controls'][0]['id'],'control')
        self.assertEqual(r['controls'][0]['posed_pivot'],[23,12])
    def test_existing_and_symlink_target_and_source_refused(self):
        target=self.root/'existing';target.mkdir();(target/'sentinel').write_text('keep')
        with self.assertRaises(ValueError):ins.inspect(self.scene,['eyes'],target)
        self.assertEqual((target/'sentinel').read_text(),'keep')
        link=self.root/'link';link.symlink_to(target,target_is_directory=True)
        with self.assertRaises(ValueError):ins.inspect(self.scene,['eyes'],link)
        (self.src/'a.png').unlink();(self.src/'a.png').symlink_to(self.src/'b.png')
        with self.assertRaises(OSError):ins.inspect(self.scene,['eyes'],self.root/'bad-source')
        self.assertFalse((self.root/'bad-source').exists())
    def test_stale_source_or_anchor_during_inspection_never_publishes(self):
        original=ins._sheet
        def mutate_source(scene,report):
            out=original(scene,report);(self.src/'a.png').write_bytes((self.src/'b.png').read_bytes());return out
        with patch.object(ins,'_sheet',mutate_source),self.assertRaisesRegex(ValueError,'source changed'):
            ins.inspect(self.scene,['eyes'],self.root/'stale-source',frame=6)
        self.assertFalse((self.root/'stale-source').exists())
        def mutate_pin(scene,report):
            out=original(scene,report);self.anchors.write_text('{"version":1,"anchors":[]}');return out
        with patch.object(ins,'_sheet',mutate_pin),self.assertRaisesRegex(ValueError,'anchor request changed'):
            ins.inspect(self.scene,['eyes','cropped'],self.root/'stale-pin',frame=6,anchors=self.anchors)
        self.assertFalse((self.root/'stale-pin').exists())

if __name__=='__main__':unittest.main()
