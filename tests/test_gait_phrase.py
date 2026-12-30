"""Full-scene regression for alternating stance/swing contact phrase."""
import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

from anime_engine.acting import compile_acting
from anime_engine.core import Scene
from anime_engine.rig import point
from test_contacts import load_scene

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"examples"))
import gait_phrase_demo


class GaitPhraseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=gait_phrase_demo.make(self.temp.name)
        self.base=json.loads((self.root/"base.json").read_text())
        self.recipe=json.loads((self.root/"acting.json").read_text())

    def compiled(self, recipe=None):
        return load_scene(compile_acting(self.base,recipe or self.recipe), self.root,"compiled.json")

    def test_actual_feet_and_support_sole_across_all_frames(self):
        old=Scene(self.root/"base.json")
        original=copy.deepcopy(self.base)
        after=self.compiled()
        self.assertEqual(original,self.base)
        initial={"l":130,"r":250}
        landings={"l":[(30,48,190,26),(78,96,250,26)],
                  "r":[(6,24,310,32),(54,72,370,32)]}
        planted_gap, baseline_gap, lift_frames=[],[],0
        for i in range(109):
            world=after.world_matrices(i/24)[0]
            prior=old.world_matrices(i/24)[0]
            self.assertEqual(world["root"], prior["root"])
            support=0
            for side in ("l","r"):
                x=initial[side]
                y=775
                for begin,end,dest,lift in landings[side]:
                    if begin<i<end:
                        # Independently calculate midpoint, endpoints and
                        # arc to ensure every airborne endpoint lands exactly.
                        t=(i-begin)/(end-begin)
                        x=x+(dest-x)*t*t*(3-2*t)
                        y-=lift*(4*t*(1-t))**2
                        break
                    if i>=end: x=dest
                tip=point(world["shin_"+side],104,0)
                self.assertLess(math.dist(tip,(x,y)),1e-6)
                self.assertAlmostEqual(math.dist(point(world["thigh_"+side],0,0),point(world["shin_"+side],0,0)),96)
                self.assertAlmostEqual(math.dist(point(world["shin_"+side],0,0),tip),104)
                if y==775:
                    support+=1
                    planted_gap.append(math.dist(tip,(x,y)))
                    baseline_gap.append(math.dist(point(prior["shin_"+side],104,0),(x,y)))
                    # Art sole is also fixed: no inherited rotation changes.
                    self.assertLess(math.dist(point(world["boot_"+side],42,43),(x,807)),1e-6)
                else:
                    lift_frames+=1
                    self.assertLess(tip[1],775)
            self.assertGreaterEqual(support,1)
        self.assertEqual(lift_frames,68)
        self.assertGreater(max(baseline_gap),20)
        self.assertLess(max(planted_gap),1e-6)

    def test_bad_requests_fail_instead_of_sliding_or_faking_contact(self):
        edits=[
            lambda g:g["feet"]["left"].update(target="pin_r"),
            lambda g:g["feet"]["left"].update(target="missing"),
            lambda g:g["steps"][1].update(start=23/24),
            lambda g:g["steps"][0].update(start=.251),
            lambda g:g["steps"][0].update(end=7/24),
            lambda g:g["steps"][0].update(lift=0),
            lambda g:g["steps"][0].update(point=[900,775]),
            lambda g:g["steps"][0].update(foot="other"),
            lambda g:g["steps"].clear(),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                recipe=copy.deepcopy(self.recipe)
                edit(recipe["gait"])
                with self.assertRaises(ValueError): self.compiled(recipe)
        recipe=copy.deepcopy(self.recipe)
        recipe["contacts"]=[{"target":"pin_l","start":0,"end":1}]
        with self.assertRaises(ValueError): self.compiled(recipe)
