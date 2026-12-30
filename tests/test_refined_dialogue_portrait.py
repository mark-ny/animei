"""Artist craft and actual registered gaze/anatomy checks for original refinement."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from examples import refined_dialogue_portrait as demo

class RefinedDialoguePortraitTests(unittest.TestCase):
    def setUp(self):
        self.old=demo.I;self.old_base=demo.base.I;self.old_ink=demo.base.ink.I
        ink=NativeInk(1080,1920,2,(0,0),supersample=1)
        demo.I=demo.base.I=demo.base.ink.I=ink;self.addCleanup(self.restore)
    def restore(self):demo.I=self.old;demo.base.I=self.old_base;demo.base.ink.I=self.old_ink
    def test_independent_mature_pose_and_registered_crop(self):
        for pose in ('attentive','front'):
            head=demo.mature_head(pose).getchannel('A');old=demo.base.head(pose).getchannel('A')
            self.assertGreater(sum(ImageChops.difference(head,old).histogram()[1:]),10000)
            self.assertEqual(head.getpixel((540,1010)),255)
            for name,im in [('eyes',demo.mature_eyes(pose,'look-down')),('eyes',demo.mature_eyes(pose,'neutral')),
              ('brows',demo.mature_brows(pose,'concerned')),('mouth',demo.mature_mouth(pose,'pressed')),('mouth',demo.mature_mouth(pose,'D'))]:
                xmin,ymin,xmax,ymax=im.getbbox(alpha_only=True);x0,y0,x1,y1=demo.CROPS[name]
                self.assertTrue(x0<=xmin<=xmax<=x1 and y0<=ymin<=ymax<=y1)
                self.assertIsNone(ImageChops.subtract(im.getchannel('A'),head).getbbox())
    def test_actual_downward_iris_shift(self):
        def center(im):
            pix=im.load();ys=[]
            for y in range(525,690):
                for x in range(330,790):
                    r,g,b,a=pix[x,y]
                    if a>128 and 30<=r<=145 and g>r*1.2 and b>r*1.15 and g>=70:ys.append(y)
            return sum(ys)/len(ys)
        for pose in ('attentive','front'):
            neutral=center(demo.mature_eyes(pose,'neutral'));down=center(demo.mature_eyes(pose,'look-down'))
            self.assertGreater(down-neutral,2.5)
    def test_hand_contact_and_sleeve_alpha(self):
        for fn,pt in [(lambda:demo.anatomical_hand('point'),(842,1564)),(lambda:demo.anatomical_hand('point'),(825,1470)),
                     (demo.left_grip_hand,(365,1450)),(demo.refined_map,(530,1360)),(demo.refined_map,(365,1450))]:
            self.assertGreaterEqual(fn().getpixel(pt)[3],128)
        for kind in ('rest','half','point','open'):
            a=demo.anatomical_hand(kind).getchannel('A');old=demo.base.right_hand(kind).getchannel('A')
            self.assertGreater(sum(ImageChops.difference(a,old).histogram()[1:]),300)
            self.assertGreaterEqual(a.getpixel((825,1470)),128)
        self.assertIsNone(ImageChops.difference(demo.refined_right_sleeve().getchannel('A'),demo.base.right_sleeve().getchannel('A')).getbbox())

if __name__=='__main__':unittest.main()
