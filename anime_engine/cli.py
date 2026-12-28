"""Local-only renderer and lip-sync CLI. No automatic downloads or remote services."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from . import __version__
from .core import Scene, MouthCues, read_json, fail, integer
from .paint import paint
from .ora import import_ora
from PIL import Image

def run(args,timeout=120):
    subprocess.run(args,check=True,timeout=timeout,stdin=subprocess.DEVNULL)
def probe(path):
    result=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],check=True,capture_output=True,text=True,timeout=30)
    return json.loads(result.stdout)
def render(scene,path):
    path=Path(path).resolve()
    if path.suffix.lower()!=".mp4":fail("render output must be MP4")
    if scene.width%2 or scene.height%2:fail("H.264 output needs even width and height")
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():fail("output already exists; choose another filename")
    start=time.monotonic()
    with tempfile.TemporaryDirectory(dir=path.parent,prefix=".anime-render-") as folder:
        tmp=Path(folder)/"out.mp4"
        args=["ffmpeg","-v","error","-nostdin","-f","rawvideo","-pix_fmt","rgb24","-s",f"{scene.width}x{scene.height}","-r",str(scene.fps),"-i","pipe:0"]
        if scene.audio:
            # Asset paths were confined by Scene. The user supplies the recording.
            args += ["-i",str(scene.audio),"-map","0:v:0","-map","1:a:0","-af","apad","-c:a","aac","-b:a","160k"]
        args += ["-t",f"{scene.duration:.9f}","-c:v","libx264","-preset","fast","-crf","18","-threads","2","-pix_fmt","yuv420p","-movflags","+faststart",str(tmp)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
        try:
            for n in range(scene.frames):
                proc.stdin.write(scene.frame(n).convert("RGB").tobytes())
            proc.stdin.close()
            if proc.wait(timeout=120)!=0:fail("encoder failed")
        except BaseException:
            proc.kill();proc.wait();raise
        info=probe(tmp);video=next(x for x in info["streams"] if x["codec_type"]=="video")
        if video["width"]!=scene.width or video["height"]!=scene.height or int(video.get("nb_frames",-1))!=scene.frames:
            fail("encoded dimensions/frame count mismatch")
        run(["ffmpeg","-v","error","-nostdin","-i",str(tmp),"-f","null","-"],timeout=180)
        if path.exists():fail("output appeared during render")
        # Publish complete verified file without overwriting an existing target.
        os.link(tmp,path)
    return {"output":str(path),"frames":scene.frames,"fps":scene.fps,"duration":scene.duration,"size":[scene.width,scene.height],"audio":bool(scene.audio),"seconds":round(time.monotonic()-start,2)}
def lipsync(audio,out,rhubarb,dialog=None,recognizer="pocketSphinx"):
    audio=Path(audio).resolve();out=Path(out).resolve();binary=Path(rhubarb).resolve()
    if not audio.is_file() or not binary.is_file() or not os.access(binary,os.X_OK):fail("existing audio and verified executable required")
    if out.exists():fail("output exists")
    if audio.stat().st_size>64*1024*1024:fail("audio exceeds 64 MiB")
    meta=probe(audio)
    if not any(x["codec_type"]=="audio" for x in meta["streams"]):fail("no audio stream")
    if not 0<float(meta["format"]["duration"])<=300:fail("voice recording must be 0-300 seconds")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".anime-lipsync-") as folder:
        wav=Path(folder)/"voice.wav";tmp=Path(folder)/"cues.json"
        run(["ffmpeg","-nostdin","-v","error","-i",str(audio),"-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",str(wav)])
        cmd=[str(binary),"-r",recognizer,"-f","json","-o",str(tmp)]
        if dialog:
            dialogue=Path(dialog).resolve()
            if not dialogue.is_file():fail("dialogue must be an existing text file")
            cmd+=["-d",str(dialogue)]
        run(cmd+[str(wav)],timeout=300)
        data=read_json(tmp);cues=MouthCues(data)
        if not cues.cues:fail("recognizer returned no mouth cues")
        data["metadata"]={"duration":float(cues.cues[-1][1]),"source":"local Rhubarb","recognizer":recognizer}
        tmp.write_text(json.dumps(data,indent=2)+"\n")
        os.link(tmp,out)
        return {"output":str(out),"cues":len(cues.cues),"duration":data["metadata"]["duration"]}

def main(argv=None):
    p=argparse.ArgumentParser(prog="macro-anime",description="Animei: lightweight local 2D art, rigging, cel motion and lip sync")
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("paint");q.add_argument("document");q.add_argument("--out",required=True)
    q=sub.add_parser("ora-import");q.add_argument("document");q.add_argument("--out",required=True)
    q=sub.add_parser("validate");q.add_argument("scene")
    q=sub.add_parser("preview");q.add_argument("scene");q.add_argument("--frame",type=int,default=0);q.add_argument("--out",required=True)
    q=sub.add_parser("onion");q.add_argument("scene");q.add_argument("--frame",type=int,required=True);q.add_argument("--layer",required=True);q.add_argument("--step",type=int,default=2);q.add_argument("--out",required=True)
    q=sub.add_parser("rigcheck");q.add_argument("scene");q.add_argument("--step",type=int,default=1)
    q=sub.add_parser("pose");q.add_argument("scene");q.add_argument("--frame",type=int,default=0)
    q=sub.add_parser("render");q.add_argument("scene");q.add_argument("--out",required=True)
    q=sub.add_parser("lipsync");q.add_argument("audio");q.add_argument("--out",required=True);q.add_argument("--rhubarb",required=True);q.add_argument("--dialog");q.add_argument("--recognizer",choices=["pocketSphinx","phonetic"],default="pocketSphinx")
    a=p.parse_args(argv)
    try:
        if a.command=="paint": result={"output":str(paint(a.document,a.out))}
        elif a.command=="ora-import":result=import_ora(a.document,a.out)
        elif a.command=="lipsync":result=lipsync(a.audio,a.out,a.rhubarb,a.dialog,a.recognizer)
        else:
            s=Scene(a.scene)
            if a.command=="validate":result={"valid":True,"frames":s.frames,"size":s.size,"fps":s.fps,"duration":s.duration,"layers":len(s.layers)}
            elif a.command=="pose":
                integer(a.frame,"frame",0,s.frames-1)
                world,opacity=s.world_matrices(a.frame/s.fps)
                result={"frame":a.frame,"world":world,"opacity":opacity}
            elif a.command=="rigcheck":
                from .core import IDENTITY
                from .rig import point
                import math
                integer(a.step,"step",1,60)
                count=0;triangles=0;max_target_gap=0.
                meshes=[l for l in s.layers if "mesh" in l]
                indices=list(range(0,s.frames,a.step))
                if indices[-1]!=s.frames-1:indices.append(s.frames-1)
                if len(indices)*sum(len(l["mesh"].triangles) for l in meshes)>8_000_000:
                    fail("rigcheck facet budget exceeded; increase --step, then check key intervals densely")
                for n in indices:
                    t=n/s.fps;world,_=s.world_matrices(t)
                    for l in meshes:
                        m=l["mesh"];dest=m.deform(t,l["id"],world,s.bind,IDENTITY)
                        try:m.check_pose(dest)
                        except ValueError as e:fail(f"frame {n} layer {l['id']}: {e}")
                        triangles+=len(m.triangles)
                    for c in s.ik:
                        end=point(world[c.lower],c.b,0);target=point(world[c.target],0,0)
                        max_target_gap=max(max_target_gap,math.dist(end,target))
                    count+=1
                result={"checked_frames":count,"total_frames":s.frames,"triangles_checked":triangles,"foldovers":0,"ik_chains":len(s.ik),"max_target_gap_px":round(max_target_gap,5),"note":"Gap can be intentional on unreachable targets. Geometry checks do not judge visual quality."}
            elif a.command=="preview":
                out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
                if out.exists():fail("preview output exists")
                s.frame(a.frame).save(out);result={"output":str(out),"frame":a.frame}
            elif a.command=="onion":
                integer(a.frame,"frame",0,s.frames-1);integer(a.step,"step",1,60)
                if a.layer not in s.ids:fail("unknown layer")
                out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
                if out.exists():fail("onion skin output exists")
                selected={a.layer};im=Image.new("RGBA",s.size,(245,245,245,255))
                for delta,color in ((-a.step,(53,142,224)),(a.step,(236,84,112))):
                    n=a.frame+delta
                    if 0<=n<s.frames:
                        ghost=s.frame(n,selected,True);overlay=Image.new("RGBA",s.size,color+(0,))
                        overlay.putalpha(ghost.getchannel("A").point(lambda x:round(x*.24)));im.alpha_composite(overlay)
                im.alpha_composite(s.frame(a.frame,selected,True));im.save(out)
                result={"output":str(out),"frame":a.frame,"layer":a.layer}
            else:result=render(s,a.out)
        print(json.dumps(result,indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:
        print(f"animei: {e}",file=sys.stderr);return 2
