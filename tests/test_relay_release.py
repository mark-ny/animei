"""Regression tests for registered hand exposures and authored eyelids."""
from pathlib import Path
import math
import tempfile
import unittest
from PIL import Image, ImageChops, ImageDraw

from anime_engine.core import Scene,matrix
from anime_engine.rig import point
from examples import brace_step as b,relaylight as r,relay_release as q


class RelayReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        cls.parts=r.masks(cls.root)
        cls.pivot=r.render_prop(cls.root)
        q.hand_cels(cls.root,cls.parts)
        q.face_cels(cls.root)
        r.dump(cls.root/"scene.json",q.scene_doc(cls.parts,cls.pivot,cls.root))
        cls.scene=Scene(cls.root/"scene.json")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_registered_hand_drawings_connected_and_distinct(self):
        masks={};hashes=set()
        for name in ("open","curl","grip","relax"):
            im=Image.open(self.root/f"part-hand-{name}.png").convert("RGBA")
            self.assertEqual(im.size,q.HAND_SIZE)
            self.assertGreaterEqual(im.getpixel(q.WRIST)[3],128)
            alpha=im.getchannel("A").point(lambda a:255 if a>=128 else 0)
            masks[name]=alpha.copy();hashes.add(r.sha(alpha.tobytes()))
            ImageDraw.floodfill(alpha,q.WRIST,1,thresh=0)
            self.assertLess(alpha.histogram()[255],15,name)
        self.assertEqual(len(hashes),4)
        # Distinct hand silhouettes, not changed opacity on one fist.
        self.assertGreater(ImageChops.difference(masks["open"],masks["grip"]).histogram()[255],1500)

    def test_distal_forearm_does_not_retain_old_knuckle_point(self):
        arm=Image.open(self.root/"part-front-arm.png").getchannel("A")
        bx,by=self.parts["front-arm"]["box"][:2]
        self.assertGreaterEqual(arm.getpixel((885-bx,595-by)),128)
        for x,y in ((893,556),(896,560),(890,562)):
            self.assertEqual(arm.getpixel((x-bx,y-by)),0)

    def test_face_cels_keep_silhouette_and_localize_changes(self):
        for face,base in (("focus","part-head.png"),("smile","part-head-smile.png")):
            src=Image.open(self.root/base).convert("RGBA")
            for variant in ("blink","half"):
                im=Image.open(self.root/f"part-head-{face}-{variant}.png").convert("RGBA")
                self.assertEqual(src.size,im.size)
                self.assertEqual(src.getchannel("A").tobytes(),im.getchannel("A").tobytes())
                delta=ImageChops.difference(src.convert("RGB"),im.convert("RGB"))
                box=delta.getbbox();self.assertTrue(box)
                # Restrict difference to the manually registered eye region.
                self.assertGreaterEqual(box[0],272)
                self.assertGreaterEqual(box[1],230)
                self.assertLessEqual(box[2],368)
                self.assertLessEqual(box[3],285)

    def test_live_camera_contacts_and_cel_boundaries(self):
        s=self.scene
        self.assertEqual((s.width,s.height,s.fps,s.frames),(1080,1920,24,144))
        for f in range(s.frames):
            t=f/s.fps;w=s.world_matrices(t)[0]
            cam=s.camera.evaluate(t)
            self.assertLessEqual(abs(cam["x"]),s.width*(cam["scale"]-1)/2)
            self.assertLessEqual(abs(cam["y"]),s.height*(cam["scale"]-1)/2)
            if b.CONTACT_START<=f<=b.CONTACT_END:
                self.assertEqual(q._cel_at(q.HAND_TRACK,f),"grip")
                grip=point(w["front-arm-target"],*r.GRIP_OFFSET)
                handle=point(w["lever"],self.pivot[0]+r.LEVER_LENGTH,self.pivot[1])
                self.assertLess(math.dist(grip,handle),1e-5)
                cam["x"]+=540;cam["y"]+=960
                xy=point(matrix(cam,(540,960)),*grip)
                self.assertTrue(0<=xy[0]<1080 and 0<=xy[1]<1920)
        self.assertLess(s.camera.evaluate(22/24)["scale"],1.25)
        self.assertGreater(s.camera.evaluate(23/24)["scale"],2.5)
        self.assertLess(s.camera.evaluate(44/24)["scale"],1.25)
        self.assertGreater(s.camera.evaluate(119/24)["scale"],2)
        for f in (26,29,43,85,119):
            t=f/s.fps;w=s.world_matrices(t)[0]
            cam=s.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960
            xy=tuple(map(round,point(matrix(cam,(540,960)),*point(w["front-arm-target"],0,0))))
            self.assertGreaterEqual(s.frame(f,layer_ids={"front-hand"},transparent=True).getpixel(xy)[3],128)
        self.assertEqual(q._cel_at(q.HAND_TRACK,85),"curl")
        self.assertEqual(q._cel_at(q.HAND_TRACK,89),"open")
        self.assertEqual(q._cel_at(q.FACE_TRACK,128),"smile-blink")

if __name__=="__main__":unittest.main()
