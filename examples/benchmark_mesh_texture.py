"""Measure retained mesh textures and exact native RGBA in a fresh process.

Run from a chosen engine checkout with PYTHONPATH=. to compare revisions.
No output video is retained; every sampled raw frame contributes to the hash.
"""
import argparse
import hashlib
import json
import time

from anime_engine.core import Scene, integer
from anime_engine.rendering import peak_rss_mib


def benchmark(path, *, samples=9):
    integer(samples,"sample count",1,18000)
    wall=time.perf_counter()
    cpu=time.process_time()
    scene=Scene(path)
    loaded=time.perf_counter()
    count=min(samples,scene.frames)
    indices=[i*(scene.frames-1)//(count-1) for i in range(count)] if count>1 else [0]
    digest=hashlib.sha256()
    per_frame=[]
    for index in indices:
        raw=scene.frame(index).tobytes()
        digest.update(raw)
        per_frame.append(hashlib.sha256(raw).hexdigest())
    elapsed=time.perf_counter()-loaded
    meshes=[layer["mesh"] for layer in scene.layers if "mesh" in layer]
    textures=[mesh._texture for mesh in meshes if mesh._texture is not None]
    return {"source_pixels":scene.total_pixels,"frames":len(indices),"indices":indices,
            "size":list(scene.size),"rgba_sha256":digest.hexdigest(),"frame_sha256":per_frame,
            "mesh_texture_bytes":sum(texture.nbytes for texture in textures),
            "mesh_texture_shapes":[list(texture.shape) for texture in textures],
            "load_seconds":loaded-wall,"render_seconds":elapsed,
            "cpu_seconds":time.process_time()-cpu,"process_peak_rss_mib":peak_rss_mib()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("--samples",type=int,default=9)
    a=parser.parse_args()
    print(json.dumps(benchmark(a.scene,samples=a.samples),indent=2))
