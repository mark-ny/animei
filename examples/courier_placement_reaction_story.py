"""Original courier placement, planted settle and matched reaction: source-only."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw

from anime_engine.core import Scene
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.registered_ora import _snapshot, _png, _read
from anime_engine.rig import point
from anime_engine.timeline import Project
from anime_engine import cel_edit
from examples.courier_placement_insert_demo import camera_matrix

SIZE=(1080,1920)
FPS=24
WIDE_END=120
SETTLE_END=126
REACTION_FRAMES=96
FRAMES=SETTLE_END+REACTION_FRAMES
FIRST_CHECK=96
MAPPING_SCALE=.315
MAPPING_OFFSET=(249.9,380.75)
WIDE_HEAD=(420,680)
CLOSE_HEAD=(540,950)
PROP=(800,1316)
CHECK_FACE="face-upright-check-story.png"
SAMPLES=(43,44,55,57,59,71,72,95,96,114,119,120,123,125,126,127,137,149,165,170,183,200,221)
SOURCE_ROOT=Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path,doc):
    path.write_bytes(_canonical(doc))


def placed_rows(doc):
    if (doc["canvas"]["width"],doc["canvas"]["height"],doc["canvas"]["fps"],doc["canvas"]["duration"])!=(*SIZE,FPS,5):
        raise ValueError("expected native five-second placement scene")
    rows={r["id"]:r for r in doc["layers"]}
    if rows["head"]["pivot"]!=list(WIDE_HEAD) or rows["capsule-control"]["pivot"]!=list(PROP):
        raise ValueError("placement geometry registration changed")
    if rows["face-art"]["cels"][-1]!={"t":FIRST_CHECK/FPS,"asset":"face-upright.png"}:
        raise ValueError("expected original wide face-upright interval")
    if rows["head-art"]["cels"][-1]!={"t":FIRST_CHECK/FPS,"asset":"head-upright.png"}:
        raise ValueError("expected matching wide head angle")
    if rows["head"]["keyframes"][-1]["t"]!=WIDE_END/FPS or rows["head"]["keyframes"][-1]["rotation"]!=0:
        raise ValueError("expected terminal forward head transform")
    return rows


def extend_wide(doc):
    """Keep every pre-terminal numerical track key; hold all but head at rest."""
    new=copy.deepcopy(doc)
    rows=placed_rows(new)
    new["canvas"]["duration"]=SETTLE_END/FPS
    rows["face-art"]["cels"][-1]["asset"]=CHECK_FACE
    # Start the glance only after the actual last planted stance, rather
    # than freeze an in-flight retreat frame. Other tracks naturally hold
    # their exact terminal values over the six new frames.
    rows["head"]["keyframes"].append({"t":SETTLE_END/FPS,"rotation":.8,"ease":"smooth"})
    return new


def revise_close(doc,rotation):
    """Start the close on the exact outgoing head rotation; preserve its later beats."""
    new=copy.deepcopy(doc)
    rows={r["id"]:r for r in new["layers"]}
    if (new["canvas"]["width"],new["canvas"]["height"],new["canvas"]["fps"],new["canvas"]["duration"])!=(*SIZE,FPS,4):
        raise ValueError("expected original native four-second reaction scene")
    if rows["head"]["pivot"]!=list(CLOSE_HEAD) or rows["head"]["keyframes"][0]!={"t":0,"rotation":0}:
        raise ValueError("expected original reaction head registration")
    if not math.isfinite(rotation) or not 0<=rotation<=.8:
        raise ValueError("unexpected bridge head rotation")
    rows["head"]["keyframes"][0]["rotation"]=rotation
    return new


def registered_face(reaction_path,face_bank,crops,wide_head):
    """Map actual close check face artwork onto the same registered wide head."""
    full=Image.new("RGBA",SIZE)
    for part in ("eyes","brows","mouth"):
        x,y,x1,y1=crops[part]
        if not (0<=x<x1<=SIZE[0] and 0<=y<y1<=SIZE[1]):
            raise ValueError("invalid face crop")
        img=_png(_read(reaction_path,face_bank[part+"-art"]),(x1-x,y1-y))
        full.alpha_composite(img,(x,y))
    s=MAPPING_SCALE; x,y=MAPPING_OFFSET
    mapped=full.transform(SIZE,Image.Transform.AFFINE,(1/s,0,-x/s,0,1/s,-y/s),resample=Image.Resampling.BICUBIC)
    alpha=mapped.getchannel("A")
    if not alpha.getbbox() or ImageChops.multiply(alpha,ImageChops.invert(wide_head.getchannel("A"))).getextrema()[1]>8:
        raise ValueError("mapped check face leaves registered wide head")
    return mapped


def copy_snapshot(source,destination):
    path,doc,size,blobs=_snapshot(source)
    if size!=SIZE:raise ValueError("native scene required")
    destination.mkdir()
    for name,b in blobs.items():
        p=destination/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    return path,doc,blobs


def project_doc(wide_name,insert_name,close_name):
    return {"version":1,"canvas":{"width":SIZE[0],"height":SIZE[1],"fps":FPS},
            "shots":[{"id":"wide-setup","scene":wide_name,"start":0,"end":44},
                     {"id":"close-seat-release","scene":insert_name,"start":0,"end":28},
                     {"id":"wide-settle","scene":wide_name,"start":72,"end":SETTLE_END},
                     {"id":"close-relief","scene":close_name,"start":0,"end":REACTION_FRAMES}]}


def material_point(scene,layer,xy,frame):
    return point(scene.world_matrices(frame/FPS)[0][layer],*xy)


def control_report(original,wide,close):
    before=Scene(original)
    w=Scene(wide)
    c=Scene(close)
    checks=0
    for frame in (0,43,72,95,96,119,120):
        a,ao=before.world_matrices(frame/FPS)
        b,bo=w.world_matrices(frame/FPS)
        if a!=b or ao!=bo or before.camera.evaluate(frame/FPS)!=w.camera.evaluate(frame/FPS):
            raise ValueError("pre-terminal evaluated transform or camera changed")
        checks+=len(a)
    settled=[]
    a,ao=w.world_matrices(WIDE_END/FPS)
    for frame in range(WIDE_END,SETTLE_END):
        b,bo=w.world_matrices(frame/FPS)
        if ao!=bo or a["capsule-control"]!=b["capsule-control"] or w.camera.evaluate(frame/FPS)!=w.camera.evaluate(WIDE_END/FPS):
            raise ValueError("capsule, opacity or camera drifted during settle")
        # All limb/root transforms independent of the head remain exactly at
        # authored terminal stance. This includes boots and actual prop pose.
        for name in a:
            if name not in {"head","head-art","face-art"} and a[name]!=b[name]:
                raise ValueError(f"unintended terminal motion: {name}")
        settled.append({"frame":frame,"capsule":material_point(w,"capsule-control",PROP,frame)})
    last=w.world_matrices((SETTLE_END-1)/FPS)[0]["head"]
    first=c.world_matrices(0)[0]["head"]
    angle=lambda a:math.degrees(math.atan2(a[1],a[0]))
    if abs(angle(last)-angle(first))>1e-8:
        raise ValueError("cut head orientation mismatch")
    wh=material_point(w,"head",WIDE_HEAD,SETTLE_END-1)
    wp=material_point(w,"capsule-control",PROP,SETTLE_END-1)
    ch=material_point(c,"head",CLOSE_HEAD,0)
    registered=(ch[0]*MAPPING_SCALE+MAPPING_OFFSET[0],ch[1]*MAPPING_SCALE+MAPPING_OFFSET[1])
    if math.dist(wh,registered)>1e-7 or not (wp[0]>wh[0] and wp[1]>wh[1]):
        raise ValueError("cut head/prop registration or eyeline wrong")
    close_prop=((wp[0]-MAPPING_OFFSET[0])/MAPPING_SCALE,(wp[1]-MAPPING_OFFSET[1])/MAPPING_SCALE)
    outside=point(camera_matrix(c,0),*close_prop)
    if 0<=outside[0]<SIZE[0] and 0<=outside[1]<SIZE[1]:
        raise ValueError("capsule should be offscreen in reaction")
    return {"evaluated_preterminal_layer_checks":checks,"terminal_settled_frames":settled,
            "wide_head":wh,"close_head_mapped_to_wide":registered,"wide_prop":wp,
            "close_projected_capsule_if_visible":outside,
            "outgoing_head_rotation_degrees":angle(last),"incoming_head_rotation_degrees":angle(first),
            "camera_relative_scale":c.camera.evaluate(0)["scale"]/MAPPING_SCALE}


def assemble(release_project,reaction_project,output):
    """Combine two explicit existing original source builds, non-destructively."""
    target=_target(output,folder=True)
    release=Project(release_project);reaction=Project(reaction_project)
    if (release.frames!=120 or release.fps!=FPS or release.size!=SIZE or release.audio_clips or release.audio
            or [(s.start,s.end) for s in release.shots]!=[(0,44),(0,28),(72,120)]):
        raise ValueError("expected exact silent placement project")
    if reaction.frames!=REACTION_FRAMES or reaction.fps!=FPS or reaction.size!=SIZE or reaction.audio_clips or reaction.audio or len(reaction.shots)!=1:
        raise ValueError("expected exact silent reaction project")
    if release.shots[0].scene_path!=release.shots[2].scene_path:
        raise ValueError("wide shots must share one original scene")
    wide_src=release.shots[0].scene_path;insert_src=release.shots[1].scene_path;close_src=reaction.shots[0].scene_path
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-reaction-story-") as td:
        work=Path(td);out=work/"story";out.mkdir()
        wpath,wdoc,wblobs=copy_snapshot(wide_src,out/"wide")
        cpath,cdoc,cblobs=copy_snapshot(close_src,out/"close")
        # Apply exactly the published v0.43 three explicit release timing
        # changes through the production held-cel plan/apply implementation.
        request={"version":1,"layer":"hand-art","intervals":[
            {"start":10,"end":11,"asset":"release-bank-loosen-1.png"},
            {"start":15,"end":16,"asset":"release-bank-loosen-2.png"},
            {"start":17,"end":18,"asset":"release-bank-loosen-3.png"}],
            "pins":[{"id":"wrist","point":[300,85]}],"preview_frames":[9,10,12,13,15,17,18]}
        write_json(work/"request.json",request)
        plan=cel_edit.create_plan(insert_src,work/"request.json",work/"plan.json")
        cel_edit.apply(insert_src,work/"plan.json",work/"retimed")
        _,_,_,iblobs=_snapshot(work/"retimed"/insert_src.name)
        (out/"insert").mkdir()
        for name,b in iblobs.items():
            p=out/"insert"/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        model_raw=_read(cpath.parent,"reaction-model.json")
        model=json.loads(model_raw)
        if model["wide_mapping"]!={"scale":MAPPING_SCALE,"offset":list(MAPPING_OFFSET)} or model["head_pivot"]!=list(CLOSE_HEAD):
            raise ValueError("reaction mapping differs")
        check_bank=model["states"]["front-check"]
        close_rows={r["id"]:r for r in cdoc["layers"]}
        for cat in ("eyes","brows","mouth"):
            r=close_rows[cat+"-art"]
            if r["cels"][0] != {"t":0,"asset":check_bank[cat+"-art"]}:
                raise ValueError("reaction model does not match actual source frame-zero cels")
            if [r["transform"]["x"],r["transform"]["y"]]!=model["face_crops"][cat][:2]:
                raise ValueError("reaction model crop does not match actual source registration")
        face=registered_face(cpath.parent,check_bank,model["face_crops"],_png(wblobs["head-upright.png"],SIZE))
        face.save(out/"wide"/CHECK_FACE,format="PNG")
        wnew=out/"wide"/wpath.name;cnew=out/"close"/cpath.name
        write_json(wnew,extend_wide(wdoc))
        wscene=Scene(wnew)
        a,b=wscene.world_matrices((SETTLE_END-1)/FPS)[0]["head"][:2]
        rotation=math.degrees(math.atan2(b,a))
        del wscene
        write_json(cnew,revise_close(cdoc,rotation))
        report=control_report(wpath,wnew,cnew)
        project_file=out/"project.json"
        write_json(project_file,project_doc("wide/"+wpath.name,"insert/"+insert_src.name,"close/"+cpath.name))
        project=Project(project_file)
        if project.frames!=FRAMES or project.summary()["cuts"]!=[44,72,SETTLE_END]:
            raise ValueError("project frame clock mismatch")
        # Independently evaluate real before/after source frames. The new
        # face is intentionally substituted only after frame 95.
        baseline=Scene(wpath);revised=Scene(wnew)
        exact=[]
        for f in (0,43,72,90,95):
            if baseline.frame(f).tobytes()!=revised.frame(f).tobytes():
                raise ValueError("unchanged wide sample differs")
            exact.append(f)
        changed=baseline.frame(119).tobytes()!=revised.frame(119).tobytes()
        if not changed:raise ValueError("authored wide eyeline revision not visible")
        del baseline,revised
        for source,blobs in ((wpath,wblobs),(cpath,cblobs)):
            if any(_read(source.parent,n)!=b for n,b in blobs.items()):
                raise ValueError("original selected sources changed")
        if _read(cpath.parent,"reaction-model.json")!=model_raw:raise ValueError("reaction face model changed during assembly")
        report.update({"frames":FRAMES,"fps":FPS,"cuts":[44,72,SETTLE_END],
            "retimed_insert_plan_sha256":plan["sha256"],"unchanged_wide_native_frames":exact,
            "changed_wide_frame119":changed,"wide_check_face_sha256":digest((out/"wide"/CHECK_FACE).read_bytes()),
            "source_wide_sha256":digest(wblobs[wpath.name]),"source_close_sha256":digest(cblobs[cpath.name]),
            "note":"Original silent stylized acting; authored spatial eyeline and actual decoded proof, not automatic realism."})
        write_json(out/"story-report.json",report)
        _rename_noreplace(out,target)
    return target/"project.json"


def rebuild(output):
    """Recreate every source from the published original Python artwork recipes."""
    target=_target(output,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-source-rebuild-") as tmp:
        b=Path(tmp)
        steps=[("courier_pickup_demo",[b/"pickup"]),
               ("courier_refinement_demo",[b/"pickup/courier-scene.json",b/"refined"]),
               ("courier_identity_reink",[b/"refined/courier-refined-scene.json",b/"identity"]),
               ("courier_balanced_place_demo",[b/"identity/courier-refined-scene.json",b/"action"]),
               ("courier_observatory_stage",[b/"action/place-scene.json",b/"stage"]),
               ("courier_placement_insert_demo",[b/"stage/observatory-place-scene.json",b/"placement"]),
               ("courier_placement_hand_bank",["generate",b/"bank"]),
               ("courier_release_exposures",[b/"placement/project.json",b/"bank/hand-bank-model.json",b/"release"]),
               ("courier_reaction_portrait",[b/"reaction"])]
        for name,args in steps:
            p=subprocess.run([sys.executable,"-m","examples."+name,*map(str,args)],cwd=SOURCE_ROOT,
                 stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=600)
            if p.returncode:raise RuntimeError(f"local {name} failed: {p.stderr[-1200:]}")
        return assemble(b/"release/project.json",b/"reaction/project.json",target)


def decoded_sheet(video,target):
    """Review actual encoded video frames, not an unrendered storyboard."""
    target=_target(target,folder=True)
    if target.suffix.lower()!=".png":raise ValueError("choose a fresh PNG review sheet filename")
    im=Image.new("RGB",(5*216,5*402),"#15191f");d=ImageDraw.Draw(im)
    p=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-i",str(video),"-map","0:v:0",
                        "-pix_fmt","rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    count=0;hashes={}
    try:
        while True:
            raw=p.stdout.read(SIZE[0]*SIZE[1]*3)
            if not raw:break
            if len(raw)!=SIZE[0]*SIZE[1]*3 or count>=FRAMES:raise ValueError("decoded unexpected frame count/size")
            if count in SAMPLES:
                hashes[str(count)]=digest(raw);idx=SAMPLES.index(count)
                tile=Image.frombytes("RGB",SIZE,raw);tile.thumbnail((216,384),Image.Resampling.LANCZOS)
                x=idx%5*216;y=idx//5*402
                im.paste(tile,(x,y));d.text((x+4,y+385),f"Frame {count:03d}",fill="white")
            count+=1
        p.stdout.close()
        if p.wait(timeout=30) or count!=FRAMES:raise ValueError("full independent video decode failed")
    finally:
        if p.poll() is None:p.kill();p.wait()
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-review-") as tmp:
        sheet=Path(tmp)/"frames.png";im.save(sheet,format="PNG");_rename_noreplace(sheet,target)
    return {"decoded_frames":count,"native_rgb24_sample_sha256":hashes,"sheet_sha256":digest(target.read_bytes())}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("build");b.add_argument("out")
    a=sub.add_parser("assemble");a.add_argument("release_project");a.add_argument("reaction_project");a.add_argument("out")
    s=sub.add_parser("sheet");s.add_argument("video");s.add_argument("out")
    args=parser.parse_args(argv)
    if args.cmd=="build":print(rebuild(args.out))
    elif args.cmd=="assemble":print(assemble(args.release_project,args.reaction_project,args.out))
    else:print(json.dumps(decoded_sheet(args.video,args.out),indent=2))


if __name__=="__main__":main()
