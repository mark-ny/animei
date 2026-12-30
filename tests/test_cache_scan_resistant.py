"""Bounded scan-resistant source admission; exact output and stale aging."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from anime_engine.core import Scene
from anime_engine.rendering import PatchCache,SOURCE_PROTECT_ACCESSES


class ScanResistantCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)

    def make_scene(self,sizes):
        rows=[]
        for i,size in enumerate(sizes):
            path=self.root/f'{i}.png';Image.new('RGBA',size,(70+i*10,20+i,60,128+i)).save(path)
            rows.append({'id':f'asset-{i}','asset':path.name})
        p=self.root/'scene.json';p.write_text(json.dumps({'version':1,'canvas':{'width':32,'height':32,'fps':12,'duration':1},'layers':rows}))
        with patch.dict(os.environ,{'ANIMEI_AFFINE_WINDOW':'0'}):scene=Scene(p)
        return scene,list(scene.assets.values())

    def cache(self,scene,mode):
        with patch.dict(os.environ,{'ANIMEI_CACHE_SCAN_RESISTANT':mode}):
            cache=PatchCache(1)
        cache.bind(scene);return cache

    def sample(self,cache,src):
        t=(.85,.06,3.4,-.04,.92,6.1);shape=(20,24)
        im=cache.transform(src,shape,t)
        self.assertEqual(im.tobytes(),src.transform(shape,Image.Transform.AFFINE,t,Image.Resampling.BICUBIC).tobytes())
        self.assertLessEqual(cache.bytes,cache.budget)
        self.assertEqual(cache.bytes,sum(v[1] for v in cache.entries.values()))
        self.assertTrue(set(cache.source_touches)<=set(cache.entries))
        return im

    def test_repeated_cyclic_scan_exact_and_no_cache_thrash(self):
        scene,art=self.make_scene([(320,320)]*4)
        legacy=self.cache(scene,'0');guard=self.cache(scene,'1')
        for _ in range(7):
            for image in art:
                self.sample(legacy,image);self.sample(guard,image)
        self.assertEqual(legacy.stats()['source_hits'],0)
        self.assertEqual(guard.stats()['source_hits'],12)
        self.assertEqual(guard.stats()['source_pressure_bypasses'],14)
        self.assertEqual(guard.stats()['evictions'],0)
        self.assertEqual(guard.stats()['source_protection_keys'],2)
        self.assertEqual(guard.stats()['peak_cached_bytes'],2*320*320*4)
        self.assertLess(guard.stats()['source_pixels_converted'],legacy.stats()['source_pixels_converted'])

    def test_stale_sources_reclaimed_after_working_set_change(self):
        scene,art=self.make_scene([(320,320)]*3)
        cache=self.cache(scene,'1')
        self.sample(cache,art[0]);self.sample(cache,art[1]);self.sample(cache,art[2])
        self.assertNotIn(('source',id(art[2])),cache.entries)
        # Repeated accesses of a different working set eventually age out both
        # old held sources; no permanently pinned first-frame art.
        for _ in range(SOURCE_PROTECT_ACCESSES+2):self.sample(cache,art[2])
        self.assertIn(('source',id(art[2])),cache.entries)
        self.assertNotIn(('source',id(art[0])),cache.entries)
        self.assertGreater(cache.stats()['source_hits'],0)
        self.assertGreater(cache.stats()['evictions'],0)
        cache.bind(Scene(scene.path));self.assertEqual(cache.bytes,0);self.assertFalse(cache.source_touches)
        self.assertEqual(cache.source_clock,0)

    def test_failed_admission_does_not_partially_evict_patch(self):
        scene,art=self.make_scene([(448,448),(320,320)])
        cache=self.cache(scene,'1');self.sample(cache,art[0]);patch_im=Image.new('RGBA',(128,256))
        cache.put_patch('static',patch_im,(0,0));cache.put_patch('static',patch_im,(0,0))
        self.assertIsNotNone(cache.get_patch('static'));old=dict(cache.entries);bytes_before=cache.bytes
        self.sample(cache,art[1]);self.assertEqual(cache.entries,old);self.assertEqual(cache.bytes,bytes_before)
        large_patch=Image.new('RGBA',(320,320));cache.put_patch('pressure',large_patch,(0,0));cache.put_patch('pressure',large_patch,(0,0))
        self.assertEqual(cache.entries,old);self.assertEqual(cache.stats()['patch_pressure_bypasses'],1)
        self.assertEqual(cache.stats()['source_pressure_bypasses'],1);self.assertEqual(cache.evictions,0)

    def test_entry_limit_and_rebind_without_retained_protection(self):
        scene,art=self.make_scene([(16,16)])
        cache=self.cache(scene,'1');self.sample(cache,art[0]);src_key=('source',id(art[0]))
        for i in range(160):
            image=Image.new('RGBA',(4,4));cache.put_patch(i,image,(0,0));cache.put_patch(i,image,(0,0))
            self.assertLessEqual(len(cache.entries),128)
            self.assertEqual(cache.bytes,sum(v[1] for v in cache.entries.values()))
        self.assertIn(src_key,cache.entries);self.assertEqual(cache.stats()['source_protection_keys'],1)
        self.assertGreater(cache.evictions,0)
        cache.bind(None);self.assertFalse(cache.entries);self.assertFalse(cache.source_touches)

    def test_unbound_direct_behavior_and_invalid_flag(self):
        with patch.dict(os.environ,{'ANIMEI_CACHE_SCAN_RESISTANT':'yes'}):
            with self.assertRaisesRegex(ValueError,'must be 0 or 1'):PatchCache(1)
        scene,art=self.make_scene([(320,320)]*3);cache=self.cache(scene,'1');cache.bind(None)
        for _ in range(3):
            for src in art:self.sample(cache,src)
        self.assertEqual(cache.stats()['source_hits'],0);self.assertGreater(cache.evictions,0);self.assertFalse(cache.source_touches)


if __name__=='__main__':unittest.main()
