"""Native courier example: restore one deliberately omitted original release cel."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from anime_engine.core import Scene, fail
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.scene_revision import _snapshot, _copy_and_fingerprint
from anime_engine.rig import point
from examples.courier_release_exposures import PROP_PIN, WRIST, START

MISSING = "release-bank-loosen-2.png"
FIRST, END = 13, 15
EXPECTED = [(0, "pinch"), (11, "loosen-1"), (13, "loosen-2"),
            (15, "loosen-3"), (17, "open")]


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def withhold(scene_path, output):
    """Build a frozen source with a missing drawing, leaving the original unchanged."""
    target = _target(output, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".courier-inbetween-") as td:
        stage = Path(td) / "example"; stage.mkdir()
        src, doc, files, staged = _snapshot(scene_path, stage / "baseline")
        s = Scene(staged)
        if (s.size, s.fps, s.frames) != ((1080, 1920), 24, 28):
            fail("select the published original native 28-frame close release scene")
        row = next(r for r in doc["layers"] if r["id"] == "hand-art")
        expected = [{"t": f/24, "asset": f"release-bank-{name}.png"} for f, name in EXPECTED]
        if row["cels"] != expected:
            fail("original five-drawing release schedule required")
        key = expected[2]; row["cels"].remove(key)
        # Move the identical independently authored missing drawing out of
        # the registered source bank. The omitted interval is now a held
        # prior pose; this is intentionally incomplete art for the exercise.
        candidate = staged.parent / MISSING
        candidate.rename(stage / "artist-loosen-2.png")
        staged.write_bytes(_canonical(doc))
        new = Scene(staged)
        if new.frames != s.frames or _copy_and_fingerprint(src.parent, files) != files:
            fail("source closure or clip timing changed")
        request = {"version": 1, "layer": "hand-art", "start": FIRST, "end": END,
                   "pins": [{"id": "wrist", "point": list(WRIST)}]}
        (stage / "request.json").write_bytes(_canonical(request))
        _rename_noreplace(stage, target)
    return {"candidate_sha256": files[MISSING]["sha256"], "source_frames": s.frames,
            "missing_range": [FIRST, END], "source_untouched": True}


def proof(original, baseline, revised):
    """Evaluate complete native before/after sequence including actual hand release."""
    original, baseline, revised = map(Scene, (original, baseline, revised))
    if any((s.size, s.fps, s.frames) != ((1080, 1920), 24, 28) for s in (original, baseline, revised)):
        fail("expected full native original close insert")
    rows = []
    for f in range(original.frames):
        controls = [s.world_matrices(f/24) for s in (original, baseline, revised)]
        if controls[0] != controls[1] or controls[0] != controls[2]:
            fail("actual world control changed")
        cameras = [s.camera.evaluate(f/24) for s in (original, baseline, revised)]
        if cameras[0] != cameras[1] or cameras[0] != cameras[2]:
            fail("actual camera changed")
        a, b, c = [s.frame(f) for s in (original, baseline, revised)]
        ah, bh, ch = [_hash(im.tobytes()) for im in (a, b, c)]
        if ah != ch or (bh != ch) != (FIRST <= f < END):
            fail("restored native scene does not exactly match original authored motion")
        # Actual isolated hand alpha at the projected capsule handle. The
        # prior held drawing should cover the grip at first release frame f13; at f14 the unchanged wrist may already clear it. The restored drawing
        # is an original separate release pose, not raster interpolation.
        grip = point(controls[0][0]["capsule-control"], *PROP_PIN)
        xy = (round(grip[0]), round(grip[1]))
        if not (0 <= xy[0] < original.width and 0 <= xy[1] < original.height):
            fail("registered prop handle leaves native image")
        a_hand, b_hand, c_hand = [s.frame(f, layer_ids=["hand-art"], transparent=True) for s in (original, baseline, revised)]
        old_alpha, before_alpha, new_alpha = [im.getpixel(xy)[3] for im in (a_hand, b_hand, c_hand)]
        if old_alpha != new_alpha or (f == FIRST and not (before_alpha >= 128 > new_alpha)):
            fail("restored actual grip release alpha differs")
        rows.append({"local_frame": f, "global_frame": f+START, "original_rgba_sha256": ah,
                     "baseline_rgba_sha256": bh, "revised_rgba_sha256": ch,
                     "baseline_grip_alpha": before_alpha, "revised_grip_alpha": new_alpha})
    return {"canvas": [1080, 1920], "fps": 24, "total_frames": len(rows),
            "exact_original_frames": len(rows), "changed_frames": [r["local_frame"] for r in rows if r["baseline_rgba_sha256"] != r["revised_rgba_sha256"]],
            "frames": rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("withhold"); a.add_argument("scene"); a.add_argument("output")
    b = sub.add_parser("proof"); b.add_argument("original"); b.add_argument("baseline"); b.add_argument("revised")
    args = p.parse_args(argv)
    try:
        result = withhold(args.scene, args.output) if args.cmd == "withhold" else proof(args.original, args.baseline, args.revised)
        print(json.dumps(result, indent=2)); return 0
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, IndexError) as exc:
        print("animei courier inbetween demo: " + str(exc)); return 2


if __name__ == "__main__":
    raise SystemExit(main())
