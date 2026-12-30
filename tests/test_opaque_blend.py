"""Exact opaque-backdrop blend specialization against integer reference."""
import unittest
from unittest.mock import patch

from anime_engine import compositing as comp

try:
    import numpy as np
except ImportError:
    np=None


@unittest.skipIf(np is None,"optional NumPy unavailable")
class OpaqueBlendTests(unittest.TestCase):
    def test_exhaustive_single_channel_alpha_and_color_combinations(self):
        # Every 8-bit sa, Cb and Cs combination for each mode (16,777,216
        # triples/mode) in the existing bounded 65,536-pixel batches.
        cb=np.repeat(np.arange(256,dtype=np.uint64),256)
        cs=np.tile(np.arange(256,dtype=np.uint64),256)
        n=len(cb)
        back=np.empty((n,4),np.uint8);front=np.empty_like(back)
        back[:,:3]=cb[:,None];back[:,3]=255
        front[:,:3]=cs[:,None]
        denominator=255*255*255
        for mode in ("multiply","screen","add"):
            if mode=="multiply":blend=cb*cs
            elif mode=="screen":blend=255*(cb+cs)-cb*cs
            else:blend=255*np.minimum(255,cb+cs)
            for sa in range(256):
                front[:,3]=sa
                actual=np.frombuffer(comp._blend_numpy(front.tobytes(),back.tobytes(),mode,np),
                                     dtype=np.uint8).reshape(-1,4)
                # Independent unsimplified general equation in uint64; no
                # reliance on the optimized opaque-backdrop derivation.
                expected=(((255-sa)*255*255*cb+sa*255*blend+denominator//2)//denominator)
                if not (np.all(actual[:,:3]==expected[:,None]) and np.all(actual[:,3]==255)):
                    self.fail(f"opaque blend differs: {mode}, source alpha {sa}")

    def test_sparse_dense_zero_source_and_mixed_alpha_fallback(self):
        rng=np.random.default_rng(12921)
        for mode in ("multiply","screen","add"):
            dst=rng.integers(0,256,(4096,4),dtype=np.uint8)
            dst[:,3]=255
            src=rng.integers(0,256,(4096,4),dtype=np.uint8)
            for count in (0,17,2047,2048,4096):
                src[:,3]=0
                src[:count,3]=rng.integers(1,256,count,dtype=np.uint8)
                ff,bb=src.tobytes(),dst.tobytes()
                with patch.object(comp,"_opaque_rgb",wraps=comp._opaque_rgb) as fast:
                    got=comp._blend_numpy(ff,bb,mode,np)
                self.assertEqual(got,comp._blend_python(ff,bb,mode))
                if count:
                    self.assertEqual(fast.call_count,1)
                    self.assertEqual(len(fast.call_args.args[0]),count if count<2048 else 4096)
                else:
                    self.assertEqual(got,bb)
                    self.assertFalse(fast.called)
                self.assertEqual(src.tobytes(),ff)
                self.assertEqual(dst.tobytes(),bb)
            dst[2048,3]=254
            ff,bb=src.tobytes(),dst.tobytes()
            with patch.object(comp,"_opaque_rgb",side_effect=AssertionError("mixed backdrop fast path")):
                self.assertEqual(comp._blend_numpy(ff,bb,mode,np),comp._blend_python(ff,bb,mode))


if __name__=="__main__":
    unittest.main()
