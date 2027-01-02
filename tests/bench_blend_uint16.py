"""Opt-in reproducible native dimension benchmark; original synthetic fixtures.
Run with two source checkouts, never as part of automatic unit discovery.
  python tests/bench_blend_uint16.py --baseline /exact/baseline --candidate . --out /tmp/result
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import resource
import statistics
import subprocess
import sys
import time
import wave

W,H,FPS=1080,1920,29
CASES=("multiply-opaque","screen-opaque","add-mixed","multiply-mixed","screen-mixed")
def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(path):return sha(Path(path).read_bytes())

def fixture(root):
    import numpy as np
    from PIL import Image
    root.mkdir(parents=True,exist_ok=False)
    # Original smooth abstract color fields, deliberately nonuniform; no
    # protected material or music. Overscan provides native integer crop.
    y,x=np.mgrid[:H+40,:W+40]
    for j,name in enumerate(("background","multiply","screen","add")):
        a=np.empty((H+40,W+40,4),dtype=np.uint8)
        a[:,:,0]=(x//11+y//13+37*j)%176+30
        a[:,:,1]=(x//21+2*(y//29)+71*j)%160+25
        a[:,:,2]=(2*(x//17)+y//31+29*j)%155+42
        a[:,:,3]=255 if name!="add" else ((x//7+y//9)%200+20)
        Image.fromarray(a,"RGBA").save(root/(name+".png"))
    layers=[]
    for j,name in enumerate(("background","multiply","screen","add")):
        layer={"id":name,"asset":name+".png","transform":{"x":-20,"y":-20}}
        if j:
            layer["blend_mode"]=name
            # Actual changing source crops; no exact held frame shortcut.
            layer["keyframes"]=[{"t":i/FPS,"x":-20+(i%5)-2} for i in range(FPS)]
        layers.append(layer)
    scene={"version":1,"canvas":{"width":W,"height":H,"fps":FPS,"duration":1,"background":"#000000"},"layers":layers}
    (root/"scene.json").write_text(json.dumps(scene))
    # Deterministic nonmusical low-amplitude PCM calibration noise.
    rng=random.Random(718)
    from array import array
    samples=array("h",(rng.randint(-1000,1000) for _ in range(48000)))
    if sys.byteorder!="little":samples.byteswap()
    with wave.open(str(root/"calibration.wav"),"wb") as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(48000);wav.writeframes(samples.tobytes())
    project={"version":1,"canvas":{"width":W,"height":H,"fps":FPS},"shots":[{"id":"graded","scene":"scene.json","start":0,"end":FPS}],"audio":"calibration.wav"}
    (root/"project.json").write_text(json.dumps(project))
    return {p.name:file_sha(p) for p in root.iterdir()}

def plane_worker(root):
    from PIL import Image
    import numpy as np
    from anime_engine.compositing import blend_patch
    box=(20,20,20+W,20+H)
    with Image.open(root/"background.png") as f:base=f.convert("RGBA").crop(box)
    rows={}
    for case in CASES:
        mode,suffix=case.split("-")
        with Image.open(root/(mode+".png")) as f:front=f.convert("RGBA").crop(box)
        if suffix=="mixed" and mode!="add":
            with Image.open(root/"add.png") as f:front.putalpha(f.convert("RGBA").crop(box).getchannel("A"))
        # One untimed warm-up; repeat measured blend only, copy/hashes outside.
        canvas=base.copy();blend_patch(canvas,(front,(0,0)),mode,backend="numpy")
        widths=[];digest=sha(canvas.tobytes());original=sha(front.tobytes())
        for _ in range(3):
            canvas=base.copy();start=time.perf_counter();blend_patch(canvas,(front,(0,0)),mode,backend="numpy");widths.append(time.perf_counter()-start)
            assert sha(canvas.tobytes())==digest and sha(front.tobytes())==original
        rows[case]={"seconds":widths,"median":statistics.median(widths),"rgba_sha256":digest}
    return {"plane":rows,"rss_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,"numpy":np.__version__}

def native_worker(root,output):
    from anime_engine.rendering import render_project
    # Full real scene parser, alpha composition, source identity checks, native
    # encoder, independent decode verification, no changed source settings.
    r=render_project(root/"project.json",output,cache_mib=32)
    def ff(*args):return subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(output),*args])
    # Hash decoded native RGB and stereo PCM; stream frame hashing to bound
    # scratch output to one frame and validate authored frame count exactly.
    p=subprocess.Popen(["ffmpeg","-v","error","-nostdin","-i",str(output),"-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE)
    rows=[]
    with p.stdout as stream:
        while data:=stream.read(W*H*3):
            assert len(data)==W*H*3
            rows.append(sha(data))
    assert p.wait()==0 and len(rows)==FPS
    pcm=ff("-map","0:a:0","-ar","48000","-ac","2","-f","s16le","-")
    assert len(pcm)%4==0
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(output)]))
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    assert (video["width"],video["height"])==(W,H) and int(video["nb_frames"])==FPS
    assert r["frames"]==FPS and r["decoded_frames"]==FPS and r["audio_timeline_samples"]==48000
    return {"render":r,"rgb_frame_sha256":rows,"pcm_sha256":sha(pcm),"decoded_stereo_samples":len(pcm)//4,"mp4_sha256":file_sha(output),"video_rate":video["r_frame_rate"],"duration":info["format"]["duration"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path);parser.add_argument("--candidate",type=Path);parser.add_argument("--out",type=Path)
    parser.add_argument("--worker",choices=("plane","native"));parser.add_argument("--fixture",type=Path);parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.worker:
        print(json.dumps(plane_worker(args.fixture) if args.worker=="plane" else native_worker(args.fixture,args.output)));return
    if not(args.baseline and args.candidate and args.out):parser.error("provide baseline, candidate and out")
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=False);root=out/"fixture";source_hashes=fixture(root)
    repos={"baseline":args.baseline.resolve(),"candidate":args.candidate.resolve()}
    env={**os.environ,"PYTHONNOUSERSITE":"1","OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"}
    # Pin existing optional optimization switches off; test only the blend math.
    for key in list(env):
        if key.startswith("ANIMEI_"):env.pop(key)
    raw={"base_sha":"2a9c4319150cb7bb92eccbf01b8fee9a504dd47f","sources":source_hashes,"plane":[],"native":[]}
    for mode,pairs in (("plane",5),("native",3)):
        for i in range(pairs):
            # Alternate order to limit systematic thermal/cache drift.
            order=("baseline","candidate") if i%2==0 else ("candidate","baseline")
            for kind in order:
                repo=repos[kind];tag=f"{mode}-{i}-{kind}"
                cmd=[sys.executable,str(Path(__file__).resolve()),"--worker",mode,"--fixture",str(root)]
                if mode=="native":cmd+=["--output",str(out/(tag+".mp4"))]
                proc=subprocess.run(cmd,cwd=repo,env={**env,"PYTHONPATH":str(repo)},capture_output=True,text=True)
                (out/(tag+".stdout")).write_text(proc.stdout);(out/(tag+".stderr")).write_text(proc.stderr)
                if proc.returncode:raise RuntimeError(f"{tag} failed {proc.returncode}: {proc.stderr}")
                row=json.loads(proc.stdout);raw[mode].append({"kind":kind,"pair":i,**row})
                (out/"raw.json").write_text(json.dumps(raw,indent=2))
                print(tag, row["render"]["seconds"] if mode=="native" else {k:round(v["median"],5) for k,v in row["plane"].items()},flush=True)
    assert source_hashes=={p.name:file_sha(p) for p in root.iterdir()}
    for case in CASES:assert len({r["plane"][case]["rgba_sha256"] for r in raw["plane"]})==1
    for key in ("rgb_frame_sha256","pcm_sha256","decoded_stereo_samples","video_rate","duration"):
        assert all(row[key]==raw["native"][0][key] for row in raw["native"]),key
    med=lambda mode,kind,key:statistics.median(key(r) for r in raw[mode] if r["kind"]==kind)
    def pair(mode,key):
        a=med(mode,"baseline",key);b=med(mode,"candidate",key)
        return {"old":a,"new":b,"relative_change_pct":100*(b-a)/a}
    results={"plane":{c:pair("plane",lambda r:r["plane"][c]["median"]) for c in CASES},"native_wall_s":pair("native",lambda r:r["render"]["seconds"]),"native_encode_s":pair("native",lambda r:r["render"]["encode_seconds"]),"native_peak_rss_mib":pair("native",lambda r:r["render"]["process_peak_rss_mib"]),"native_pixel_pcm_parity":True,"source_sha_unchanged":True,"mp4_byte_identical":len({r["mp4_sha256"] for r in raw["native"]})==1,"frame_count":FPS,"decoded_stereo_samples":raw["native"][0]["decoded_stereo_samples"]}
    (out/"summary.json").write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2),flush=True)
if __name__=="__main__":main()
