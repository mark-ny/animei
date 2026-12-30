"""Render a bounded, frame-exact local project range as a reviewable MP4."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

from .audio_mixer import sample_at
from .core import fail, integer
from .rendering import AUDIO_RATE, _verify_mp4, audio_samples, render
from .timeline import Project

MAX_PREVIEW_FRAMES = 300
MAX_PREVIEW_SECONDS = 15


class PreviewRange:
    """Read-only range view; compose original project frames before downsampling."""
    audio_input_format = "wav"

    def __init__(self, project, start, end, divisor=2):
        self.source_project = project
        self.start = integer(start, "preview start", 0, project.frames - 1)
        self.end = integer(end, "preview end", self.start + 1, project.frames)
        self.frames = self.end - self.start
        self.fps = project.fps
        if self.frames > min(MAX_PREVIEW_FRAMES, self.fps * MAX_PREVIEW_SECONDS):
            fail("preview range exceeds 300 frames or 15 seconds")
        self.divisor = integer(divisor, "preview divisor", 1, 4)
        if self.divisor not in (1, 2, 4):
            fail("preview divisor must be 1, 2 or 4")
        self.duration = self.frames / self.fps
        if self.divisor == 1:
            self.size = project.size
        else:
            # Keep the nearest smaller even dimension on both axes so the
            # existing H.264 renderer accepts the result. No hidden crop.
            self.size = tuple((d // self.divisor) // 2 * 2 for d in project.size)
        self.width, self.height = self.size
        if self.width % 2 or self.height % 2 or min(self.size) < 2:
            fail("preview output requires positive even dimensions; use divisor 2 or 4")
        self._preview_audio_window = (sample_at(self.start, self.fps),
                                      sample_at(self.end, self.fps))

    @property
    def audio(self):
        return self.source_project.audio

    @property
    def audio_clips(self):
        return self.source_project.audio_clips

    def frame(self, index, *, patch_cache=None):
        integer(index, "preview frame", 0, self.frames - 1)
        full = self.source_project.frame(self.start + index, patch_cache=patch_cache)
        if full.size == self.size:
            return full
        return full.resize(self.size, Image.Resampling.LANCZOS)

    def report(self):
        p = self.source_project
        shots = []
        for shot in p.shots:
            left = max(self.start, shot.timeline_start)
            right = min(self.end, shot.timeline_end)
            if left < right:
                shots.append({"id": shot.id,
                    "source_start": shot.start + left - shot.timeline_start,
                    "source_end": shot.start + right - shot.timeline_start,
                    "project_start": left, "project_end": right,
                    "preview_start": left - self.start, "preview_end": right - self.start})
        dissolves = []
        for dissolve in p.transition_report():
            left = max(self.start, dissolve["timeline_start"])
            right = min(self.end, dissolve["timeline_end"])
            if left < right:
                dissolves.append({**dissolve,
                    "visible_project_start": left, "visible_project_end": right,
                    "preview_start": left - self.start, "preview_end": right - self.start})
        result = {"source_range": {"start": self.start, "end": self.end},
                  "source_size": list(p.size), "divisor": self.divisor,
                  "cuts": [shot.timeline_start - self.start for shot in p.shots[1:]
                           if not shot.dissolve and self.start <= shot.timeline_start < self.end],
                  "shots": shots, "dissolves": dissolves}
        if self.audio is not None:
            result["source_audio_window"] = {"start_sample": self._preview_audio_window[0],
                "end_sample": self._preview_audio_window[1],
                "output_samples": audio_samples(self)}
        return result


def render_preview(manifest, output, *, start, end, divisor=2, cache_mib=0):
    preview = PreviewRange(Project(manifest), start, end, divisor)
    result = render(preview, output, cache_mib)
    return {**result, **preview.report()}


def verify_preview(manifest, output, *, start, end, divisor=2):
    preview = PreviewRange(Project(manifest), start, end, divisor)
    path = Path(output).resolve()
    if path.suffix.lower() != ".mp4" or not path.is_file():
        fail("verify requires an existing local MP4")
    decoded, decoded_audio = _verify_mp4(path, preview)
    return {"valid": True, "frames": preview.frames, "decoded_frames": decoded,
            "fps": preview.fps, "duration": preview.duration, "size": list(preview.size),
            "audio": bool(preview.audio),
            "audio_sample_rate": AUDIO_RATE if preview.audio else None,
            "audio_timeline_samples": audio_samples(preview) if preview.audio else None,
            "decoded_audio_samples": decoded_audio, **preview.report()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("render", "verify"):
        p = commands.add_parser(name)
        p.add_argument("project")
        p.add_argument("--start", type=int, required=True)
        p.add_argument("--end", type=int, required=True)
        p.add_argument("--divisor", type=int, choices=(1,2,4), default=2)
        p.add_argument("--out", required=True, help="new preview MP4 (render) or existing MP4 (verify)")
        if name == "render":
            p.add_argument("--cache-mib", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        kwargs = {"start": args.start, "end": args.end, "divisor": args.divisor}
        if args.command == "render":
            result = render_preview(args.project, args.out, cache_mib=args.cache_mib, **kwargs)
        else:
            result = verify_preview(args.project, args.out, **kwargs)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, subprocess.SubprocessError) as exc:
        print(f"animei preview: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
