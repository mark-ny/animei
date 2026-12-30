"""Neutral two-shot dissolve with two local non-musical diagnostic PCM clips."""
import argparse
import array
import json
from pathlib import Path
import random
import sys
import wave

from project_export_demo import build


def _write(path, channels, values):
    samples = array.array("h", values)
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(channels)
        stream.setsampwidth(2)
        stream.setframerate(48000)
        stream.writeframes(samples.tobytes())


def make_demo(folder):
    project = build(Path(folder))
    rng = random.Random(58)
    n = 48000 * 2
    # Independent broadband calibration noise; second clip is right-only.
    # The source trims and gain/fade envelopes are authored in project frames.
    _write(project.parent / "mono.wav", 1,
           (rng.randrange(-24000,24000) for _ in range(n)))
    _write(project.parent / "right.wav", 2,
           (v for _ in range(n) for v in (0,rng.randrange(-24000,24000))))
    manifest = json.loads(project.read_text())
    manifest["shots"][1]["dissolve"] = 4  # overlap [8,12)
    manifest["audio_clips"] = [
        {"id":"primary","file":"mono.wav","start":2,"end":14,"timeline_start":1,
         "gain":0.5,"fade_in":2,"fade_out":3},
        {"id":"secondary","file":"right.wav","start":1,"end":14,"timeline_start":7,
         "gain":0.5,"fade_in":2,"fade_out":2},
    ]
    project.write_text(json.dumps(manifest,indent=2)+"\n")
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(make_demo(parser.parse_args().folder))
