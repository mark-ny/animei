import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageChops
from anime_engine.core import Scene
from anime_engine.registered_ora import _read_ora,_write_ora
from anime_engine.registered_pose_batch import export,revise
from anime_engine import registered_pose_batch as batch

def write(p,d):p.write_text(json.dumps(d))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class RegisteredPoseBatch(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.source=self.root/'source';self.source.mkdir()
        for name,col,b in [('a','#8b4d42',(6,6,28,28)),('alt','#aa7655',(6,6,28,28)),
                           ('b','#456d75',(6,6,28,28)),('hand','#c7a26f',(34,34,53,53)),
                           ('stage','#263d45',(0,0,63,63))]:
            im=Image.new('RGBA',(64,64));ImageDraw.Draw(im).rectangle(b,fill=col);im.save(self.source/(name+'.png'))
        common=[{'id':'bg','asset':'stage.png','z':-10},
                {'id':'control','pivot':[10,10],'transform':{'x':12,'y':11}},
                {'id':'hand','asset':'hand.png','z':2}]
        a={'version':1,'canvas':{'width':64,'height':64,'fps':24,'duration':1,'background':'#131e29'},
           'layers': common+[{'id':'head','parent':'control','z':1,'cels':[{'t':0,'asset':'a.png'},{'t':.5,'asset':'alt.png'}]}]}
        b=copy.deepcopy(a);b['layers'][-1]={'id':'head','parent':'control','z':1,'asset':'b.png'}
        write(self.source/'a.json',a);write(self.source/'b.json',b)
        pins=[{'id':'face-pin','layer':'head','point':[12,12]},
              {'id':'hand-pin','layer':'hand','point':[40,40]},
              {'id':'weak-advisory','layer':'head','point':[0,0],'required':False}]
        self.spec_doc={'version':1,'poses':[{'id':'a','scene':'a.json','frame':12,'layers':['head','hand'],'pins':pins},
          {'id':'b','scene':'b.json','frame':0,'layers':['head','hand'],'pins':pins}]}
        self.spec=self.source/'poses.json';write(self.spec,self.spec_doc)
        self.handoff=self.root/'handoff';self.record=export(self.spec,self.handoff)
        self.edits=self.root/'edits';self.edits.mkdir();self.editdoc=self.edits/'edits.json'
    def tearDown(self):self.tmp.cleanup()

    def edit(self,pose,drawing,color,*,clear=False):
        src=self.handoff/'poses'/pose/'handoff';r=json.loads((src/'registration.json').read_text())
        art=_read_ora(src/'artwork.ora',(64,64),r['drawings'])
        target=art[drawing]
        pt=(40,40) if drawing.startswith('hand') else (12,12)
        target.putpixel(pt,(0,0,0,0) if clear else color)
        path=self.edits/(pose+'.ora')
        _write_ora(path,(64,64),[(x,art[x['name']]) for x in r['drawings']])
        return {'pose':pose,'ora':path.name}
    def editlist(self,rows):
        write(self.editdoc,{'version':1,'edits':rows});return self.editdoc

    def test_actual_cel_slot_roundtrip_and_unchanged_source(self):
        r=self.record;self.assertEqual(r['canvas'],[64,64])
        a=r['poses'][0];self.assertEqual(a['frame'],12)
        draws={v['name']:v for v in a['drawings']}
        self.assertEqual(draws['head__drawing-002']['slots'],[['cels',1]])
        ins=json.loads((self.handoff/'poses'/'a'/'inspector.json').read_text())
        layer=next(x for x in ins['layers'] if x['id']=='head')
        self.assertEqual(layer['active_asset'],'alt.png')
        self.assertEqual(layer['posed_screen_matrix'][4:],[2,1])
        self.assertEqual(next(a for a in ins['anchors'] if a['id']=='weak-advisory')['center_alpha'],0)
        before={p.name:sha(p) for p in self.source.iterdir()}
        e=self.edit('a','head__drawing-002',(255,210,130,255))
        dest=self.root/'revision';report=revise(self.spec,self.handoff,self.editlist([e]),dest)
        self.assertEqual(len(report['poses'][0]['changed']),1);self.assertEqual(report['poses'][0]['changed'][0]['original'],'alt.png')
        self.assertEqual(report['poses'][1]['changed'],[])
        orig=Scene(self.source/'a.json');new=Scene(dest/'poses'/'a'/'scene'/'a.json')
        self.assertEqual(orig.frame(0).tobytes(),new.frame(0).tobytes())
        diff=ImageChops.difference(orig.frame(12).convert('RGB'),new.frame(12).convert('RGB'))
        self.assertEqual(diff.getbbox(),(14,13,15,14))
        self.assertEqual(report['poses'][0]['geometry_registration'],'exact')
        self.assertEqual(len(report['shared_selected_drawings']['hand.png']['occurrences']),2)
        oldb=Scene(self.source/'b.json');newb=Scene(dest/'poses'/'b'/'scene'/'b.json')
        self.assertEqual(oldb.frame(0).tobytes(),newb.frame(0).tobytes())
        self.assertEqual({p.name:sha(p) for p in self.source.iterdir()},before)

    def test_shared_selected_edit_requires_consistency(self):
        e=self.edit('a','hand__drawing-001',(200,80,40,255))
        dest=self.root/'conflict'
        with self.assertRaisesRegex(ValueError,'divergent edits'):
            revise(self.spec,self.handoff,self.editlist([e]),dest)
        self.assertFalse(dest.exists())
        e2=self.edit('b','hand__drawing-001',(200,80,40,255))
        r=revise(self.spec,self.handoff,self.editlist([e,e2]),self.root/'consistent')
        self.assertEqual(len(r['shared_selected_drawings']['hand.png']['occurrences']),2)
        for pose in r['poses']:self.assertEqual(pose['changed'][0]['original'],'hand.png')

    def test_alpha_failure_atomic_across_poses(self):
        good=self.edit('a','head__drawing-002',(255,220,130,255))
        bad=self.edit('b','head__drawing-001',(0,0,0,0),clear=True)
        dest=self.root/'alpha-failure'
        with self.assertRaisesRegex(ValueError,'alpha silhouette'):
            revise(self.spec,self.handoff,self.editlist([good,bad]),dest)
        self.assertFalse(dest.exists())

    def test_stale_source_and_handoff_tampering_fail_closed(self):
        stage=self.source/'stage.png';raw=stage.read_bytes();im=Image.open(stage).convert('RGBA');im.putpixel((0,0),(255,0,0,255));im.save(stage)
        dest=self.root/'stale'
        with self.assertRaisesRegex(ValueError,'stale source'):
            revise(self.spec,self.handoff,self.editlist([]),dest)
        self.assertFalse(dest.exists());stage.write_bytes(raw)
        r=self.handoff/'poses'/'a'/'handoff'/'artwork.ora';original=r.read_bytes();r.write_bytes(original+b'junk')
        with self.assertRaisesRegex(ValueError,'handoff artifact changed'):
            revise(self.spec,self.handoff,self.editlist([]),dest)
        self.assertFalse(dest.exists());r.write_bytes(original)
        preview=self.handoff/'poses'/'a'/'inspector.png';preview.write_bytes(preview.read_bytes()+b'junk')
        with self.assertRaisesRegex(ValueError,'inspector preview changed'):
            revise(self.spec,self.handoff,self.editlist([]),dest)
        self.assertFalse(dest.exists())

    def test_batch_export_is_deterministic(self):
        again=self.root/'repeat';record=export(self.spec,again)
        self.assertEqual(record,self.record)
        def inventory(root):return {p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
        self.assertEqual(inventory(self.handoff),inventory(again))
        edits=self.editlist([]);a=self.root/'rev-a';b=self.root/'rev-b'
        self.assertEqual(revise(self.spec,self.handoff,edits,a),revise(self.spec,again,edits,b))
        self.assertEqual(inventory(a),inventory(b))

    def test_containment_required_pins_and_budgets(self):
        d=copy.deepcopy(self.spec_doc);d['poses'][0]['scene']='../escape.json';q=self.source/'bad.json';write(q,d)
        with self.assertRaises(ValueError):export(q,self.root/'escape')
        # Symlink source and traversal in edit manifest are both refused.
        (self.source/'symlink.json').symlink_to(self.source/'a.json')
        d['poses'][0]['scene']='symlink.json';write(q,d)
        with self.assertRaises((OSError,ValueError)):export(q,self.root/'symlink')
        d=copy.deepcopy(self.spec_doc);d['poses'][0]['pins'][0]['point']=[0,0];write(q,d)
        dest=self.root/'pin'
        with self.assertRaisesRegex(ValueError,'required pin'):export(q,dest)
        self.assertFalse(dest.exists())
        with self.assertRaises(ValueError):revise(self.spec,self.handoff,self.editlist([{'pose':'a','ora':'../escape.ora'}]),self.root/'edit-escape')
        with patch.object(batch,'MAX_BATCH_DRAW_PIXELS',1):
            with self.assertRaisesRegex(ValueError,'budget'):export(self.spec,self.root/'budget')
        self.assertFalse((self.root/'budget').exists())
        with self.assertRaises(ValueError):export(self.spec,self.handoff)

if __name__=='__main__':unittest.main()
