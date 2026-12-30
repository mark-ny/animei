import copy
import math
import unittest

from anime_engine.acting import compile_acting
from anime_engine.core import Track, matrix, multiply
from anime_engine.rig import point


class GroundedGaitTest(unittest.TestCase):
    def setUp(self):
        def control(name,p,parent=None):
            row={"id":name,"pivot":list(p),"transform":{"x":p[0],"y":p[1]}}
            if parent: row["parent"]=parent
            return row
        self.scene={"version":1,"canvas":{"width":100,"height":100,"fps":12,"duration":2},
                    "layers":[control("pelvis",(50,20))]}
        for side,x in (("left",40),("right",60)):
            names=[f"{side}-{s}" for s in ("thigh","shin","foot")]
            for i,(name,y) in enumerate(zip(names,(20,40,60))):
                self.scene["layers"].append(control(name,(x,y),"pelvis" if i==0 else names[i-1]))
        limits={key:[-180,180] for key in ("upper","lower","hand")}
        self.recipe={"version":1,"grounded_gait":{
            "feet":{side:{"thigh":f"{side}-thigh","shin":f"{side}-shin","foot":f"{side}-foot",
                "sole":[x,65],"point":[x,65],"bend":bend,"joint_limits":limits}
                for side,x,bend in (("left",40,1),("right",60,-1))},
            "steps":[{"foot":"right","start_frame":4,"end_frame":12,
                      "point":[70,65],"lift":7,"pitch":15}]},
            "inbetweens":[{"layer":"pelvis","channel":"y","limits":[20,28],"max_speed":20,
                           "knots":[{"frame":0,"value":20,"velocity":0},
                                    {"frame":12,"value":28,"velocity":0},
                                    {"frame":24,"value":28,"velocity":0}]}]}
    def test_sole_locks_and_swing_pitch(self):
        source=copy.deepcopy(self.scene)
        out=compile_acting(self.scene,self.recipe)
        self.assertEqual(source,self.scene)
        rows={l["id"]:l for l in out["layers"]}
        tracks={n:Track(l.get("transform"),l.get("keyframes"),2) for n,l in rows.items()}
        for i in range(25):
            cache={}
            def world(n):
                if n not in cache:
                    l=rows[n]; m=matrix(tracks[n].evaluate(i/12),l["pivot"])
                    cache[n]=multiply(world(l["parent"]),m) if l.get("parent") else m
                return cache[n]
            for side,x in (("left",40),("right",60)):
                m=world(f"{side}-foot");a=world(f"grounded-sole-{side}")
                self.assertLess(math.dist(point(m,x,65),point(a,0,0)),1e-6)
                angle=math.degrees(math.atan2(m[1],m[0]))
                expected=0
                if side=="right" and 4<=i<=12:
                    u=(i-4)/8;expected=15*16*u*u*(1-u)*(1-u)
                self.assertAlmostEqual(angle,expected)
            self.assertEqual(point(world("grounded-sole-left"),0,0),(40,65))
        self.assertEqual(point(world("grounded-sole-right"),0,0),(70,65))

    def test_reject_overlapping_swings_collision_and_unknown_fields(self):
        for bad in ({"foot":"left","start_frame":8,"end_frame":14,"point":[45,65],"lift":5,"pitch":0},
                    {"foot":"right","start_frame":15,"end_frame":20,"point":[70,65],"lift":3,"pitch":90}):
            recipe=copy.deepcopy(self.recipe)
            recipe["grounded_gait"]["steps"].append(bad)
            with self.assertRaises(ValueError): compile_acting(self.scene,recipe)
        impossible=copy.deepcopy(self.recipe)
        impossible["grounded_gait"]["steps"][0]["point"]=[500,65]
        with self.assertRaisesRegex(ValueError,"unreachable FK grip"):
            compile_acting(self.scene,impossible)
        too_many=copy.deepcopy(self.recipe)
        too_many["grounded_gait"]["steps"] *= 129
        with self.assertRaisesRegex(ValueError,"1-128 steps"):
            compile_acting(self.scene,too_many)
        bad_scene=copy.deepcopy(self.scene)
        bad_scene["layers"].append({"id":"grounded-sole-left"})
        with self.assertRaisesRegex(ValueError,"anchor ID"):
            compile_acting(bad_scene,self.recipe)

    def test_exact_toe_off_and_heel_strike_roll_landmarks(self):
        recipe=copy.deepcopy(self.recipe)
        right=recipe["grounded_gait"]["feet"]["right"]
        right.update(heel=[56,65],toe=[64,65])
        step=recipe["grounded_gait"]["steps"][0]
        step.update(roll={"toe_frames":2,"heel_frames":3,"toe_degrees":20,"heel_degrees":15},pitch=0)
        # Crouch enough during transition for the bounded rig.
        out=compile_acting(self.scene,recipe)
        rows={l["id"]:l for l in out["layers"]}
        tracks={n:Track(l.get("transform"),l.get("keyframes"),2) for n,l in rows.items()}
        for i in range(25):
            cache={}
            def world(n):
                if n not in cache:
                    l=rows[n];m=matrix(tracks[n].evaluate(i/12),l["pivot"])
                    cache[n]=multiply(world(l["parent"]),m) if l.get("parent") else m
                return cache[n]
            foot=world("right-foot")
            self.assertLess(math.dist(point(world("left-foot"),40,65),(40,65)),1e-6)
            if i<=2:
                self.assertLess(math.dist(point(foot,60,65),(60,65)),1e-6)
            if 2<=i<=4:
                self.assertLess(math.dist(point(foot,64,65),(64,65)),1e-6)
                self.assertLessEqual(point(foot,56,65)[1],65+1e-6)
            if 12<=i<=15:
                self.assertLess(math.dist(point(foot,56,65),(66,65)),1e-6)
                self.assertLessEqual(point(foot,64,65)[1],65+1e-6)
            if i>=15:
                self.assertLess(math.dist(point(foot,60,65),(70,65)),1e-6)
            if i==4:
                self.assertAlmostEqual(math.degrees(math.atan2(foot[1],foot[0])),20)
            if i==12:
                self.assertAlmostEqual(math.degrees(math.atan2(foot[1],foot[0])),-15)

    def test_roll_validation(self):
        recipe=copy.deepcopy(self.recipe)
        feet=recipe["grounded_gait"]["feet"]
        feet["right"].update(heel=[56,65],toe=[64,65])
        step=recipe["grounded_gait"]["steps"][0]
        step.update(roll={"toe_frames":2,"heel_frames":3,"toe_degrees":20,"heel_degrees":15})
        bad=copy.deepcopy(recipe);bad["grounded_gait"]["feet"]["right"]["heel"]=[56,66]
        with self.assertRaisesRegex(ValueError,"horizontal bind sole"):compile_acting(self.scene,bad)
        bad=copy.deepcopy(recipe);bad["grounded_gait"]["steps"][0]["roll"]["toe_frames"]=5
        with self.assertRaisesRegex(ValueError,"intervals"):compile_acting(self.scene,bad)
        bad=copy.deepcopy(recipe);bad["grounded_gait"]["steps"].append(
            {"foot":"left","start_frame":14,"end_frame":20,"point":[45,65],"lift":4,"pitch":0})
        with self.assertRaisesRegex(ValueError,"intervals"):compile_acting(self.scene,bad)
        bad=copy.deepcopy(recipe);del bad["grounded_gait"]["feet"]["right"]["toe"]
        with self.assertRaisesRegex(ValueError,"provided together"):compile_acting(self.scene,bad)
