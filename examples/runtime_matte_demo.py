"""Original native-HD moving light clipped to a separately editable silhouette."""
import argparse
import json
from pathlib import Path

from PIL import Image
from project_hd_benchmark import _art


def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    _art(root,"wide",.95)
    p=root/"scene.json"
    scene=json.loads(p.read_text())
    # Keep the original layered robot and moving camera; use a neutral
    # solid canvas so the matte is clearly visible against it.
    scene["canvas"]["background"]="#172C38"
    layers=[row for row in scene["layers"] if row["id"] in ("rig","body","eyes")]
    w,h=640,820
    data=bytearray(w*h*4)
    for y in range(h):
        center=200+.30*y
        for x in range(w):
            distance=abs(x-center)
            strength=max(0.,1.-distance/125)**1.5
            vertical=min(1.,y/55,(h-1-y)/55)
            a=round(114*strength*vertical)
            i=(y*w+x)*4
            data[i:i+4]=bytes((255,220,143,a))
    Image.frombytes("RGBA",(w,h),bytes(data)).save(root/"sweep.png")
    # The light follows its own world-space animation, not the body rig.
    # Its separately editable matte follows the rig and stays invisible.
    silhouette={"id":"silhouette","parent":"rig","asset":"body.png","matte_only":True}
    light={"id":"light-sweep","asset":"sweep.png","alpha_matte":"silhouette",
           "transform":{"x":60,"y":450,"opacity":.9},
           "keyframes":[{"t":0,"x":60},{"t":1,"x":290},{"t":2,"x":625}]}
    scene["layers"]=[layers[0],layers[1],silhouette,light,layers[2]]
    p.write_text(json.dumps(scene,indent=2)+"\n")
    # Separate neutral baseline retains the artwork/clock without clipping.
    unmasked=json.loads(json.dumps(scene))
    unmasked["layers"]=[row for row in unmasked["layers"] if row["id"]!="silhouette"]
    for row in unmasked["layers"]:row.pop("alpha_matte",None)
    (root/"unmasked.json").write_text(json.dumps(unmasked,indent=2)+"\n")
    return p


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(build(parser.parse_args().folder))
