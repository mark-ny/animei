import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from anime_engine.core import Scene
from anime_engine.motion_review import review, main
from anime_engine.project_history import _digest
from anime_engine.scene_revision import pixel_difference


class MotionReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.source=self.root/'scene.json'
        for name,color in [('a.png','red'),('b.png','blue')]:
            im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((5,6,12,13),fill=color);im.save(self.root/name)
        self.doc={'version':1,'canvas':{'width':32,'height':32,'fps':4,'duration':1.5,'background':'#00000000'},
                  'layers':[{'id':'control','pivot':[8,8],'keyframes':[{'t':0.5,'x':4,'ease':'hold'},{'t':1.0,'x':4,'ease':'hold'}]},
                            {'id':'art','parent':'control','cels':[{'t':0,'asset':'a.png'},{'t':0.75,'asset':'b.png'},{'t':1.25,'asset':'b.png'}]}]}
        self.write()
    def write(self):self.source.write_text(json.dumps(self.doc))
    def test_exact_consecutive_actual_frames_and_hash(self):
        result=review(self.source,self.root/'review',0,6,controls=['control'],drawings=['art'],
                      speed_px_s=10,acceleration_px_s2=50,visible_fraction=0.01)
        s=Scene(self.source)
        frames=result['frames'];self.assertIsNone(frames[0]['adjacent'])
        self.assertIsNone(frames[0]['controls']['control']['velocity_px_s'])
        self.assertIsNone(frames[1]['controls']['control']['acceleration_px_s2'])
        for i,row in enumerate(frames):
            self.assertEqual(row['rgba_sha256'],hashlib.sha256(s.frame(i).tobytes()).hexdigest())
            if i:self.assertEqual(row['adjacent'],pixel_difference(s.frame(i-1),s.frame(i))[0])
        self.assertEqual(frames[2]['controls']['control']['velocity_px_s'],[16,0])
        self.assertEqual(frames[2]['controls']['control']['acceleration_px_s2'],[64,0])
        self.assertEqual(frames[3]['controls']['control']['acceleration_px_s2'],[-64,0])
        self.assertEqual(frames[3]['drawings']['art']['asset'],'b.png')
        self.assertTrue(frames[3]['drawings']['art']['asset_changed'])
        self.assertTrue(frames[5]['drawings']['art']['slot_changed'])
        self.assertFalse(frames[5]['drawings']['art']['asset_changed'])
        self.assertEqual(frames[5]['adjacent']['rgba']['pixels'],0)
        self.assertEqual(result['summary']['exact_rgba_holds'],3)
        self.assertEqual({r['kind'] for r in frames[2]['advisories']},{'speed_px_s','acceleration_px_s2','visible_fraction'})
        self.assertEqual(result['sheet_sha256'],hashlib.sha256((self.root/'review/motion.png').read_bytes()).hexdigest())
        self.assertEqual(result['source_revision_sha256'],_digest(result['source_files']))
        self.assertEqual(result['review_sha256'],_digest({k:v for k,v in result.items() if k!='review_sha256'}))
        self.assertEqual(json.loads((self.root/'review/motion.json').read_text()),result)
    def test_range_boundary_and_no_thresholds(self):
        res=review(self.source,self.root/'slice',2,5,controls=['control'],drawings=['art'])
        self.assertEqual(res['range'],[2,5]);self.assertIsNone(res['frames'][0]['adjacent'])
        self.assertEqual(res['frames'][0]['controls']['control']['screen_px'],[4,0])
        self.assertIsNone(res['frames'][0]['drawings']['art']['asset_changed'])
        self.assertEqual(res['summary']['advisory_frames'],0)
        self.assertEqual(res['sheet_frames'],[2,3,4])
    def test_camera_parent_opacity_and_mouth_slots(self):
        self.doc['camera']={'keyframes':[{'t':0.5,'x':3,'ease':'hold'}]}
        self.doc['layers'][0]['keyframes'].append({'t':1.0,'opacity':0.25,'ease':'hold'})
        (self.root/'cues.json').write_text(json.dumps({'mouthCues':[{'start':0.5,'end':0.75,'value':'A'}]}))
        mouths={k:'a.png' for k in 'ABCDEFGHX'};mouths['A']='b.png'
        self.doc['layers'].append({'id':'mouth','parent':'control','mouths':mouths,'cues':'cues.json'})
        self.write()
        result=review(self.source,self.root/'camera',0,6,controls=['control'],drawings=['mouth'])
        frames=result['frames']
        self.assertEqual(frames[2]['controls']['control']['screen_px'],[7,0])
        self.assertEqual(frames[2]['controls']['control']['velocity_px_s'],[28,0])
        self.assertEqual(frames[2]['drawings']['mouth']['slot'],['mouths','A'])
        self.assertTrue(frames[3]['drawings']['mouth']['slot_changed'])
        self.assertEqual(frames[4]['drawings']['mouth']['inherited_opacity'],.25)

    def test_mesh_anchor_fails_closed(self):
        self.doc['layers'].append({'id':'mesh','asset':'a.png','mesh':{
            'vertices':[[2,2],[12,2],[12,12]],'triangles':[[0,1,2]]}})
        self.write()
        with self.assertRaisesRegex(ValueError,'deformed vertices'):
            review(self.source,self.root/'mesh',0,2,controls=['mesh'])
        self.assertFalse((self.root/'mesh').exists())

    def test_cli_and_no_overwrite(self):
        out=self.root/'cli'
        args=[str(self.source),'--out',str(out),'--range','0','3','--control','control']
        self.assertEqual(main(args),0);self.assertEqual(main(args),2)
        self.assertEqual(set(p.name for p in out.iterdir()),{'motion.png','motion.json'})
    def test_reject_unsafe_or_excessive(self):
        for start,end in [(0,1),(True,3),(0,7),(0,97),(-1,2)]:
            with self.assertRaises(ValueError):review(self.source,self.root/'bad',start,end)
        for kwargs in [dict(controls=['missing']),dict(controls=['control','control']),dict(drawings=['control']),
                       dict(speed_px_s=float('nan')),dict(visible_fraction=1.1)]:
            with self.assertRaises(ValueError):review(self.source,self.root/'bad',0,2,**kwargs)
        with patch('anime_engine.motion_review.MAX_PIXELS',100):
            with self.assertRaisesRegex(ValueError,'evaluated pixels'):review(self.source,self.root/'bad',0,2)
        (self.root/'a.png').unlink();(self.root/'a.png').symlink_to(self.root/'b.png')
        with self.assertRaises(OSError):review(self.source,self.root/'bad',0,2)
        self.assertFalse((self.root/'bad').exists())
    def test_source_drift_refused_and_cleanup(self):
        from anime_engine import motion_review as module
        original=module._motion
        def mutate(*args):
            value=original(*args);self.doc['canvas']['background']='black';self.write();return value
        with patch.object(module,'_motion',mutate):
            with self.assertRaisesRegex(ValueError,'source changed'):review(self.source,self.root/'bad',0,2)
        self.assertFalse((self.root/'bad').exists())
        self.assertFalse(any(self.root.glob('.motion-review-*')))


if __name__=='__main__':unittest.main()
