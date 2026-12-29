"""Original, public-safe robot weight-shift contact calibration scene."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

INK = "#172f3b"
TEAL = "#238d88"
MINT = "#8ee0c9"
CREAM = "#fae8bb"


def make(directory):
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    (out / "sprites").mkdir(exist_ok=True)
    layers, chains = [], []

    def art(name, size, draw):
        im = Image.new("RGBA", size)
        draw(ImageDraw.Draw(im))
        im.save(out / "sprites" / f"{name}.png")
        return f"sprites/{name}.png"

    def layer(name, transform=None, parent=None, z=1, asset=None, pivot=(0, 0), keys=None):
        row = {"id": name, "transform": transform or {}, "z": z}
        if parent:
            row["parent"] = parent
        if asset:
            row.update(asset=asset, pivot=list(pivot))
        if keys:
            row["keyframes"] = keys
        layers.append(row)

    def background(d):
        d.rectangle((0, 0, 539, 959), fill="#102432")
        d.ellipse((35, 220, 505, 795), fill="#183e48")
        for x in range(60, 501, 40):
            d.line((x, 800, x, 810), fill="#557d7b", width=1)
        d.line((45, 800, 495, 800), fill=MINT, width=2)
        for x in (210, 330):
            d.line((x, 747, x, 817), fill="#93afac", width=1)
            d.ellipse((x-12, 763, x+12, 787), outline=MINT, width=2)
        try:
            title = ImageFont.truetype("DejaVuSans-Bold.ttf", 30)
            sans = ImageFont.truetype("DejaVuSans.ttf", 18)
        except OSError:
            title = sans = ImageFont.load_default()
        d.text((45, 66), "ANIMEI / CONTACT LAB", font=title, fill=CREAM)
        d.text((45, 112), "WEIGHT SHIFT • PLANTED ANKLES", font=sans, fill=MINT)
        d.line((45, 150, 495, 150), fill=MINT, width=2)
        d.text((45, 855), "WORLD-SPACE PIN / 2-BONE IK", font=sans, fill=CREAM)

    layer("bg", z=0, asset=art("background", (540, 960), background))
    layer("root", {"x": 270, "y": 590}, keys=[
        {"t": .75, "x": 252, "y": 610},
        {"t": 1.75, "x": 292, "y": 594},
        {"t": 2.75, "x": 280, "y": 617},
        {"t": 4, "x": 270, "y": 590},
    ])

    def bar(d, length, width, color):
        cy = width // 2
        d.rounded_rectangle((1, 1, length + width - 2, width - 2),
                            radius=cy-2, fill=color, outline=INK, width=4)
        d.line((cy+10, cy-9, length+cy-10, cy-9), fill=MINT, width=3)
        d.ellipse((cy-10, cy-10, cy+10, cy+10), fill=CREAM, outline=INK, width=2)

    thigh = art("thigh", (96+42, 42), lambda d: bar(d, 96, 42, "#378582"))
    shin = art("shin", (104+38, 38), lambda d: bar(d, 104, 38, "#24656b"))
    def draw_boot(d):
        d.rounded_rectangle((3, 9, 81, 43), radius=13, fill=CREAM, outline=INK, width=4)
        d.line((9, 34, 75, 34), fill=INK, width=3)
        d.ellipse((31, 1, 51, 21), fill=MINT, outline=INK, width=3)
    boot = art("boot", (85, 46), draw_boot)

    for side, hip, foot, bend in (("l", -42, -60, -1), ("r", 42, 60, 1)):
        u, l, target = ("thigh_"+side, "shin_"+side, "pin_"+side)
        layer(u, {"x": hip}, "root", 2)
        layer(u+"_art", {}, u, 2, thigh, (21, 21))
        layer(l, {"x": 96}, u, 3)
        layer(l+"_art", {}, l, 3, shin, (19, 19))
        layer(target, {"x": foot, "y": 185}, "root", 4)
        # Boot art follows the contact target, not the rotating shin.
        # With a translation-only parent and enforced reach, its ankle and
        # sole stay stationary. Do not do this for unreachable/free targets.
        layer("boot_"+side, {}, target, 5, boot, (42, 11))
        chains.append({"upper": u, "lower": l, "target": target,
                       "upper_length": 96, "lower_length": 104, "bend": bend})

    def torso(d):
        d.rounded_rectangle((3, 3, 166, 178), radius=34, fill=TEAL, outline=INK, width=5)
        d.rounded_rectangle((19, 20, 149, 72), radius=18, fill=INK)
        d.ellipse((61, 28, 109, 65), fill=MINT)
        d.line((24, 119, 145, 119), fill=MINT, width=3)
        d.rounded_rectangle((42, 135, 127, 159), radius=6, fill="#28656b")
    layer("chest", {}, "root", 8)
    def armbar(d):
        bar(d, 79, 35, "#378582")
    arm = art("arm", (114, 35), armbar)
    fore = art("forearm", (105, 33), lambda d: bar(d, 72, 33, "#28656b"))
    hand = art("hand", (43, 43), lambda d: d.ellipse((1,1,41,41),fill=CREAM,outline=INK,width=4))
    for side, x, rot in (("l", -70, 110), ("r", 70, 70)):
        upper, lower = "arm_"+side, "fore_"+side
        layer(upper, {"x": x, "y": -140, "rotation": rot}, "chest", 6)
        layer(upper+"_art", {}, upper, 6, arm, (17, 17))
        layer(lower, {"x": 79, "rotation": 0}, upper, 7)
        layer(lower+"_art", {}, lower, 7, fore, (16, 16))
        layer("hand_"+side, {"x": 72}, lower, 7, hand, (21,21))
    layer("torso", {"y": -8}, "chest", 8, art("torso", (170, 182), torso), (85,165))
    def head(d):
        d.rounded_rectangle((2, 2, 158, 126), radius=46, fill=CREAM, outline=INK, width=5)
        d.rounded_rectangle((15, 30, 145, 94), radius=27, fill=INK)
        d.ellipse((43, 51, 58, 66), fill=MINT)
        d.ellipse((102, 51, 117, 66), fill=MINT)
        d.arc((66, 70, 94, 86), 0, 180, fill=MINT, width=2)
    layer("head", {"y": -170}, "chest", 9, art("head", (161, 129), head), (80,115))

    scene = {"version": 1, "canvas": {"width": 540, "height": 960, "fps": 24, "duration": 4},
             "layers": layers, "ik": chains}
    recipe = {
        "version": 1,
        "poses": {
            "lean_l": {"chest": {"rotation": -7}, "head": {"rotation": 5},
                       "arm_l": {"rotation": 118}, "arm_r": {"rotation": 85}},
            "lean_r": {"chest": {"rotation": 8}, "head": {"rotation": -6},
                       "arm_l": {"rotation": 92}, "arm_r": {"rotation": 65}},
            "crouch": {"chest": {"rotation": 0}, "head": {"rotation": 1},
                       "arm_l": {"rotation": 110}, "arm_r": {"rotation": 70}},
            "rest": {"chest": {"rotation": 0}, "head": {"rotation": 0}},
        },
        "beats": [
            {"at": .75, "pose": "lean_l", "blend": .75},
            {"at": 1.75, "pose": "lean_r", "blend": 1},
            {"at": 2.75, "pose": "crouch", "blend": 1},
            {"at": 4, "pose": "rest", "blend": 1.25},
        ],
        "contacts": [
            {"target": "pin_l", "start": 0, "end": 4},
            {"target": "pin_r", "start": 0, "end": 4},
        ],
    }
    for name, data in (("base.json", scene), ("acting.json", recipe)):
        (out / name).write_text(json.dumps(data, indent=2))
    return out


if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "renders/contact"))
