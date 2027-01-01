"""Exact bounded native frame review and protected spooled comparison evidence."""
import hashlib
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops
from anime_engine import scene_revision as review
from anime_engine import motion_review, render_compare


def whole_flatten(im, matte):
    out = Image.new('RGBA', im.size, (matte, matte, matte, 255))
    out.alpha_composite(im)
    return out.convert('RGB')


def whole_max(diff):
    channels = diff.split()
    result = channels[0]
    for channel in channels[1:]:
        result = ImageChops.lighter(result, channel)
    return result


def whole_metrics(mask):
    box = mask.getbbox()
    return {'pixels':sum(mask.histogram()[1:]), 'bounds':list(box) if box else None,
            'max_channel_delta':mask.getextrema()[1]}


def whole_reference(before, after):
    raw = ImageChops.difference(before, after)
    rgba, alpha = whole_metrics(whole_max(raw)), whole_metrics(raw.getchannel('A'))
    dark = whole_max(ImageChops.difference(whole_flatten(before, 0), whole_flatten(after, 0)))
    light = whole_max(ImageChops.difference(whole_flatten(before, 255), whole_flatten(after, 255)))
    visible = ImageChops.lighter(dark, light)
    stats = {'rgba':rgba,'alpha':alpha,'visible_over_black':whole_metrics(dark),
             'visible_over_white':whole_metrics(light),'visible_either_matte':whole_metrics(visible)}
    stats['raw_only_pixels'] = rgba['pixels'] - stats['visible_either_matte']['pixels']
    return stats, visible


class ReviewTransport(unittest.TestCase):
    def test_exact_odd_size_and_cross_band_hidden_transparent_rgba(self):
        for size in [(1,17),(13,17),(39,61)]:
            rng=random.Random(123)
            first=Image.frombytes('RGBA',size,rng.randbytes(size[0]*size[1]*4))
            after=first.copy()
            after.putpixel((0,0),(210,30,1,0))
            first.putpixel((0,0),(0,40,199,0))  # invisible raw-only difference
            after.putpixel((size[0]-1,size[1]-1),(1,250,90,254))
            for _ in range(size[0]*size[1]//5):
                after.putpixel((rng.randrange(size[0]),rng.randrange(size[1])),tuple(rng.randbytes(4)))
            expected, mask=whole_reference(first,after)
            with patch.object(review,'_DIFF_STRIP_BYTES',100):
                actual,actual_mask=review.pixel_difference(first,after)
                self.assertEqual(actual,expected)
                self.assertEqual(actual_mask.tobytes(),mask.tobytes())
                metrics,no_mask=review.pixel_difference(first,after,include_mask=False)
                self.assertEqual(metrics,expected)
                self.assertIsNone(no_mask)
                for matte in (0,48,255):
                    self.assertEqual(review._flatten(first,matte).tobytes(),whole_flatten(first,matte).tobytes())
                same,zero=review.pixel_difference(first,first)
                self.assertEqual(same,whole_reference(first,first)[0])
                self.assertIsNone(zero.getbbox())

    def test_native_difference_guard_retains_every_pixel_and_mask(self):
        size=(1080,1920)
        before=Image.new('RGBA',size,(33,24,90,0))
        after=Image.new('RGBA',size,(133,1,8,0))
        before.putpixel((1079,1919),(11,17,31,255))
        after.putpixel((1079,1919),(11,17,32,255))
        after.putpixel((2,121),(44,1,7,128))
        expected,mask=whole_reference(before,after)
        real_difference=ImageChops.difference
        original_alpha=Image.Image.alpha_composite
        limit=512*1024
        calls=[]
        def guard_diff(a,b):
            self.assertLessEqual(a.width*a.height*4,limit)
            calls.append(a.size)
            return real_difference(a,b)
        def guard_alpha(im,*args,**kwargs):
            self.assertLessEqual(im.width*im.height*4,limit)
            return original_alpha(im,*args,**kwargs)
        with patch('PIL.ImageChops.difference',side_effect=guard_diff),patch.object(Image.Image,'alpha_composite',guard_alpha):
            actual,actual_mask=review.pixel_difference(before,after)
            stats,no_mask=review.pixel_difference(before,after,include_mask=False)
            flattened=review._flatten(after,48)
        self.assertGreater(len(calls),20)
        self.assertEqual(actual,expected);self.assertEqual(stats,expected)
        self.assertEqual(actual_mask.tobytes(),mask.tobytes())
        self.assertEqual(flattened.tobytes(),whole_flatten(after,48).tobytes())
        self.assertIsNone(no_mask)
        self.assertEqual(actual['rgba']['bounds'],[0,0,1080,1920])
        self.assertEqual(actual['visible_either_matte']['bounds'],[2,121,1080,1920])

    def test_native_hash_and_spool_guard_preserve_hidden_pixels(self):
        size=(1080,1920)
        im=Image.new('RGBA',size,(29,37,101,0));im.putpixel((1079,1919),(14,52,8,128))
        expected=im.tobytes(); digest=hashlib.sha256(expected).hexdigest()
        real_tobytes=Image.Image.tobytes
        calls=[]
        def guard(image,*args,**kwargs):
            self.assertLessEqual(image.width*image.height*4,512*1024)
            calls.append(image.size)
            return real_tobytes(image,*args,**kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'f.rgba'
            with patch.object(Image.Image,'tobytes',guard):
                self.assertEqual(review._frame_hash(im),digest)
                self.assertEqual(review._write_spooled_frame(path,im,size),digest)
            self.assertGreater(len(calls),20)
            self.assertEqual(path.read_bytes(),expected)
            self.assertEqual(review._read_spooled_frame(path,size,digest).tobytes(),expected)
            # Fixed-length byte change must be detected; don't merely check size.
            with path.open('r+b') as stream:
                stream.seek(4);stream.write(b'\xff')
            with self.assertRaisesRegex(ValueError,'frozen RGBA hash'):
                review._read_spooled_frame(path,size,digest)
            path.write_bytes(expected+b'x')
            with self.assertRaisesRegex(ValueError,'frozen RGBA hash'):
                review._read_spooled_frame(path,size,digest)
            path.unlink()
            (Path(tmp)/'other.rgba').write_bytes(expected);path.symlink_to(Path(tmp)/'other.rgba')
            with self.assertRaises(OSError):review._read_spooled_frame(path,size,digest)

    def test_actual_motion_diagnostic_discarded_mask_and_frame_hash(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/'scene.json'
            Image.new('RGBA',(24,24),(10,77,132,255)).save(root/'object.png')
            source.write_text(json.dumps({'version':1,'canvas':{'width':1080,'height':1920,'fps':24,'background':'#111119','duration':0.125},
                'layers':[{'id':'object','asset':'object.png','pivot':[12,12],'transform':{'x':150,'y':350},
                'keyframes':[{'t':0.0833333333333,'x':170}]}]}))
            from anime_engine.core import Scene
            scene=Scene(source)
            expected=[hashlib.sha256(scene.frame(i).tobytes()).hexdigest() for i in range(3)]
            real_tobytes=Image.Image.tobytes
            real_diff=review.pixel_difference
            calls=[]
            def guard(image,*args,**kwargs):
                self.assertLessEqual(image.width*image.height*4,512*1024)
                return real_tobytes(image,*args,**kwargs)
            def check_mask(a,b,**kwargs):
                self.assertEqual(kwargs,{'include_mask':False})
                r=real_diff(a,b,**kwargs);self.assertIsNone(r[1]);calls.append(True);return r
            with patch.object(Image.Image,'tobytes',guard),patch.object(motion_review,'pixel_difference',side_effect=check_mask):
                report=motion_review.review(source,root/'review',0,3)
            self.assertEqual(len(calls),2)
            self.assertEqual([x['rgba_sha256'] for x in report['frames']],expected)
            self.assertEqual(report['summary']['evaluated_frames'],3)

    def test_actual_native_compare_worker_bounded_dual_digest(self):
        from anime_engine.timeline import Project
        from anime_engine.render_config import FLAGS
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            Image.new('RGBA',(24,24),(10,77,132,220)).save(root/'object.png')
            source=root/'scene.json'
            source.write_text(json.dumps({'version':1,'canvas':{'width':1080,'height':1920,'fps':24,
                'background':'#111119','duration':0.125},
                'layers':[{'id':'object','asset':'object.png','transform':{'x':150,'y':350},
                'keyframes':[{'t':2/24,'x':170}]}]}))
            project=root/'project.json'
            project.write_text(json.dumps({'version':1,'canvas':{'width':1080,'height':1920,'fps':24},
                'shots':[{'id':'shot','scene':'scene.json','start':0,'end':3}]}))
            frames=[];aggregate=hashlib.sha256()
            with patch.dict(os.environ,dict.fromkeys(FLAGS,'0')):
                scene=Project(project)
                for i in range(3):
                    raw=scene.frame(i).tobytes()
                    frames.append({'project_frame':i,'sha256':hashlib.sha256(raw).hexdigest()})
                    aggregate.update(raw)
                del raw,scene
                real_tobytes=Image.Image.tobytes
                calls=[]
                def guard(image,*args,**kwargs):
                    self.assertLessEqual(image.width*image.height*4,512*1024)
                    calls.append(image.size)
                    return real_tobytes(image,*args,**kwargs)
                with patch.object(Image.Image,'tobytes',guard):
                    result=render_compare._worker(project,[[0,3]],'legacy-cache',2)
            self.assertGreater(len(calls),20)
            self.assertEqual(result['frames'],frames)
            self.assertEqual(result['rgba_sha256'],aggregate.hexdigest())

    def test_actual_scene_revision_detects_spooled_drift_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/'scene.json'
            Image.new('RGBA',(24,24),(10,77,132,255)).save(root/'object.png')
            source.write_text(json.dumps({'version':1,'canvas':{'width':1080,'height':1920,'fps':24,'background':'#111119','duration':0.125},
                'layers':[{'id':'object','asset':'object.png','pivot':[12,12],'transform':{'x':150,'y':350}}]}))
            from anime_engine.core import Scene
            calls=[]
            def construct(path):
                calls.append(path)
                if len(calls)==2:
                    spool=next(root.glob('.scene-revision-*/before-0.rgba'))
                    with spool.open('r+b') as stream:stream.write(b'\xfe')
                return Scene(path)
            with patch.object(review,'Scene',side_effect=construct):
                with self.assertRaisesRegex(ValueError,'frozen RGBA hash'):
                    review.review(source,source,[0],root/'bad')
            self.assertFalse((root/'bad').exists())
            self.assertFalse(any(root.glob('.scene-revision-*')))

if __name__=='__main__':
    unittest.main()
