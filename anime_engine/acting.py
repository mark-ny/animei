"""Compile reusable acting poses and restrained secondary motion into a v1 scene.

The renderer remains unchanged; authored transform tracks and lip cues stay intact.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
from pathlib import Path
import tempfile

from .core import DEFAULT, EASINGS, MAX_FILE, Scene, Track, fail, integer, number, read_json


def _mapping(value, name):
    if not isinstance(value, dict):
        fail(f"{name}: expected object")
    return value


def _array(value, name, limit):
    if not isinstance(value, list) or len(value) > limit:
        fail(f"{name}: expected array of at most {limit} entries")
    return value


def _fields(value, allowed, name):
    _mapping(value, name)
    if value.keys() - allowed:
        fail(f"{name}: unknown field(s): {', '.join(sorted(value.keys() - allowed))}")


def _bake_blinks(layers, entries, frames, fps):
    """Compile artist-drawn eyelid poses into held cel switches at exact frames."""
    for item in _array(entries, "blinks", 100):
        _fields(item, {"layer", "half", "closed", "events"}, "blink group")
        name = item.get("layer")
        if not isinstance(name, str) or name not in layers:
            fail("blink group requires an existing layer")
        layer = layers[name]
        if "asset" not in layer or any(k in layer for k in ("mesh", "mouths", "cels")):
            fail(f"{name}: blink layer must be a separate static asset (no mesh, mouth or cel schedule)")
        opened, half, closed = layer["asset"], item.get("half"), item.get("closed")
        if not all(isinstance(x, str) and x for x in (opened, half, closed)):
            fail(f"{name}: open, half and closed eye asset paths are required")
        if len({opened, half, closed}) != 3:
            fail(f"{name}: eye artwork paths must be distinct")
        events = _array(item.get("events"), "blink events", 249)
        if not events:
            fail("blink events cannot be empty")
        cels = [{"t": 0, "asset": opened}]
        last_end = 0
        for event in events:
            _fields(event, {"frame", "close_frames", "hold_frames", "open_frames"}, "blink event")
            start = integer(event.get("frame"), "blink start frame", 1, frames-1)
            close = integer(event.get("close_frames", 1), "blink close frames", 1, 60)
            hold = integer(event.get("hold_frames", 1), "blink hold frames", 1, 60)
            opening = integer(event.get("open_frames", 2), "blink open frames", 1, 60)
            end = start + close + hold + opening
            if start <= last_end:
                fail(f"{name}: blink events must be ordered with at least one open frame between")
            if end >= frames:
                fail(f"{name}: blink must finish within the shot with an open frame")
            for frame, asset in ((start,half), (start+close,closed),
                                 (start+close+hold,half), (end,opened)):
                cels.append({"t":frame/fps,"asset":asset})
            last_end = end
        layer.pop("asset")
        layer["cels"] = cels


def compile_acting(scene, recipe):
    """Return a new renderable scene dict without changing scene or recipe.

    Poses are absolute local transforms. Unspecified channels retain their previous
    values. Secondary motion is additive and evaluated over the existing curve.
    Optional contact pins are baked into existing IK target tracks.
    Drawn eyelid states are compiled to frame-aligned held cels.
    """
    _fields(recipe, {"version", "poses", "beats", "secondary", "contacts", "blinks", "gait", "performance", "inbetweens", "camera_framing", "grip_mounts", "fk_grips", "grounded_gait"}, "acting recipe")
    if recipe.get("version") != 1:
        fail("acting recipe version must be 1")
    scene = copy.deepcopy(scene)
    canvas = scene["canvas"]
    fps = canvas.get("fps", 24)
    frames = round(canvas["duration"] * fps)
    duration = frames / fps
    layers = {layer["id"]: layer for layer in scene["layers"]}
    tracks = {name: Track(layer.get("transform"), layer.get("keyframes"), duration)
              for name, layer in layers.items()}
    poses = _mapping(recipe.get("poses", {}), "poses")
    if len(poses)>128:
        fail("at most 128 named poses")
    for pose, entries in poses.items():
        for name, values in _mapping(entries, f"pose {pose}").items():
            if name not in layers:
                fail(f"unknown pose layer: {name}")
            Track(_mapping(values, f"pose {pose}/{name}"), duration=duration)

    ik_controlled = {chain[j] for chain in scene.get("ik", []) for j in ("upper", "lower")}

    def check_control(name, prop):
        if prop not in DEFAULT:
            fail(f"unknown transform channel {prop}")
        if name in ik_controlled and prop == "rotation":
            fail(f"{name}: animate the IK target, not the constrained rotation")
        if "weights" in layers[name].get("mesh", {}):
            fail(f"{name}: animate the skin's bones, not its layer")

    beats = _array(recipe.get("beats", []), "beats", 2000)
    schedules = {}
    if "performance" in recipe:
        from .performance import expand_performance
        extra, schedules = expand_performance(recipe["performance"], layers, fps, frames)
        # Existing authored beats still must be ordered. Do not silently sort
        # invalid input or exceed the ordinary beat budget.
        for i, beat in enumerate(beats):
            _mapping(beat, "beat")
            at = number(beat.get("at"), "beat at", 0, duration)
            if i and at <= beats[i-1]["at"]:
                fail("beats must have strictly increasing times")
        beats = sorted([*beats, *extra], key=lambda beat:beat["at"])
        _array(beats, "combined beats", 2000)
    pose_keys = {}
    last_beat = -1
    for beat in beats:
        _fields(beat, {"at", "pose", "blend", "ease"}, "beat")
        at = number(beat.get("at"), "beat at", 0, duration)
        if at <= last_beat:
            fail("beats must have strictly increasing times")
        last_beat = at
        pose_name = beat.get("pose")
        if not isinstance(pose_name,str) or pose_name not in poses:
            fail(f"unknown pose: {pose_name}")
        blend = number(beat.get("blend", 0), "beat blend", 0, at)
        easing = beat.get("ease", "smooth")
        if not isinstance(easing,str) or easing not in EASINGS:
            fail("unknown beat easing")
        for name, values in poses[pose_name].items():
            for prop, target in values.items():
                check_control(name, prop)
                if any(prop in key for key in layers[name].get("keyframes", [])):
                    fail(f"{name}.{prop}: pose would replace authored keyframes")
                channel = pose_keys.setdefault((name, prop), [(0.0, tracks[name].base[prop], "linear")])
                start = at - blend
                previous = channel[-1]
                if start < previous[0] - 1e-9:
                    fail(f"{name}.{prop}: overlapping pose blends")
                if blend:
                    if start > previous[0] + 1e-9:
                        channel.append((start, previous[1], "hold"))
                    channel.append((at, target, easing))
                elif at == 0:
                    channel[0] = (0.0, target, "linear")
                else:
                    channel.append((at, target, "hold"))

    oscillators = {}
    for item in _array(recipe.get("secondary", []), "secondary", 128):
        _fields(item, {"layer", "channel", "amplitude", "period", "phase", "start", "end", "fade"}, "secondary")
        name, prop = item.get("layer"), item.get("channel")
        if not isinstance(name,str) or name not in layers:
            fail(f"unknown secondary layer: {name}")
        if not isinstance(prop,str):
            fail("secondary channel must be a string")
        check_control(name, prop)
        amp = number(item.get("amplitude"), "amplitude", -10000, 10000)
        period = number(item.get("period"), "period", 2/fps, 300)
        phase = number(item.get("phase", 0), "phase", -3600, 3600)
        start = number(item.get("start", 0), "start", 0, duration)
        end = number(item.get("end", duration), "end", start, duration)
        if end <= start:
            fail("secondary end must be after start")
        fade = number(item.get("fade", 0), "fade", 0, (end-start)/2)
        oscillators.setdefault((name,prop), []).append((amp,period,phase,start,end,fade))

    for name, layer in layers.items():
        affected = {prop for node, prop in pose_keys.keys() | oscillators.keys() if node == name}
        if not affected:
            continue
        # Strip only affected channels. Keep every authored unrelated key and its easing.
        keys = [{k:v for k,v in key.items() if k not in affected}
                for key in layer.get("keyframes", [])]
        keys = [k for k in keys if k.keys()-{"t","ease"}]
        sparse = []
        for prop in sorted(affected):
            for t,value,mode in pose_keys.get((name,prop), []):
                sparse.append({"t":t, prop:value, "ease":mode})
        composed = Track(layer.get("transform"), [*layer.get("keyframes", []), *sparse], duration)
        # Rebuild oscillator channels at frame boundaries. Other channels remain sparse.
        dense_props = {prop for prop in affected if (name,prop) in oscillators}
        final = [{k:v for k,v in key.items() if k not in dense_props}
                 for key in [*keys,*sparse]]
        final = [k for k in final if k.keys()-{"t","ease"}]
        if dense_props:
            if frames + len(final) + 1 > 10000:
                fail(f"{name}: secondary motion exceeds the 10,000 keyframe budget; split the shot")
            for i in range(frames+1):
                t = i/fps
                values = composed.evaluate(t)
                frame = {"t":t, "ease":"linear"}
                for prop in sorted(dense_props):
                    v = values[prop]
                    for amp,period,phase,start,end,fade in oscillators[(name,prop)]:
                        if start <= t <= end:
                            s = min(1., (t-start)/fade, (end-t)/fade) if fade else 1.
                            # Smooth start/end support avoids a hard onset when fade is used.
                            v += amp * (s*s*(3-2*s)) * math.sin(2*math.pi*(t-start)/period + math.radians(phase))
                    frame[prop] = v
                final.append(frame)
        final.sort(key=lambda key:key["t"])
        Track(layer.get("transform"), final, duration)
        layer["keyframes"] = final
    from .contacts import bake_contacts
    from .gait import gait_contacts
    explicit = _array(recipe.get("contacts", []), "contacts", 128)
    all_contacts = [*explicit, *gait_contacts(recipe.get("gait"), fps, frames)]
    from .inbetween import bake_curves
    blocked = {row.get("target") for row in all_contacts if isinstance(row,dict) and isinstance(row.get("target"),str)}
    bake_curves(layers, recipe.get("inbetweens", []), fps, frames, check_control, blocked,
                recipe.get("performance", {}).get("dialogue"))
    bake_contacts(scene, all_contacts)
    from .grip_mount import bake_mounts
    bake_mounts(scene, recipe.get("grip_mounts", []), fps, frames)
    from .fk_grip import bake_fk_grips
    from .grounded_gait import grounded_gait
    sole_grips = grounded_gait(scene, recipe.get("grounded_gait"), fps, frames)
    bake_fk_grips(scene, [*_array(recipe.get("fk_grips", []), "fk_grips", 8), *sole_grips],
                  fps, frames, recipe.get("grip_mounts", []))
    for name, cels in schedules.items():
        layers[name].pop("asset")
        layers[name]["cels"] = cels
    _bake_blinks(layers, recipe.get("blinks", []), frames, fps)
    if "camera_framing" in recipe:
        from .camera_framing import bake_framing
        bake_framing(scene, recipe["camera_framing"], fps, frames)
    return scene


def compile_file(scene_path, recipe_path, output_path):
    target=Path(output_path)
    if target.is_symlink():fail("compiled scene output cannot be a symbolic link")
    scene_path, output_path = Path(scene_path).resolve(), target.resolve()
    if output_path.parent != scene_path.parent:
        fail("compiled scene must be beside its source scene so relative assets are preserved")
    if output_path == scene_path or output_path.exists() or output_path.is_symlink():
        fail("choose a new output path distinct from the source scene")
    original = Scene(scene_path)
    recipe = read_json(recipe_path)
    data = compile_acting(read_json(scene_path), recipe)
    if "dialogue" in recipe.get("performance", {}):
        from .dialogue import verify_dialogue_audio
        verify_dialogue_audio(original.audio, recipe["performance"]["dialogue"])
    source_sizes = {name: original.ids[name]["asset"].size
                    for name in recipe.get("performance", {}).get("states", {})}
    del original
    encoded = json.dumps(data, indent=2).encode("utf-8")
    if len(encoded)>MAX_FILE:
        fail("compiled scene exceeds 32 MiB")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=output_path.parent, suffix=".json", delete=False) as f:
            temp = Path(f.name)
            f.write(encoded)
        compiled = Scene(temp)
        for item in recipe.get("blinks", []):
            if len({image.size for _, image in compiled.ids[item["layer"]]["cels"]}) != 1:
                fail(f"{item['layer']}: blink artwork must have matching dimensions")
        if "performance" in recipe:
            for name in recipe["performance"]["states"]:
                cels = compiled.ids[name].get("cels", [])
                if cels and any(image.size != source_sizes[name] for _, image in cels):
                    fail(f"{name}: performance artwork must have matching dimensions")
        os.link(temp, output_path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("recipe")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        print(compile_file(args.scene, args.recipe, args.out))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"acting: {exc}\n")


if __name__ == "__main__":
    main()
