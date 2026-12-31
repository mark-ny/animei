"""Focused source, light registration, and final-shot contract checks."""
import copy
import math
import unittest
from PIL import Image,ImageDraw
from anime_engine.core import Track
from examples import courier_beacon_finale as demo
from examples import courier_signal_cutaway as signal
from examples import courier_placement_reaction_story as story


class Fixture:
    def __init__(self,doc,frames):
        self.frames=frames;self.ik=[];self.ids={}
        for row in doc['layers']:
            self.ids[row['id']]={'track':Track(row.get('transform'),row.get('keyframes'),frames/24)}
    def world_matrices(self,t):
        angle=math.radians(-.6)
        return {'head':(math.cos(angle),math.sin(angle),-math.sin(angle),math.cos(angle),0,0)},None


class BeaconTests(unittest.TestCase):
    def test_ending_keeps_all_original_six_shots_and_appends_explicit_range(self):
        doc=signal.revised_project(story.project_doc('wide/a.json','insert/b.json','close/c.json'),
            'insert/d.json','close/e.json')
        orig=copy.deepcopy(doc)
        new=demo.revised_project(doc,'wide/finale.json')
        self.assertEqual(doc,orig)
        self.assertEqual(new['shots'][:-1],doc['shots'])
        self.assertEqual(new['shots'][-1],dict(id='observatory-beacon',scene='wide/finale.json',start=0,end=54))
        self.assertEqual(sum(s['end']-s['start'] for s in new['shots']),300)
        self.assertEqual(demo.CUTS,[44,72,126,162,186,246])

    def test_freeze_uses_evaluated_local_pose_without_changing_rest_transform(self):
        doc={'version':1,'canvas':{'width':1080,'height':1920,'fps':24,'duration':126/24},
             'layers':[
                {'id':'head','transform':{'x':420,'y':680},'keyframes':[{'t':0,'rotation':0},{'t':5,'rotation':1}]},
                {'id':'face-art','cels':[{'t':0,'asset':'a.png'},{'t':4,'asset':'old.png'}]},
                {'id':'stage-seated-light','transform':{'opacity':0},'keyframes':[{'t':0,'opacity':0},{'t':5,'opacity':.72}]},
                {'id':'pelvis','transform':{'x':400,'y':1100},'keyframes':[{'t':0,'x':440},{'t':5,'x':420}]},
                {'id':'boot','parent':'pelvis','asset':'boot.png'}]}
        before=copy.deepcopy(doc)
        new=demo.freeze_pose(doc,Fixture(doc,126),Fixture({'layers':[]},96))
        self.assertEqual(doc,before)
        a,b=signal.rows(doc),signal.rows(new)
        self.assertEqual(b['pelvis']['transform'],a['pelvis']['transform'])
        self.assertEqual(b['pelvis']['keyframes'][0]['x'],420)
        self.assertEqual(b['boot'],a['boot'])
        self.assertAlmostEqual(b['head']['keyframes'][0]['rotation'],-.6)
        self.assertEqual(b['face-art']['cels'],[{'t':0,'asset':demo.FACE_NAMES[0]},
            {'t':13/24,'asset':demo.FACE_NAMES[1]}])

    def test_light_source_excludes_transparent_areas_and_foreground_leaves(self):
        img=Image.new('RGBA',(100,100),(115,124,113,255))
        d=ImageDraw.Draw(img)
        d.rectangle((0,0,40,100),fill=(76,107,99,255))
        d.rectangle((70,0,100,100),fill=(0,0,0,0))
        light=demo.glow_texture(img,[[(15,50),(50,15),(85,50),(50,85)]],solid=True,radius=3)
        self.assertGreater(light.getpixel((50,50))[3],200)
        self.assertEqual(light.getpixel((39,50))[3],0)
        self.assertEqual(light.getpixel((70,50))[3],0)
        self.assertEqual(light.getpixel((50,0))[3],0)

    def test_engraved_pillar_locations_match_authored_original_path(self):
        self.assertAlmostEqual(demo.arch_point(215,745)[0],183.05)
        self.assertAlmostEqual(demo.arch_point(751,745)[0],863.77)
        self.assertAlmostEqual(demo.arch_point(215,745)[1],625.15)
        img=Image.new('RGBA',(1080,1361),(115,124,113,255))
        for y in demo.DIAMOND_YS:
            layer=demo.pillar_light(img,y)
            bound=layer.getbbox()
            self.assertLess(bound[0],183)
            self.assertGreater(bound[2],864)
            self.assertLess(bound[3]-bound[1],85)
        with self.assertRaises(ValueError):demo.pillar_light(img,700)


if __name__=='__main__':unittest.main()
