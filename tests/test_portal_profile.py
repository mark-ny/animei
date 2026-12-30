"""Original profile/rear drawings, registered foot/grip and physical portal matte."""
import json,tempfile,unittest
from pathlib import Path
from PIL import ImageChops
from anime_engine.native_ink import NativeInk
from anime_engine.core import Scene
from examples import portal_profile_demo as demo

class PortalProfileTests(unittest.TestCase):
    def setUp(self):
        self.old,self.old_base=demo.I,demo.ink.I
        demo.I=demo.ink.I=NativeInk(1080,1920,2,(0,0),supersample=1)
        self.addCleanup(self.restore)
    def restore(self):demo.I=self.old;demo.ink.I=self.old_base
    def test_independent_profile_and_away_art(self):
        for fn,xy in [(demo.head,(350,660)),(demo.torso,(330,1080))]:
            a=fn(False).getchannel('A');b=fn(True).getchannel('A')
            self.assertGreater(sum(ImageChops.difference(a,b).histogram()[1:]),1000)
            self.assertEqual(a.getpixel(xy),255);self.assertEqual(b.getpixel(xy),255)
        for away in (False,True):
            alpha=demo.head(away).getchannel('A')
            for cel in (demo.eyes('look-right',away),demo.brows(away),demo.mouth(away)):
                self.assertIsNone(ImageChops.subtract(cel.getchannel('A'),alpha).getbbox())
    def test_registered_contact(self):
        for fn,xy in [(demo.near_hand,(558,780)),(demo.lantern,(558,780)),(demo.near_hand,(535,820)),(demo.near_arm,(535,820)),
                      (lambda:demo.boot('left'),(300,1666)),(lambda:demo.boot('right'),(435,1666))]:
            self.assertGreaterEqual(fn().getpixel(xy)[3],128)
    def test_door_leaves_actual_matte_and_opening(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);demo.I.save(demo.aperture(),p/'mask.png')
            demo.I.save(demo.door_leaf('left'),p/'left.png');demo.I.save(demo.door_leaf('right'),p/'right.png')
            doc={'version':1,'canvas':{'width':1080,'height':1920,'fps':2,'duration':1},'layers':[
             {'id':'mask','asset':'mask.png','matte_only':True},
             {'id':'left','asset':'left.png','alpha_matte':'mask','keyframes':[{'t':0,'x':0},{'t':.5,'x':-176}]},
             {'id':'right','asset':'right.png','alpha_matte':'mask','keyframes':[{'t':0,'x':0},{'t':.5,'x':176}]}]}
            f=p/'scene.json';f.write_text(json.dumps(doc));s=Scene(f)
            closed=s.frame(0,transparent=True).getchannel('A');opened=s.frame(1,transparent=True).getchannel('A')
            self.assertEqual(closed.getpixel((840,1100)),255);self.assertEqual(opened.getpixel((840,1100)),0)
            self.assertIsNone(ImageChops.subtract(opened,demo.aperture().getchannel('A')).getbbox())
if __name__=='__main__':unittest.main()
