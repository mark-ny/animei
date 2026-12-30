"""Framing trajectories preserve artist focus and exact scene-layer motion."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from anime_engine.acting import compile_acting
from anime_engine.core import Scene,Track,matrix,ease
from anime_engine.rig import point


class CameraFramingTests(unittest.TestCase):
    def setUp(self):
        self.base={"version":1,"canvas":{"width":100,"height":100,"fps":24,"duration":1},
                   "layers":[{"id":"marker","asset":"marker.png","transform":{"x":50,"y":50}},
                             {"id":"other","keyframes":[{"t":1,"rotation":3}]}]}
        self.spec={"knots":[{"frame":0,"focus":[50,50],"screen":[45,55],"scale":1.3},
                            {"frame":24,"focus":[60,40],"screen":[55,45],"scale":1.6,"rotation":3}]}

    def test_exact_screen_projection_and_preserved_layers(self):
        source=copy.deepcopy(self.base)
        output=compile_acting(self.base,{"version":1,"camera_framing":self.spec})
        self.assertEqual(self.base,source)
        self.assertEqual(output["layers"],source["layers"])
        track=Track(None,output["camera"]["keyframes"],1)
        for f in range(25):
            q=ease("smooth",f/24)
            focus=(50+10*q,50-10*q);desired=(45+10*q,55-10*q)
            tr=track.evaluate(f/24);tr["x"]+=50;tr["y"]+=50
            mapped=point(matrix(tr,(50,50)),*focus)
            self.assertLess(math.dist(mapped,desired),1e-9)

    def test_real_camera_pixels_and_focus(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);Image.new("RGBA",(4,4),"red").save(root/"marker.png")
            # Same stationary world marker deliberately held at screen 45,55.
            spec={"knots":[{"frame":0,"focus":[50,50],"screen":[45,55],"scale":1.3},
                           {"frame":24,"focus":[50,50],"screen":[45,55],"scale":1.6}]}
            result=compile_acting(self.base,{"version":1,"camera_framing":spec})
            (root/"scene.json").write_text(json.dumps(result))
            shot=Scene(root/"scene.json")
            for f in (0,8,16,23):
                self.assertEqual(shot.frame(f).getpixel((46,56))[:3],(255,0,0))

    def test_reject_invalid_or_canvas_exposing_moves(self):
        edits=[lambda s:s["knots"][0].update(scale=1),
               lambda s:s["knots"][1].update(screen=[99,99]),
               lambda s:s["knots"][0].update(focus=[-3,50]),
               lambda s:s["knots"][1].update(frame=23),
               lambda s:s["knots"][1].update(ease="hold"),
               lambda s:s.update(keep_canvas_covered="yes")]
        for edit in edits:
            spec=copy.deepcopy(self.spec);edit(spec)
            with self.subTest(spec=spec),self.assertRaises(ValueError):
                compile_acting(self.base,{"version":1,"camera_framing":spec})
        # Both endpoint views cover the square, but the interpolated
        # zoom cannot cover the rotating intermediate viewport.
        mid_exposure={"knots":[{"frame":0,"focus":[50,50],"screen":[50,50],"scale":1},
            {"frame":24,"focus":[50,50],"screen":[50,50],"scale":math.sqrt(2),"rotation":45}]}
        with self.assertRaisesRegex(ValueError,"exposes source canvas at frame"):
            compile_acting(self.base,{"version":1,"camera_framing":mid_exposure})
        source=self.base|{"camera":{"transform":{"scale":1.1}}}
        with self.assertRaisesRegex(ValueError,"authored camera"):
            compile_acting(source,{"version":1,"camera_framing":self.spec})
        # Deliberate uncovered framing may be requested for a stage with
        # known oversized art; guard is explicit, not silently bypassed.
        spec=copy.deepcopy(self.spec);spec["keep_canvas_covered"]=False
        spec["knots"][0]["scale"]=.8
        self.assertEqual(len(compile_acting(self.base,{"version":1,"camera_framing":spec})["camera"]["keyframes"]),25)
