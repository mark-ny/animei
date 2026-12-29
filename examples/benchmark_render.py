"""Generate a neutral rig and compare uncached/cached renderer in fresh processes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from make_rig_demo import make
from make_hd_demo import build


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="new empty workspace for the neutral rig")
    p.add_argument("--cache-mib", type=int, default=16)
    p.add_argument("--hd", action="store_true", help="direct 1080×1920 scene rendering")
    p.add_argument("--max-frames", type=int, default=120)
    p.add_argument("--workload", choices=("both", "animated_camera", "held_camera"), default="both")
    args = p.parse_args()
    if not 1 <= args.cache_mib <= 128:
        p.error("cache MiB must be 1–128")
    if not 1 <= args.max_frames <= 120:
        p.error("max frames must be 1–120")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("benchmark workspace must be empty")
    original = build(out) if args.hd else make(out)
    doc = json.loads(original.read_text())
    doc.pop("camera", None)
    held = out / "held-camera.json"
    held.write_text(json.dumps(doc))
    results = {}
    for name, scene in (("animated_camera", original), ("held_camera", held)):
        if args.workload not in ("both", name):
            continue
        reports = []
        for mib in (0, args.cache_mib):
            report = json.loads(subprocess.check_output([
                sys.executable, "-m", "anime_engine", "profile", str(scene),
                "--cache-mib", str(mib), "--max-frames", str(args.max_frames)], text=True))
            reports.append(report)
        if reports[0]["rgba_sha256"] != reports[1]["rgba_sha256"]:
            raise RuntimeError(f"{name}: pixel mismatch")
        results[name] = {"uncached": reports[0], "cached": reports[1],
                         "pixel_equivalent": True}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
