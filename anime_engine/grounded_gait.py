"""Author a stance/swing phrase with sole position AND foot orientation."""
import math

from .core import ease, fail, integer, number
from .gait import gait_contacts
from .contacts import _xy


def grounded_gait(scene, spec, fps, frames):
    """Build ordinary independent anchor controls and FK grip constraints.

    An artist supplies a sole landmark and bend direction for each fixed-length
    chain. At least one sole stays planted during every swing. Pitch is an
    authored swing envelope, not a dynamics, automatic walk, or ground solver.
    """
    if spec is None:
        return []
    if not isinstance(spec, dict) or set(spec) != {"feet", "steps"}:
        fail("grounded_gait requires feet and steps")
    feet = spec["feet"]
    if not isinstance(feet, dict) or set(feet) != {"left", "right"}:
        fail("grounded_gait feet requires left and right")
    existing = {l["id"] for l in scene["layers"]}
    legacy = {"feet": {}, "steps": []}
    grips = []
    pitches = {"left": [], "right": []}
    roll_geometry = {}
    anchors = {}
    for side, foot in feet.items():
        required={"thigh", "shin", "foot", "sole", "point", "bend", "joint_limits"}
        if not isinstance(foot, dict) or not required<=set(foot)<=required|{"heel","toe"}:
            fail("grounded_gait foot needs thigh, shin, foot, sole, point, bend, joint_limits")
        ident = f"grounded-sole-{side}"
        if ident in existing:
            fail("grounded_gait anchor ID already exists")
        xy = _xy(foot["point"], "grounded_gait initial point")
        legacy["feet"][side] = {"target": ident, "point": list(xy)}
        anchors[side]=xy
        if ("heel" in foot)!=("toe" in foot):
            fail("grounded_gait optional heel and toe must be provided together")
        if "heel" in foot:
            sole=_xy(foot["sole"],"grounded heel/toe sole")
            heel=_xy(foot["heel"],"grounded heel");toe=_xy(foot["toe"],"grounded toe")
            if not (abs(heel[1]-sole[1])<1e-7 and abs(toe[1]-sole[1])<1e-7
                    and min(heel[0],toe[0])<sole[0]<max(heel[0],toe[0])):
                fail("heel/sole/toe must form an ordered horizontal bind sole")
            roll_geometry[side]=((heel[0]-sole[0],0.),(toe[0]-sole[0],0.),
                                 1 if toe[0]>heel[0] else -1)
        grips.append({
            "upper": foot["thigh"], "lower": foot["shin"], "hand": foot["foot"],
            "follow": {"layer": ident, "point": [0, 0]}, "hand_point": foot["sole"],
            "orientation_offset": 0, "bend": foot["bend"], "start_frame": 0,
            "end_frame": frames, "fade_in_frames": 0, "fade_out_frames": 0,
            "joint_limits": foot["joint_limits"],
        })
    if not isinstance(spec["steps"], list) or not 1 <= len(spec["steps"]) <= 128:
        fail("grounded_gait expects 1-128 steps")
    previous_full_end=0
    for step in spec["steps"]:
        required={"foot","start_frame","end_frame","point","lift","pitch"}
        if not isinstance(step, dict) or not required<=set(step)<=required|{"roll"}:
            fail("grounded_gait step needs foot/start_frame/end_frame/point/lift/pitch")
        side = step["foot"]
        if not isinstance(side, str) or side not in feet:
            fail("grounded_gait step foot must be left or right")
        a = integer(step["start_frame"], "swing start", 0, frames)
        b = integer(step["end_frame"], "swing end", 0, frames)
        pitch = number(step["pitch"], "swing pitch", -60, 60)
        legacy["steps"].append({"foot": side, "start": a/fps, "end": b/fps,
                                "point": step["point"], "lift": step["lift"]})
        dest=_xy(step["point"],"grounded landing point")
        lift=number(step["lift"],"grounded swing lift",.01,4096)
        toe_frames=heel_frames=0
        toe_angle=heel_angle=0.
        if "roll" in step:
            roll=step["roll"]
            if side not in roll_geometry or not isinstance(roll,dict) or set(roll)!={"toe_frames","heel_frames","toe_degrees","heel_degrees"}:
                fail("grounded roll requires heel/toe geometry and toe_frames/heel_frames/toe_degrees/heel_degrees")
            toe_frames=integer(roll["toe_frames"],"toe roll frames",1,120)
            heel_frames=integer(roll["heel_frames"],"heel roll frames",1,120)
            direction=roll_geometry[side][2]
            toe_angle=direction*number(roll["toe_degrees"],"toe roll degrees",.1,35)
            heel_angle=-direction*number(roll["heel_degrees"],"heel roll degrees",.1,35)
        if a-toe_frames<previous_full_end or b+heel_frames>frames:
            fail("grounded swing/roll intervals must be ordered, nonoverlapping and within shot")
        previous_full_end=b+heel_frames
        pitches[side].append((a,b,pitch,anchors[side],dest,lift,toe_frames,heel_frames,toe_angle,heel_angle))
        anchors[side]=dest
    # Existing validated gait paths provide ordered, non-overlapping swings.
    for side, path in zip(("left", "right"), gait_contacts(legacy, fps, frames)):
        keys = []
        for i, row in enumerate(path["path"]):
            rotation = 0.
            xy=row["point"]
            for a,b,pitch,start,dest,lift,tf,hf,ta,ha in pitches[side]:
                if not a-tf<=i<=b+hf:continue
                if tf:
                    heel,toe,_=roll_geometry[side]
                    def around(flat,offset,angle):
                        rad=math.radians(angle)
                        c,s=math.cos(rad),math.sin(rad)
                        x,y=offset
                        return (flat[0]+x-c*x+s*y,flat[1]+y-s*x-c*y)
                    if i<=a:
                        rotation=ta*ease("smooth",(i-a+tf)/tf)
                        xy=around(start,toe,rotation)
                    elif i>=b:
                        rotation=ha*(1-ease("smooth",(i-b)/hf))
                        xy=around(dest,heel,rotation)
                    else:
                        u=(i-a)/(b-a);q=ease("smooth",u);arc=16*u*u*(1-u)*(1-u)
                        rotation=ta+(ha-ta)*q+pitch*arc
                        start_roll=around(start,toe,ta);end_roll=around(dest,heel,ha)
                        xy=(start_roll[0]+(end_roll[0]-start_roll[0])*q,
                            start_roll[1]+(end_roll[1]-start_roll[1])*q-lift*arc)
                    if abs(rotation)>60:fail("combined swing/roll pitch exceeds 60 degrees")
                else:
                    u=(i-a)/(b-a)
                    rotation=pitch*16*u*u*(1-u)*(1-u)
                break
            keys.append({"t": row["t"], "x": xy[0], "y": xy[1],
                         "rotation": rotation, "ease": "linear"})
        scene["layers"].append({"id": path["target"], "pivot": [0, 0],
                                "transform": {"x": keys[0]["x"], "y": keys[0]["y"]},
                                "keyframes": keys})
    return grips
