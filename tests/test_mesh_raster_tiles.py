"""Bounded mesh work tiles must preserve the exact native raster arithmetic."""
import math
import os
import unittest
from unittest.mock import patch

from PIL import Image
from anime_engine.core import IDENTITY
from anime_engine.rig import Mesh, MESH_TILE_CELLS, _raster_tiles

try:
    import numpy as np
except ImportError:
    np = None


class RasterTileGeometryTests(unittest.TestCase):
    def test_partition_covers_rect_without_overlapping(self):
        # A native-sized triangle bound must split; origin is not zero.
        bounds = (27, 19, 1057, 1909)
        tiles = list(_raster_tiles(*bounds, True))
        self.assertGreater(len(tiles), 1)
        self.assertEqual(list(_raster_tiles(*bounds, False)), [bounds])
        self.assertEqual(tiles[0][:2], bounds[:2])
        self.assertEqual(tiles[-1][2:], bounds[2:])
        for left,top,right,bottom in tiles:
            self.assertGreater((right-left)*(bottom-top),0)
            self.assertLessEqual((right-left)*(bottom-top), MESH_TILE_CELLS)
        self.assertEqual(sum((r-l)*(b-t) for l,t,r,b in tiles),
                         (bounds[2]-bounds[0])*(bounds[3]-bounds[1]))
        for a,b in zip(tiles, tiles[1:]):
            self.assertEqual(a[3],b[1])
            self.assertEqual((a[0],a[2]),(b[0],b[2]))

    def test_invalid_opt_in_rejected(self):
        image = Image.new('RGBA',(32,32))
        spec={'vertices':[[0,0],[32,0],[32,32]],'triangles':[[0,1,2]]}
        with patch.dict(os.environ,{'ANIMEI_MESH_RASTER_TILES':'maybe'}):
            with self.assertRaisesRegex(ValueError,'ANIMEI_MESH_RASTER_TILES must be 0 or 1'):
                Mesh(spec,image,{},1)
        with patch.dict(os.environ):
            os.environ.pop('ANIMEI_MESH_RASTER_TILES',None)
            self.assertFalse(Mesh(spec,image,{},1)._raster_tiled)


@unittest.skipIf(np is None,'optional NumPy required for mesh rasterization')
class RasterTileParityTests(unittest.TestCase):
    def setup_pair(self, *, window='0', transparent=False):
        # Windowed, off-origin artwork, nonzero hidden RGB, overlapping
        # triangles that share/overlap coverage in screen space.
        pixels=np.random.default_rng(4444).integers(0,256,(360,480,4),dtype=np.uint8)
        pixels[::3,::2,3]=0
        pixels[1::3,1::2,3]=255
        if transparent:
            pixels[:,:,3]=0
        image=Image.fromarray(pixels,'RGBA')
        spec={'vertices':[[120.375,83],[390,83.25],[389.75,304],[120,303.75],
                          [160,105],[350,105],[351,270]],
              'triangles':[[0,1,2],[0,2,3],[4,5,6]],
              'morphs':{'bend':[[0,0],[2,-1],[1,4],[-2,1],[1,1],[2,0],[-1,2]]},
              'morph_keys':{'bend':[{'t':0,'value':0},{'t':1,'value':1}]}}
        meshes=[]
        for tiled in ('0','1'):
            with patch.dict(os.environ,{'ANIMEI_MESH_RASTER_TILES':tiled,
                                        'ANIMEI_MESH_TEXTURE_WINDOW':window}):
                meshes.append(Mesh(spec,image,{'mesh':{}},1))
        return meshes

    def assert_same(self, ordinary, tiled, dest, size, opacity):
        a=ordinary.rasterize(dest,size,opacity)
        b=tiled.rasterize(dest,size,opacity)
        self.assertEqual(a is None,b is None)
        if a is not None:
            self.assertEqual(a[1],b[1])
            self.assertEqual(a[0].size,b[0].size)
            self.assertEqual(a[0].tobytes(),b[0].tobytes())

    def test_large_fractional_clipped_morph_window_and_opacity(self):
        for window in ('0','1'):
            ordinary,tiled=self.setup_pair(window=window)
            for angle,t,opacity in ((0,.1,.37),(.09,.65,1),(-.12,1,.79)):
                c,s=math.cos(angle)*4,math.sin(angle)*4
                pose={'mesh':(c,s,-s,c,-520.25,-310.75)}
                dest=ordinary.deform(t,'mesh',pose,{'mesh':IDENTITY},IDENTITY)
                # Significantly larger than the scratch-cell cap, clipped at
                # native boundaries and requiring multiple tile rows.
                self.assertGreater((max(x for x,y in dest)-min(x for x,y in dest))*
                                   (max(y for x,y in dest)-min(y for x,y in dest)),
                                   MESH_TILE_CELLS)
                self.assert_same(ordinary,tiled,dest,(1080,1920),opacity)

    def test_transparent_source_overlap_and_hidden_rgb(self):
        ordinary,tiled=self.setup_pair(transparent=True)
        pose={'mesh':(3,0,0,3,-110.25,-130.5)}
        dest=ordinary.deform(0,'mesh',pose,{'mesh':IDENTITY},IDENTITY)
        self.assert_same(ordinary,tiled,dest,(1080,1920),.42)
        self.assertIsNone(tiled.rasterize([(x+2000,y+3000) for x,y in dest],(1080,1920)))
        # No change to pose validation even when the image is transparent.
        with self.assertRaisesRegex(ValueError,'foldover'):
            tiled.rasterize([(-x,y) for x,y in dest],(1080,1920))

    def test_window_fallback_with_tile_partition(self):
        ordinary,tiled=self.setup_pair(window='1')
        # Deliberately prepare a too-small private backing texture to exercise
        # the existing defensive extent fallback (not a normal public input).
        for mesh in (ordinary,tiled):
            mesh._texture_window=(190,150,240,170)
        dest=[(x*4-500.5,y*4-320.125) for x,y in ordinary.vertices]
        self.assert_same(ordinary,tiled,dest,(1080,1920),.8)
        self.assertEqual(tiled._texture_origin,(0,0))
        self.assertEqual(tiled._texture.shape[:2],(360,480))


if __name__=='__main__':
    unittest.main()
