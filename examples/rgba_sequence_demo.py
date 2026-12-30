"""Original native-HD transparent character for PNG compositor interchange."""
import argparse
import json
from pathlib import Path

from project_hd_benchmark import _art, W, H, FPS


def build(root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    # Reuse the original vector-style mechanical character artwork, not
    # an opaque video. Both authored scenes have genuinely transparent
    # canvases and retain their articulated motion, camera and separate eyes.
    for name, zoom in (("wide",.95),("detail",1.43)):
        folder=root/name
        folder.mkdir()
        _art(folder,name,zoom)
        manifest=folder/"scene.json"
        scene=json.loads(manifest.read_text())
        scene["canvas"]["background"]="#00000000"
        scene["layers"]=[row for row in scene["layers"] if row["id"] in ("rig","body","eyes")]
        manifest.write_text(json.dumps(scene,indent=2)+"\n")
    project={"version":1,"canvas":{"width":W,"height":H,"fps":FPS},
             "shots":[{"id":"wide","scene":"wide/scene.json","start":2,"end":14},
                      {"id":"close","scene":"detail/scene.json","start":1,"end":13,"dissolve":4}]}
    path=root/"project.json"
    path.write_text(json.dumps(project,indent=2)+"\n")
    return path


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(build(parser.parse_args().folder))
