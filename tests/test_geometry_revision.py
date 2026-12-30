import json,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
from anime_engine.geometry_revision import inspect,apply
from anime_engine.core import Scene

class GeometryRevisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.source=self.root/'source';self.source.mkdir()
        self.scene=self.source/'scene.json';self.old=self.source/'old.png';self.new=self.root/'new.png'
        self.draw(self.old,(8,8,22,22));self.draw(self.new,(8,8,25,24))
        self.doc={'version':1,'canvas':{'width':40,'height':40,'fps':12,'duration':1},'layers':[
            {'id':'wrist','pivot':[12,12],'transform':{'x':12,'y':12}},
            {'id':'hand','asset':'old.png','parent':'wrist'},
            {'id':'other','asset':'old.png','z':-1}]}
        self.scene.write_text(json.dumps(self.doc));self.anchors=self.root/'anchors.json';self.write_anchors([('pivot',[12,12]),('palm',[17,18])])
    def draw(self,path,box):
        im=Image.new('RGBA',(40,40));ImageDraw.Draw(im).rectangle(box,fill='white');im.save(path)
    def write_anchors(self,rows):
        self.anchors.write_text(json.dumps({'version':1,'anchors':[{'id':i,'point':p} for i,p in rows]}))
    def review(self):return inspect(self.scene,'hand',self.new,self.anchors,self.root/'review')
    def test_inspect_approve_copy(self):
        before=self.old.read_bytes();r=self.review();self.assertGreater(r['changed_alpha_pixels'],0)
        self.assertTrue((self.root/'review/geometry-review.png').is_file());out=self.root/'revision'
        apply(self.scene,'hand',self.new,self.anchors,r['approval_sha256'],out)
        d=json.loads((out/'scene.json').read_text());self.assertEqual(d['layers'][2]['asset'],'old.png')
        self.assertEqual((out/'old.png').read_bytes(),before);self.assertEqual(self.old.read_bytes(),before)
        self.assertEqual(Scene(out/'scene.json').size,(40,40))
        self.assertEqual((out/d['layers'][1]['asset']).read_bytes(),self.new.read_bytes())
    def test_wrong_digest_and_stale_rejected(self):
        r=self.review()
        with self.assertRaisesRegex(ValueError,'digest'):apply(self.scene,'hand',self.new,self.anchors,'0'*64,self.root/'revision')
        self.draw(self.new,(8,8,26,25))
        with self.assertRaisesRegex(ValueError,'digest'):apply(self.scene,'hand',self.new,self.anchors,r['approval_sha256'],self.root/'revision')
        self.assertFalse((self.root/'revision').exists())
    def test_missing_pivot_or_transparent_attachment(self):
        self.write_anchors([('a',[14,14]),('b',[17,18])])
        with self.assertRaisesRegex(ValueError,'pivot'):self.review()
        self.write_anchors([('a',[12,12]),('b',[9,9])]);self.draw(self.new,(11,11,25,24))
        with self.assertRaisesRegex(ValueError,'solid'):self.review()
    def test_unchanged_geometry_must_use_ora(self):
        self.new.write_bytes(self.old.read_bytes())
        with self.assertRaisesRegex(ValueError,'unchanged'):self.review()
    def test_mesh_expansion_outside_rejected(self):
        self.doc['layers'][1]['mesh']={'vertices':[[7,7],[24,7],[24,24],[7,24]],'triangles':[[0,1,2],[0,2,3]]}
        self.doc['layers'][1].pop('parent');self.scene.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError,'cover'):self.review()
        self.assertFalse((self.root/'review').exists())
    def test_valid_mesh_inside_approval(self):
        self.doc['layers'][1]['mesh']={'vertices':[[6,6],[30,6],[30,30],[6,30]],'triangles':[[0,1,2],[0,2,3]]}
        self.doc['layers'][1].pop('parent');self.scene.write_text(json.dumps(self.doc))
        r=self.review();self.assertTrue(r['mesh_preserved'])
        apply(self.scene,'hand',self.new,self.anchors,r['approval_sha256'],self.root/'revision')
        self.assertEqual(json.loads((self.root/'revision/geometry-revision.json').read_text())['mesh_bind_check']['bind_alpha_max_difference'],0)
if __name__=='__main__':unittest.main()
