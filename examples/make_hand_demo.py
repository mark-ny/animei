"""Build the original pen/hand layer stack and a short grip-preserving gesture."""
from __future__ import annotations
import json
from pathlib import Path
import sys

from anime_engine.authoring import make_rig
from anime_engine.paint import paint
from anime_engine.core import Scene


def make(out):
    src=Path(__file__).resolve().parent/"hand_grip"
    out=Path(out)
    paint(src/"art.json",out)
    base=make_rig(out/"layers.json",src/"rig.json",output="grip-rest.json",fps=12,duration=2)
    data=json.loads(base.read_text())
    for layer in data["layers"]:
        if layer["id"]=="wrist":
            layer["keyframes"]=[
                {"t":.5,"rotation":-4},
                {"t":1,"rotation":4},
                {"t":1.5,"rotation":-3},
                {"t":2,"rotation":0},
            ]
        elif layer["id"]=="pen":
            # Hinge about the grip; the marker at the grip remains exactly
            # coincident with the foreground finger's authored contact.
            layer["keyframes"]=[
                {"t":.5,"rotation":5},
                {"t":1,"rotation":-5},
                {"t":1.5,"rotation":3},
                {"t":2,"rotation":0},
            ]
    output=out/"grip-motion.json"
    with output.open("x") as f:
        json.dump(data,f,indent=2)
    Scene(output)
    return output


if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/hand-grip"))
