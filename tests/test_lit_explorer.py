"""Verify original intermediate ink, adjusted grip and directional lighting."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from examples import lit_explorer_demo as demo

class LitExplorerTests(unittest.TestCase):
    def setUp(self):
        self.old_base,self.old=demo.base.I,demo.I
        ink=NativeInk(1080,1920,2,(0,0),supersample=1)
        demo.base.I=ink;demo.I=ink
        self.addCleanup(self.restore)
    def restore(self):demo.base.I=self.old_base;demo.I=self.old
    def test_independent_intermediate_pose_registration(self):
        mid=demo.intermediate_head();a=mid.getchannel('A')
        for pose in (False,True):
            b=demo.base.head_base(pose).getchannel('A')
            self.assertGreater(sum(ImageChops.difference(a,b).histogram()[1:]),1000)
        self.assertEqual(a.getpixel((470,1030)),255)
        for cel in (demo.intermediate_eyes('look-right'),demo.intermediate_brows('curious'),demo.intermediate_mouth('wonder')):
            self.assertIsNone(ImageChops.subtract(cel.getchannel('A'),a).getbbox())
    def test_adjusted_hand_and_sleeve_registration(self):
        hand=demo.adjusted_hand();sleeve=demo.adjusted_sleeve();old=demo.base.hand()
        self.assertGreater(sum(ImageChops.difference(hand.getchannel('A'),old.getchannel('A')).histogram()[1:]),100)
        self.assertEqual(hand.getpixel((815,1035))[3],255)
        self.assertEqual(hand.getpixel((770,1115))[3],255)
        self.assertEqual(sleeve.getpixel((770,1115))[3],255)
    def test_light_sources_have_directional_falloff(self):
        for pose in ('down','mid','up'):
            im=demo.face_light(pose);a=im.getchannel('A')
            self.assertGreater(a.getpixel((635,790)),30)
            self.assertLess(a.getpixel((300,400)),10)
        self.assertGreater(demo.hand_light().getpixel((815,1035))[3],30)
        self.assertGreater(demo.cloth_light().getpixel((620,1190))[3],30)
        self.assertGreater(demo.door_reveal().getpixel((846,696))[3],100)

if __name__=='__main__':unittest.main()
