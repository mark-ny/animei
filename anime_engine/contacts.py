"""Bake world-space contact pins into ordinary local IK target keys.

This is an offline, frame-sampled authoring operation. The rendered schema,
runtime IK solver, and original input tracks are unchanged.
"""
from __future__ import annotations

import bisect
import math

from .core import EASINGS, IDENTITY, Track, ease, fail, integer, matrix, multiply, number
from .rig import IK, inv_affine, point


def _frame(value, name, fps, frames):
    seconds = number(value, name, 0, frames / fps)
    i = round(seconds * fps)
    if abs(seconds * fps - i) > 1e-7:
        fail(f"{name}: use frame-aligned seconds (n / {fps})")
    return i


def _xy(value, name, bound=1000000):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        fail(f"{name} must be [x,y]")
    return tuple(number(v, name, -bound, bound) for v in value)


def _path(value, start, end, fps, frames):
    if not isinstance(value, list) or not 2 <= len(value) <= 2048:
        fail("contact path: expected 2-2048 keyframes")
    keys = []
    for key in value:
        if not isinstance(key, dict) or set(key) - {"t", "point", "ease"}:
            fail("contact path key: expected t, point and optional ease")
        i = _frame(key.get("t"), "contact path time", fps, frames)
        if not start <= i <= end or keys and i <= keys[-1][0]:
            fail("contact path keys must increase strictly within the interval")
        easing = key.get("ease", "linear")
        # A hard hold followed by a jump would disconnect a moving pen.
        if not isinstance(easing, str) or easing not in EASINGS - {"hold"}:
            fail("contact path needs continuous easing (no hold)")
        keys.append((i, _xy(key.get("point"), "contact path point"), easing))
    if keys[0][0] != start or keys[-1][0] != end:
        fail("contact path must span the full start/end interval")
    return keys


def _path_at(keys, i):
    j = bisect.bisect_right(keys, i, key=lambda key: key[0]) - 1
    if j == len(keys) - 1:
        return keys[j][1]
    a, p, _ = keys[j]
    b, q, mode = keys[j+1]
    w = ease(mode, (i-a)/(b-a))
    return tuple(u + (v-u)*w for u, v in zip(p, q))


def bake_contacts(scene, contacts):
    """Modify an already copied/compiled scene, leaving its other tracks intact.

    Contacts pin a two-bone IK endpoint or a target-local prop landmark
    to a static or moving path in scene (not camera) space, or a point
    attached to an independently animated reference layer.
    The caller is responsible for validating asset paths and image geometry.
    """
    if not isinstance(contacts, list) or len(contacts) > 128:
        fail("contacts: expected array of at most 128 entries")
    if not contacts:
        return
    fps = integer(scene["canvas"].get("fps", 24), "fps", 1, 60)
    duration = number(scene["canvas"]["duration"], "duration", 1 / fps, 300)
    frames = round(duration * fps)
    duration = frames / fps
    # Match Track's key budget and reject excessive work before dense baking.
    if frames + 1 > 10000:
        fail("contact bake exceeds the 10,000 keyframe budget; split the shot")

    ids = {}
    source = {}
    for layer in scene["layers"]:
        ident = layer["id"]
        if ident in ids:
            fail("contact rig: duplicate layer")
        pivot = layer.get("pivot", [0, 0])
        if not isinstance(pivot, (list, tuple)) or len(pivot) != 2:
            fail("contact rig: pivot needs two coordinates")
        ids[ident] = {
            "id": ident, "parent": layer.get("parent"),
            "pivot": tuple(number(v, "pivot") for v in pivot),
            "track": Track(layer.get("transform"), layer.get("keyframes"), duration),
        }
        source[ident] = layer

    depths = {}
    for ident in ids:
        path = set()
        node = ident
        while node is not None:
            if node not in ids or node in path:
                fail("contact rig: parent cycle or missing parent")
            path.add(node)
            node = ids[node]["parent"]
        depths[ident] = len(path)

    specs = scene.get("ik", [])
    if not isinstance(specs, list) or len(specs) > 16:
        fail("invalid IK constraint count")
    chains = []
    controlled = set()
    by_target = {}
    for spec in specs:
        chain = IK(spec, ids)
        bones = {chain.upper, chain.lower}
        if bones & controlled:
            fail("overlapping IK chains")
        controlled.update(bones)
        chains.append(chain)
        by_target.setdefault(chain.target, []).append(chain)

    intervals = {}
    for contact in contacts:
        if not isinstance(contact, dict) or set(contact) - {
            "target", "start", "end", "point", "fade_in", "fade_out", "offset", "path", "follow", "joint_limits"
        }:
            fail("contact: expected target, start, end, optional point/path/follow/offset/fade_in/fade_out/joint_limits")
        name = contact.get("target")
        if not isinstance(name, str) or len(by_target.get(name, [])) != 1:
            fail("contact target must identify exactly one existing IK chain")
        if name in controlled:
            fail(f"{name}: contact target cannot also be an IK bone")
        start = _frame(contact.get("start"), "contact start", fps, frames)
        end = _frame(contact.get("end"), "contact end", fps, frames)
        if start >= end or start == frames:
            fail("contact end must be after start")
        incoming = _frame(contact.get("fade_in", 0), "contact fade_in", fps, frames)
        outgoing = _frame(contact.get("fade_out", 0), "contact fade_out", fps, frames)
        if incoming + outgoing >= end - start:
            fail("contact fades must leave a nonzero fully locked interval")
        if sum(k in contact for k in ("point", "path", "follow")) > 1:
            fail("contact point, path and follow are mutually exclusive")
        follow = None
        if "follow" in contact:
            spec = contact["follow"]
            if not isinstance(spec, dict) or set(spec) != {"layer", "point"}:
                fail("contact follow requires layer and point")
            ref = spec["layer"]
            if not isinstance(ref, str) or ref not in ids:
                fail("contact follow layer must exist")
            # Prevent circular and order-dependent anchor feedback. The
            # reference may belong to a normally animated hierarchy.
            node = ref
            while node is not None:
                if node in controlled or node in by_target:
                    fail("contact follow reference must be independent of IK bones and targets")
                node = ids[node]["parent"]
            follow = (ref, _xy(spec["point"], "contact follow point"))
        limits = {}
        if "joint_limits" in contact:
            raw = contact["joint_limits"]
            if not isinstance(raw, dict) or not raw or set(raw) - {"upper", "lower"}:
                fail("contact joint_limits expects upper and/or lower angle ranges")
            for joint, value in raw.items():
                lo, hi = _xy(value, "contact joint angle range", 360)
                if lo > hi:
                    fail("contact joint angle range must increase")
                limits[joint] = (lo, hi)
        anchor = _xy(contact["point"], "contact point") if "point" in contact else None
        offset = _xy(contact.get("offset", [0, 0]), "contact offset", 100000)
        path = _path(contact["path"], start, end, fps, frames) if "path" in contact else None
        intervals.setdefault(name, []).append({
            "start": start, "end": end, "fade_in": incoming,
            "fade_out": outgoing, "captured": anchor, "offset": offset, "path": path,
            "follow": follow, "limits": limits,
        })

    # Ascending tree depth means a shoulder/hip controlled by another locked
    # chain is solved first. Targets share their chains' upper-parent by IK's
    # invariant, so same-depth chains cannot be ancestors of one another.
    targets = sorted(intervals, key=lambda n: (depths[n], n))
    keys_by_target = {}
    for name in targets:
        entries = intervals[name]
        entries.sort(key=lambda e: e["start"])
        if any(a["end"] >= b["start"] for a, b in zip(entries, entries[1:])):
            fail(f"{name}: contact intervals overlap (endpoints are inclusive)")
        unrelated = [
            {k: v for k, v in key.items() if k not in ("x", "y")}
            for key in source[name].get("keyframes", [])
        ]
        unrelated = [key for key in unrelated if key.keys() - {"t", "ease"}]
        if frames + 1 + len(unrelated) > 10000:
            fail(f"{name}: contact bake exceeds the 10,000 keyframe budget; split the shot")
        keys_by_target[name] = unrelated

    def world(ident, locals_, cache):
        if ident is None:
            return IDENTITY
        if ident not in cache:
            node = ids[ident]
            parent = world(node["parent"], locals_, cache)
            cache[ident] = multiply(parent, matrix(locals_[ident], node["pivot"]))
        return cache[ident]

    cursors = dict.fromkeys(targets, 0)
    for i in range(frames + 1):
        t = i / fps
        locals_ = {name: node["track"].evaluate(t) for name, node in ids.items()}
        for chain in chains:
            chain.apply(locals_)
        cache = {}
        for name in targets:
            entries = intervals[name]
            cursor = cursors[name]
            while cursor < len(entries) and entries[cursor]["end"] < i:
                cursor += 1
            cursors[name] = cursor
            tr = locals_[name]
            if cursor < len(entries):
                pin = entries[cursor]
                if pin["start"] <= i <= pin["end"]:
                    parent = world(ids[name]["parent"], locals_, cache)
                    # The grip's local rotation/scale is still authored. A
                    # zero-translation target matrix maps its nib/landmark
                    # offset into the IK chain parent's coordinates.
                    dx, dy = point(matrix({**tr, "x": 0., "y": 0.}), *pin["offset"])
                    if pin["follow"] is not None:
                        ref, local_point = pin["follow"]
                        anchor = point(world(ref, locals_, cache), *local_point)
                    elif pin["path"] is not None:
                        anchor = _path_at(pin["path"], i)
                    else:
                        if i == pin["start"] and pin["captured"] is None:
                            pin["captured"] = point(parent, tr["x"] + dx, tr["y"] + dy)
                        anchor = pin["captured"]
                    weight = 1.
                    if pin["fade_in"]:
                        weight = min(weight, (i - pin["start"]) / pin["fade_in"])
                    if pin["fade_out"]:
                        weight = min(weight, (pin["end"] - i) / pin["fade_out"])
                    weight = ease("smooth", weight)
                    if weight:
                        x, y = point(inv_affine(parent), *anchor)
                        tr["x"] += (x - dx - tr["x"]) * weight
                        tr["y"] += (y - dy - tr["y"]) * weight
                        chain = by_target[name][0]
                        if weight == 1.:
                            u = locals_[chain.upper]
                            dist = math.hypot(tr["x"] - u["x"], tr["y"] - u["y"])
                            # The existing IK solver intentionally clamps
                            # unreachable targets. A contact must not silently
                            # slide, so reject pins outside the physical reach.
                            if dist < abs(chain.a - chain.b) - 1e-6 or dist > chain.a + chain.b + 1e-6:
                                fail(f"{name}: unreachable locked contact at frame {i} ({t:.6g}s); adjust the body or anchor")
                        chain.apply(locals_)
                        # Limits apply throughout weighted contact, including
                        # approach/release. Fail rather than clamp and break
                        # the endpoint lock. Angles use IK's local convention.
                        for joint, (lo, hi) in pin["limits"].items():
                            angle = locals_[getattr(chain, joint)]["rotation"]
                            if not lo - 1e-6 <= angle <= hi + 1e-6:
                                fail(f"{name}: {joint} joint angle {angle:.4g} outside [{lo:g}, {hi:g}] at frame {i}")
                        # A changed target/bone can affect descendants.
                        cache.clear()
                        if weight == 1.:
                            tip = point(world(chain.lower, locals_, cache), chain.b, 0.)
                            wrist = point(parent, tr["x"], tr["y"])
                            # Verify from the actual solved wrist, not merely
                            # the requested target (unreachable IK clamps).
                            a, b, c, d, _, _ = parent
                            landmark = (tip[0] + a*dx + c*dy, tip[1] + b*dx + d*dy)
                            if math.dist(tip, wrist) > 1e-3:
                                fail(f"{name}: locked endpoint misses wrist target at frame {i}")
                            if math.dist(landmark, anchor) > 1e-3:
                                fail(f"{name}: locked landmark misses anchor at frame {i}; adjust the pose or scale")

            keys_by_target[name].append(
                {"t": t, "x": tr["x"], "y": tr["y"], "ease": "linear"}
            )

    for name, keys in keys_by_target.items():
        keys.sort(key=lambda key: key["t"])
        Track(source[name].get("transform"), keys, duration)
        source[name]["keyframes"] = keys
