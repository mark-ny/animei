"""Bake world-space contact pins into ordinary local IK target keys.

This is an offline, frame-sampled authoring operation. The rendered schema,
runtime IK solver, and original input tracks are unchanged.
"""
from __future__ import annotations

import math

from .core import IDENTITY, Track, ease, fail, integer, matrix, multiply, number
from .rig import IK, inv_affine, point


def _frame(value, name, fps, frames):
    seconds = number(value, name, 0, frames / fps)
    i = round(seconds * fps)
    if abs(seconds * fps - i) > 1e-7:
        fail(f"{name}: use frame-aligned seconds (n / {fps})")
    return i


def bake_contacts(scene, contacts):
    """Modify an already copied/compiled scene, leaving its other tracks intact.

    Contacts pin the two-bone IK chain endpoint in scene (not camera) space.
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
            "target", "start", "end", "point", "fade_in", "fade_out"
        }:
            fail("contact: expected target, start, end, optional point/fade_in/fade_out")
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
        anchor = contact.get("point")
        if "point" in contact:
            if not isinstance(anchor, (list, tuple)) or len(anchor) != 2:
                fail("contact point must be [x,y] in scene pixels")
            anchor = tuple(number(v, "contact point", -1000000, 1000000) for v in anchor)
        intervals.setdefault(name, []).append({
            "start": start, "end": end, "fade_in": incoming,
            "fade_out": outgoing, "anchor": anchor, "captured": anchor,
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
                    # A captured anchor uses the authored target position at
                    # the start of the interval, before modifying its track.
                    if i == pin["start"] and pin["captured"] is None:
                        pin["captured"] = point(parent, tr["x"], tr["y"])
                    anchor = pin["captured"]
                    weight = 1.
                    if pin["fade_in"]:
                        weight = min(weight, (i - pin["start"]) / pin["fade_in"])
                    if pin["fade_out"]:
                        weight = min(weight, (pin["end"] - i) / pin["fade_out"])
                    weight = ease("smooth", weight)
                    if weight:
                        x, y = point(inv_affine(parent), *anchor)
                        tr["x"] += (x - tr["x"]) * weight
                        tr["y"] += (y - tr["y"]) * weight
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
                        # A changed target/bone can affect descendants.
                        cache.clear()
                        if weight == 1.:
                            tip = point(world(chain.lower, locals_, cache), chain.b, 0.)
                            if math.hypot(tip[0] - anchor[0], tip[1] - anchor[1]) > 1e-3:
                                fail(f"{name}: locked endpoint misses anchor at frame {i}; adjust the pose or scale")

            keys_by_target[name].append(
                {"t": t, "x": tr["x"], "y": tr["y"], "ease": "linear"}
            )

    for name, keys in keys_by_target.items():
        keys.sort(key=lambda key: key["t"])
        Track(source[name].get("transform"), keys, duration)
        source[name]["keyframes"] = keys
