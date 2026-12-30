"""Benchmark actual authored lighting blocks in the current engine checkout.

Capture at most 80 deterministic NumPy blocks from a bounded project sample,
then replay their exact bytes in-memory. Scene capture is excluded from the
kernel timing; this does not measure whole-frame render speed.
"""
import argparse
import hashlib
import json
import time

from anime_engine.core import integer
from anime_engine.timeline import Project
from anime_engine import compositing as comp


def benchmark(path, frames, *, repeats=3, batches=3):
    import numpy as np
    repeats=integer(repeats,"repeats",1,10)
    batches=integer(batches,"batches",1,6)
    project=Project(path)
    if not 1<=len(frames)<=32:
        raise ValueError("select 1-32 project frames")
    frames=[integer(i,"frame",0,project.frames-1) for i in frames]
    old=comp._blend_numpy
    samples=[]
    count=opaque=sparse=pixels=0
    def capture(front,back,mode,np):
        nonlocal count,opaque,sparse,pixels
        f=np.frombuffer(front,dtype=np.uint8).reshape(-1,4)
        b=np.frombuffer(back,dtype=np.uint8).reshape(-1,4)
        count+=1
        pixels+=len(f)
        opaque+=bool(np.all(b[:,3]==255))
        sparse+=np.count_nonzero(f[:,3])*2<len(f)
        # Existing block cap bounds retained samples to at most 40 MiB.
        if count%6==1 and len(samples)<80:
            samples.append((front,back,mode))
        return old(front,back,mode,np)
    comp._blend_numpy=capture
    try:
        for frame in frames:
            project.frame(frame)
    finally:
        comp._blend_numpy=old
    if not samples:
        raise ValueError("no NumPy nonnormal layer blend blocks were sampled")
    stats=[]
    for _ in range(batches):
        digest=hashlib.sha256()
        wall,cpu=time.perf_counter(),time.process_time()
        for __ in range(repeats):
            for front,back,mode in samples:
                digest.update(old(front,back,mode,np))
        stats.append({"wall_seconds":time.perf_counter()-wall,
                      "cpu_seconds":time.process_time()-cpu,"sha256":digest.hexdigest()})
    return {"frames":frames,"blocks":count,"opaque_blocks":opaque,"sparse_blocks":int(sparse),
            "pixels":pixels,"sample_blocks":len(samples),
            "sample_pixels":sum(len(front)//4 for front,_,_ in samples),
            "repeats":repeats,"batches":stats}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--frames",nargs="+",type=int,required=True)
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--batches",type=int,default=3)
    a=p.parse_args()
    print(json.dumps(benchmark(a.project,a.frames,repeats=a.repeats,batches=a.batches),indent=2))
