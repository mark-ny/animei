"""Expand coordinated, frame-anchored face/body performance cues."""

from .core import EASINGS, fail, integer
from .dialogue import dialogue_grid, anchor_frame


def expand_performance(performance, layers, fps, frames):
    """Return ordinary pose beats and per-layer held expression cel schedules.

    Each shared cue locates a pose arrival on the frame grid. Artists can
    independently anticipate or delay facial drawings relative to that beat.
    This does not generate art, infer speech, or override mouth cue tracks.
    """
    if (not isinstance(performance, dict) or not {"states", "cues"} <= performance.keys()
            or set(performance)-{"states","cues","dialogue"}):
        fail("performance requires states and cues, optional dialogue")
    grid = dialogue_grid(performance["dialogue"], fps, frames) if "dialogue" in performance else None
    groups = performance["states"]
    if not isinstance(groups, dict) or not 1 <= len(groups) <= 100:
        fail("performance states needs 1-100 separate static layers")
    for layer_id, states in groups.items():
        if layer_id not in layers:
            fail("performance states must name existing layers")
        layer = layers[layer_id]
        if "asset" not in layer or any(k in layer for k in ("cels", "mouths", "mesh")):
            fail(f"{layer_id}: performance requires separate static artwork")
        if not isinstance(states, dict) or not 1 <= len(states) <= 32:
            fail(f"{layer_id}: expected 1-32 named expression states")
        if not all(isinstance(k, str) and k and isinstance(v, str) and v for k, v in states.items()):
            fail(f"{layer_id}: expression names and artwork paths must be nonempty text")
    events = performance["cues"]
    if not isinstance(events, list) or not 1 <= len(events) <= 999:
        fail("performance cues needs 1-999 cue objects")
    beats = []
    changes = {name: {} for name in groups}
    last = -1
    for cue in events:
        if not isinstance(cue, dict) or set(cue) - {"frame", "anchor", "pose", "blend_frames", "ease", "cels"}:
            fail("performance cue expects frame or dialogue anchor, optional pose/blend_frames/ease and cels")
        if "anchor" in cue:
            if grid is None or "frame" in cue:
                fail("dialogue anchor requires dialogue metadata and no absolute frame")
            frame = anchor_frame(cue["anchor"], grid, fps, frames)
        else:
            frame = integer(cue.get("frame"), "performance cue frame", 0, frames - 1)
        if frame <= last:
            fail("performance cue frames must increase strictly")
        last = frame
        if "pose" in cue:
            pose = cue["pose"]
            if not isinstance(pose, str) or not pose:
                fail("performance pose must be a name")
            blend = integer(cue.get("blend_frames", 0), "performance pose blend frames", 0, frame)
            easing = cue.get("ease", "smooth")
            if not isinstance(easing, str) or easing not in EASINGS:
                fail("performance pose ease invalid")
            beats.append({"at": frame/fps, "pose": pose, "blend": blend/fps, "ease": easing})
        elif {"blend_frames", "ease"} & cue.keys():
            fail("performance blend/ease requires a pose")
        cels = cue.get("cels", {})
        if not isinstance(cels, dict) or set(cels) - groups.keys():
            fail("performance cue cels must name registered expression layers")
        if "pose" not in cue and not cels:
            fail("performance cue has no pose or expression")
        for name, event in cels.items():
            if not isinstance(event, dict) or set(event) - {"state", "offset_frames"}:
                fail("performance cel event needs state and optional offset_frames")
            state = event.get("state")
            if not isinstance(state,str) or state not in groups[name]:
                fail(f"{name}: unknown expression state")
            offset = integer(event.get("offset_frames", 0), "performance expression offset", -120, 120)
            at = frame + offset
            if not 0 <= at < frames:
                fail(f"{name}: expression offset leaves shot")
            if at in changes[name]:
                fail(f"{name}: colliding expression cues at frame {at}")
            changes[name][at] = groups[name][state]
    schedules = {}
    for name, events in changes.items():
        if not events:
            continue
        active = layers[name]["asset"]
        cels = [{"t": 0, "asset": events.get(0, active)}]
        active = cels[0]["asset"]
        for frame, asset in sorted(events.items()):
            if frame and asset != active:
                cels.append({"t": frame/fps, "asset": asset})
                active = asset
        if len(cels) > 1000:
            fail(f"{name}: too many expression cels")
        schedules[name] = cels
    return beats, schedules
