"""Profile actual authored layer blends with or without the optional NumPy backend."""
import argparse
import json
import sys
import time


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("--without-numpy",action="store_true",
                        help="simulate a missing optional NumPy (a non-mesh scene is required)")
    parser.add_argument("--start",type=int,default=2)
    parser.add_argument("--step",type=int,default=3)
    parser.add_argument("--max-frames",type=int,default=8)
    parser.add_argument("--cache-mib",type=int,default=16)
    args=parser.parse_args()
    if args.without_numpy:
        # Run in a fresh process, before importing any engine modules.
        sys.modules["numpy"]=None
    from anime_engine.core import Scene
    from anime_engine.rendering import profile
    scene=Scene(args.scene)
    cpu,wall=time.process_time(),time.monotonic()
    result=profile(scene,args.cache_mib,args.start,args.step,args.max_frames)
    result["process_cpu_seconds"]=round(time.process_time()-cpu,4)
    result["profile_wall_seconds"]=round(time.monotonic()-wall,4)
    result["blend_backend_requested"]="without-numpy" if args.without_numpy else "auto"
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
