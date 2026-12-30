"""Original editable face visibility, clean nose and isolated paint registration."""
import unittest
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from examples import layered_face_portrait as demo

class LayeredFacePortraitTests(unittest.TestCase):
    def setUp(self):
        self.old=demo.I;self.old_previous=demo.previous.I;self.old_base=demo.previous.base.I;self.old_ink=demo.previous.base.ink.I
        new=NativeInk(1080,1920,2,(0,0),supersample=1)
        demo.I=demo.previous.I=demo.previous.base.I=demo.previous.base.ink.I=new
        self.addCleanup(self.restore)
    def restore(self):demo.I=self.old;demo.previous.I=self.old_previous;demo.previous.base.I=self.old_base;demo.previous.base.ink.I=self.old_ink
    def test_visible_regions_and_registered_pose_layers(self):
        for pose in ('attentive','front'):
            base=demo.base_face(pose);a=base.getchannel('A');self.assertEqual(a.getpixel((540,1010)),255)
            hair,skin,ear,bang,back=demo.visible_masks(pose)
            self.assertIsNone(ImageChops.multiply(skin,bang).getbbox())
            self.assertIsNone(ImageChops.multiply(ear,skin).getbbox())
            # Separate masks fully partition the opaque binding region.
            u=ImageChops.lighter(ImageChops.lighter(hair,skin),ear)
            self.assertIsNone(ImageChops.difference(a,u).getbbox())
            for fn in (demo.face_shadow,demo.face_highlight,demo.line_art):
                art=fn(pose);self.assertIsNotNone(art.getbbox(alpha_only=True))
                self.assertEqual(art.size,base.size)
    def test_nose_shadow_localized_no_blurred_halo(self):
        # Both shading and line are sparse in nose-only region; no broad
        # blurred triangle like the previous portrait.
        box=(500,630,580,750)
        a=demo.face_shadow('front').getchannel('A').crop(box)
        line=demo.line_art('front').getchannel('A').crop(box)
        self.assertGreater(sum(a.histogram()[1:]),50)
        self.assertLess(sum(a.histogram()[1:]),a.width*a.height*.35)
        self.assertGreater(sum(line.histogram()[1:]),30)
        self.assertLess(sum(line.histogram()[1:]),line.width*line.height*.12)
        self.assertEqual(a.getpixel((0,0)),0)
        self.assertEqual(a.getpixel((a.width-1,a.height-1)),0)
    def test_opaque_base_unchanged_when_paint_changes(self):
        for pose in ('attentive','front'):
            base=demo.base_face(pose);shadow=demo.face_shadow(pose)
            hi=demo.face_highlight(pose);ink=demo.line_art(pose)
            a=base.getchannel('A');dark=base.copy();dark.alpha_composite(shadow);dark.alpha_composite(ink)
            lit=base.copy();lit.alpha_composite(shadow);lit.alpha_composite(hi);lit.alpha_composite(ink)
            # Matte clipping in Scene handles edge AA; at bind geometry
            # interior remains opaque. Actual artist paint changes RGB.
            self.assertEqual(a.getpixel((540,1010)),255)
            self.assertGreater(sum(ImageChops.difference(dark.convert('RGB'),lit.convert('RGB')).convert('L').histogram()[1:]),5000)
if __name__=='__main__':unittest.main()
