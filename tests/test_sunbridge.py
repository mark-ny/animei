"""Locally authored arrival-and-greeting study: no downloads or models."""
import math
import unittest
from PIL import ImageDraw
from examples import sunbridge as s
from examples import skylatch as art


class SunbridgeTests(unittest.TestCase):
    def test_two_grounded_steps_with_continuous_support(self):
        support={k:0 for k in s.FEET}
        for f in range(s.FRAMES):
            p=s.pose(f);planted=0
            for name,(lo,hi,start,end,*_) in s.FEET.items():
                hip,knee,ankle=p[name]
                self.assertAlmostEqual(math.dist(hip,knee),art.THIGH,places=7)
                self.assertAlmostEqual(math.dist(knee,ankle),art.SHIN,places=7)
                if p['f']<=lo or p['f']>=hi:
                    self.assertEqual(ankle,start if p['f']<=lo else end)
                    self.assertAlmostEqual(p[name+'_pitch'],0,places=7)
                    planted+=1;support[name]+=1
            self.assertGreaterEqual(planted,1)
        self.assertGreater(s.pose(44)['root'][0]-s.pose(0)['root'][0],100)
        self.assertLess(s.pose(16)['near'][-1][1],750)
        self.assertLess(s.pose(34)['far'][-1][1],745)
        self.assertEqual(s.pose(107)['near'][-1],s.FEET['near'][3])
        self.assertEqual(s.pose(107)['far'][-1],s.FEET['far'][3])
        finale=s.pose(107)
        self.assertGreater(math.dist(finale['near'][-1],finale['far'][-1]),60)
        for chain in ('near','far'):
            self.assertGreater(math.dist(finale[chain][0],finale[chain][-1]),.98*(art.THIGH+art.SHIN))

    def test_upright_raise_wave_settle_and_fixed_limb_lengths(self):
        for f in range(s.FRAMES):
            p=s.pose(f)
            for chain in ('arm','back'):
                sh,e,w=p[chain]
                self.assertAlmostEqual(math.dist(sh,e),art.UPPER,places=7)
                self.assertAlmostEqual(math.dist(e,w),art.LOWER,places=7)
            self.assertLess(abs(p['angle']),5)
        initial=s.pose(44);raised=s.pose(62);finish=s.pose(107)
        self.assertLess(raised['arm'][-1][1],raised['arm'][0][1]-30)
        self.assertGreater(initial['arm'][-1][1]-raised['arm'][-1][1],140)
        self.assertGreater(finish['arm'][-1][1]-raised['arm'][-1][1],140)
        self.assertNotEqual(s.pose(70)['arm'][-1],s.pose(76)['arm'][-1])

    def test_palm_cel_remains_connected_to_real_wrist(self):
        keys=(0,44,56,62,70,76,82,86,98,107)
        drawings=set()
        for f in keys:
            p=s.pose(f);w=p['arm'][-1];da,im=s.palm(p,'arm',1);im=da.done(im)
            mask=im.getchannel('A').point(lambda x:255 if x>=128 else 0)
            xy=(round(w[0]*2-da.box[0]),round(w[1]*2-da.box[1]))
            self.assertEqual(mask.getpixel(xy),255)
            ImageDraw.floodfill(mask,xy,1,thresh=0)
            self.assertLessEqual(mask.histogram()[255],2)
            self.assertEqual(im.getpixel((0,0))[3],0)
            drawings.add(art.sha(im.tobytes()))
        self.assertGreaterEqual(len(drawings),8)

if __name__=='__main__':unittest.main()
