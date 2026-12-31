"""Bounded exact premultiplied NumPy path and dependency-free fallback."""
from fractions import Fraction
import os
import random
from unittest import TestCase, mock

from PIL import Image
from anime_engine import compositing as c


class VectorDissolveTests(TestCase):
    def pair(self, size, opaque=False):
        rng=random.Random(191)
        def source():
            raw=bytearray(rng.randbytes(size[0]*size[1]*4))
            if opaque:
                raw[3::4]=bytes([255])*len(raw[3::4])
            else:
                # Include extreme coverage, quantization-to-zero and hidden RGB.
                for i in range(3,min(len(raw),300),4):
                    raw[i]=(0,1,254,255)[(i//4)%4]
            return Image.frombytes('RGBA',size,bytes(raw))
        return source(),source()

    def render(self,a,b,w,enabled):
        with mock.patch.dict(os.environ,{'ANIMEI_VECTOR_DISSOLVE':enabled}):
            return c.premultiplied_dissolve(a,b,w).tobytes()

    def test_scalar_unchanged_and_optional_fallback(self):
        a,b=self.pair((13,81));w=Fraction(120,121)
        scalar=self.render(a,b,w,'0')
        with mock.patch.object(c,'_numpy_module',return_value=None):
            self.assertEqual(self.render(a,b,w,'1'),scalar)
        with self.assertRaises(ValueError):
            self.render(a,b,w,'invalid')
        with mock.patch.object(c,'_numpy_module',side_effect=AssertionError('unexpected import')):
            self.assertEqual(self.render(a,b,w,'0'),scalar)

    def test_all_legal_denominators_and_quantized_zero(self):
        if c._numpy_module() is None:
            self.skipTest('optional NumPy absent')
        a,b=self.pair((9,5))
        for d in range(2,122):
            for n in {1,d-1,d//2}:
                with self.subTest(n=n,d=d):
                    w=Fraction(n,d)
                    self.assertEqual(self.render(a,b,w,'0'),self.render(a,b,w,'1'))
        a=Image.new('RGBA',(1,1),(255,255,255,1));b=Image.new('RGBA',(1,1),(42,12,122,0))
        self.assertEqual(self.render(a,b,Fraction(120,121),'1'),bytes(4))

    def test_opaque_and_mixed_native_width_across_blocks_and_tail(self):
        if c._numpy_module() is None:
            self.skipTest('optional NumPy absent')
        for opaque in (False,True):
            a,b=self.pair((1080,137),opaque)
            before=(a.tobytes(),b.tobytes())
            original=c._dissolve_numpy
            sizes=[]
            def check(x,y,n,d,np):
                sizes.append(len(x)//4)
                self.assertLessEqual(len(x)//4,c.VECTOR_BLOCK_PIXELS)
                return original(x,y,n,d,np)
            with mock.patch.object(c,'_dissolve_numpy',side_effect=check):
                for w in (Fraction(1,2),Fraction(119,121),Fraction(3,8)):
                    self.assertEqual(self.render(a,b,w,'0'),self.render(a,b,w,'1'))
            self.assertGreater(len(sizes),3)
            self.assertEqual((a.tobytes(),b.tobytes()),before)

    def test_unsupported_direct_width_does_not_import_numpy(self):
        a,b=self.pair((c.VECTOR_BLOCK_PIXELS+1,1))
        with mock.patch.object(c,'_numpy_module',side_effect=AssertionError('unexpected import')):
            self.assertEqual(self.render(a,b,Fraction(2,3),'0'),self.render(a,b,Fraction(2,3),'1'))

    def test_empty_direct_raster_uses_legacy_path(self):
        for size in ((0,1),(1,0),(0,0)):
            a,b=Image.new('RGBA',size),Image.new('RGBA',size)
            with mock.patch.object(c,'_numpy_module',side_effect=AssertionError('unexpected import')):
                self.assertEqual(self.render(a,b,Fraction(2,3),'0'),self.render(a,b,Fraction(2,3),'1'))
