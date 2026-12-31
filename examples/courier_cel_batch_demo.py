"""Exercise coordinated registered-cel authoring on the original courier."""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
from pathlib import Path
import tempfile
from anime_engine.core import Scene, fail
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.scene_revision import _snapshot, _copy_and_fingerprint

FIRST, END = 12, 18
TRACKS = (("eyes-art", "eyes-near-check.png", [123, 75]),
          ("brows-art", "brows-near-check.png", [123, 71]))


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def withhold(scene_path, output):
    """Withhold two independent original drawings from a copy of the shot."""
    target = _target(output, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".courier-cel-batch-") as td:
        stage = Path(td) / "exercise"; stage.mkdir()
        src, doc, files, staged = _snapshot(scene_path, stage / "baseline")
        s = Scene(staged)
        if (s.size, s.fps, s.frames) != ((1080, 1920), 24, 96):
            fail("select the published original native 96-frame reaction portrait")
        candidates = stage / "drawings"; candidates.mkdir()
        request = {"version": 1, "start": FIRST, "end": END, "layers": []}
        for i, (layer, asset, pin) in enumerate(TRACKS, 1):
            row = next(r for r in doc["layers"] if r["id"] == layer)
            event = {"t": FIRST/24, "asset": asset}
            if event not in row["cels"] or not any(v["t"] == END/24 for v in row["cels"]):
                fail("original independently authored face schedule required")
            row["cels"].remove(event)
            (staged.parent / asset).rename(candidates / f"{i:02d}.png")
            request["layers"].append({"layer": layer, "pins": [{"id": "original-overlap", "point": pin}]})
        staged.write_bytes(_canonical(doc))
        if Scene(staged).frames != s.frames or _copy_and_fingerprint(src.parent, files) != files:
            fail("source closure or clip timing changed")
        (stage / "request.json").write_bytes(_canonical(request))
        _rename_noreplace(stage, target)
    return {"canvas": [1080, 1920], "fps": 24, "frames": s.frames, "missing_range": [FIRST, END],
            "drawings": {n: files[n]["sha256"] for _, n, _ in TRACKS}, "source_untouched": True}


def _observe(path):
    """Evaluate the entire actual native sequence; keep only hashed frames."""
    s = Scene(path)
    if (s.size, s.fps, s.frames) != ((1080, 1920), 24, 96):
        fail("expected full native original reaction shot")
    result = []
    for f in range(s.frames):
        controls = _hash(_canonical(s.world_matrices(f/24)))
        camera = _hash(_canonical(s.camera.evaluate(f/24)))
        row = {"frame": f, "rgba_sha256": _hash(s.frame(f).tobytes()),
               "controls_sha256": controls, "camera_sha256": camera}
        # At the exact interval and adjacent frames, independently verify
        # each selected physical layer plus the untouched head and mouth.
        if FIRST-1 <= f <= END:
            row["isolated"] = {n: _hash(s.frame(f, layer_ids=[n], transparent=True).tobytes())
                               for n in ("eyes-art", "brows-art", "head-art", "mouth-art")}
        result.append(row)
    del s; gc.collect()
    return result


def proof(original, baseline, revised):
    old, missing, restored = [_observe(p) for p in (original, baseline, revised)]
    rows = []
    for a, b, c in zip(old, missing, restored):
        f = a["frame"]
        edited = FIRST <= f < END
        if a != c or any(a[k] != b[k] for k in ("controls_sha256", "camera_sha256")):
            fail("restored art or source controls differ from the original")
        if (b["rgba_sha256"] != c["rgba_sha256"]) != edited:
            fail("unexpected native pixel change outside intended interval")
        for layer in a.get("isolated", {}):
            if (b["isolated"][layer] != c["isolated"][layer]) != (edited and layer in {"eyes-art", "brows-art"}):
                fail("isolated source exposure differs outside the selected layer or interval")
        rows.append({"frame": f, "original_rgba_sha256": a["rgba_sha256"],
                     "baseline_rgba_sha256": b["rgba_sha256"], "restored_rgba_sha256": c["rgba_sha256"],
                     "controls_sha256": c["controls_sha256"], "camera_sha256": c["camera_sha256"],
                     "isolated_changed_layers": [n for n in a.get("isolated", {}) if b["isolated"][n] != c["isolated"][n]]})
    return {"canvas": [1080, 1920], "fps": 24, "total_frames": len(rows),
            "exact_original_frames": len(rows),
            "changed_frames": [r["frame"] for r in rows if r["baseline_rgba_sha256"] != r["restored_rgba_sha256"]],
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
        print("animei courier cel-batch exercise: " + str(exc)); return 2


if __name__ == "__main__":
    raise SystemExit(main())
