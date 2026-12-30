"""Compile bilateral stance/swing phrases to existing world-space contact paths."""
from __future__ import annotations

from .contacts import _frame, _xy
from .core import fail, integer, number, ease


def gait_contacts(gait, fps, frames):
    """Return two full-shot contact paths; at least one foot always supports.

    Locations are authored world coordinates, not inferred from a character or
    terrain. A two-link IK contact solver validates them after pose composition.
    """
    if gait is None:
        return []
    fps = integer(fps, "fps", 1, 60)
    if not isinstance(gait, dict) or set(gait) != {"feet", "steps"}:
        fail("gait needs feet and steps")
    if frames > 2047:
        fail("gait exceeds 2,048 path samples; split the shot")
    feet = gait["feet"]
    if not isinstance(feet, dict) or set(feet) != {"left", "right"}:
        fail("gait feet needs left and right")
    anchors, targets = {}, {}
    for side, spec in feet.items():
        if not isinstance(spec, dict) or set(spec) != {"target", "point"}:
            fail("gait foot needs target and point")
        name = spec["target"]
        if not isinstance(name, str) or not name:
            fail("gait foot target must be a layer ID")
        targets[side] = name
        anchors[side] = _xy(spec["point"], "gait initial point")
    if targets["left"] == targets["right"]:
        fail("gait foot targets must be different")
    steps = gait["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 128:
        fail("gait expects 1-128 steps")

    by_side = {"left": [], "right": []}
    previous_end = 0
    for row in steps:
        if not isinstance(row, dict) or set(row) != {"foot", "start", "end", "point", "lift"}:
            fail("gait step requires foot, start, end, point and lift")
        side = row["foot"]
        if not isinstance(side, str) or side not in feet:
            fail("gait step foot must be left or right")
        begin = _frame(row["start"], "gait start", fps, frames)
        end = _frame(row["end"], "gait end", fps, frames)
        if begin < previous_end:
            fail("gait swings must be ordered and nonoverlapping; keep one sole planted")
        if end - begin < 2:
            fail("gait swing needs at least two frames")
        previous_end = end
        dest = _xy(row["point"], "gait landing point")
        lift = number(row["lift"], "gait lift", 0.01, 4096)
        by_side[side].append((begin, end, dest, lift))

    out = []
    for side in ("left", "right"):
        start = anchors[side]
        steps = by_side[side]
        j = 0
        path = []
        for i in range(frames + 1):
            while j < len(steps) and i > steps[j][1]:
                start = steps[j][2]
                j += 1
            p = start
            if j < len(steps):
                a, b, dest, lift = steps[j]
                if a <= i <= b:
                    t = (i-a)/(b-a)
                    w = ease("smooth", t)
                    # Quartic lift peaks at 1/2, has zero velocity at both
                    # takeoff/touchdown, and is exactly zero at the ends.
                    arc = 16*t*t*(1-t)*(1-t)
                    p = (start[0]+(dest[0]-start[0])*w,
                         start[1]+(dest[1]-start[1])*w-lift*arc)
            path.append({"t": i/fps, "point": list(p), "ease": "linear"})
        out.append({"target": targets[side], "start": 0, "end": frames/fps, "path": path})
    return out
