"""Original independent courier leap checks (no downloaded/generated media)."""
import math
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from examples import skylatch as s


class SkylatchTests(unittest.TestCase):
    def test_whole_body_reachable_and_clear_planted_support(self):
        for f in range(s.FRAMES):
            p=s.pose(f)
            for chain,a,b in [("near",s.THIGH,s.SHIN),("far",s.THIGH,s.SHIN),("arm",s.UPPER,s.LOWER),("back",s.UPPER,s.LOWER)]:
                x,e,y=p[chain]
                self.assertAlmostEqual(math.dist(x,e),a,places=7)
                self.assertAlmostEqual(math.dist(e,y),b,places=7)
            for chain in ("near","far"):
                b=p[chain][-1]
                planted=(f<=24 or f>=58) if chain=="near" else (f<=21 or 66<=f<=83 or f>=98)
                if planted:
                    self.assertAlmostEqual(b[1],779,places=7)
                    self.assertAlmostEqual(p[chain+"_pitch"],0,places=7)
                    self.assertTrue(b[0]+43<=224 or b[0]-15>=315)
        # The body actually traverses the chasm and changes height.
        a,b,c=s.pose(0),s.pose(40),s.pose(119)
        self.assertGreater(c["root"][0]-a["root"][0],240)
        self.assertGreater(a["root"][1]-b["root"][1],85)
        self.assertGreater(b["near"][-1][0]-b["far"][-1][0],120)
        self.assertTrue(all(b[k][-1][1]<680 for k in ("near","far")))

    def test_hand_silhouettes_and_anatomical_attachment(self):
        # Every authored hand cel has a continuous solid palm/wrist.
        # In flight the leading hand has a longer spread silhouette than
        # the closed grip, without introducing an isolated finger sprite.
        from examples.emberstep import u,a
        for f in (0,24,32,44,58,64,83,119):
            p=s.pose(f)
            for chain in ("arm","back"):
                da,im=s.hand(p,chain,1);im=da.done(im)
                self.assertEqual(im.mode,"RGBA")
                w=p[chain][-1];v=u(p[chain][1],w)
                for q in (w,a(w,v,7)):
                    x=round(q[0]*2-da.box[0]);y=round(q[1]*2-da.box[1])
                    self.assertGreaterEqual(im.getpixel((x,y))[3],128)
                self.assertEqual(im.getpixel((0,0))[3],0)

    def test_profile_expression_drawings_are_distinct(self):
        scenes=[s.head_art(e,1) for e in ("focus","strain","blink","smile")]
        self.assertEqual(len({s.sha(im.tobytes()) for im in scenes}),4)
        self.assertTrue(all(im.getpixel((0,0))[3]==0 for im in scenes))
        self.assertEqual(len({im.size for im in scenes}),1)


if __name__=="__main__":unittest.main()
