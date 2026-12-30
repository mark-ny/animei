"""Original native-HD editable multiply, screen and additive lighting passes."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image
from runtime_matte_demo import build as build_matte


def gradient(path, width, height, color, peak, center):
    image=bytearray(width*height*4)
    for y in range(height):
        dy=(y-center[1])/(height*.5)
        for x in range(width):
            dx=(x-center[0])/(width*.5)
            strength=max(0.,1.-math.hypot(dx,dy))**1.4
            i=(y*width+x)*4
            image[i:i+4]=bytes((*color,round(peak*strength)))
    Image.frombytes("RGBA",(width,height),bytes(image)).save(path)


def build(root):
    p=build_matte(root)
    root=Path(root)
    doc=json.loads(p.read_text())
    gradient(root/"shadow.png",720,1000,(55,90,150),185,(360,500))
    gradient(root/"accent.png",350,310,(66,168,255),180,(175,155))
    shadow={"id":"cool-shadow","asset":"shadow.png","alpha_matte":"silhouette",
            "blend_mode":"multiply","transform":{"x":110,"y":480,"opacity":.9},
            "keyframes":[{"t":0,"x":110},{"t":1,"x":330},{"t":2,"x":440}]}
    highlight=next(row for row in doc["layers"] if row["id"]=="light-sweep")
    highlight["blend_mode"]="screen"
    accent={"id":"cool-glint","asset":"accent.png","alpha_matte":"silhouette",
            "blend_mode":"add","transform":{"x":570,"y":650,"opacity":.75},
            "keyframes":[{"t":0,"x":570,"opacity":.35},{"t":1,"x":430,"opacity":.95},
                         {"t":2,"x":580,"opacity":.45}]}
    pos=doc["layers"].index(highlight)
    doc["layers"].insert(pos,shadow)
    doc["layers"].insert(pos+2,accent)
    p.write_text(json.dumps(doc,indent=2)+"\n")
    normal=json.loads(json.dumps(doc))
    for row in normal["layers"]:row.pop("blend_mode",None)
    (root/"normal.json").write_text(json.dumps(normal,indent=2)+"\n")
    return p


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(build(parser.parse_args().folder))
