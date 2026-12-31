"""Clean-room rebuild of the complete original v0.36 courier story.

Run from a source checkout with explicit local dependencies. No downloads,
private proof directories, network or existing project files are read.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import wave
import zlib

from anime_engine.project_bundle import _rename_noreplace, _target
from anime_engine.timeline import Project
from examples.courier_signal_dialogue_demo import RHUBARB_HASH
from examples.courier_matched_story_demo import PROJECT_SHA, MIX_SHA
from examples.courier_continuous_turn_demo import BASELINE_WAV_SHA, BASELINE_CUE_SHA

SOURCE_ROOT=Path(__file__).resolve().parents[1]
REFERENCE_FILES=101
# Canonical sorted path+SHA256 inventory of the original published v0.36
# generated source closure, before diagnostic renders/rebuild reports.
REFERENCE_CLOSURE_SHA="155a91e96c342eb93a01353e39f4d135638ebc7ea5da7a9d58f066c9f2a0fbfc"
REFERENCE_FINAL_SCENES={
    "retrieve/courier-scene.json":"03b40328b47c29810c8cc1c9ba129dd47579a407f554f53417c2f5553af7a9d6",
    "dialogue/turn-scene.json":"b7c4a941e5ca5271ebe2ca726cb830498336c97730e40f728fbce308926f9510",
    "insert/signal-insert-scene.json":"a56a3e094aa1c5905bc5c66a7857d8d7a3be15e6d72e2dd4042b5ff81ee99fda",
    "wall/signal-wall-scene.json":"fb608b2f6d4ad9067dd49faeb7ac956c0765f7ae756da419699a60808ae00fcb",
}
FRAMES=238;FPS=24;RATE=48000
NATIVE_SAMPLES=(0,95,96,108,149,189,190,214,237)


def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""):h.update(block)
    return h.hexdigest()


def closure_inventory(root):
    root=Path(root).resolve()
    if not root.is_dir():raise ValueError("source closure must be a directory")
    rows=[]
    for p in sorted(root.rglob("*")):
        mode=p.lstat().st_mode
        if stat.S_ISDIR(mode):continue
        if not stat.S_ISREG(mode):raise ValueError("source closure cannot contain links or special files")
        rows.append({"path":p.relative_to(root).as_posix(),"sha256":digest(p)})
    return rows,hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def local_dependencies(rhubarb=None):
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    binary=Path(rhubarb).expanduser() if rhubarb is not None else shutil.which("rhubarb")
    if not ffmpeg or not ffprobe or binary is None:
        raise ValueError("local FFmpeg/ffprobe and pinned Rhubarb 1.14.0 are required; supply --rhubarb PATH (no automatic downloads)")
    binary=Path(binary).resolve(strict=True)
    if not binary.is_file() or not os.access(binary,os.X_OK) or digest(binary)!=RHUBARB_HASH:
        raise ValueError("expected executable with pinned original Rhubarb 1.14.0 SHA256")
    def version(argv):
        text=subprocess.check_output(argv,stderr=subprocess.STDOUT,timeout=20,text=True)
        return next((line.strip() for line in text.splitlines() if line.strip()),"unknown")
    filters=subprocess.check_output([ffmpeg,"-hide_banner","-filters"],stderr=subprocess.STDOUT,timeout=20,text=True)
    if not any(" flite " in line for line in filters.splitlines()):
        raise ValueError("local FFmpeg must include the FLITE source filter")
    import PIL
    try:import numpy
    except ImportError as error:raise ValueError("NumPy is required for native skinned mesh proofs") from error
    tools={"python":platform.python_version(),"platform":platform.system(),"machine":platform.machine(),
        "pillow":PIL.__version__,"numpy":numpy.__version__,"zlib_compile":zlib.ZLIB_VERSION,
        "zlib_runtime":zlib.ZLIB_RUNTIME_VERSION,"ffmpeg":version([ffmpeg,"-version"]),
        "ffprobe":version([ffprobe,"-version"]),"rhubarb":version([str(binary),"--version"]),
        "rhubarb_sha256":RHUBARB_HASH,"ffmpeg_flite":True}
    return binary,tools


def run_step(module,args,*,timeout=600):
    """Isolate generators' native image memory; never execute fetched code."""
    environment=dict(os.environ)
    environment["PYTHONPATH"]=str(SOURCE_ROOT)
    environment["PYTHONHASHSEED"]="0"
    argv=[sys.executable,"-m",module,*map(str,args)]
    start=time.monotonic()
    p=subprocess.run(argv,cwd=SOURCE_ROOT,env=environment,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=timeout)
    if p.returncode:
        details=(p.stderr or p.stdout).strip()[-1800:]
        raise RuntimeError(f"local step {module} failed (exit {p.returncode}): {details}")
    return p.stdout,round(time.monotonic()-start,3)


def validate_source(root):
    project=Project(root/"project.json")
    # Existing recipes already enforce exact source inputs and audio SHA.
    # Final closure equality is a stronger release-level assertion, not
    # an option to override those guards on a different toolchain.
    rows,closure=closure_inventory(root)
    if len(rows)!=REFERENCE_FILES or closure!=REFERENCE_CLOSURE_SHA:
        raise ValueError(f"generated v0.36 source closure differs (files {len(rows)}, SHA256 {closure}); compare toolchain versions, do not bypass revision guards")
    expected={"project.json":PROJECT_SHA,"dialogue/dialogue.wav":BASELINE_WAV_SHA,
        "dialogue/dialogue-cues.json":BASELINE_CUE_SHA,"mixed-timeline.wav":MIX_SHA,**REFERENCE_FINAL_SCENES}
    for name,sha in expected.items():
        if digest(root/name)!=sha:raise ValueError(f"reference dependency differs: {name}")
    if (project.frames,project.fps,project.size)!=(FRAMES,FPS,(1080,1920)):
        raise ValueError("published visual frame clock differs")
    clips=project.audio_clips
    if len(clips)!=1 or clips[0].timeline_start_sample!=192000 or clips[0].timeline_end_sample!=380000:
        raise ValueError("published audio clock differs")
    return project,{"files":len(rows),"closure_sha256":closure,"reference_match":True,
        "inventory":rows,"key_dependencies":expected,"project":project.summary()}


def verify_native(project,video,mix):
    """Independently decode actual full media, check source samples and clock."""
    import numpy as np
    width,height=project.size;size=width*height*3;errs={};count=0
    p=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-i",str(video),"-map","0:v:0",
        "-pix_fmt","rgb24","-f","rawvideo","-"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        while True:
            raw=p.stdout.read(size)
            if not raw:break
            if len(raw)!=size or count>=FRAMES:raise ValueError("native video decode frame count differs")
            if count in NATIVE_SAMPLES:
                actual=np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3).astype(np.int16)
                expected=np.asarray(project.frame(count).convert("RGB"),dtype=np.int16)
                errs[str(count)]=float(np.abs(actual-expected).mean())
            count+=1
        p.stdout.close()
        if p.wait(timeout=30) or count!=FRAMES:raise ValueError("native video failed full independent decode")
    finally:
        if p.poll() is None:p.kill();p.wait(timeout=10)
        p.stderr.close()
    with wave.open(str(mix),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())!=(2,2,RATE,476000):
            raise ValueError("published PCM mix contract differs")
        pcm=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").reshape(-1,2).astype(float)
    raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(video),"-map","0:a:0",
        "-ar",str(RATE),"-ac","2","-f","s16le","-"],timeout=60)
    audio=np.frombuffer(raw,dtype="<i2").reshape(-1,2).astype(float)
    if not len(pcm)<=len(audio)<len(pcm)+1024:raise ValueError("unexpected codec audio padding")
    a=audio[:len(pcm)]
    corrs={}
    for offset in range(-12,13):
        x=pcm[max(-offset,0):len(pcm)-max(offset,0),0]
        y=a[max(offset,0):len(pcm)-max(-offset,0),0]
        corrs[offset]=float(np.corrcoef(x,y)[0,1])
    if max(corrs,key=corrs.get)!=0 or corrs[0]<.99:raise ValueError("audio sample alignment differs")
    first,after=project.audio_clips[0].timeline_start_sample,project.audio_clips[0].timeline_end_sample
    lead=float(np.abs(a[:first]).max());tail=float(np.abs(a[after:]).max())
    if lead or tail:raise ValueError("unexpected nonzero audio outside registered clip")
    if max(errs.values())>5:raise ValueError("decoded video differs unexpectedly from source scene frames")
    return {"decoded_frames":count,"native_frame_mae":errs,"max_native_frame_mae":max(errs.values()),
        "source_audio_samples":len(pcm),"decoded_audio_samples":len(audio),"codec_padding":len(audio)-len(pcm),
        "best_sample_offset":0,"audio_correlation_at_zero":corrs[0],"leading_peak":lead,"trailing_peak":tail,
        "video_sha256":digest(video)}


def build(target,rhubarb=None,*,render=True):
    target=_target(target,folder=True)
    binary,tools=local_dependencies(rhubarb)
    steps=[]
    def step(module,args,timeout=600):
        print(f"Rebuild: {module}",file=sys.stderr,flush=True)
        stdout,seconds=run_step(module,args,timeout=timeout)
        steps.append({"module":module,"seconds":seconds})
        return stdout
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-rebuild-") as temp:
        stage=Path(temp)
        # Strict original source generator order. These paths are all inside
        # this invocation's private staging directory, never a prior proof.
        pickup=stage/"pickup";refined=stage/"refined";retrieve=stage/"retrieval"
        turn_art=stage/"turn-art";dialogue=stage/"dialogue"
        signal_art=stage/"signal-art";story=stage/"story";identity=stage/"identity";final=stage/"final"
        step("examples.courier_pickup_demo",[pickup])
        step("examples.courier_refinement_demo",[pickup/"courier-scene.json",refined])
        step("examples.courier_tucked_retrieval_demo",[refined/"courier-refined-scene.json",retrieve])
        step("examples.courier_turn_portrait",[turn_art])
        step("examples.courier_continuous_turn_demo",[turn_art/"courier-dialogue-scene.json",dialogue,"--rhubarb",binary])
        step("examples.courier_signal_insert",[signal_art])
        step("examples.courier_signal_story_demo",[retrieve/"courier-scene.json",dialogue/"turn-scene.json",signal_art,story])
        step("examples.courier_identity_reink",[refined/"courier-refined-scene.json",identity])
        step("examples.courier_matched_story_demo",[story/"project.json",identity,final])
        project,source=validate_source(final)
        report={"version":1,"source_only":not render,"toolchain":tools,"steps":steps,"source":source,
            "note":"No previous generated media read; reference SHA guards require matching deterministic source bytes. Encoder bytes can vary across FFmpeg builds."}
        if render:
            video=final/"story.mp4"
            render_report=json.loads(step("anime_engine",["render-project",final/"project.json","--out",video,"--cache-mib",0],timeout=1800))
            strict=json.loads(step("anime_engine",["verify-project",final/"project.json",video],timeout=120))
            if not strict.get("valid"):raise ValueError("strict native export verification failed")
            report["render"]={k:v for k,v in render_report.items() if k!="output"}
            report["strict_verify"]=strict
            report["independent_decode"]=verify_native(project,video,final/"mixed-timeline.wav")
        (final/"rebuild-report.json").write_text(json.dumps(report,indent=2)+"\n")
        # Only complete, verified output becomes visible. Concurrent target
        # collision is refused by atomic Linux exclusive rename.
        _rename_noreplace(final,target)
    return target/"project.json"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",help="fresh output directory under an existing parent")
    p.add_argument("--rhubarb",help="pinned trusted local executable (otherwise PATH lookup)")
    p.add_argument("--source-only",action="store_true",help="validate exact source closure without MP4 rendering")
    a=p.parse_args()
    try:print(build(a.out,a.rhubarb,render=not a.source_only))
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as error:p.exit(1,f"courier rebuild: {error}\n")
