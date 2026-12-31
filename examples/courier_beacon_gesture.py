"""Alternate original beacon finale: planted recoil, reaching gesture, release."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
import subprocess

from PIL import Image, ImageChops, ImageDraw
from anime_engine.acting import compile_acting
from anime_engine.core import Scene
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.registered_ora import _snapshot
from anime_engine.rig import point
from anime_engine.timeline import Project
from examples import courier_beacon_finale as finale
from examples import courier_placement_reaction_story as story
from examples.courier_tucked_retrieval_demo import ROOT, SOLE, PROP, PIVOTS
from examples.courier_refinement_demo import C, Drawing, taper

FPS=finale.FPS
SIZE=finale.SIZE
FRAMES=finale.ENDING
START=finale.FRAMES-FRAMES
# Existing rest -> recoil -> rising relay -> crest response -> composed release.
# The staggered curve keys give the forearm and wrist a delayed follow-through.
MOTION={
    "pelvis": [(0,420,1120),(5,420,1120),(12,410,1139),(19,414,1135),
               (28,424,1132),(37,422,1135),(46,421,1127),(50,420,1120),(54,420,1120)],
    "torso": [(0,0),(5,0),(11,-6),(17,-4),(27,-3),(35,-4),(44,1),(50,0),(54,0)],
    "right-upper": [(0,0),(6,0),(12,7),(18,-25),(27,-61),(33,-57),
                    (37,-53),(45,-9),(50,0),(54,0)],
    "right-lower": [(0,0),(8,0),(13,7),(20,-27),(29,-66),(35,-64),
                    (39,-45),(47,-3),(50,0),(54,0)],
    "right-hand": [(0,0),(10,0),(14,7),(22,12),(31,20),(36,16),
                   (40,19),(48,3),(50,0),(54,0)],
    "left-upper": [(0,0),(6,0),(12,12),(18,8),(28,11),(37,7),
                   (46,-2),(50,0),(54,0)],
    "left-lower": [(0,0),(8,0),(14,-10),(23,-2),(31,-7),(40,-3),(48,2),(50,0),(54,0)],
    "left-hand": [(0,0),(10,0),(15,8),(26,3),(37,-4),(48,0),(54,0)],
    "ground-shadow": [(0,420,1),(5,420,1),(12,410,1.03),(20,414,1.02),
                      (28,424,1.02),(37,422,1.02),(46,421,1.01),(50,420,1),(54,420,1)]
}
ARM_SET={f"{s}-{p}" for s in ("left","right") for p in ("upper","lower","hand")}
LEG_SET={f"{s}-{p}" for s in ("left","right") for p in ("thigh","shin","foot")}
CONTROL_IDS={"pelvis","torso","ground-shadow"}|ARM_SET|LEG_SET
HALF_HAND="gesture-hand-half-open.png"
HAND_CELS=({"t":0,"asset":"hand-rest.png"},{"t":14/FPS,"asset":HALF_HAND},
           {"t":20/FPS,"asset":"hand-open.png"},{"t":44/FPS,"asset":HALF_HAND},
           {"t":48/FPS,"asset":"hand-rest.png"})
SAMPLES=(0,5,11,16,22,28,33,39,44,49,53)



def half_hand():
    """An authored relaxed part-open hand, same native wrist and palette.

    Distinct slightly curled fingertips anticipate the reach. Unlike the
    existing grip drawing, thumb and index do not close on a prop.
    """
    d=Drawing(ss=2);im=d.canvas()
    outline=C((630,1085),(618,1096,622,1112,617,1126),
        (609,1135,610,1143,618,1144),(625,1143,632,1134,637,1128),
        (635,1143,632,1157,639,1164),(646,1171,653,1164,653,1154),
        (653,1148,654,1142,657,1139),(659,1152,660,1168,668,1169),
        (676,1171,680,1159,678,1149),(678,1143,676,1137,677,1134),
        (683,1145,687,1158,694,1155),(701,1152,699,1141,694,1133),
        (700,1138,707,1138,709,1132),(710,1125,699,1114,693,1106),
        (684,1093,674,1087,661,1084),(647,1080,638,1082,630,1085))
    d.metal(im,outline,('#b17a65','#e7b291'),edge='#76534f',w=2.6,axis='x')
    alpha=im.getchannel('A');shade=d.canvas()
    d.shape(shade,C((631,1099),(638,1107,641,1120,640,1131),
        (639,1142,642,1156,647,1163),(638,1159,633,1148,629,1136),
        (624,1120,620,1109,631,1099)),'#b77d6a')
    taper(d,shade,C((636,1094),(645,1089,657,1092,668,1099)),'#f3c9a6',2.4,.5)
    for p in (C((637,1128),(640,1138,643,1146,647,1153)),
              C((657,1139),(660,1147,665,1155,668,1159)),
              C((677,1134),(683,1142,688,1148,692,1149)),
              C((693,1128),(698,1134,701,1135,705,1133))):
        taper(d,shade,p,'#97665a',1.6,.45)
    for x,y in ((643,1158),(668,1162),(693,1149),(705,1131)):
        d.oval(shade,(x-2.5,y-3.5,x+2.5,y+1),'#edc0a4','#b88374',.7)
    im.alpha_composite(shade);im.putalpha(alpha)
    return d.ink.finish(im)


def key_schedule(row,channels,knots):
    """Keep the original local base/rest and authored frame-zero pose."""
    start=copy.deepcopy(row["keyframes"][0])
    if start["t"]!=0 or any(abs(start[c]-v)>1e-8 for c,v in zip(channels,knots[0][1:])):
        raise ValueError("unexpected original registered stance")
    row["keyframes"]=[start]+[
        {"t":f/FPS,**dict(zip(channels,values)),"ease":"smooth"}
        for f,*values in knots[1:]]


def revise(doc):
    new=copy.deepcopy(doc)
    if (new["canvas"]["width"],new["canvas"]["height"],new["canvas"]["fps"],
        new["canvas"]["duration"])!=(*SIZE,FPS,FRAMES/FPS):
        raise ValueError("expected original native 54-frame beacon finale")
    rows=finale.signal.rows(new)
    if rows["hand-art"]["cels"]!=[{"t":0,"asset":"hand-rest.png"}]:
        raise ValueError("expected original relaxed hand")
    for side in SOLE:
        anchor=rows["grounded-sole-"+side]["keyframes"][0]
        if (anchor["x"],anchor["y"])!=SOLE[side]:
            raise ValueError("original sole registration differs")
    if any(tuple(rows[n]["pivot"])!=v for n,v in PIVOTS.items()):
        raise ValueError("original rig pivots differ")
    for name,knots in MOTION.items():
        channels=("x","y") if name=="pelvis" else ("x","scale") if name=="ground-shadow" else ("rotation",)
        key_schedule(rows[name],channels,knots)
    # The original hand bank uses the same registered wrist; a distinct
    # authored half-open cel bridges both opening and relaxed release.
    rows["hand-art"]["cels"]=list(copy.deepcopy(HAND_CELS))
    limits={"upper":[-40,40],"lower":[-65,65],"hand":[-45,45]}
    pins=[{"upper":f"{s}-thigh","lower":f"{s}-shin","hand":f"{s}-foot",
           "follow":{"layer":"grounded-sole-"+s,"point":[0,0]},
           "hand_point":list(SOLE[s]),"orientation_offset":0,"bend":bend,
           "start_frame":0,"end_frame":FRAMES,"fade_in_frames":0,"fade_out_frames":0,
           "joint_limits":limits} for s,bend in (("left",-1),("right",1))]
    new=compile_acting(new,{"version":1,"fk_grips":pins})
    # Preserve the exact already-solved original rotations at the still
    # opening and final settle (analytical solver roundoff otherwise differs).
    a,b=finale.signal.rows(doc),finale.signal.rows(new)
    for n in LEG_SET:
        rot=a[n]["keyframes"][0]["rotation"]
        for k in b[n]["keyframes"]:
            f=round(k["t"]*FPS)
            if "rotation" in k and (f<=5 or f>=50):
                k["rotation"]=rot
    for n,row in a.items():
        if n not in CONTROL_IDS|{"hand-art"} and b[n]!=row:
            raise ValueError("unintended original layer change: "+n)
        if n in CONTROL_IDS and b[n].get("transform")!=row.get("transform"):
            raise ValueError("changed rest transform")
    return new


def geometry(before,after):
    if before.bind!=after.bind or before.size!=after.size or before.frames!=after.frames:
        raise ValueError("rest matrices/frame clock changed")
    maxima={"sole":0.,"joint":0.,"prop":0.,"foot_angle":0.}
    counts={k:0 for k in maxima}
    def check(k,v):
        maxima[k]=max(maxima[k],v);counts[k]+=1
    samples=[]
    rest,ro=before.world_matrices(0)
    for f in range(FRAMES+1):
        t=f/FPS;w,o=after.world_matrices(t);old,old_op=before.world_matrices(t)
        for s,xy in SOLE.items():
            foot=w[s+"-foot"]
            check("sole",math.dist(point(foot,*xy),xy))
            check("foot_angle",abs(math.degrees(math.atan2(foot[1],foot[0]))))
            for upper,lower in (("thigh","shin"),("shin","foot"),("upper","lower"),("lower","hand")):
                a,b=s+"-"+upper,s+"-"+lower
                check("joint",math.dist(point(w[a],*PIVOTS[b]),point(w[b],*PIVOTS[b])))
        check("prop",math.dist(point(w["capsule-control"],*PROP),PROP))
        if w["capsule-control"]!=old["capsule-control"] or w["capsule-art"]!=old["capsule-art"]:
            raise ValueError("seated prop changed")
        for n in ("stage-arch","stage-floor","stage-far","step-front","stage-seated-light",
                  "beacon-crest","beacon-capsule",*(f"beacon-pillar-{i}" for i in range(1,7))):
            if w[n]!=old[n] or o[n]!=old_op[n]:
                raise ValueError("environment/relay changed")
        if after.camera.evaluate(t)!=before.camera.evaluate(t):
            raise ValueError("camera changed")
        if f<=5 or f>=50:
            if w!=old or o!=old_op:
                raise ValueError("opening/settled actual transform differs")
        if f in SAMPLES:
            samples.append({"frame":f,"pelvis":point(w["pelvis"],*ROOT),
                "wrist":point(w["right-hand"],*PIVOTS["right-hand"]),
                "rest_wrist_distance":math.dist(point(w["right-hand"],*PIVOTS["right-hand"]),
                                                 point(rest["right-hand"],*PIVOTS["right-hand"])),
                "right_arm_deg":[after.ids[n]["track"].evaluate(t)["rotation"] for n in
                                 ("right-upper","right-lower","right-hand")]})
    if max(maxima.values())>1e-6:
        raise ValueError(f"contact/joint drift: {maxima}")
    if max(x["rest_wrist_distance"] for x in samples)<150:
        raise ValueError("gesture excursion too small")
    return {"max_error":maxima,"checks":counts,"samples":samples,"same_bind":True}


def assemble(source,output,*,render_samples=True):
    source=Path(source).resolve();target=_target(output,folder=True)
    p=Project(source)
    if (p.frames,p.fps,p.size)!=(finale.FRAMES,FPS,SIZE) or p.summary()["cuts"]!=finale.CUTS or p.audio or p.audio_clips:
        raise ValueError("expected original complete silent beacon story")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".beacon-gesture-") as td:
        out=Path(td)/"story";out.mkdir()
        snapshot={}
        # Copy the actual source closure from every shot, including art
        # shared by the original and finale. Do not change any source bytes.
        for shot in p.shots:
            path,_,_,blobs=_snapshot(shot.scene_path)
            base=path.parent.relative_to(source.parent)
            for name,data in blobs.items():
                rel=base/name
                if rel in snapshot and snapshot[rel]!=data:
                    raise ValueError("conflicting shared source")
                snapshot[rel]=data
        for rel,data in snapshot.items():
            dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        prior=p.shots[-1].scene_path
        orig=Scene(prior)
        new=revise(json.loads(prior.read_text()))
        rel=prior.parent.relative_to(source.parent)/"observatory-beacon-gesture.json"
        half_hand().save((out/rel).parent/HALF_HAND)
        # Verify original dimensions, visible wrist and distinct authored pose.
        new_hand=Image.open((out/rel).parent/HALF_HAND).convert("RGBA")
        if new_hand.size!=SIZE or new_hand.getpixel(PIVOTS["right-hand"])[3]<128:
            raise ValueError("half-open hand loses the original wrist registration")
        for name in ("hand-rest.png","hand-open.png","hand-pinch.png"):
            if new_hand.tobytes()==Image.open((out/rel).parent/name).convert("RGBA").tobytes():
                raise ValueError("half-open cel must be independent art")
        story.write_json(out/rel,new)
        compiled=Scene(out/rel)
        report=geometry(orig,compiled)
        original_doc=json.loads(source.read_text())
        doc=copy.deepcopy(original_doc)
        if doc["shots"][-1].get("id")!="observatory-beacon" or doc["shots"][-1]["start"]!=0 or doc["shots"][-1]["end"]!=FRAMES:
            raise ValueError("unexpected finale shot")
        doc["shots"][-1]["scene"]=rel.as_posix()
        story.write_json(out/"project.json",doc)
        compiled_project=Project(out/"project.json")
        if compiled_project.frames!=p.frames or compiled_project.summary()["cuts"]!=p.summary()["cuts"]:
            raise ValueError("project clock or cut changed")
        equal=[];changed=[]
        if render_samples:
            for f in (0,43,44,71,72,125,126,161,162,185,186,245,246,251,257,268,279,285,299):
                a=p.frame(f);b=compiled_project.frame(f)
                if a.tobytes()==b.tobytes():equal.append(f)
                elif f<START or f<=START+5 or f>=START+50:
                    raise ValueError(f"unintended native frame difference: {f}")
                else:
                    d=ImageChops.difference(a.convert("RGB"),b.convert("RGB"))
                    bbox=d.getbbox()
                    if not bbox:raise ValueError("expected visible RGB difference")
                    changed.append({"frame":f,"difference_bbox":bbox})
            if len(changed)<3:raise ValueError("gesture not visibly different")
        if any((source.parent/r).read_bytes()!=d or (out/r).read_bytes()!=d for r,d in snapshot.items()):
            raise ValueError("original source bytes changed")
        report.update({"source_closure_count":len(snapshot),
            "source_closure_sha256":hashlib.sha256(b"".join(str(r).encode()+b"\0"+hashlib.sha256(d).digest() for r,d in sorted(snapshot.items()))).hexdigest(),
            "frame_clock":{"project":p.frames,"finale":FRAMES,"fps":FPS,"size":SIZE,"cuts":finale.CUTS},
            "equal_actual_native_frames":equal,"changed_actual_native_frames":changed,
            "note":"Authored limited 2D acting; no automatic anatomy or studio-quality claim."})
        story.write_json(out/"gesture-report.json",report)
        # A precise local shot-only project allows independent native
        # re-render and review without repeatedly rendering prior shots.
        only={**doc,"shots":[doc["shots"][-1]]}
        story.write_json(out/"gesture-project.json",only)
        Project(out/"gesture-project.json")
        _rename_noreplace(out,target)
    return target/"project.json"


def build(output):
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".beacon-gesture-base-") as td:
        return assemble(finale.rebuild(Path(td)/"original"),target)


def sheet(video,out):
    out=_target(out,folder=True)
    if out.suffix.lower()!=".png":raise ValueError("choose a new PNG")
    grid=Image.new("RGB",(3*360,4*664),"#192229")
    d=ImageDraw.Draw(grid);n=0;hashes={}
    p=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-i",str(video),"-map","0:v:0","-pix_fmt","rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        while True:
            data=p.stdout.read(SIZE[0]*SIZE[1]*3)
            if not data:break
            if len(data)!=SIZE[0]*SIZE[1]*3 or n>=FRAMES:raise ValueError("unexpected frame")
            if n in SAMPLES:
                k=SAMPLES.index(n);x=(k%3)*360;y=(k//3)*664
                tile=Image.frombytes("RGB",SIZE,data);tile.thumbnail((360,640),Image.Resampling.LANCZOS)
                grid.paste(tile,(x,y));d.text((x+8,y+644),f"Finale frame {n:02d}",fill="white")
                hashes[str(n)]=hashlib.sha256(data).hexdigest()
            n+=1
        p.stdout.close()
        if p.wait(timeout=30) or n!=FRAMES:raise ValueError("incomplete native decode")
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".beacon-gesture-sheet-") as td:
        path=Path(td)/"sheet.png";grid.save(path);_rename_noreplace(path,out)
    return {"decoded_frames":n,"sample_rgb24_hashes":hashes,"sheet_sha256":hashlib.sha256(out.read_bytes()).hexdigest()}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="cmd",required=True)
    a=subs.add_parser("assemble");a.add_argument("project");a.add_argument("out")
    b=subs.add_parser("build");b.add_argument("out")
    s=subs.add_parser("sheet");s.add_argument("video");s.add_argument("out")
    args=parser.parse_args(argv)
    if args.cmd=="assemble":print(assemble(args.project,args.out))
    elif args.cmd=="build":print(build(args.out))
    else:print(json.dumps(sheet(args.video,args.out),indent=2))


if __name__=="__main__":main()
