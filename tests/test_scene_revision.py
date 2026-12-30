import gc,hashlib,json,tempfile,unittest,weakref
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from anime_engine.core import Scene
from anime_engine.scene_revision import pixel_difference,review,MAX_WORK_PIXELS
from anime_engine.project_history import _digest


class SceneRevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.before=self.make('before');self.after=self.make('after')

    def make(self,name):
        folder=self.root/name;folder.mkdir();p=folder/'scene.json'
        im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((5,6,11,13),fill=(60,90,120,255));im.save(folder/'art.png')
        scene={'version':1,'canvas':{'width':32,'height':32,'fps':4,'duration':1,'background':'#00000000'},
          'layers':[{'id':'control','pivot':[0,0]},{'id':'body','asset':'art.png','parent':'control','z':3}]}
        p.write_text(json.dumps(scene));return p

    def change(self,path,func):
        d=json.loads(path.read_text());func(d);path.write_text(json.dumps(d))

    def test_exact_masks_hidden_and_alpha(self):
        a=Image.new('RGBA',(4,2));b=a.copy()
        a.putpixel((1,0),(25,20,30,0));b.putpixel((1,0),(80,4,7,0))
        a.putpixel((2,1),(0,0,0,1));b.putpixel((2,1),(0,0,0,2))
        a.putpixel((3,1),(5,12,255,255));b.putpixel((3,1),(5,12,254,255))
        stats,mask=pixel_difference(a,b)
        self.assertEqual(stats['rgba']['pixels'],3);self.assertEqual(stats['rgba']['bounds'],[1,0,4,2]);self.assertEqual(stats['alpha']['pixels'],1)
        self.assertEqual(stats['visible_over_black']['pixels'],1);self.assertEqual(stats['visible_over_white']['pixels'],2)
        self.assertEqual(stats['visible_either_matte']['pixels'],2);self.assertEqual(stats['raw_only_pixels'],1);self.assertEqual(mask.getbbox(),(2,1,4,2))
        same,_=pixel_difference(a,a);self.assertEqual(same['rgba'],{'pixels':0,'bounds':None,'max_channel_delta':0})

    def test_real_render_stats_and_structure(self):
        # Same structural layer but changed artwork, plus a timed parent shift.
        p=self.after.parent/'art.png';im=Image.open(p).convert('RGBA');im.putpixel((6,7),(255,10,8,255));im.save(p)
        self.change(self.after,lambda d:d['layers'][0].update(keyframes=[{'t':0.5,'x':3,'ease':'hold'}]))
        target=self.root/'review';report=review(self.before,self.after,[0,2,3],target)
        self.assertEqual(report['dependencies']['changed'],['art.png','scene.json']);self.assertEqual(report['structure']['changed_layers'][0]['changed_fields'],['keyframes'])
        self.assertEqual(report['frames'][0]['pixel_difference']['rgba']['pixels'],1)
        self.assertEqual(report['frames'][0]['pose']['changed_controls'],[])
        detail=report['frames'][0]['region_detail'];self.assertTrue(detail['native_scale']);self.assertEqual(detail['source_bounds'],[0,0,23,24])
        self.assertEqual(detail['sha256'],hashlib.sha256((target/detail['file']).read_bytes()).hexdigest())
        for row in report['frames'][1:]:
            self.assertEqual(row['pose']['max_projected_pivot_shift_px'],3)
            self.assertEqual(len(row['pose']['changed_controls']),2)
        for row in report['frames']:
            for label,path in [('before',self.before),('after',self.after)]:
                self.assertEqual(row[label+'_rgba_sha256'],hashlib.sha256(Scene(path).frame(row['frame']).tobytes()).hexdigest())
        saved=json.loads((target/'review.json').read_text());self.assertEqual(saved,report)
        self.assertEqual(saved.pop('review_sha256'),_digest(saved));self.assertEqual(saved['comparison_sha256'],hashlib.sha256((target/'comparison.png').read_bytes()).hexdigest())
        with Image.open(target/'comparison.png') as im:self.assertEqual(im.size,(1052,1150))
        with self.assertRaises(ValueError):review(self.before,self.after,[0],target)

    def test_identical_revisions(self):
        target=self.root/"same";result=review(self.before,self.before,[0],target)
        row=result["frames"][0]
        self.assertEqual(row["before_rgba_sha256"],row["after_rgba_sha256"]);self.assertIsNone(row["region_detail"])
        self.assertEqual(row["pixel_difference"]["visible_either_matte"]["pixels"],0)
        self.assertEqual(set(x.name for x in target.iterdir()),{"review.json","comparison.png"})

    def test_release_first_scene_before_loading_second(self):
        # Disable incidental automatic collection to prove only one scene pool
        # survives across the revision boundary even when resolver cycles exist.
        references=[]
        def construct(path):
            if references:self.assertIsNone(references[0]())
            scene=Scene(path);references.append(weakref.ref(scene));return scene
        was_enabled=gc.isenabled();gc.disable()
        try:
            with patch("anime_engine.scene_revision.Scene",side_effect=construct):
                review(self.before,self.after,[0],self.root/"release")
            self.assertTrue(all(r() is None for r in references))
        finally:
            if was_enabled:gc.enable()

    def test_reject_mismatch_and_invalid_selection(self):
        for frames in [[],[0,0],[True],[-1],[4]]:
            with self.assertRaises(ValueError):review(self.before,self.after,frames,self.root/'review')
        with patch('anime_engine.scene_revision.MAX_WORK_PIXELS',1000):
            with self.assertRaisesRegex(ValueError,'source pixels'):review(self.before,self.after,[0],self.root/'review')
        self.change(self.after,lambda d:d['canvas'].update(fps=5))
        with self.assertRaisesRegex(ValueError,'canvas and fps'):review(self.before,self.after,[0],self.root/'review')
        self.assertFalse((self.root/'review').exists())

    def test_reject_symlink_and_traversal(self):
        art=self.after.parent/'art.png';art.unlink();art.symlink_to(self.before.parent/'art.png')
        with self.assertRaises(OSError):review(self.before,self.after,[0],self.root/'review')
        self.change(self.after,lambda d:d['layers'][1].update(asset='../before/art.png'))
        with self.assertRaisesRegex(ValueError,'relative paths'):review(self.before,self.after,[0],self.root/'review')
        link=self.root/'scene.json';link.symlink_to(self.before)
        with self.assertRaisesRegex(ValueError,'not a symlink'):review(link,self.after,[0],self.root/'review')

    def test_source_drift_rejected(self):
        from anime_engine import scene_revision as mod
        original=mod._row
        def mutate(*args):
            original(*args);self.change(self.before,lambda d:d['canvas'].update(background='#ff00ff'))
        with patch('anime_engine.scene_revision._row',mutate):
            with self.assertRaisesRegex(ValueError,'source changed'):review(self.before,self.after,[0],self.root/'review')
        self.assertFalse((self.root/'review').exists())
        self.assertFalse(any(self.root.glob('.scene-revision-*')))

if __name__=='__main__':unittest.main()
