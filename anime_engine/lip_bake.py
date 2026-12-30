"""Convert a local Rhubarb mouth rig into an editable, frame-aligned cel track."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import copy
import json
import os
from pathlib import Path
import tempfile

from .core import MAX_FILE, MAX_FRAMES, MouthCues, Scene, fail, integer, number, read_json
from .lip_review import baseline_hash, review_shapes


def quantize(cues, fps, frames, offset=0., preserve_closures=True):
    """Choose one cue per frame by maximum temporal overlap (gaps are rest).

    A lost A (closed lips) cue may claim a substantially intersecting frame
    from implicit rest or a multiply represented non-A cue. Never manufacture
    a shape that doesn't touch that frame or displace another A frame.
    """
    fps = integer(fps, "fps", 1, 60)
    frames = integer(frames, "frames", 1, MAX_FRAMES)
    offset = number(offset, "cue offset", -300, 300)
    if not isinstance(preserve_closures, bool):
        fail("preserve_closures must be boolean")
    source = MouthCues(cues).cues
    duration = frames / fps
    intervals = []
    clipped = outside = 0
    last_end = 0.
    for i, (a, b, shape) in enumerate(source):
        a, b = a + offset, b + offset
        if b <= 0 or a >= duration:
            outside += 1
            continue
        # MouthCues allows a tiny overlap for decimal timestamps; normalize
        # that rounding tolerance here rather than double-counting it.
        start, end = max(a, last_end, 0.), min(b, duration)
        if start != a or end != b:
            clipped += 1
        if start >= end:
            outside += 1
            continue
        intervals.append((start, end, shape, i))
        last_end = end

    winners = []
    closure_choices = defaultdict(list)
    j = 0
    for frame in range(frames):
        left, right = frame / fps, (frame + 1) / fps
        while j < len(intervals) and intervals[j][1] <= left:
            j += 1
        choices = []
        k = j
        total = 0.
        while k < len(intervals) and intervals[k][0] < right:
            a, b, shape, i = intervals[k]
            overlap = min(b, right) - max(a, left)
            if overlap > 1e-12:
                choices.append((overlap, i, shape))
                total += overlap
                if shape == "A" and overlap * fps >= .25 - 1e-9:
                    closure_choices[i].append((overlap, frame))
            k += 1
        choices.append((max(0., right - left - total), None, "X"))
        # Compare in rounded seconds for deterministic decimal boundary ties;
        # prefer a real cue over a gap, then earlier cue order.
        _, idx, shape = max(choices, key=lambda v: (round(v[0], 12), v[1] is not None,
                                                    -v[1] if v[1] is not None else 0))
        winners.append((idx, shape))

    counts = Counter(i for i, _ in winners if i is not None)
    rescued = []
    if preserve_closures:
        for _, _, shape, i in intervals:
            if shape != "A" or counts[i]:
                continue
            for _, f in sorted(closure_choices[i], key=lambda v: (-v[0], v[1])):
                old_i, old_shape = winners[f]
                if old_shape == "A" or (old_i is not None and counts[old_i] <= 1):
                    continue
                winners[f] = (i, "A")
                counts[i] += 1
                if old_i is not None:
                    counts[old_i] -= 1
                rescued.append({"cue": i, "frame": f})
                break

    misses = [{"cue": i, "shape": s, "start": a, "end": b}
              for a, b, s, i in intervals if not counts[i]]
    shapes = [shape for _, shape in winners]
    return shapes, {
        "fps": fps, "frames": frames, "cue_offset": offset,
        "source_cues": len(source), "baseline_sha256": baseline_hash(shapes), "in_shot_cues": len(intervals),
        "outside_shot_cues": outside, "clipped_cues": clipped,
        "represented_cues": len(intervals) - len(misses),
        "unrepresented_cues": len(misses),
        "unrepresented_A_closures": sum(x["shape"] == "A" for x in misses),
        "unrepresented_examples": misses[:100],
        "rescued_A_closures": len(rescued), "rescued_examples": rescued[:100],
        "shape_frames": dict(sorted(Counter(shapes).items())),
        "method": "maximum-overlap, bounded A-closure rescue" if preserve_closures else "maximum-overlap",
    }


def bake_file(scene_path, layer_id, output_path, preserve_closures=True, review=None):
    """Validate local scene and write a new JSON beside it; return diagnostics."""
    target = Path(output_path)
    if target.is_symlink():
        fail("output cannot be a symbolic link")
    original, output = Path(scene_path).resolve(), target.resolve()
    if output.parent != original.parent or output == original or output.exists():
        fail("choose a new output beside the source scene")
    source = Scene(original)
    data = read_json(original)
    layer = next((l for l in data["layers"] if l["id"] == layer_id), None)
    if layer is None or "mouths" not in layer:
        fail("choose an existing A-H and X mouth-cue layer")
    # The validated Scene already checked asset locality, size, and all cue
    # timing. Construct the normalized cue data from that loaded object.
    actual = source.ids[layer_id]
    cues = {"mouthCues": [{"start": a, "end": b, "value": s}
                           for a, b, s in actual["cues"].cues]}
    shapes, report = quantize(cues, source.fps, source.frames, actual["offset"],
                              preserve_closures)
    if review is not None:
        shapes, diagnostics = review_shapes(shapes, source.fps, review)
        report["artist_review"] = diagnostics
    out = copy.deepcopy(data)
    baked = next(l for l in out["layers"] if l["id"] == layer_id)
    assets = baked.pop("mouths")
    baked.pop("cues", None)
    baked.pop("cue_offset", None)
    cels = [{"t": f / source.fps, "asset": assets[s]}
            for f, s in enumerate(shapes) if f == 0 or s != shapes[f - 1]]
    if len(cels) > 1000:
        fail("mouth bake exceeds the 1000-cel limit; split the shot")
    baked["cels"] = cels
    encoded = (json.dumps(out, indent=2) + "\n").encode("utf-8")
    if len(encoded) > MAX_FILE:
        fail("compiled scene exceeds 32 MiB")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".json", delete=False) as f:
            temp = Path(f.name)
            f.write(encoded)
        Scene(temp)
        os.link(temp, output)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    report.update(output=str(output), layer=layer_id, cel_count=len(cels))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene")
    p.add_argument("--layer", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--no-closure-rescue", action="store_true")
    p.add_argument("--review", help="optional artist-authored correction/silence review JSON")
    a = p.parse_args()
    try:
        review = read_json(a.review) if a.review else None
        if a.review and review is None:
            fail("lip review must be a versioned object")
        print(json.dumps(bake_file(a.scene, a.layer, a.out, not a.no_closure_rescue, review), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, f"lip_bake: {exc}\n")


if __name__ == "__main__":
    main()
