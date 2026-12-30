"""Original diagnostic face with local synthesized words and hand-authored cues.

Requires FFmpeg's optional libflite filter; this is NOT speech recognition.
"""
import array
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

from PIL import Image, ImageDraw
from blink_demo import make as make_face, SKIN, INK
from anime_engine.acting import compile_file

FPS = 24
RATE = 48000


def speech(out):
    # Generate original diagnostic words locally. Preserve real word sample
    # lengths and insert known silent gaps. The internal mouth poses are
    # deliberately authored approximations, not a phonetic recognizer result.
    words = [
        ("Make", [("A", .14), ("D", .38), ("C", .30), ("B", .18)]),
        ("a", [("D", .68), ("C", .32)]),
        ("move", [("A", .15), ("E", .45), ("F", .27), ("G", .13)]),
    ]
    data = array.array("h", [0] * round(.28 * RATE))
    rows = []
    with tempfile.TemporaryDirectory(dir=out) as folder:
        for word, plan in words:
            path = Path(folder) / f"{word}.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi",
                            "-i", f"flite=text={word}:voice=slt", "-ar", str(RATE),
                            "-ac", "1", "-c:a", "pcm_s16le", str(path)], check=True,
                           timeout=30)
            with wave.open(str(path), "rb") as w:
                samples = array.array("h", w.readframes(w.getnframes()))
            # Identify audible bounds by peak in 10 ms windows; retain 20ms
            # margin around the active portion to avoid cutting consonants.
            stride = RATE // 100
            active = [i for i in range(0, len(samples), stride)
                      if max(map(abs, samples[i:i + stride]), default=0) > 160]
            if not active:
                raise RuntimeError("diagnostic voice unavailable")
            start = max(0, active[0] - 2 * stride)
            end = min(len(samples), active[-1] + 3 * stride)
            samples = samples[start:end]
            cursor = len(data)
            elapsed = 0.
            for i, (shape, share) in enumerate(plan):
                begin = cursor + round(elapsed * len(samples))
                elapsed += share
                stop = cursor + (len(samples) if i == len(plan) - 1 else round(elapsed * len(samples)))
                rows.append({"start": begin / RATE, "end": stop / RATE, "value": shape})
            data.extend(samples)
            data.extend([0] * round(.18 * RATE))
    if len(data) > 4 * RATE:
        raise RuntimeError("diagnostic speech did not fit 4-second scene")
    data.extend([0] * (4 * RATE - len(data)))
    with wave.open(str(out / "diagnostic.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    (out / "mouth-cues.json").write_text(json.dumps(
        {"metadata": {"source": "locally synthesized diagnostic; hand-authored approximate poses",
                      "duration": 4}, "mouthCues": rows}, indent=2))
    return rows


def make(out):
    out = Path(out)
    make_face(out)
    # Replace only the existing original smile with separate, aligned,
    # genuinely drawn mouth artwork on an otherwise unchanged character.
    face = out / "sprites/face.png"
    with Image.open(face) as original:
        art = original.convert("RGBA")
    draw = ImageDraw.Draw(art)
    draw.rectangle((101, 178, 151, 209), fill=SKIN)
    art.save(face)
    # Neutral original lip cels. All share a consistent 70x48 canvas/pivot.
    # Draw different silhouettes, tooth and tongue placements, not a
    # vertically scaled single image.
    assets = {}
    for s in "ABCDEFGHX":
        im = Image.new("RGBA", (210, 144))
        d = ImageDraw.Draw(im)
        def poly(points, color, outline=None):
            d.polygon([(x * 3, y * 3) for x, y in points], fill=color,
                      outline=outline, width=3 if outline else 1)
        def oval(box, color, outline=None):
            d.ellipse(tuple(x * 3 for x in box), fill=color, outline=outline,
                      width=4 if outline else 1)
        def line(points, color=INK, width=2):
            d.line([(x * 3, y * 3) for x, y in points], fill=color, width=width * 3)
        if s == "X":
            line([(17, 24), (29, 27), (41, 27), (53, 24)])
        elif s == "A":
            poly([(13, 24), (26, 20), (35, 21), (44, 20), (57, 24),
                  (44, 28), (35, 29), (25, 28)], "#985e58", INK)
            line([(14, 24), (35, 25), (56, 24)], INK, 1)
        elif s == "B":
            poly([(11, 20), (59, 20), (52, 29), (18, 29)], INK)
            poly([(15, 21), (55, 21), (49, 25), (21, 25)], "#fff4e7")
        elif s == "C":
            poly([(12, 20), (35, 17), (58, 20), (51, 31), (35, 34),
                  (19, 31)], INK)
            poly([(16, 21), (35, 19), (54, 21), (50, 25), (20, 25)], "#fff4e7")
            oval((25, 29, 45, 34), "#c96d72")
        elif s == "D":
            oval((14, 12, 56, 38), INK)
            poly([(19, 17), (51, 17), (47, 22), (23, 22)], "#fff4e7")
            oval((25, 29, 45, 37), "#c96d72")
        elif s == "E":
            oval((21, 12, 49, 36), "#925c54", INK)
            oval((25, 15, 45, 33), INK)
        elif s == "F":
            oval((25, 18, 45, 32), "#985e58", INK)
            oval((31, 21, 39, 29), INK)
        elif s == "G":
            poly([(13, 20), (57, 20), (50, 31), (20, 31)], "#a66b62", INK)
            poly([(17, 21), (53, 21), (48, 25), (22, 25)], "#fff4e7")
        elif s == "H":
            oval((18, 16, 52, 34), INK)
            poly([(22, 18), (48, 18), (44, 22), (26, 22)], "#fff4e7")
            oval((28, 21, 44, 33), "#c96d72")
        name = f"sprites/mouth-{s}.png"
        im.resize((70, 48), Image.Resampling.LANCZOS).save(out / name)
        assets[s] = name
    speech(out)
    base = json.loads((out / "base.json").read_text())
    base["audio"] = "diagnostic.wav"
    base["layers"].append({"id": "mouth", "parent": "head", "pivot": [35, 24],
                           "transform": {"x": -1, "y": -24}, "z": 5,
                           "mouths": assets, "cues": "mouth-cues.json"})
    (out / "base.json").write_text(json.dumps(base, indent=2))
    compile_file(out / "base.json", out / "acting.json", out / "posed.json")
    return out / "posed.json"


if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "renders/lip-bake"))
