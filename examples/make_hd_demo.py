"""Build the original rig demo at a 1080×1920 output resolution.
The authored illustration remains 540×960; render directly into the larger
viewport, not by upscaling a finished video. For production, supply HD art.
"""
from pathlib import Path
import json,sys
from make_rig_demo import make

def build(out):
    out=Path(out)
    p=make(out)
    d=json.loads(p.read_text())
    d["canvas"]["width"]=1080
    d["canvas"]["height"]=1920
    for layer in d["layers"]:
        if "parent" not in layer:layer["parent"]="output-stage"
    d["layers"].append({"id":"output-stage","transform":{"scale":2}})
    for k in d.get("camera",{}).get("keyframes",[]):
        for prop in ("x","y"):
            if prop in k:k[prop]*=2
    path=out/"fullhd-scene.json"
    path.write_text(json.dumps(d,indent=2)+"\n")
    return path

if __name__=="__main__":
    print(build(Path(sys.argv[1] if len(sys.argv)>1 else "renders/hd-demo")))
