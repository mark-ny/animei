"""Artist tangent curves, exact frame keys, continuous bound checks."""
import copy
import math
from pathlib import Path
import tempfile
import unittest

from anime_engine.acting import compile_acting
from anime_engine.core import Track
from anime_engine.inbetween import sample_curve,_polynomial,_derivative


class InbetweenTests(unittest.TestCase):
    def setUp(self):
        self.knots=[{"frame":0,"value":0},{"frame":12,"value":10,"velocity":15},
                    {"frame":24,"value":22,"velocity":5},{"frame":36,"value":25}]
        self.curve={"layer":"arm","channel":"rotation","limits":[0,30],"max_speed":45,"knots":self.knots}
        self.base={"version":1,"canvas":{"width":32,"height":32,"fps":24,"duration":1.5},
                   "layers":[{"id":"arm","transform":{"rotation":0},
                              "keyframes":[{"t":.5,"x":5},{"t":1.5,"x":12}]},
                             {"id":"face","keyframes":[{"t":1,"rotation":2}]}]}

    def test_exact_samples_and_shared_tangent_continuity(self):
        values=sample_curve(self.knots,24,36,[0,30],45)
        self.assertEqual([values[i] for i in (0,12,24,36)],[0,10,22,25])
        left=_polynomial(0,10,0,15,.5)
        right=_polynomial(10,22,15,5,.5)
        self.assertEqual(_derivative(left,1,.5),_derivative(right,0,.5))
        self.assertEqual(_derivative(left,1,.5),15)
        self.assertTrue(all(p<=q for p,q in zip(values,values[1:])))
        self.assertLessEqual(max(abs(q-p)*24 for p,q in zip(values,values[1:])),45)
        src=copy.deepcopy(self.base)
        result=compile_acting(self.base,{"version":1,"inbetweens":[self.curve]})
        self.assertEqual(self.base,src)
        self.assertEqual(result["layers"][1],src["layers"][1])
        old=Track(src["layers"][0]["transform"],src["layers"][0]["keyframes"],1.5)
        new=Track(result["layers"][0]["transform"],result["layers"][0]["keyframes"],1.5)
        for f,value in enumerate(values):
            self.assertAlmostEqual(new.evaluate(f/24)["rotation"],value)
            self.assertEqual(new.evaluate(f/24)["x"],old.evaluate(f/24)["x"])

    def test_continuous_limit_and_speed_even_between_samples(self):
        bad=[{"frame":0,"value":0},{"frame":1,"value":.9,"velocity":100},
             {"frame":2,"value":.9,"velocity":-100},{"frame":3,"value":0}]
        with self.assertRaisesRegex(ValueError,"continuous value limit"):
            sample_curve(bad,24,3,[0,1],200)
        with self.assertRaisesRegex(ValueError,"continuous speed limit"):
            sample_curve([{"frame":0,"value":0},{"frame":24,"value":1}],24,24,[0,1],1.1)
        for knots in (
            [{"frame":1,"value":0},{"frame":36,"value":10}],
            [{"frame":0,"value":0,"velocity":1},{"frame":36,"value":10}],
            [{"frame":0,"value":0},{"frame":0,"value":10},{"frame":36,"value":10}],
        ):
            with self.assertRaises(ValueError): sample_curve(knots,24,36,[0,30],45)

    def test_refuse_authored_and_compiled_channel_conflicts(self):
        bad=copy.deepcopy(self.curve);bad["channel"]="x"
        with self.assertRaisesRegex(ValueError,"replace"):
            compile_acting(self.base,{"version":1,"inbetweens":[bad]})
        with self.assertRaisesRegex(ValueError,"replace"):
            compile_acting(self.base,{"version":1,"inbetweens":[self.curve,self.curve]})
        with self.assertRaisesRegex(ValueError,"replace"):
            compile_acting(self.base,{"version":1,"poses":{"turn":{"arm":{"rotation":10}}},
                                     "beats":[{"at":.5,"pose":"turn"}],"inbetweens":[self.curve]})
        with self.assertRaisesRegex(ValueError,"replace"):
            compile_acting(self.base,{"version":1,"secondary":[{"layer":"arm","channel":"rotation",
                "amplitude":1,"period":1}],"inbetweens":[self.curve]})
