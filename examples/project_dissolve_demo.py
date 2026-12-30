"""Original neutral two-shot dissolve with timed diagnostic audio pulses."""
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
    # 4-frame dissolve at 12 FPS: starts at 8/12s, ends at 1s.
    # Pulses cross both transition boundaries; silence must be padded
    # after the local master recording ends at 1.3s.
    windows = [(0.25, 0.30), (0.63, 0.72), (0.96, 1.05), (1.18, 1.23)]
    samples = array.array("h", (rng.randrange(-16000, 16000)
        if any(round(a * rate) <= i < round(b * rate) for a, b in windows)
        else 0 for i in range(round(1.3 * rate))))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(project.parent / "master.wav"), "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(rate)
        recording.writeframes(samples.tobytes())
    manifest = json.loads(project.read_text())
    manifest["audio"] = "master.wav"
    manifest["shots"][1]["dissolve"] = 4
    project.write_text(json.dumps(manifest, indent=2) + "\n")
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(make_demo(parser.parse_args().folder))
