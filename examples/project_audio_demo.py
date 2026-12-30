"""Neutral original two-shot audio-timing proof (calibration noise, not music)."""
import argparse
import array
import json
from pathlib import Path
import random
import sys
import wave

from project_export_demo import build


def make_demo(folder):
    project = build(Path(folder))
    rate = 44100
    rng = random.Random(53)
    # First pulse before the 1-second cut, second spans it, third follows it.
    # Last half-second of the 2-second timeline must be padded with silence.
    windows = [(0.38, 0.44), (0.96, 1.06), (1.30, 1.36)]
    samples = array.array("h", (rng.randrange(-16000, 16000)
        if any(round(start * rate) <= index < round(end * rate) for start, end in windows)
        else 0 for index in range(round(1.5 * rate))))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(project.parent / "master.wav"), "wb") as voice:
        voice.setnchannels(1)
        voice.setsampwidth(2)
        voice.setframerate(rate)
        voice.writeframes(samples.tobytes())
    manifest = json.loads(project.read_text())
    manifest["audio"] = "master.wav"
    project.write_text(json.dumps(manifest, indent=2) + "\n")
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(make_demo(parser.parse_args().folder))
