"""Generate a neutral rig and compare uncached/cached renderer in fresh processes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from make_rig_demo import make


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="new empty workspace for the neutral rig")
    p.add_argument("--cache-mib", type=int, default=16)
    args = p.parse_args()
    if not 1 <= args.cache_mib <= 128:
        p.error("cache MiB must be 1–128")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("benchmark workspace must be empty")
    original = make(out)
    doc = json.loads(original.read_text())
    doc.pop("camera", None)
    held = out / "held-camera.json"
    held.write_text(json.dumps(doc))
    results = {}
    for name, scene in (("animated_camera", original), ("held_camera", held)):
        reports = []
        for mib in (0, args.cache_mib):
            report = json.loads(subprocess.check_output([
                sys.executable, "-m", "anime_engine", "profile", str(scene),
                "--cache-mib", str(mib)], text=True))
            reports.append(report)
        if reports[0]["rgba_sha256"] != reports[1]["rgba_sha256"]:
            raise RuntimeError(f"{name}: pixel mismatch")
        results[name] = {"uncached": reports[0], "cached": reports[1],
                         "pixel_equivalent": True}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
