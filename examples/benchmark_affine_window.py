"""Compare exact native multi-shot frames and the optional affine source window."""
import argparse
import hashlib
import json
import os
import time

from anime_engine.core import integer
from anime_engine.rendering import peak_rss_mib,make_cache
from anime_engine.timeline import Project


def benchmark(path, frames=None, *, all_frames=False, cache_mib=0):
    project=Project(path)
    if all_frames:
        frames=range(project.frames)
    elif frames is None:
        count=min(10,project.frames)
        frames=[n*(project.frames-1)//(count-1) for n in range(count)] if count>1 else [0]
    frames=[integer(i,"frame",0,project.frames-1) for i in frames]
    if not frames or len(frames)>18000:
        raise ValueError("expected 1-18000 sampled frames")
    cache=make_cache(cache_mib)
    digest=hashlib.sha256()
    each=[]
    start=time.perf_counter()
    cpu=time.process_time()
    for frame in frames:
        raw=project.frame(frame,patch_cache=cache).tobytes()
        digest.update(raw)
        each.append(hashlib.sha256(raw).hexdigest())
    return {"mode":os.environ.get("ANIMEI_AFFINE_WINDOW","0"),"frames":frames,
            "size":list(project.size),"fps":project.fps,"rgba_sha256":digest.hexdigest(),
            "frame_sha256":each,"render_seconds":time.perf_counter()-start,
            "cpu_seconds":time.process_time()-cpu,"process_peak_rss_mib":peak_rss_mib(),
            "cache_mib":cache_mib,"cache":cache.stats() if cache else None}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--frames",type=int,nargs="+")
    g.add_argument("--all",action="store_true",help="hash every project frame")
    p.add_argument("--cache-mib",type=int,default=0)
    a=p.parse_args()
    print(json.dumps(benchmark(a.project,a.frames,all_frames=a.all,cache_mib=a.cache_mib),indent=2))
