"""Verify original pose recipes, shared grip and native registered head variants."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
import examples.three_quarter_explorer_demo as demo

class ThreeQuarterExplorerTests(unittest.TestCase):
    def setUp(self):
        self.original=demo.I;demo.I=NativeInk(1080,1920,2,(0,0),supersample=1)
        self.addCleanup(self.restore)
    def restore(self):demo.I=self.original
    def test_independent_head_silhouettes(self):
        down=demo.head_base(False);up=demo.head_base(True)
        self.assertEqual(down.size,(1080,1920));self.assertEqual(up.size,down.size)
        diff=ImageChops.difference(down.getchannel('A'),up.getchannel('A'))
        self.assertGreater(sum(diff.histogram()[1:]),10000)
        # Common neck/hair region firmly overlaps the stationary attachment.
        x,y=map(round,demo.I.point(demo.HEAD))
        self.assertEqual(down.getpixel((x,y))[3],255)
        self.assertEqual(up.getpixel((x,y))[3],255)
    def test_actual_contact_and_registered_art(self):
        hand=demo.hand();lantern=demo.lantern();p=tuple(map(round,demo.I.point(demo.PIN)))
        self.assertEqual(hand.getpixel(p)[3],255);self.assertEqual(lantern.getpixel(p)[3],255)
        x,y=map(round,demo.I.point(demo.WRIST));self.assertGreaterEqual(hand.getpixel((x,y))[3],128)
        self.assertGreaterEqual(demo.sleeve().getpixel((x,y))[3],128)
    def test_face_pose_specific_cels(self):
        down=demo.eyes('look-right',False);up=demo.eyes('surprise',True)
        self.assertNotEqual(down.getbbox(alpha_only=True),up.getbbox(alpha_only=True))
        self.assertEqual(down.size,up.size)
        for pose in (False,True):
            alpha=demo.head_base(pose).getchannel('A')
            for cel in (demo.eyes('look-right',pose),demo.brows('curious',pose),demo.mouth('wonder',pose)):
                self.assertIsNotNone(cel.getbbox(alpha_only=True))
                self.assertIsNone(ImageChops.subtract(cel.getchannel('A'),alpha).getbbox())

if __name__=='__main__':unittest.main()
