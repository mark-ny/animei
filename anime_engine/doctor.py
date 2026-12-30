"""Offline local Animei dependency and bounded video toolchain acceptance check."""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile

from . import __version__

MAX_REPORT = 64 * 1024
SMOKE_FRAMES = 4
SMOKE_FPS = 12
SMOKE_AUDIO_SAMPLES = 16000


def _release(value):
    match=re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?(?:\.post\d+)?(?:\+[A-Za-z0-9._-]+)?",value or "")
    return tuple(int(part or 0) for part in match.groups()) if match else None


def _module(name, minimum, maximum):
    try:
        module=importlib.import_module(name)
        if name=="PIL":
            importlib.import_module("PIL.Image")
        elif name=="numpy":
            module.empty((1,),dtype=module.uint8)
        version=str(getattr(module,"__version__","unknown"))
        release=_release(version)
        return {"ok":bool(release and minimum<=release<maximum), "version":version,
                "required_range":f">={minimum[0]}.{minimum[1]},<{maximum[0]}",
                "imported":True}
    except Exception as exc:
        return {"ok":False,"imported":False,"version":None,
                "error":type(exc).__name__,"required_range":f">={minimum[0]}.{minimum[1]},<{maximum[0]}"}


def _engine():
    try:
        distribution=importlib.metadata.version("macro-anime-engine")
    except importlib.metadata.PackageNotFoundError:
        distribution=None
    except (OSError,ValueError,TypeError) as exc:
        return {"ok":False,"version":__version__,"distribution_version":None,
                "error":type(exc).__name__,"source_checkout_or_unregistered":False}
    return {"ok":distribution is None or distribution==__version__,
            "version":__version__,"distribution_version":distribution,
            "source_checkout_or_unregistered":distribution is None}


def _tool(name):
    found=shutil.which(name)
    if found:
        try:
            path=Path(found).resolve(strict=True)
            if path.is_file() and os.access(path,os.X_OK):
                return {"ok":True,"executable":str(path),"path_checked":True}
        except (OSError,RuntimeError):
            pass
    return {"ok":False,"reason":"executable not found on PATH"}


def _rhubarb(value):
    if value is None:
        return {"ok":False,"status":"not_provided","recognition_tested":False}
    try:
        path=Path(value)
        if not path.is_absolute():
            raise ValueError("absolute path required")
        path=path.resolve(strict=True)
        if not path.is_file() or not os.access(path,os.X_OK):
            raise ValueError("not executable")
        return {"ok":True,"status":"trusted_path_only","executable":str(path),
                "recognition_tested":False,"executed":False}
    except (OSError,ValueError,RuntimeError,TypeError):
        return {"ok":False,"status":"invalid_explicit_path","recognition_tested":False}


def _memory():
    result={"physical_mib":None,"available_mib":None,"cgroup_limit_mib":None}
    try:
        wanted={"MemTotal":"physical_mib","MemAvailable":"available_mib"}
        with open("/proc/meminfo",encoding="ascii") as stream:
            for line in stream:
                key,_,rest=line.partition(":")
                if key in wanted:
                    result[wanted[key]]=round(int(rest.split()[0])/1024,1)
    except (OSError,ValueError,IndexError):
        pass
    try:
        # Linux cgroup v2; this is only the visible current mount limit,
        # not an assertion about nested allocation or the user's device.
        value=Path("/sys/fs/cgroup/memory.max").read_text().strip()
        if value!="max" and 0<int(value)<2**60:
            result["cgroup_limit_mib"]=round(int(value)/1024**2,1)
    except (OSError,ValueError):
        pass
    result["note"]="Local environment reading, not a render RSS or available-memory guarantee."
    return result


def _smoke(root, mesh=False):
    """Create and verify a tiny original local project in a fresh directory."""
    import wave
    from PIL import Image,ImageDraw
    from .preflight import inspect_resources
    from .rendering import render_project,verify_project_mp4

    root=Path(root).resolve(strict=True)
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("smoke directory must be fresh and empty")
    sprite=Image.new("RGBA",(24,24),(0,0,0,0))
    draw=ImageDraw.Draw(sprite)
    draw.rounded_rectangle((2,2,21,21),radius=5,fill="#58d3b7")
    draw.rectangle((6,6,17,9),fill="#192b41")
    sprite.save(root/"badge.png")
    layers=[{"id":"badge","asset":"badge.png","transform":{"x":8,"y":8},
             "keyframes":[{"t":3/SMOKE_FPS,"x":28,"y":22,"rotation":9}]}]
    if mesh:
        layers.append({"id":"mesh","asset":"badge.png",
                       "transform":{"x":24,"y":51},
                       "keyframes":[{"t":3/SMOKE_FPS,"rotation":-8}],
                       "mesh":{"vertices":[[0,0],[24,0],[24,24],[0,24]],
                               "triangles":[[0,1,2],[0,2,3]]}})
    scene={"version":1,"canvas":{"width":64,"height":96,"fps":SMOKE_FPS,
           "duration":SMOKE_FRAMES/SMOKE_FPS,"background":"#14253c"},"layers":layers}
    (root/"scene.json").write_text(json.dumps(scene),encoding="utf-8")
    # Original isolated diagnostic clicks, not music or speech recognition.
    pcm=bytearray(SMOKE_AUDIO_SAMPLES*2)
    for index in (0,4000,8000,12000):
        pcm[2*index:2*index+2]=int(2000).to_bytes(2,"little",signed=True)
    with wave.open(str(root/"calibration.wav"),"wb") as stream:
        stream.setparams((1,2,48000,0,"NONE","not compressed"));stream.writeframes(pcm)
    project={"version":1,"canvas":{"width":64,"height":96,"fps":SMOKE_FPS},
             "shots":[{"id":"smoke","scene":"scene.json","start":0,"end":SMOKE_FRAMES}],
             "audio":"calibration.wav"}
    manifest=root/"project.json"
    manifest.write_text(json.dumps(project),encoding="utf-8")
    ledger=inspect_resources(manifest,scope="project",cache_mib=0,max_tracked_mib=16)
    if ledger["within_tracked_budget"] is not True:
        raise ValueError("tiny smoke tracked-pixel budget failed")
    output=root/"smoke.mp4"
    rendered=render_project(manifest,output,cache_mib=0)
    verified=verify_project_mp4(manifest,output)
    if (verified["decoded_frames"]!=SMOKE_FRAMES or verified["fps"]!=SMOKE_FPS or
            verified["audio_timeline_samples"]!=SMOKE_AUDIO_SAMPLES or
            verified["size"]!=[64,96]):
        raise ValueError("tiny smoke output does not match the exact frame/sample clock")
    return {"status":"passed","size":verified["size"],"frames":SMOKE_FRAMES,
            "decoded_frames":verified["decoded_frames"],"fps":SMOKE_FPS,
            "audio_timeline_samples":verified["audio_timeline_samples"],
            "decoded_audio_samples":verified["decoded_audio_samples"],
            "mesh_rendered":bool(mesh),"tracked_bytes":ledger["peak"]["tracked_bytes"],
            "tracked_budget_mib":16,"render_seconds":rendered["seconds"],
            "process_peak_rss_mib":rendered["process_peak_rss_mib"],
            "note":"Tiny local H.264/AAC encode and independent full decode; not a full project or recognition test."}


def _smoke_worker(root, mesh):
    root=Path(root)
    try:
        report=_smoke(root,mesh)
    except Exception as exc:
        report={"status":"failed","error":type(exc).__name__,"reason":str(exc)[:400]}
    with (root/"result.json").open("x",encoding="utf-8") as stream:
        json.dump(report,stream)


def _stop_worker(process):
    try:
        if os.name=="posix":
            os.killpg(process.pid,signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass
    process.wait()


def _run_smoke(mesh=False, timeout=60):
    # Child process and Linux process group ensure a hung local encoder cannot
    # leave a running smoke job; no temporary open project or output survives.
    with tempfile.TemporaryDirectory(prefix="animei-doctor-") as temporary:
        root=Path(temporary)
        env=os.environ.copy()
        package_parent=str(Path(__file__).resolve().parent.parent)
        env["PYTHONPATH"]=package_parent+(os.pathsep+env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        command=[sys.executable,"-c",
                 "import sys; from anime_engine.doctor import _smoke_worker; _smoke_worker(sys.argv[1],sys.argv[2]=='1')",
                 str(root),"1" if mesh else "0"]
        try:
            child=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                   start_new_session=(os.name=="posix"))
            try:
                code=child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                # Kill the group even if the worker exits between timeout
                # and polling, since an encoder child could still remain.
                _stop_worker(child)
                return {"status":"failed","reason":f"tiny smoke timed out after {timeout}s"}
            finally:
                if child.poll() is None:
                    _stop_worker(child)
            report=root/"result.json"
            if code or not report.is_file() or report.stat().st_size>MAX_REPORT:
                return {"status":"failed","reason":"smoke worker did not return a valid report"}
            result=json.loads(report.read_text(encoding="utf-8"))
            if not isinstance(result,dict) or result.get("status") not in ("passed","failed"):
                return {"status":"failed","reason":"invalid smoke worker status"}
            return result
        except (OSError,ValueError,RuntimeError):
            return {"status":"failed","reason":"could not run local smoke worker"}


def doctor(*, check_only=False, require_mesh=False, require_lipsync=False,
           rhubarb=None, timeout=60):
    if isinstance(timeout,bool) or not isinstance(timeout,int) or not 1<=timeout<=120:
        raise ValueError("smoke timeout must be an integer between 1 and 120 seconds")
    checks={"python":{"ok":sys.version_info>=(3,10),"version":sys.version.split()[0]},
            "engine":_engine(),
            "pillow":_module("PIL",(10,4,0),(14,0,0)),
            "numpy":_module("numpy",(1,26,0),(3,0,0)),
            "ffmpeg":_tool("ffmpeg"),"ffprobe":_tool("ffprobe"),
            "rhubarb":_rhubarb(rhubarb)}
    required=["python","engine","pillow","ffmpeg","ffprobe"]
    if require_mesh:required.append("numpy")
    if require_lipsync or rhubarb is not None:required.append("rhubarb")
    failures=[name for name in required if not checks[name]["ok"]]
    help_for={
        "python":"Use Python 3.10+ in the local virtual environment.",
        "engine":"Check PYTHONPATH and python -m pip show macro-anime-engine; use the matching checkout or wheel.",
        "pillow":"Install a trusted local Pillow wheel in >=10.4,<14 into the selected environment.",
        "numpy":"For mesh rendering, install a trusted local NumPy wheel in >=1.26,<3.",
        "ffmpeg":"Install a trusted local FFmpeg build with libx264 and AAC; make ffmpeg available on PATH.",
        "ffprobe":"Install FFmpeg's matching ffprobe executable and make it available on PATH.",
        "rhubarb":"Provide --rhubarb /absolute/path/to/a/trusted/executable; actual recognition requires a separate recording test.",
    }
    actions=[help_for[key] for key in failures]
    if failures:
        smoke={"status":"not_run","reason":"required dependency checks failed"}
        status="blocked"
    elif check_only:
        smoke={"status":"not_run","reason":"check-only requested"}
        status="dependencies_checked"
    else:
        smoke=_run_smoke(require_mesh,timeout)
        status="smoke_passed" if smoke["status"]=="passed" else "blocked"
        if status=="blocked":
            actions.append("Check the local executable permissions/codecs and free memory, then rerun the tiny smoke.")
    if not checks["numpy"]["ok"] and not require_mesh:
        actions.append(help_for["numpy"])
    if not checks["rhubarb"]["ok"] and not (require_lipsync or rhubarb is not None):
        actions.append(help_for["rhubarb"])
    actions.extend(["Run python -m anime_engine.preflight PROJECT --scope project before a larger render.",
                    "Use the existing bounded preview and verify commands on the actual project before delivery."])
    return {"status":status,"checks":checks,"required_checks":required,"failed_checks":failures,
            "smoke":smoke,"memory":_memory(),"actions":actions,
            "limitations":["No installs, network downloads, uploads or automatic Rhubarb execution.",
                           "Dependency imports and a tiny smoke are not a production-grade graphics/recognition or total-RAM guarantee.",
                           "Tests apply only to the interpreter and machine executing this command."]}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only",action="store_true",help="inventory only, no render")
    p.add_argument("--require-mesh",action="store_true",help="require compatible NumPy and exercise a tiny mesh")
    p.add_argument("--rhubarb",help="absolute path to an already trusted local executable (path check only)")
    p.add_argument("--require-lipsync",action="store_true",help="require explicit executable path; recognition is not tested")
    p.add_argument("--timeout",type=int,default=60,help="tiny smoke timeout seconds, 1-120")
    a=p.parse_args(argv)
    try:
        report=doctor(check_only=a.check_only,require_mesh=a.require_mesh,
                      require_lipsync=a.require_lipsync,rhubarb=a.rhubarb,timeout=a.timeout)
        print(json.dumps(report,indent=2))
        return 2 if report["status"]=="blocked" else 0
    except ValueError as exc:
        print(f"animei doctor: {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
