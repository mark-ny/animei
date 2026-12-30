"""Explicit cropped artwork registration, selected ORA intake and fail-closed rig publication."""
import hashlib
import io
import json
import stat
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw
from anime_engine import asset_intake as ai
from anime_engine.core import Scene
from anime_engine.registered_ora import export, revise


def png_bytes(im):
    buf=io.BytesIO();im.save(buf,format='PNG');return buf.getvalue()


class AssetIntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/'source';self.src.mkdir()
        art=Image.new('RGBA',(16,16));ImageDraw.Draw(art).rectangle((6,6,11,11),fill='#ffdd00')
        art.save(self.src/'trim.png')
        self.a=Image.new('RGBA',(12,12));ImageDraw.Draw(self.a).rectangle((3,3,8,8),fill='red')
        self.b=Image.new('RGBA',(16,16));ImageDraw.Draw(self.b).rectangle((6,6,11,11),fill='blue')
        self.ora=self.src/'pose.ora';self.write_ora()
        self.doc={'version':1,'canvas':{'width':64,'height':64,'fps':12,'duration':1,'background':'#102233'},
            'drawings':[
                {'id':'trim','source':{'path':'trim.png'},'offset':[-3,0]},
                {'id':'pose-a','source':{'path':'pose.ora','layer':'red pose'},'offset':[3,2]},
                {'id':'pose-b','source':{'path':'pose.ora','layer':'blue pose'},'offset':[2,2]}],
            'controls':[{'id':'joint','pivot':[16,17]}],
            'layers':[{'id':'bg-art','drawing':'trim'},
                {'id':'hand-art','control':'joint','cels':[{'frame':0,'drawing':'pose-a'},{'frame':6,'drawing':'pose-b'}]}],
            'anchors':[{'id':'wrist','layer':'hand-art','point':[16,17]}],
            'review_frames':[0,5,6,11]}
        self.spec=self.src/'intake.json';self.save_spec()
    def save_spec(self):self.spec.write_text(json.dumps(self.doc))
    def write_ora(self, transform=None, extra=None, utf16=False):
        image=ET.Element('image',{'w':'64','h':'64'});stack=ET.SubElement(image,'stack')
        for name,member,offset,visibility in [('red pose','data/a.png',(8,10),'visible'),
                ('blue pose','data/b.png',(6,7),'hidden'),('unused','data/no.png',(0,0),'hidden')]:
            ET.SubElement(stack,'layer',{'name':name,'src':member,'x':str(offset[0]),'y':str(offset[1]),
                          'opacity':'1','visibility':visibility,'composite-op':'svg:src-over'})
        if transform:transform(image,stack)
        xml=ET.tostring(image,encoding='utf-16' if utf16 else 'utf-8',xml_declaration=True)
        with zipfile.ZipFile(self.ora,'w') as z:
            z.writestr('mimetype',b'image/openraster')
            z.writestr('stack.xml',xml)
            z.writestr('data/a.png',png_bytes(self.a));z.writestr('data/b.png',png_bytes(self.b))
            # Deliberately invalid PNG in unselected layer: its metadata is
            # validated but no unrelated drawing pixels are decoded.
            z.writestr('data/no.png',b'unselected member')
            if extra:extra(z)
    def hashes(self):
        return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.src.iterdir()}
    def bad(self,name):
        dest=self.root/name
        with self.assertRaises((ValueError,OSError,KeyError,TypeError)):
            ai.intake(self.spec,dest)
        self.assertFalse(dest.exists())
    def test_mixed_selected_registration_exact_pixels_and_hold(self):
        before=self.hashes();out=self.root/'intake';report=ai.intake(self.spec,out)
        self.assertEqual(self.hashes(),before)
        self.assertEqual(report['format'],'animei-asset-intake-1')
        self.assertEqual(set(report['source_sha256']),{'trim.png','pose.ora'})
        self.assertEqual(len(report['drawings']),3);self.assertEqual(len(report['anchor_checks']),2)
        rows={r['id']:r for r in report['drawings']}
        self.assertEqual(rows['trim']['effective_offset'],[-3,0])
        self.assertEqual(rows['trim']['source_alpha_bounds'],[6,6,12,12])
        self.assertEqual(rows['trim']['registered_alpha_bounds'],[3,6,9,12])
        self.assertEqual(rows['pose-a']['effective_offset'],[11,12]);self.assertEqual(rows['pose-b']['effective_offset'],[8,9])
        self.assertEqual(rows['pose-a']['registered_alpha_bounds'],[14,15,20,21]);self.assertEqual(rows['pose-b']['registered_alpha_bounds'],[14,15,20,21])
        self.assertEqual(rows['pose-b']['source_visible'],False)
        for name,source,offset in [('pose-a',self.a,[11,12]),('pose-b',self.b,[8,9])]:
            with Image.open(out/'assets'/f'{name}.png') as im:
                self.assertEqual(im.size,(64,64))
                self.assertEqual(im.crop((*offset,offset[0]+source.width,offset[1]+source.height)).tobytes(),source.tobytes())
        self.assertTrue(all(a['min_3x3_alpha']==255 for a in report['anchor_checks']))
        scene=Scene(out/'scene.json')
        self.assertEqual(scene.frame(0).getpixel((16,17)),(255,0,0,255))
        self.assertEqual(scene.frame(5).getpixel((16,17)),(255,0,0,255))
        self.assertEqual(scene.frame(6).getpixel((16,17)),(0,0,255,255))
        self.assertEqual(scene.frame(11).getpixel((16,17)),(0,0,255,255))
        self.assertEqual(scene.ids['hand-art']['parent'],'joint')
        self.assertEqual(scene.ids['wrist']['parent'],'joint')
        self.assertEqual(report['evaluated_frames'][1]['active_drawings']['hand-art'],'pose-a')
        self.assertEqual(report['evaluated_frames'][2]['active_drawings']['hand-art'],'pose-b')
        self.assertNotEqual(report['evaluated_frames'][1]['rgba_sha256'],report['evaluated_frames'][2]['rgba_sha256'])
        self.assertEqual(report['scene_sha256'],hashlib.sha256((out/'scene.json').read_bytes()).hexdigest())
        self.assertEqual(report['record_sha256'],ai._digest({k:v for k,v in report.items() if k!='record_sha256'}))
        with Image.open(out/'intake-preview.png') as im:
            self.assertEqual(list(im.size),report['preview']['size'])
        out2=self.root/'reproduced'
        ai.intake(self.spec,out2)
        files=lambda p:{f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
        self.assertEqual(files(out),files(out2))
    def test_existing_registered_ora_handoff_and_revise(self):
        out=self.root/'intake';ai.intake(self.spec,out);scene=out/'scene.json'
        hand=self.root/'handoff';record=export(scene,['hand-art'],hand)
        self.assertEqual(len(record['drawings']),2)
        edit=self.root/'edited.ora'
        with zipfile.ZipFile(hand/'artwork.ora') as src,zipfile.ZipFile(edit,'x') as dst:
            stack=ET.fromstring(src.read('stack.xml')).find('stack')
            target=next(r.get('src') for r in stack if r.get('name')=='hand-art__drawing-002')
            for item in src.infolist():
                raw=src.read(item)
                if item.filename==target:
                    im=Image.open(io.BytesIO(raw)).convert('RGBA');im.putpixel((16,17),(0,255,0,255));raw=png_bytes(im)
                dst.writestr(item.filename,raw)
        rev=self.root/'revision';result=revise(scene,hand/'registration.json',edit,rev)
        self.assertEqual(result['registered_alpha'],'exact');self.assertEqual(len(result['changed']),1)
        self.assertEqual(Scene(rev/'scene.json').frame(6).getpixel((16,17)),(0,255,0,255))
        self.assertEqual(Scene(scene).frame(6).getpixel((16,17)),(0,0,255,255))
    def test_reject_clipped_alpha_and_weak_variant_pin_without_output(self):
        self.doc['drawings'][0]['offset']=[-9,0];self.save_spec();self.bad('clipped')
        self.doc['drawings'][0]['offset']=[-3,0];self.doc['drawings'][2]['offset']=[10,2];self.save_spec();self.bad('weak')
    def test_blank_input_only_explicit_and_no_anchor(self):
        Image.new('RGBA',(4,4)).save(self.src/'blank.png')
        self.doc['drawings'][0]={'id':'trim','source':{'path':'blank.png'},'offset':[0,0]};self.save_spec();self.bad('implicitblank')
        self.doc['drawings'][0]['allow_blank']=True;self.save_spec();r=ai.intake(self.spec,self.root/'blank')
        self.assertIsNone(r['drawings'][0]['registered_alpha_bounds'])
    def test_bindings_bounds_and_missing_unselected_source(self):
        self.doc['layers'][1]['cels'][1]['frame']=0;self.save_spec();self.bad('duplicatetime')
        self.doc['layers'][1]['cels'][1]['frame']=6
        self.doc['drawings'][2]['source']['layer']='missing';self.save_spec();self.bad('missing-layer')
        self.doc['drawings'][2]['source']['layer']='blue pose'
        self.doc['layers'][1]['control']='missing';self.save_spec();self.bad('missing-control')
        self.doc['layers'][1]['control']='joint'
        self.doc['controls'][0]['parent']='joint';self.save_spec();self.bad('cycle')
        self.doc['controls'][0].pop('parent')
        self.doc['drawings'].append({'id':'unused','source':{'path':'trim.png'},'offset':[0,0]});self.save_spec();self.bad('unbound')
    def test_ora_unsafe_metadata_rejected(self):
        self.write_ora(transform=lambda root,stack: ET.SubElement(stack,'stack',{'name':'group'}));self.bad('group')
        self.write_ora(transform=lambda root,stack:stack[0].set('composite-op','svg:multiply'));self.bad('blend')
        self.write_ora(transform=lambda root,stack:stack[1].set('name','red pose'));self.bad('duplicate')
        self.write_ora(extra=lambda z:z.writestr('../escape.png',png_bytes(self.a)));self.bad('trav')
        def symlink(z):
            info=zipfile.ZipInfo('data/symlink.png');info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(info,b'../escape.png')
        self.write_ora(extra=symlink);self.bad('archive-symlink')
        self.write_ora(utf16=True);self.bad('utf16')
        with zipfile.ZipFile(self.ora,'w') as z:
            z.writestr('mimetype',b'image/openraster');z.writestr('stack.xml',b'<!DOCTYPE image [<!ENTITY x "aaaa">]><image w="64" h="64"><stack/></image>')
        self.bad('dtd')
    def test_existing_destination_and_symlink_source_refused(self):
        target=self.root/'keep';target.mkdir();(target/'sentinel').write_text('keep')
        with self.assertRaises(ValueError):ai.intake(self.spec,target)
        self.assertEqual((target/'sentinel').read_text(),'keep')
        link=self.root/'link';link.symlink_to(target,target_is_directory=True)
        with self.assertRaises(ValueError):ai.intake(self.spec,link)
        (self.src/'trim.png').unlink();(self.src/'trim.png').symlink_to(self.ora)
        self.bad('source-link')
        self.doc['drawings'][0]['source']['path']='../other.png';self.save_spec();self.bad('relative-escape')
    def test_source_stale_during_preview_atomic_fail(self):
        original=ai._preview
        def mutate(scene,report,frames):
            result=original(scene,report,frames)
            self.a.save(self.src/'trim.png')
            return result
        with patch.object(ai,'_preview',mutate),self.assertRaisesRegex(ValueError,'source changed'):
            ai.intake(self.spec,self.root/'stale')
        self.assertFalse((self.root/'stale').exists())
        self.assertFalse(list(self.root.glob('.asset-intake-*')))

if __name__=='__main__':unittest.main()
