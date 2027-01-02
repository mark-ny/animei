"""Pure authored Threshold geometry and original source registrations."""
from pathlib import Path
import math
import tempfile
import unittest
from PIL import Image,ImageDraw
from examples import threshold as m,firstlight as f0,skylatch as s


class ThresholdTests(unittest.TestCase):
    def test_held_turn_and_contact_clock(self):
        g=m.geometry()
        self.assertEqual(m.FRAMES,144)
        self.assertEqual(g["planted_foot_frames"],228)
        self.assertLess(g["max_limb_length_error"],1e-8)
        for f in range(m.FRAMES):
            p=m.pose(f)
            self.assertLessEqual(p["f"],f)
            self.assertTrue(any(not any(lo<p["f"]<hi for lo,hi,*_ in m.STEPS[n]) for n in m.STEPS))
            for n in m.STEPS:
                self.assertEqual(p[n][-1],m.foot(n,p["f"])[0])
        p0,p1=m.pose(0),m.pose(50)
        # Explicitly projected two shoulder and two pelvis pins turn together.
        self.assertGreater(p1["yaw"],.8)
        self.assertLess(math.dist(p1["la"][0],p1["ra"][0]),.75*math.dist(p0["la"][0],p0["ra"][0]))
        self.assertLess(math.dist(p1["left"][0],p1["right"][0]),.75*math.dist(p0["left"][0],p0["right"][0]))
        for n,rows in m.STEPS.items():
            for lo,hi,start,end,lift in rows:
                self.assertEqual(m.foot(n,lo)[0][0],start)
                self.assertEqual(m.foot(n,hi)[0][0],end)
                self.assertAlmostEqual(m.foot(n,(lo+hi)/2)[0][1],(801 if n=="left" else 805)-lift)
        self.assertEqual(m.pose(143)["left"][-1],(266,801))
        self.assertEqual(m.pose(143)["right"][-1],(320,805))
        self.assertGreater(m.pose(143)["root"][0]-p0["root"][0],110)

    def test_source_turn_shapes_and_wrist_registration(self):
        # Inspect independent source artwork, not a scaled prior full-body raster.
        arts=[]
        for f in (0,42,64,98,118,143):
            p=m.pose(f)
            d,im=m.torso(p);pic=d.done(im);b=pic.getchannel("A").getbbox()
            arts.append((b[2]-b[0],s.sha(pic.tobytes())))
            for n in ("la","ra"):
                x,y=p[n][-1]
                for draw in (m.hand,f0.sleeve):
                    d,im=draw(p,n);mask=d.done(im).getchannel("A").point(lambda z:255 if z>=128 else 0)
                    pin=(round(2*x-d.box[0]),round(2*y-d.box[1]))
                    self.assertEqual(mask.getpixel(pin),255)
                    if draw==m.hand:
                        ImageDraw.floodfill(mask,pin,1,thresh=0)
                        self.assertLessEqual(mask.histogram()[255],6)
        self.assertGreater(arts[0][0],arts[-1][0]+60)
        self.assertEqual(len({v for _,v in arts}),len(arts))
        for frame in (0,28,50,74,98,143):
            p=m.pose(frame)
            for n in ("left","right"):
                _,_,pin=p[n];d,im=m.leg(p,n);mask=d.done(im).getchannel("A")
                # Both contact boots share the 825 design-pixel floor,
                # although the far ankle is 4 pixels higher.
                for dx in (-7,0,9):
                    q=(round(2*(pin[0]+dx)-d.box[0]),round(2*(m.FLOOR-3)-d.box[1]))
                    self.assertGreaterEqual(mask.getpixel(q),220)

    def test_document_separate_gate_and_authored_body_cels(self):
        origins={n:[(0,(0,0)),(28,(2,3))] for n in ("left-leg","right-leg","torso","la-sleeve","ra-sleeve","la-hand","ra-hand")}
        doc=m.doc(origins);ls={l["id"]:l for l in doc["layers"]}
        self.assertEqual(doc["canvas"]["duration"],6)
        self.assertEqual(doc["canvas"]["fps"],24)
        self.assertEqual([k["x"] for k in ls["door"]["keyframes"]],[700,700,1038,1038])
        self.assertEqual(ls["face-warm"]["alpha_matte"],"head")
        self.assertEqual(ls["face-warm"]["blend_mode"],"screen")
        self.assertLess(ls["la-sleeve"]["z"],ls["torso"]["z"])
        self.assertGreater(ls["ra-sleeve"]["z"],ls["torso"]["z"])
        self.assertEqual(len(ls["head"]["cels"]),12)
        self.assertEqual(len(ls["torso"]["cels"]),2)
        self.assertEqual(ls["torso"]["cels"][1]["asset"],"torso-028.png")
        self.assertEqual(len(doc["camera"]["keyframes"]),2)


if __name__=="__main__":unittest.main()
