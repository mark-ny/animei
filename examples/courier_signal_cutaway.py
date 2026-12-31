"""Original reaction story with an authored eye-line cutaway and reflected light."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess

from PIL import Image, ImageDraw

from anime_engine.core import Scene
from anime_engine.timeline import Project
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.registered_ora import _snapshot, _png
from examples import courier_placement_reaction_story as story

FPS=24
SIZE=(1080,1920)
LOOK_END=36
SIGNAL_FRAMES=24
FRAMES=story.FRAMES+SIGNAL_FRAMES
CUTS=[44,72,126,162,186]
PROP_ASSETS={"background","ledge","seated-light","capsule-control","capsule-art"}
CLOSE_ASSETS={"head-front.png","head-near.png","head-quarter.png","head-lower.png"}


def rows(doc):
    return {r["id"]:r for r in doc["layers"]}


def key(frame, opacity):
    return {"t":frame/FPS,"opacity":opacity,"ease":"smooth"}


def emission_mask(capsule):
    """Registered lighting inside the existing diamond, without repainting its rim."""
    if capsule.size!=(480,640):
        raise ValueError("unexpected capsule artwork dimensions")
    capsule=capsule.convert("RGBA")
    if capsule.getpixel((240,360))!=(216,185,128,255):
        raise ValueError("unexpected capsule glyph registration")
    result=Image.new("RGBA",capsule.size)
    src=capsule.load(); dst=result.load()
    # Artist-chosen diamond bounds, clipped by the actual original warm fill.
    for y in range(304,419):
        for x in range(183,298):
            dist=abs(x-240)+abs(y-360)
            if dist>56:continue
            r,g,b,a=src[x,y]
            if not (r>185 and g>155 and r-g>15 and g-b>24):continue
            alpha=round(a*min(1,max(0,(58-dist)/7))*(.70+.22*(1-dist/56)))
            dst[x,y]=(255,233,171,alpha)
    if result.getchannel("A").getbbox() is None:
        raise ValueError("capsule glyph mask empty")
    return result


def cheek_light(head):
    """Local warm reflected light clipped to existing lower-right skin and ink."""
    if head.size!=SIZE:
        raise ValueError("unexpected head canvas")
    head=head.convert("RGBA")
    result=Image.new("RGBA",SIZE); src=head.load(); dst=result.load()
    for y in range(595,998):
        for x in range(470,755):
            r,g,b,a=src[x,y]
            # Keep cool hair, skin contours, eye and mouth ink untouched.
            if not (a and r>=135 and g>=90 and r-g>=22 and g-b>=8):continue
            # Directional soft ramp from the offscreen capsule below-right.
            weight=min(1,max(0,(x-470)/240))*min(1,max(0,(y-595)/340))
            if weight:
                dst[x,y]=(255,217,150,round(a*.52*weight))
    if not result.getbbox():raise ValueError("empty reaction cheek lighting")
    return result


def signal_scene(doc):
    """A fresh cutaway at the authored terminal prop seat, with no hands."""
    src=rows(doc)
    if not PROP_ASSETS.issubset(src) or src["capsule-control"]["pivot"]!=[240,370]:
        raise ValueError("unexpected original insert registration")
    c=src["capsule-control"]["keyframes"][-1]
    if (c["x"],c["y"],c["rotation"])!=(540,900,0):
        raise ValueError("original prop is not seated at exact expected pin")
    layers=[copy.deepcopy(r) for r in doc["layers"] if r["id"] in PROP_ASSETS]
    new={"version":1,"canvas":{**doc["canvas"],"duration":SIGNAL_FRAMES/FPS},"layers":layers}
    r=rows(new)
    for id in ("capsule-control","seated-light"):
        r[id].pop("keyframes")
    r["capsule-control"]["transform"]={"x":540,"y":900,"rotation":0}
    # Response follows the courier's checking glance. Begin at existing
    # seated glow; rise gently once and decay to a restrained held light.
    r["seated-light"]["transform"]={"opacity":.7808325}
    r["seated-light"]["keyframes"]=[key(0,.7808325),key(5,.84),key(12,1),key(24,.91)]
    layers.append({"id":"signal-glyph","parent":"capsule-control","asset":"signal-glyph.png","z":2.5,
                   "transform":{"opacity":0},"keyframes":[key(0,0),key(4,.12),key(12,1),key(18,.78),key(24,.68)]})
    # A deliberate slow insert push. Center on the seated capsule;
    # the original scene already uses a flattened optical close-up.
    new["camera"]={"transform":{"scale":1,"x":0,"y":0},"keyframes":[
        {"t":0,"scale":1,"x":0,"y":0},
        {"t":1,"scale":1.075,"x":0,"y":4.5,"ease":"smooth"}]}
    return new


def lit_close(doc):
    """One explicitly authored light cue, separate from existing expressions."""
    result=copy.deepcopy(doc)
    head=rows(result)["head-art"]
    if {c["asset"] for c in head["cels"]}!=CLOSE_ASSETS:
        raise ValueError("unexpected original reaction head bank")
    cels=[{"t":c["t"],"asset":"signal-light-"+c["asset"]} for c in head["cels"]]
    result["layers"].append({"id":"signal-reflection","parent":"head","z":2.5,
        "cels":cels,"transform":{"opacity":0},"keyframes":[key(0,0),key(35,0),key(36,.78),key(44,.67),key(57,.36),key(74,.13),key(96,0)]})
    return result


def revised_project(doc,signal_name,lit_name):
    result=copy.deepcopy(doc)
    if [(r["start"],r["end"]) for r in result["shots"]]!=[(0,44),(0,28),(72,126),(0,96)]:
        raise ValueError("expected v0.44 story shot clock")
    last=result["shots"].pop()
    result["shots"] += [
        {"id":"close-check","scene":lit_name,"start":0,"end":LOOK_END},
        {"id":"capsule-signal","scene":signal_name,"start":0,"end":SIGNAL_FRAMES},
        {"id":"close-relief","scene":lit_name,"start":LOOK_END,"end":last["end"]}]
    return result


def assemble(source,output):
    """Copy exact original scene dependencies; never overwrite inputs."""
    target=_target(output,folder=True);project=Project(source)
    if (project.frames,project.fps,project.size)!=(story.FRAMES,FPS,SIZE) or project.audio or project.audio_clips:
        raise ValueError("expected original silent v0.44 story")
    if project.summary()["cuts"]!=[44,72,126]:raise ValueError("unexpected original shots")
    source=Path(source).resolve()
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-signal-") as tmp:
        out=Path(tmp)/"story";out.mkdir()
        original_doc=json.loads(source.read_text())
        snapshots={}
        for shot in project.shots:
            if shot.scene_path in snapshots:continue
            path,doc,size,blobs=_snapshot(shot.scene_path)
            directory=out/path.parent.relative_to(source.parent)
            directory.mkdir(parents=True,exist_ok=True)
            for name,data in blobs.items():
                dest=directory/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
            snapshots[shot.scene_path]=(path,doc,size,blobs,directory)
        ip,idoc,_,ib,idirectory=snapshots[project.shots[1].scene_path]
        cp,cdoc,_,cb,cdirectory=snapshots[project.shots[3].scene_path]
        signal_path=idirectory/"capsule-signal-scene.json"
        lit_path=cdirectory/"lit-reaction-scene.json"
        mask=emission_mask(_png(ib["capsule-detail.png"],(480,640)))
        mask.save(idirectory/"signal-glyph.png")
        for name in sorted(CLOSE_ASSETS):
            cheek_light(_png(cb[name],SIZE)).save(cdirectory/("signal-light-"+name))
        story.write_json(signal_path,signal_scene(idoc));story.write_json(lit_path,lit_close(cdoc))
        pp=out/"project.json"
        story.write_json(pp,revised_project(original_doc,signal_path.relative_to(out).as_posix(),lit_path.relative_to(out).as_posix()))
        after=Project(pp)
        if after.frames!=FRAMES or after.summary()["cuts"]!=CUTS:raise ValueError("revised clock mismatch")
        # Independent actual RGBA comparisons before and after the cutaway.
        unchanged=[]
        for f in (0,43,44,71,72,119,125,126,137,149,161):
            if project.frame(f).tobytes()!=after.frame(f).tobytes():
                raise ValueError(f"unexpected changed pre-signal frame {f}")
            unchanged.append(f)
        signal=Scene(signal_path)
        m0,_=signal.world_matrices(0)
        for f in range(SIGNAL_FRAMES):
            mf,_=signal.world_matrices(f/FPS)
            if mf["capsule-control"]!=m0["capsule-control"]:
                raise ValueError("signal prop moved off seat")
        before=Scene(cp);lit=Scene(lit_path)
        for f in range(96):
            a,op=before.world_matrices(f/FPS);b,bop=lit.world_matrices(f/FPS)
            if any(a[i]!=b[i] or op[i]!=bop[i] for i in a) or before.camera.evaluate(f/FPS)!=lit.camera.evaluate(f/FPS):
                raise ValueError("existing reaction animation changed")
        if before.frame(36).tobytes()==lit.frame(36).tobytes():
            raise ValueError("expected visible reflected light")
        if signal.frame(0).tobytes()==signal.frame(12).tobytes():
            raise ValueError("expected visible signal")
        for original,(_,_,_,blobs,_) in snapshots.items():
            if any((original.parent/name).read_bytes()!=data for name,data in blobs.items()):
                raise ValueError("original source was changed")
        report={"frames":FRAMES,"cuts":CUTS,"unchanged_actual_native_frames":unchanged,
                "seated_prop_frames_verified":SIGNAL_FRAMES,"reaction_control_frames_verified":96,
                "reflection_visible":True,"signal_visible":True,
                "note":"Original source-only authored limited animation. No automatic lighting or studio quality claim."}
        story.write_json(out/"signal-report.json",report);_rename_noreplace(out,target)
    return target/"project.json"


def rebuild(output):
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-signal-source-") as tmp:
        src=story.rebuild(Path(tmp)/"source")
        return assemble(src,target)


def decoded_sheet(video,target):
    """Review the actual complete native decoded story including the cutaway."""
    target=_target(target,folder=True)
    if target.suffix.lower()!=".png":raise ValueError("choose a fresh PNG")
    frames=(43,44,71,72,119,125,126,149,161,162,166,174,180,185,186,189,191,194,201,221,245)
    sheet=Image.new("RGB",(5*216,5*405),"#15191f");d=ImageDraw.Draw(sheet)
    p=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-i",str(video),"-map","0:v:0",
                        "-pix_fmt","rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    count=0;hashes={}
    try:
        while True:
            data=p.stdout.read(SIZE[0]*SIZE[1]*3)
            if not data:break
            if len(data)!=SIZE[0]*SIZE[1]*3 or count>=FRAMES:
                raise ValueError("unexpected native frame count or size")
            if count in frames:
                hashes[str(count)]=hashlib.sha256(data).hexdigest()
                i=frames.index(count);x=i%5*216;y=i//5*405
                tile=Image.frombytes("RGB",SIZE,data);tile.thumbnail((216,384),Image.Resampling.LANCZOS)
                sheet.paste(tile,(x,y));d.text((x+5,y+386),f"Frame {count:03d}",fill="white")
            count+=1
        p.stdout.close()
        if p.wait(timeout=30) or count!=FRAMES:
            raise ValueError("complete independent decode failed")
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-signal-review-") as tmp:
        path=Path(tmp)/"sheet.png";sheet.save(path);_rename_noreplace(path,target)
    return {"decoded_frames":count,"native_rgb24_sample_sha256":hashes,
            "sheet_sha256":hashlib.sha256(target.read_bytes()).hexdigest()}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("build");b.add_argument("out")
    a=sub.add_parser("assemble");a.add_argument("project");a.add_argument("out")
    s=sub.add_parser("sheet");s.add_argument("video");s.add_argument("out")
    args=p.parse_args(argv)
    if args.cmd=="sheet":print(json.dumps(decoded_sheet(args.video,args.out),indent=2))
    else:print(rebuild(args.out) if args.cmd=="build" else assemble(args.project,args.out))


if __name__=="__main__":main()
