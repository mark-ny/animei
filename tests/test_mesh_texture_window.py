import math
import os
import unittest
from unittest.mock import patch

from PIL import Image

from anime_engine.core import IDENTITY
from anime_engine.rig import Mesh

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, "optional NumPy required for mesh rendering")
class MeshTextureWindowTests(unittest.TestCase):
    def rgba(self, size, transparent=False):
        w,h=size
        data=np.random.default_rng(314159).integers(0,256,(h,w,4),dtype=np.uint8)
        data[::3,::2,3]=0  # hidden nonzero RGB and exact zero alpha
        data[1::3,1::2,3]=255
        if transparent:
            data[:,:,3]=0
        return Image.fromarray(data,"RGBA")

    def mesh(self, image, points, morph=False, mode="1"):
        spec={"vertices":points,"triangles":[[0,1,2],[0,2,3]]}
        if morph:
            spec["morphs"]={"lean":[[0,0],[2,-1],[3,1],[-1,0]]}
            spec["morph_keys"]={"lean":[{"t":0,"value":0},{"t":1,"value":1}]}
        with patch.dict(os.environ,{"ANIMEI_MESH_TEXTURE_WINDOW":mode}):
            return Mesh(spec,image,{"mesh":{}},1)

    def test_explicit_opt_in_preserves_full_default(self):
        image=self.rgba((128,128))
        points=[[32,32],[48,32],[48,48],[32,48]]
        legacy=self.mesh(image,points,mode="0")
        low_memory=self.mesh(image,points,mode="1")
        self.assert_same(low_memory,legacy,[(x-.1,y+.25) for x,y in points])
        self.assertEqual(legacy._texture_origin,(0,0))
        self.assertEqual(legacy._texture.nbytes,128*128*4*4)
        self.assertLess(low_memory._texture.nbytes,legacy._texture.nbytes)
        with self.assertRaisesRegex(ValueError,"must be 0 or 1"):
            self.mesh(image,points,mode="yes")

    def assert_same(self, window, full, dest, size=(100,100), opacity=1):
        a=window.rasterize(dest,size,opacity)
        b=full.rasterize(dest,size,opacity)
        self.assertEqual(a is None,b is None)
        if a is not None:
            self.assertEqual(a[1],b[1])
            self.assertEqual(a[0].size,b[0].size)
            self.assertEqual(a[0].tobytes(),b[0].tobytes())

    def test_fractional_morphs_clipping_and_transparent_hidden_rgb(self):
        for transparent in (False,True):
            image=self.rgba((512,256),transparent)
            points=[[150.125,81.25],[181.875,81.125],[182.75,121.625],[149.5,122.875]]
            window=self.mesh(image,points,morph=True)
            full=self.mesh(image,points,morph=True)
            full._prepare_texture(np,full=True)
            for time in (0,.125,.5,1):
                for angle,tx,ty in ((0,-155,-75),(.3,-95,-135),(-.5,-160,15)):
                    c,s=math.cos(angle),math.sin(angle)
                    pose={"mesh":(c,s,-s,c,tx,ty)}
                    dest=window.deform(time,"mesh",pose,{"mesh":IDENTITY},IDENTITY)
                    for opacity in (.13,.5,1):
                        self.assert_same(window,full,dest,opacity=opacity)
            self.assertLess(window._texture.nbytes, full._texture.nbytes//20)
            self.assertGreater(window._texture_origin[0],0)
            self.assertGreater(window._texture_origin[1],0)

    def test_extreme_image_edges_and_full_window(self):
        # 8192 is the maximum legal source vertex. Near-edge bilinear samples
        # must clamp to the original image, not the cropped texture boundary.
        image=self.rgba((8192,8))
        for points in ([[8184.01,0],[8192,0],[8192,8],[8184.01,8]],
                       [[0,0],[8.75,.125],[8.5,8],[0,8]]):
            window=self.mesh(image,points)
            full=self.mesh(image,points)
            full._prepare_texture(np,full=True)
            x=min(p[0] for p in points)
            dest=[((px-x)*4+.25,py*4-.5) for px,py in points]
            self.assert_same(window,full,dest,(40,32),opacity=.75)
            self.assertLess(window._texture.nbytes,full._texture.nbytes//100)
        small=self.rgba((32,32))
        points=[[0,0],[32,0],[32,32],[0,32]]
        window=self.mesh(small,points);full=self.mesh(small,points)
        full._prepare_texture(np,full=True)
        self.assert_same(window,full,[(x-.25,y+.125) for x,y in points],(32,32))
        self.assertEqual(window._texture_origin,(0,0))
        self.assertEqual(window._texture.nbytes,full._texture.nbytes)

    def test_unexpected_sampling_extent_falls_back_to_full_texture(self):
        image=self.rgba((64,64))
        points=[[16,16],[48,16],[48,48],[16,48]]
        window=self.mesh(image,points);full=self.mesh(image,points)
        full._prepare_texture(np,full=True)
        # Force an unexpectedly small backing to exercise the guard, without
        # changing legal registered source vertices or the sampled destination.
        window._texture_window=(25,25,30,30)
        dest=[(x-.25,y+.75) for x,y in points]
        self.assert_same(window,full,dest,(64,64))
        self.assertEqual(window._texture_origin,(0,0))
        self.assertEqual(window._texture.nbytes,full._texture.nbytes)


if __name__=="__main__":
    unittest.main()
