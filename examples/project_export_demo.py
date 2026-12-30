"""Original silent two-shot calibration scene, not production anime artwork.

Generate a reusable character with two separately authored shots. The final
timeline trims the source handles before and after each planned shot.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def build(root: Path):
    root.mkdir(parents=True, exist_ok=False)
    size, fps = (360, 640), 12
    w, h = size

    # One original, non-branded mechanical character. Separate body and eyes
    # are composited in both shots to exercise layer transforms and trim cuts.
    body = Image.new("RGBA", (200, 224))
    d = ImageDraw.Draw(body)
    d.ellipse((33, 157, 167, 211), fill="#21343f")
    d.rounded_rectangle((54, 106, 146, 202), radius=24, fill="#9fcac5",
                        outline="#324b58", width=4)
    d.rounded_rectangle((31, 26, 169, 137), radius=22, fill="#d1ddd1",
                        outline="#324b58", width=4)
    d.rounded_rectangle((46, 47, 154, 114), radius=16, fill="#21343f")
    d.line((100, 27, 105, 8), fill="#324b58", width=4)
    d.ellipse((100, 3, 113, 16), fill="#f5b864")
    d.rounded_rectangle((80, 146, 120, 165), radius=5,
                        fill="#f5b864", outline="#324b58", width=2)
    d.line((48, 139, 22, 164), fill="#688789", width=12)
    d.line((151, 139, 178, 113), fill="#688789", width=12)
    d.ellipse((168, 99, 186, 117), fill="#9fcac5", outline="#324b58", width=3)
    d.line((77, 201, 68, 216, 44, 216), fill="#324b58", width=8)
    d.line((125, 201, 134, 216, 158, 216), fill="#324b58", width=8)
    eyes = Image.new("RGBA", body.size)
    e = ImageDraw.Draw(eyes)
    e.rounded_rectangle((68, 70, 87, 83), radius=6, fill="#ffd18b")
    e.rounded_rectangle((113, 70, 132, 83), radius=6, fill="#ffd18b")

    for name, background, zoom in (("establish", "#253749", .9),
                                     ("reaction", "#1c2c3b", 1.65)):
        folder = root / name
        folder.mkdir()
        backdrop = Image.new("RGBA", size, background)
        g = ImageDraw.Draw(backdrop)
        for yy in range(0, h, 8):
            f = yy / h
            shade = (int(26 + f * 25), int(43 + f * 18), int(61 + f * 15), 255)
            g.rectangle((0, yy, w, yy + 7), fill=shade)
        g.rounded_rectangle((28, 87, 332, 387), radius=30,
                            outline="#6f9b94", width=3)
        g.line((180, 88, 180, 386), fill="#4c666f", width=2)
        g.line((28, 238, 332, 238), fill="#4c666f", width=2)
        g.ellipse((68, 153, 96, 181), fill="#ffd18b")
        g.rectangle((0, 502, w, h), fill="#203543")
        for k in range(-2, 7):
            x = k * 72
            g.line((180, 502, x, 639), fill="#3c5961", width=2)
        for yy in (528, 557, 593):
            g.line((0, yy, w, yy), fill="#3c5961", width=2)
        backdrop.save(folder / "background.png")
        body.save(folder / "body.png")
        eyes.save(folder / "eyes.png")
        # Wide pose settles, closer reaction keeps the same authored identity.
        base = {"x": 180, "y": 418 if name == "establish" else 388,
                "scale": zoom}
        keys = [{"t": 0, "rotation": -4},
                {"t": .5, "rotation": 1, "y": base["y"] - 8},
                {"t": 1.2, "rotation": 3, "y": base["y"]}]
        scene = {
            "version": 1, "canvas": {"width": w, "height": h, "fps": fps,
                                       "duration": 16 / fps, "background": background},
            "layers": [
                {"id": "background", "asset": "background.png"},
                {"id": "rig", "pivot": [100, 170], "transform": base,
                 "keyframes": keys},
                {"id": "body", "parent": "rig", "asset": "body.png"},
                {"id": "eyes", "parent": "rig", "asset": "eyes.png",
                 "keyframes": [{"t": 0, "opacity": .85}, {"t": .5, "opacity": 1}]},
            ],
        }
        (folder / "scene.json").write_text(json.dumps(scene, indent=2) + "\n",
                                           encoding="utf-8")

    manifest = {"version": 1, "canvas": {"width": w, "height": h, "fps": fps},
                "shots": [
        {"id": "wide", "scene": "establish/scene.json", "start": 2, "end": 14},
        {"id": "close", "scene": "reaction/scene.json", "start": 1, "end": 13},
    ]}
    out = root / "project.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(build(parser.parse_args().folder))
