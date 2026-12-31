"""The alternate authored gesture preserves grounded registration and story scope."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image,ImageDraw
from anime_engine.core import Scene
from examples import courier_beacon_gesture as demo


def fixture():
    parents={"pelvis":None,"torso":"pelvis","head":"torso"}
    for s in ("left","right"):
        parents.update({s+"-upper":"torso",s+"-lower":s+"-upper",s+"-hand":s+"-lower",
                        s+"-thigh":"pelvis",s+"-shin":s+"-thigh",s+"-foot":s+"-shin"})
    rows=[]
    right_rest={"right-thigh":-3.4295401220396684,
                "right-shin":6.7017221368327355,"right-foot":-3.272182014793067}
    for n,pivot in demo.PIVOTS.items():
        tr={"x":pivot[0],"y":pivot[1]}
        rows.append({"id":n,"parent":parents[n],"pivot":list(pivot),"transform":tr,
                     "keyframes":[{"t":0,**tr,"rotation":right_rest.get(n,0),"opacity":1,"scale":1}]})
    rows.append({"id":"ground-shadow","transform":{"x":420,"y":1664},
                 "keyframes":[{"t":0,"x":420,"y":1664,"scale":1}]})
    rows.append({"id":"capsule-control","pivot":list(demo.PROP),"transform":{"x":800,"y":1316}})
    for s,p in demo.SOLE.items():
        rows.append({"id":"grounded-sole-"+s,"transform":{"x":p[0],"y":p[1]},
                     "keyframes":[{"t":0,"x":p[0],"y":p[1]}]})
    # Full-canvas artist wrist registration; tiny drawn swatches are adequate
    # to exercise actual frame changes without the large production art bank.
    rows.append({"id":"hand-art","parent":"right-hand","cels":[{"t":0,"asset":"hand-rest.png"}]})
    for n in ("capsule-art","stage-arch","stage-floor","stage-far","step-front","stage-seated-light",
              "beacon-crest","beacon-capsule",*(f"beacon-pillar-{i}" for i in range(1,7))):
        rows.append({"id":n})
    return {"version":1,"canvas":{"width":1080,"height":1920,"fps":24,"duration":54/24},
            "layers":rows}


class BeaconGestureTests(unittest.TestCase):
    def test_non_destructive_scope_and_cel_schedule(self):
        a=fixture();saved=copy.deepcopy(a);b=demo.revise(a)
        self.assertEqual(a,saved)
        rows=demo.finale.signal.rows(a);new=demo.finale.signal.rows(b)
        self.assertEqual(set(rows),set(new))
        for n in rows:
            self.assertEqual(rows[n].get("transform"),new[n].get("transform"))
            if n not in demo.CONTROL_IDS|{"hand-art"}:self.assertEqual(rows[n],new[n])
        self.assertEqual(new["hand-art"]["cels"],list(demo.HAND_CELS))
        # Explicit original still and end remain unchanged including
        # source layer ordering and duration.
        self.assertEqual(a["canvas"],b["canvas"])
        self.assertNotEqual(rows["right-upper"]["keyframes"],new["right-upper"]["keyframes"])

    def test_planted_recoil_arc_and_release_through_actual_scene(self):
        a=fixture();b=demo.revise(a)
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp)
            for name,size in (("hand-rest.png",24),("hand-open.png",36),(demo.HALF_HAND,30)):
                im=Image.new("RGBA",demo.SIZE);d=ImageDraw.Draw(im)
                d.ellipse((631,1082,669,1090+size),fill=(211,160,130,255))
                im.save(t/name)
            paths=[t/"old.json",t/"new.json"]
            for p,x in zip(paths,(a,b)):p.write_text(json.dumps(x))
            old,new=map(Scene,paths)
            r=demo.geometry(old,new)
            self.assertLess(max(r["max_error"].values()),1e-6)
            self.assertEqual(r["checks"]["sole"],110)
            self.assertEqual(r["checks"]["joint"],440)
            self.assertTrue(r["same_bind"])
            self.assertGreater(max(x["rest_wrist_distance"] for x in r["samples"]),150)
            for i in (0,5,53):
                self.assertEqual(old.frame(i).tobytes(),new.frame(i).tobytes())
            self.assertNotEqual(old.frame(28).tobytes(),new.frame(28).tobytes())

    def test_authored_half_hand_wrist_registration(self):
        from examples.courier_refinement_demo import refined_hand
        im=demo.half_hand()
        self.assertEqual(im.size,demo.SIZE)
        self.assertGreaterEqual(im.getpixel(demo.PIVOTS["right-hand"])[3],128)
        for kind in ("open","rest","pinch"):
            self.assertNotEqual(im.tobytes(),refined_hand(kind).tobytes())

    def test_rejects_wrong_original_registration(self):
        for mutate in (
            lambda a:a["canvas"].update(duration=2),
            lambda a:demo.finale.signal.rows(a)["grounded-sole-left"]["keyframes"][0].update(x=309),
            lambda a:demo.finale.signal.rows(a)["right-upper"].update(pivot=[562,754]),
            lambda a:demo.finale.signal.rows(a)["hand-art"].update(cels=[{"asset":"hand-open.png","t":0}]),
        ):
            with self.subTest(mutate=mutate):
                a=fixture();mutate(a)
                with self.assertRaises(ValueError):demo.revise(a)


if __name__=="__main__":unittest.main()
