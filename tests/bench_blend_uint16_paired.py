"""Isolate exact baseline/current opaque-backdrop kernel inside one Python process.
Use same full native-size blend_patch, alternate old/current in each pair.
This diagnostic reduces cross-process CPU noise; separate native export
measurements remain the primary end-to-end evidence.
"""
import importlib.util, json, os, sys, time, statistics
from pathlib import Path
from hashlib import sha256
from PIL import Image
from anime_engine import compositing as comp

base=Path(sys.argv[1]);fixture=Path(sys.argv[2])
spec=importlib.util.spec_from_file_location("anime_engine._cycle64_base",base/"anime_engine/compositing.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
new=comp._opaque_rgb
if hasattr(os,"sched_getaffinity"):
    cpus=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(cpus)})
def digest(im):return sha256(im.tobytes()).hexdigest()
box=(20,20,1100,1940)
with Image.open(fixture/"background.png") as im:back=im.convert("RGBA").crop(box)
result={}
for case in ("multiply-opaque","screen-opaque","add-mixed","multiply-mixed","screen-mixed"):
    mode,alpha=case.split("-")
    with Image.open(fixture/(mode+".png")) as im:src=im.convert("RGBA").crop(box)
    if alpha=="mixed" and mode!="add":
        with Image.open(fixture/"add.png") as im:src.putalpha(im.convert("RGBA").crop(box).getchannel("A"))
    rows=[]
    expected=None
    for i in range(-1,20):
        order=("baseline","candidate") if i%2==0 else ("candidate","baseline")
        timings={}
        for kind in order:
            comp._opaque_rgb=old._opaque_rgb if kind=="baseline" else new
            canvas=back.copy();t=time.perf_counter();comp.blend_patch(canvas,(src,(0,0)),mode,backend="numpy");elapsed=time.perf_counter()-t
            current=digest(canvas)
            if expected is None:expected=current
            assert current==expected
            timings[kind]=elapsed
        if i>=0:rows.append(timings)
    a=statistics.median(x["baseline"] for x in rows);b=statistics.median(x["candidate"] for x in rows)
    result[case]={"paired_runs":rows,"base_median_s":a,"candidate_median_s":b,"relative_change_pct":100*(b-a)/a,"paired_median_ratio_change_pct":100*(statistics.median(x["candidate"]/x["baseline"] for x in rows)-1),"rgba_sha256":expected}
    print(case,a,b,result[case]["relative_change_pct"],file=sys.stderr,flush=True)
comp._opaque_rgb=new
print(json.dumps(result,indent=2))
