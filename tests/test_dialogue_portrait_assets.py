"""Native original dialogue pose, crop registration and physical prop contact."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from examples import dialogue_portrait_assets as demo

class DialoguePortraitTests(unittest.TestCase):
    def setUp(self):
        self.old=demo.I;self.old_base=demo.ink.I
        demo.I=demo.ink.I=NativeInk(1080,1920,2,(0,0),supersample=1)
        self.addCleanup(self.restore)
    def restore(self):demo.I=self.old;demo.ink.I=self.old_base
    def test_independently_registered_heads_and_face_banks(self):
        a=demo.head('attentive').getchannel('A');b=demo.head('front').getchannel('A')
        self.assertGreater(sum(ImageChops.difference(a,b).histogram()[1:]),10000)
        self.assertEqual(a.getpixel((540,1010)),255);self.assertEqual(b.getpixel((540,1010)),255)
        for pose,head in [('attentive',a),('front',b)]:
            variants=[('eyes',demo.eyes(pose,n)) for n in ('neutral','look-right','look-left','half','closed','wonder')]
            variants += [('brows',demo.brows(pose,n)) for n in ('neutral','raised','concerned')]
            variants += [('mouth',demo.mouth(pose,n)) for n in 'ABCDEFGHX']
            for name,im in variants:
                alpha=im.getchannel('A');xmin,ymin,xmax,ymax=alpha.getbbox()
                x0,y0,x1,y1=demo.CROPS[name]
                self.assertTrue(x0<=xmin and y0<=ymin and xmax<=x1 and ymax<=y1,(pose,name,alpha.getbbox()))
                self.assertIsNone(ImageChops.subtract(alpha,head).getbbox(),(pose,name))
    def test_all_phoneme_shapes_distinct_and_same_crop(self):
        for pose in ('attentive','front'):
            seen=set()
            for kind in 'ABCDEFGHX':
                im=demo.mouth(pose,kind).crop(demo.CROPS['mouth'])
                self.assertEqual(im.size,(300,140))
                key=im.tobytes();self.assertNotIn(key,seen);seen.add(key)
    def test_solid_fingertip_and_map_registration(self):
        for fn,pt in [(demo.map_art,(530,1360)),(demo.map_art,(365,1450)),(demo.left_hand,(365,1450)),
          (lambda:demo.right_hand('point'),(842,1564)),(demo.right_sleeve,(825,1470)),(lambda:demo.right_hand('point'),(825,1470))]:
            self.assertEqual(fn().getpixel(pt)[3],255)
        for kind in ('rest','half','point','open'):self.assertGreaterEqual(demo.right_hand(kind).getpixel((825,1470))[3],128)

if __name__=='__main__':unittest.main()
