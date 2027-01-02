"""Original firstlight pose-bank, body geometry and actual native registration."""
from pathlib import Path
import math
import tempfile
import unittest

from PIL import ImageDraw
from anime_engine.core import Scene
from examples import firstlight as m
from examples import skylatch as s
from examples.emberstep import write_cel


class FirstlightTests(unittest.TestCase):
    def test_multi_angle_head_art_and_expression_identity(self):
        tokens=("L1,left,watch","F,front,watch","R1,right,watch","R2,right,surprise",
                "F,front,smile","F,front,smile-blink")
        art={token:m.face_art(token) for token in tokens}
        for im in art.values():
            self.assertEqual(im.size,(528,592))
            self.assertGreaterEqual(im.getpixel((264,528))[3],250)
            self.assertEqual(im.getpixel((0,0))[3],0)
        self.assertEqual(len({s.sha(im.tobytes()) for im in art.values()}),len(tokens))
        silhouettes={s.sha(art[t].getchannel("A").tobytes()) for t in tokens[:4]}
        self.assertEqual(len(silhouettes),4)
        self.assertEqual(art[tokens[1]].getchannel("A").tobytes(),art[tokens[-1]].getchannel("A").tobytes())
        self.assertEqual(art[tokens[-2]].getchannel("A").tobytes(),art[tokens[-1]].getchannel("A").tobytes())
        self.assertGreater(m.ANGLES["R2"][3]-m.ANGLES["L1"][3],35)
        self.assertLess(m.ANGLES["R2"][7],m.ANGLES["R2"][5])
        # Same drawn head orientation, eyes lead before the turn.
        glance=m.face_art("L1,right,watch")
        self.assertEqual(glance.getchannel("A").tobytes(),art[tokens[0]].getchannel("A").tobytes())
        self.assertNotEqual(glance.tobytes(),art[tokens[0]].tobytes())

    def test_whole_body_geometry_all_frames_and_staged_cels(self):
        self.assertEqual(m.FRAMES,132)
        for frame in range(m.FRAMES):
            p=m.pose(frame)
            for n,l1,l2 in (("left",m.THIGH,m.SHIN),("right",m.THIGH,m.SHIN),
                            ("la",m.UPPER,m.LOWER),("ra",m.UPPER,m.LOWER)):
                q,e,w=p[n]
                self.assertAlmostEqual(math.dist(q,e),l1,places=8)
                self.assertAlmostEqual(math.dist(e,w),l2,places=8)
                if n in m.FEET:self.assertEqual(w,m.FEET[n])
                else:self.assertGreater(e[1]-q[1],30) # never a backward shoulder spike
        self.assertGreater(math.dist(m.pose(0)["ra"][-1],m.pose(42)["ra"][-1]),100)
        self.assertGreater(m.pose(36)["root"][1]-m.pose(0)["root"][1],10)
        self.assertGreater(m.pose(66)["root"][0]-m.pose(26)["root"][0],20)
        # Actual document records independent facial artwork, camera cuts
        # and silhouette-clipped reaction light (no affine yaw spoof).
        origins={n:[(0,(0,0))] for n in ("left-leg","right-leg","torso","la-sleeve",
                                         "ra-sleeve","la-hand","ra-hand")}
        doc=m.doc(origins);ls={l["id"]:l for l in doc["layers"]}
        self.assertEqual(len(ls["head"]["cels"]),18)
        self.assertEqual(len({q["asset"] for q in ls["head"]["cels"]}),16)
        self.assertEqual(ls["face-reflection"]["alpha_matte"],"head")
        self.assertEqual(ls["face-reflection"]["blend_mode"],"screen")
        self.assertEqual([round(k["t"]*m.FPS) for k in doc["camera"]["keyframes"] if k["ease"]=="hold"],[51,80])

    def test_actual_registered_source_hands_and_native_wrist_seams(self):
        # Whole source hand is connected at each held drawing's anatomical
        # wrist. Then render a small set of actual native independent
        # sleeve/hand layers, not a numerical pin-only simulation.
        for f in m.EXPOSURES:
            p=m.pose(f)
            for n in ("la","ra"):
                d,im=m.hand(p,n);a=d.done(im).getchannel("A")
                x,y=p[n][-1];pin=(round(2*x-d.box[0]),round(2*y-d.box[1]))
                mask=a.point(lambda z:255 if z>=128 else 0)
                self.assertEqual(mask.getpixel(pin),255)
                ImageDraw.floodfill(mask,pin,1,thresh=0)
                self.assertEqual(mask.histogram()[255],0)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            frames=(0,36,50,72)
            origins={n:[] for n in ("la-sleeve","la-hand","ra-sleeve","ra-hand")}
            for i,f in enumerate(frames):
                p=m.pose(f)
                for n in ("la","ra"):
                    for suffix,fn in (("-sleeve",m.sleeve),("-hand",m.hand)):
                        d,im=fn(p,n);name=n+suffix
                        xy=write_cel(root,f"{name}-{i:03}",d,im)
                        origins[name].append((i,xy))
            layers=[s.cel_layer(n,z,origins[n]) for z,n in enumerate(origins)]
            doc={"version":1,"canvas":{"width":1080,"height":1920,"fps":24,
                                         "duration":4/24,"background":"#222333"},"layers":layers}
            s.write(root/"scene.json",doc);scene=Scene(root/"scene.json")
            for i,f in enumerate(frames):
                p=m.pose(f)
                for n in ("la","ra"):
                    xy=tuple(round(x*2) for x in p[n][-1])
                    for suffix in ("-sleeve","-hand"):
                        al=scene.frame(i,layer_ids={n+suffix},transparent=True).getpixel(xy)[3]
                        self.assertGreaterEqual(al,240)


if __name__=="__main__":unittest.main()
