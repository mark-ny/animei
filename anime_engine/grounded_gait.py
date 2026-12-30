"""Author a stance/swing phrase with sole position AND foot orientation."""
from .core import fail, integer, number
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
    for side, foot in feet.items():
        if not isinstance(foot, dict) or set(foot) != {
            "thigh", "shin", "foot", "sole", "point", "bend", "joint_limits"
        }:
            fail("grounded_gait foot needs thigh, shin, foot, sole, point, bend, joint_limits")
        ident = f"grounded-sole-{side}"
        if ident in existing:
            fail("grounded_gait anchor ID already exists")
        xy = _xy(foot["point"], "grounded_gait initial point")
        legacy["feet"][side] = {"target": ident, "point": list(xy)}
        grips.append({
            "upper": foot["thigh"], "lower": foot["shin"], "hand": foot["foot"],
            "follow": {"layer": ident, "point": [0, 0]}, "hand_point": foot["sole"],
            "orientation_offset": 0, "bend": foot["bend"], "start_frame": 0,
            "end_frame": frames, "fade_in_frames": 0, "fade_out_frames": 0,
            "joint_limits": foot["joint_limits"],
        })
    if not isinstance(spec["steps"], list) or not 1 <= len(spec["steps"]) <= 128:
        fail("grounded_gait expects 1-128 steps")
    for step in spec["steps"]:
        if not isinstance(step, dict) or set(step) != {
            "foot", "start_frame", "end_frame", "point", "lift", "pitch"
        }:
            fail("grounded_gait step needs foot/start_frame/end_frame/point/lift/pitch")
        side = step["foot"]
        if not isinstance(side, str) or side not in feet:
            fail("grounded_gait step foot must be left or right")
        a = integer(step["start_frame"], "swing start", 0, frames)
        b = integer(step["end_frame"], "swing end", 0, frames)
        pitch = number(step["pitch"], "swing pitch", -60, 60)
        legacy["steps"].append({"foot": side, "start": a/fps, "end": b/fps,
                                "point": step["point"], "lift": step["lift"]})
        pitches[side].append((a, b, pitch))
    # Existing validated gait paths provide ordered, non-overlapping swings.
    for side, path in zip(("left", "right"), gait_contacts(legacy, fps, frames)):
        keys = []
        for i, row in enumerate(path["path"]):
            rotation = 0.
            for a, b, pitch in pitches[side]:
                if a <= i <= b:
                    u = (i-a)/(b-a)
                    rotation = pitch*16*u*u*(1-u)*(1-u)
                    break
            keys.append({"t": row["t"], "x": row["point"][0], "y": row["point"][1],
                         "rotation": rotation, "ease": "linear"})
        scene["layers"].append({"id": path["target"], "pivot": [0, 0],
                                "transform": {"x": keys[0]["x"], "y": keys[0]["y"]},
                                "keyframes": keys})
    return grips
