import copy
import unittest
from anime_engine.performance import expand_performance

class LinkedCelsTest(unittest.TestCase):
    def setUp(self):
        self.layers={n:{"id":n,"asset":n+"-down.png"} for n in ("head","eye","mouth")}
        self.p={"states":{},"cel_sets":{"face":{
                "down":{n:n+"-down.png" for n in self.layers},
                "up":{n:n+"-up.png" for n in self.layers}}},
                "cues":[{"frame":0,"sets":{"face":"down"}},
                        {"frame":6,"sets":{"face":"up"}}]}
    def test_all_registered_parts_change_same_frame(self):
        original=copy.deepcopy(self.p)
        _,sched=expand_performance(self.p,self.layers,12,12)
        self.assertEqual(original,self.p)
        self.assertEqual(set(sched),set(self.layers))
        for name,rows in sched.items():
            self.assertEqual(rows,[{"t":0,"asset":name+"-down.png"},{"t":.5,"asset":name+"-up.png"}])
    def test_reject_missing_parts_independent_override_and_missing_initial(self):
        changes=[]
        p=copy.deepcopy(self.p);del p["cel_sets"]["face"]["up"]["mouth"];changes.append(p)
        p=copy.deepcopy(self.p);p["cues"][1]["cels"]={"mouth":{"state":"down"}};changes.append(p)
        p=copy.deepcopy(self.p);p["cues"].pop(0);changes.append(p)
        p=copy.deepcopy(self.p);p["states"]["head"]={"other":"head-other.png"};changes.append(p)
        for p in changes:
            with self.assertRaises(ValueError):expand_performance(p,self.layers,12,12)
