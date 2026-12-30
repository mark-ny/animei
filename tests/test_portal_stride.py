"""Registered boot pose banks and genuinely independent intermediate turn drawing."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from examples import portal_stride_demo as demo

class PortalStrideTests(unittest.TestCase):
    def setUp(self):
        self.old=demo.I;self.old_base=demo.base.I;self.old_ink=demo.base.ink.I
        ink=NativeInk(1080,1920,2,(0,0),supersample=1)
        demo.I=demo.base.I=demo.base.ink.I=ink;self.addCleanup(self.restore)
    def restore(self):demo.I=self.old;demo.base.I=self.old_base;demo.base.ink.I=self.old_ink
    def test_turn_independent_head_and_torso(self):
        for fn,oldfn,pivot in [(demo.turn_head,demo.base.head,(350,660)),(demo.turn_torso,demo.base.torso,(330,1080))]:
            a=fn().getchannel('A')
            self.assertEqual(a.getpixel(pivot),255)
            for pose in (False,True):
                b=oldfn(pose).getchannel('A')
                self.assertGreater(sum(ImageChops.difference(a,b).histogram()[1:]),1000)
        a=demo.turn_head().getchannel('A')
        for cel in (demo.turn_eyes('look-right'),demo.turn_brows(),demo.turn_mouth()):
            self.assertIsNone(ImageChops.subtract(cel.getchannel('A'),a).getbbox())
    def test_boot_ankle_and_contact(self):
        for side in ('left','right'):
            ankle=tuple(round(x) for x in demo.I.point(demo.PIVOTS[side+'-foot']))
            flat=demo.articulated_boot(side,'flat').getchannel('A')
            for state,anchor in [('flat',demo.base.SOLES[side]),('heel',demo.HEEL[side]),('toe',demo.TOE[side]),('swing',None)]:
                a=demo.articulated_boot(side,state).getchannel('A')
                self.assertGreaterEqual(a.getpixel(ankle),128)
                if anchor:self.assertGreaterEqual(a.getpixel(tuple(anchor)),128)
                if state!='flat':self.assertGreater(sum(ImageChops.difference(a,flat).histogram()[1:]),100)
            self.assertEqual(demo.articulated_boot(side,'heel').getpixel(tuple(demo.TOE[side]))[3],0)
            self.assertEqual(demo.articulated_boot(side,'toe').getpixel(tuple(demo.HEEL[side]))[3],0)
    def test_refined_cloth_keeps_joint_coverage(self):
        for side in ('left','right'):
            a=demo.refined_trouser(side).getchannel('A')
            for joint in ('thigh','shin','foot'):
                p=tuple(round(x) for x in demo.I.point(demo.PIVOTS[side+'-'+joint]))
                self.assertEqual(a.getpixel(p),255)
            self.assertGreater(sum(ImageChops.difference(a,demo.base.trousers(side).getchannel('A')).histogram()[1:]),100)

if __name__=='__main__':unittest.main()
