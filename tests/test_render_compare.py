"""Bounded independent-process comparisons of existing exact renderer flags."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image,ImageDraw

from anime_engine import render_compare
from anime_engine.render_config import FLAGS
from anime_engine.timeline import Project


class RenderCompareTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        im=Image.new('RGBA',(64,96),(160,40,80,0));ImageDraw.Draw(im).ellipse((4,8,21,26),fill=(100,55,240,170));im.save(self.root/'art.png')
        for name,bg in [('a','#243955'),('b','#385232')]:
            (self.root/f'{name}.json').write_text(json.dumps({'version':1,
                'canvas':{'width':64,'height':96,'fps':24,'duration':6/24,'background':bg},
                'layers':[{'id':'art','asset':'art.png','transform':{'x':4,'y':8},
                           'keyframes':[{'t':3/24,'x':8.4}]}]}))
        self.project=self.root/'project.json'
        self.project.write_text(json.dumps({'version':1,'canvas':{'width':64,'height':96,'fps':24},
            'shots':[{'id':'a','scene':'a.json','start':0,'end':6},
                     {'id':'b','scene':'b.json','start':0,'end':6,'dissolve':2,'dissolve_alpha':'premultiplied'}]}))

    def test_actual_fresh_workers_exact_frame_mapping_alternating_and_flags(self):
        target=self.root/'comparison.json'
        with patch.dict(os.environ,dict.fromkeys(FLAGS,'1')):
            r=render_compare.compare(self.project,target,ranges=[[0,2],[4,7]],cache_mib=2,repeats=2,
                                     presets=['guarded-window','guarded-window-mesh-hold','uncached-window-mesh'])
            self.assertEqual(os.environ['ANIMEI_FRAME_REUSE'],'1')
            self.assertEqual(os.environ['ANIMEI_AFFINE_WINDOW'],'1')
            self.assertTrue(all(os.environ[f]=='1' for f in FLAGS))
        names=[r['configuration']['name'] for r in r['runs']]
        self.assertEqual(names,['legacy-cache','guarded-window','guarded-window-mesh-hold','uncached-window-mesh',
                                'uncached-window-mesh','guarded-window-mesh-hold','guarded-window','legacy-cache'])
        self.assertEqual(r['selected_frames'],[0,1,4,5,6])
        self.assertTrue(r['same_rgba_for_all_runs'])
        project=Project(self.project)
        import hashlib
        expected=[{'project_frame':f,'sha256':hashlib.sha256(project.frame(f).tobytes()).hexdigest()} for f in r['selected_frames']]
        for row in r['runs']:
            self.assertEqual(set(row['configuration']['flags']),set(FLAGS))
            self.assertTrue(all(row['configuration']['flags'][f]=='0' for f in FLAGS[4:]))
            self.assertEqual(row['frames'],expected)
            self.assertEqual(row['rgba_sha256'],r['rgba_sha256'])
            self.assertGreaterEqual(row['render_and_hash_cpu_seconds'],0)
            self.assertLessEqual((row['cache'] or {}).get('peak_cached_bytes',0),2*1024*1024)
            if row['configuration']['name']=='legacy-cache':
                self.assertEqual(set(row['configuration']['flags'].values()),{'0'})
                self.assertIsNone(row['frame_reuse'])
            if row['configuration']['name']=='uncached-window-mesh':self.assertIsNone(row['cache'])
        self.assertEqual(json.loads(target.read_text()),r)
        with self.assertRaises(ValueError):render_compare.compare(self.project,target,ranges=[[0,1]])

    def test_caps_ranges_and_bad_presets_reject_before_workers(self):
        bad=[
            dict(ranges=[[0,2],[1,4]]),
            dict(ranges=[[0,11]]),
            dict(ranges=[[0,1]],presets=['legacy-cache']),
            dict(ranges=[[0,1]],presets=['invalid']),
            dict(ranges=[[0,1]],repeats=3),
            dict(ranges=[[0,1]],timeout=999),
        ]
        with patch.object(render_compare,'_run') as worker:
            for kw in bad:
                with self.assertRaises(ValueError):render_compare.compare(self.project,self.root/'bad.json',**kw)
            with patch.object(render_compare,'MAX_SELECTED',1):
                with self.assertRaisesRegex(ValueError,'24 selected'):render_compare.compare(self.project,self.root/'bad.json',ranges=[[0,2]])
            with patch.object(render_compare,'MAX_RUN_PIXELS',1):
                with self.assertRaisesRegex(ValueError,'64 million'):render_compare.compare(self.project,self.root/'bad.json',ranges=[[0,1]])
            with patch.object(render_compare,'MAX_TOTAL_PIXELS',1):
                with self.assertRaisesRegex(ValueError,'256 million'):render_compare.compare(self.project,self.root/'bad.json',ranges=[[0,1]])
            worker.assert_not_called()
        self.assertFalse((self.root/'bad.json').exists())

    def test_mismatch_timeout_and_original_source_drift_fail_closed(self):
        target=self.root/'bad.json'
        original=render_compare._run
        def wrong(*args):
            r=original(*args)
            if r['configuration']['name']=='guarded-window':r['frames'][0]['sha256']='0'*64
            return r
        with patch.object(render_compare,'_run',wrong):
            with self.assertRaisesRegex(ValueError,'exact native RGBA mismatch'):
                render_compare.compare(self.project,target,ranges=[[0,2]],presets=['guarded-window'],repeats=1)
        self.assertFalse(target.exists())
        with patch.object(render_compare,'_run',side_effect=subprocess.TimeoutExpired('fixed worker',10)):
            with self.assertRaises(subprocess.TimeoutExpired):
                render_compare.compare(self.project,target,ranges=[[0,1]],repeats=1)
        self.assertFalse(target.exists())
        transfer=render_compare._transfer_files
        def mutate(*a,**kw):
            self.project.write_text(self.project.read_text()+'\n')
            return transfer(*a,**kw)
        with patch.object(render_compare,'_transfer_files',mutate):
            with self.assertRaisesRegex(ValueError,'changed since preflight'):
                render_compare.compare(self.project,target,ranges=[[0,1]],presets=['guarded-window'],repeats=1)
        self.assertFalse(target.exists())
        self.assertFalse(any(self.root.glob('.render-compare-*')))

if __name__=='__main__':unittest.main()
