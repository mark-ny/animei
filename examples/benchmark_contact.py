"""Profile the original contact calibration; compare tiny cache and optional baseline checkout."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys

from contact_demo import make
from anime_engine.acting import compile_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new, empty benchmark workspace")
    parser.add_argument("--cache-mib", type=int, default=1)
    parser.add_argument("--max-frames", type=int, default=24)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--before", type=Path, help="optional earlier Animei checkout")
    args = parser.parse_args()
    if not 1 <= args.cache_mib <= 128 or not 1 <= args.max_frames <= 96 or not 1 <= args.repeats <= 5:
        parser.error("cache 1–128 MiB, max frames 1–96, repeats 1–5")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("benchmark workspace must be empty")
    make(out)
    scene = out / "scene.json"
    compile_file(out / "base.json", out / "acting.json", scene)
    current = Path(__file__).resolve().parents[1]
    jobs = [("uncached", current, 0), ("cached", current, args.cache_mib)]
    if args.before:
        jobs.append(("before", args.before.resolve(), args.cache_mib))
    results = {name: [] for name, _, _ in jobs}
    for rep in range(args.repeats):
        for name, cwd, budget in (jobs if rep % 2 == 0 else list(reversed(jobs))):
            report = json.loads(subprocess.check_output([
                sys.executable, "-m", "anime_engine", "profile", str(scene),
                "--cache-mib", str(budget), "--max-frames", str(args.max_frames)],
                cwd=cwd, text=True))
            results[name].append(report)
    all_reports = [r for reports in results.values() for r in reports]
    hashes = {r["rgba_sha256"] for r in all_reports}
    if len(hashes) != 1:
        raise RuntimeError("Exact RGBA mismatch between profiles")
    print(json.dumps({
        "pixel_equivalent": True, "rgba_sha256": hashes.pop(),
        "reports": results,
        "median_render_seconds": {name: statistics.median(r["render_seconds"] for r in reports)
                                  for name, reports in results.items()},
        "median_process_peak_rss_mib": {
            name: statistics.median(r["process_peak_rss_mib"] for r in reports)
            if all(r["process_peak_rss_mib"] is not None for r in reports) else None
            for name, reports in results.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
