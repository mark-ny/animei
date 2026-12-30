"""Original HD calibrator: non-musical noise pulses align to visible frame cues.

    python examples/av_sync_demo.py renders/av-sync
    python -m anime_engine render renders/av-sync/scene.json --out renders/av-sync/proof.mp4

No third-party assets, speech, or soundtracks. Use only as a timing diagnostic.
"""
import json
import random
import struct
import sys
import wave
from pathlib import Path
from PIL import Image, ImageDraw

FPS = 29
FRAMES = 37
RATE = 44_100
SPANS = [(5, 8), (21, 24)]


def make(folder):
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=False)
    for name, color in [("idle", (60, 70, 83, 255)), ("active", (31, 217, 167, 255))]:
        im = Image.new("RGBA", (340, 340))
        d = ImageDraw.Draw(im)
        d.ellipse((10, 10, 329, 329), fill=(24, 32, 44, 255), outline=(130, 141, 155, 255), width=4)
        d.ellipse((64, 64, 275, 275), fill=color)
        im.save(root / f"{name}.png")
    cels = [{"t": 0, "asset": "idle.png"}]
    for start, stop in SPANS:
        cels.extend(({"t": start / FPS, "asset": "active.png"},
                     {"t": stop / FPS, "asset": "idle.png"}))
    scene = {
        "version": 1, "canvas": {"width": 1080, "height": 1920, "fps": FPS,
                                  "duration": FRAMES / FPS, "background": "#101722"},
        "audio": "calibration.wav",
        "layers": [{"id": "cue", "cels": cels, "transform": {"x": 370, "y": 790}}],
    }
    (root / "scene.json").write_text(json.dumps(scene, indent=2) + "\n")
    # Shorter input tests padded output. The same rational frame boundaries
    # drive these PCM pulses and the cels above. No music or speech inference.
    rng = random.Random(149)
    values = [rng.randrange(-18_000, 18_000)
              if any(a / FPS <= i / RATE < b / FPS for a, b in SPANS) else 0
              for i in range(round(1.0 * RATE))]
    with wave.open(str(root / "calibration.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(values)}h", *values))
    return root / "scene.json"


if __name__ == "__main__":
    print(make(sys.argv[1]))
