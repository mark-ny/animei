"""Exact narrow-integer opaque-backdrop blocks, all channel extremes."""
import unittest
from unittest.mock import patch
from PIL import Image
from anime_engine import compositing as comp
try:
    import numpy as np
except ImportError:
    np=None

@unittest.skipIf(np is None,"optional NumPy unavailable")
class NarrowBlendTests(unittest.TestCase):
    def test_exhaustive_opaque_source_and_unchanged_add_alpha(self):
        # Existing full old-equation exhaustive opaque blend test validates
        # all 256^3 combinations. Here isolate fast paths and explicitly
        # exercise max values and every pair at opaque source alpha.
        # The existing add mode is retained unchanged.
        b=np.repeat(np.arange(256,dtype=np.int64),256)
        s=np.tile(np.arange(256,dtype=np.int64),256)
        dst=np.empty((len(b),4),np.uint8);src=np.empty_like(dst)
        dst[:,:3]=b[:,None];dst[:,3]=255
        src[:,:3]=s[:,None];src[:,3]=255
        for mode,wanted in (
            ("multiply",(b*s+127)//255),
            ("screen",b+(s*(255-b)+127)//255),
            ("add",np.minimum(255,b+s)),
        ):
            actual=comp._opaque_rgb(src,dst,mode,np)
            np.testing.assert_array_equal(actual,np.broadcast_to(wanted[:,None],actual.shape))
        for alpha in (0,1,127,128,254,255):
            src[:,3]=alpha
            expected=b+(alpha*np.minimum(s,255-b)+127)//255
            np.testing.assert_array_equal(comp._opaque_rgb(src,dst,"add",np),np.broadcast_to(expected[:,None],(len(b),3)))

    def test_opaque_probe_is_not_the_complete_check(self):
        rng=np.random.default_rng(24)
        src=rng.integers(0,256,(65536,4),dtype=np.uint8)
        dst=rng.integers(0,256,src.shape,dtype=np.uint8)
        src[:,3]=dst[:,3]=255
        # The cheap probes alone would call this opaque. A nonopaque
        # interior pixel still requires the original general equation.
        src[1137,3]=93
        for mode in ("multiply","screen","add"):
            self.assertEqual(comp._blend_numpy(src.tobytes(),dst.tobytes(),mode,np),
                             comp._blend_python(src.tobytes(),dst.tobytes(),mode))

    def test_dense_sparse_and_mixed_alpha_no_mutation_and_pixel_cap(self):
        rng=np.random.default_rng(247)
        # Odd native patch width, multiple vector blocks, offset canvas.
        size=(719,203)
        dst=rng.integers(0,256,(208,725,4),dtype=np.uint8)
        src=rng.integers(0,256,(203,719,4),dtype=np.uint8)
        for alpha in ("mixed","opaque","sparse","fully-transparent"):
            if alpha=="opaque":src[:,:,3]=255
            elif alpha=="mixed":src[:,:,3]=rng.integers(0,256,src.shape[:2],dtype=np.uint8)
            elif alpha=="sparse":
                src[:,:,3]=0;src[:,::11,3]=255
            else:src[:,:,3]=0
            for backdrop in (255,254):
                dst[:,:,3]=255;dst[4,3,3]=backdrop
                for mode in ("multiply","screen","add"):
                    source=Image.fromarray(src,"RGBA")
                    expected=Image.fromarray(dst,"RGBA");actual=expected.copy()
                    before=source.tobytes()
                    comp.blend_patch(expected,(source,(3,4)),mode,backend="python")
                    with patch.object(comp,"_blend_numpy",wraps=comp._blend_numpy) as vector:
                        comp.blend_patch(actual,(source,(3,4)),mode,backend="numpy")
                        self.assertTrue(all(len(c.args[0])//4<=comp.VECTOR_BLOCK_PIXELS for c in vector.call_args_list))
                    self.assertEqual(actual.tobytes(),expected.tobytes())
                    self.assertEqual(source.tobytes(),before)
