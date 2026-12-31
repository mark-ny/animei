"""Schedule a separately authored five-drawing native capsule release bank."""
from __future__ import annotations
import argparse,copy,hashlib,math,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageChops
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.timeline import Project
from anime_engine.project_bundle import _target,_rename_noreplace
from anime_engine.registered_ora import _snapshot,_read,_json,_png
from examples import courier_placement_insert_demo as prior

START,END,FPS=prior.START,prior.END,prior.FPS
W,H=prior.HAND_SIZE
WRIST=prior.map_point(prior.PIVOTS["right-hand"],prior.HAND_OFFSET)
GRIP=prior.map_point(prior.HAND,prior.HAND_OFFSET)
PROP_PIN=prior.map_point(prior.HANDLE,prior.CAP_OFFSET)
SCHEDULE=((44,"pinch"),(55,"loosen-1"),(57,"loosen-2"),(59,"loosen-3"),(61,"open"))
SOURCE_HAND=((0,"hand-detail-pinch.png"),(13/FPS,"hand-detail-open.png"))
SHOTS=(("wide-setup","wide/observatory-place-scene.json",0,44),
       ("close-seat-release","insert/insert-scene.json",0,28),
       ("wide-payoff","wide/observatory-place-scene.json",72,120))

def sha(data):return hashlib.sha256(data).hexdigest()

def selected_state(frame):
    if not START<=frame<END:raise ValueError("release exposure is outside original insert")
    return next(state for at,state in reversed(SCHEDULE) if at<=frame)

def alpha_delta(a,b):
    x=np.asarray(a.getchannel("A"),dtype=np.int16);y=np.asarray(b.getchannel("A"),dtype=np.int16)
    denom=int(np.maximum(x,y).sum())
    return float(np.abs(x-y).sum()/max(1,denom))

def local_alpha(im,p):
    return int(im.getpixel(tuple(round(v) for v in p))[3])

def visible_bbox(im):
    return im.getchannel("A").getbbox()

def load_bank(manifest):
    p=Path(manifest).absolute()
    if p.is_symlink() or p.suffix.lower()!=".json":raise ValueError("direct native hand model JSON required")
    root=p.parent.resolve(strict=True);raw=_read(root,p.name,limit=100000)
    m=_json(raw)
    if not isinstance(m,dict) or not {"size","wrist","grip","states"}<=m.keys():raise ValueError("native artist model fields required")
    if m["size"]!=[W,H] or m["wrist"]!=list(WRIST) or m["grip"]!=list(GRIP):
        raise ValueError("native release bank registration differs")
    names=m["states"]
    if not isinstance(names,dict) or set(names)!={s for _,s in SCHEDULE} or not all(isinstance(v,str) for v in names.values()) or len(set(names.values()))!=len(SCHEDULE):
        raise ValueError("exact five separate artist drawings required")
    blobs={};ims={};pins={}
    for state,name in names.items():
        blob=_read(root,name,limit=8*1024*1024)
        if "records" in m and (not isinstance(m["records"],dict) or not isinstance(m["records"].get(state),dict) or m["records"][state].get("sha256")!=sha(blob)):
            raise ValueError("artist model artwork hash differs")
        image=_png(blob,(W,H))
        if visible_bbox(image) is None:raise ValueError("empty artist drawing")
        wrist=local_alpha(image,WRIST);grip=local_alpha(image,GRIP)
        if wrist<128:raise ValueError("native wrist is not solid in "+state)
        if state in ("pinch","loosen-1") and grip<128:raise ValueError("held grip pin lacks actual ink")
        if state in ("loosen-2","loosen-3") and grip>=128:raise ValueError("release drawing still covers old bind grip")
        blobs[state]=blob;ims[state]=image;pins[state]={"wrist":wrist,"grip":grip,"bbox":list(visible_bbox(image)),"sha256":sha(blob)}
    if len({sha(b) for b in blobs.values()})!=len(SCHEDULE) or len({sha(im.tobytes()) for im in ims.values()})!=len(SCHEDULE):raise ValueError("artist states must be distinct actual drawings")
    if _read(root,p.name,limit=100000)!=raw or any(_read(root,n,limit=8*1024*1024)!=blobs[s] for s,n in names.items()):
        raise ValueError("artist source changed while validating")
    return raw,blobs,ims,pins

def assert_source(project_file):
    p=Path(project_file).absolute()
    if p.is_symlink() or p.name!="project.json":raise ValueError("select original project.json")
    root=p.parent.resolve(strict=True);manifest=_read(root,p.name,limit=1024*1024)
    data=_json(manifest)
    if "audio" in data or "audio_clips" in data:raise ValueError("silent original placement project required")
    for rel in ("wide/observatory-place-scene.json","insert/insert-scene.json"):
        if "audio" in _json(_read(root,rel)):raise ValueError("silent original scene required")
    proj=Project(root/p.name)
    if (proj.frames,proj.fps,proj.size)!=(120,FPS,(1080,1920)) or proj.audio_clips or proj.audio:
        raise ValueError("original 120-frame silent story required")
    if tuple((s.id,s.scene,s.start,s.end) for s in proj.shots)!=SHOTS or any(s.dissolve for s in proj.shots):
        raise ValueError("original placement story cuts differ")
    return root,manifest

def build(project_file,bank_file,out):
    target=_target(out,folder=True)
    root,manifest=assert_source(project_file)
    raw,art,images,pins=load_bank(bank_file)
    _,wide_doc,_,wide_blobs=_snapshot(root/"wide"/"observatory-place-scene.json")
    _,insert_doc,size,insert_blobs=_snapshot(root/"insert"/"insert-scene.json")
    if size!=(1080,1920) or insert_doc["canvas"]["fps"]!=FPS or insert_doc["canvas"]["duration"]!=(END-START)/FPS:
        raise ValueError("original native close scene clock differs")
    by={l["id"]:l for l in insert_doc["layers"]}
    if by["right-hand"]["pivot"]!=list(WRIST) or by["hand-art"].get("parent")!="right-hand":
        raise ValueError("original wrist/hand layer registration differs")
    if tuple((c["t"],c["asset"]) for c in by["hand-art"]["cels"])!=SOURCE_HAND:
        raise ValueError("original two-cel release schedule required")
    if by["capsule-control"]["pivot"]!=list(prior.map_point(prior.PROP,prior.CAP_OFFSET)):
        raise ValueError("original capsule pivot differs")
    old_images=[_png(insert_blobs[n],(W,H)) for _,n in SOURCE_HAND]
    new_doc=copy.deepcopy(insert_doc)
    changed=next(l for l in new_doc["layers"] if l["id"]=="hand-art")
    changed["cels"]=[{"t":(f-START)/FPS,"asset":f"release-bank-{s}.png"} for f,s in SCHEDULE]
    check=copy.deepcopy(new_doc);next(l for l in check["layers"] if l["id"]=="hand-art")["cels"]=copy.deepcopy(by["hand-art"]["cels"])
    if check!=insert_doc:raise ValueError("drawing-only revision modified non-hand source")
    # Preserve all original dependencies, including old endpoint PNGs.
    # Create independent new files; do not rename or overwrite any source.
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-release-") as td:
        stage=Path(td)/"story";stage.mkdir()
        for folder,blobs in (("wide",wide_blobs),("insert",insert_blobs)):
            for name,blob in blobs.items():
                p=stage/folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(blob)
        for s,blob in art.items():
            p=stage/"insert"/f"release-bank-{s}.png"
            if p.exists():raise ValueError("artist bank filename collides with source")
            p.write_bytes(blob)
        # Preserve artist model with its original named source assets in
        # an independent editable bank rather than leaving broken links.
        bank_dir=stage/"artist-bank";bank_dir.mkdir()
        for s,name in _json(raw)["states"].items():
            dest=bank_dir/name
            if dest.exists():raise ValueError("artist bank name collision")
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(art[s])
        model_out=bank_dir/"model.json"
        if model_out.exists():raise ValueError("artist asset conflicts with bank model")
        model_out.write_bytes(raw)
        (stage/"project.json").write_bytes(manifest)
        prior.write(stage/"insert"/"insert-scene.json",new_doc)
        revised=Project(stage/"project.json");old=Scene(root/"insert"/"insert-scene.json");new=Scene(stage/"insert"/"insert-scene.json")
        if revised.frames!=120:raise ValueError("output frame clock changed")
        contact=[];world_checks=0;grips=[];seated=[];lighting=[];actual_previous=None;baseline_previous=None
        old_step=[];new_step=[]
        for f in range(START,END+1):
            t=(f-START)/FPS
            ow,oa=old.world_matrices(t);nw,na=new.world_matrices(t)
            if ow!=nw or oa!=na:raise ValueError("drawing-only revision changed original control or light")
            world_checks+=len(ow)
            grip=point(nw["right-hand"],*GRIP);handle=point(nw["capsule-control"],*PROP_PIN)
            gap=math.dist(grip,handle)
            if f<=56:grips.append(gap)
            if f>=48:seated.append(math.dist(point(nw["capsule-control"],*prior.map_point(prior.PROP,prior.CAP_OFFSET)),prior.CENTER))
            lighting.append(abs(oa["seated-light"]-na["seated-light"]))
            if f==END:continue
            # Actual independently rendered alpha of hand at projected
            # handle; holding cels must visibly cover the declared pin.
            hi=new.frame(f-START,layer_ids=["hand-art"],transparent=True)
            ci=new.frame(f-START,layer_ids=["capsule-art"],transparent=True)
            base=old.frame(f-START,layer_ids=["hand-art"],transparent=True)
            if not (0<=handle[0]<1080 and 0<=handle[1]<1920):raise ValueError("handle leaves close image")
            ha=local_alpha(hi,handle);ca=local_alpha(ci,handle)
            if ca<128 or (f<=56 and ha<128):raise ValueError("actual rendered grip pin is not covered")
            if f>=57 and ha>=128:raise ValueError("actual rendered released handle pin remains covered")
            wrist=point(nw["right-hand"],*WRIST);rw=tuple(round(v) for v in wrist)
            wa=sa=None
            if 0<=rw[0]<1080 and 0<=rw[1]<1920:
                sa=local_alpha(new.frame(f-START,layer_ids=["sleeve-art"],transparent=True),wrist)
                wa=local_alpha(hi,wrist)
                if min(wa,sa)<128:raise ValueError("actual visible wrist/sleeve registration lost")
            state=selected_state(f);contact.append({"frame":f,"state":state,"handle_alpha":ca,"hand_at_handle_alpha":ha,"wrist_hand_alpha":wa,"wrist_sleeve_alpha":sa,"nominal_grip_gap_px":gap})
            if f>=64 and ImageChops.multiply(hi.getchannel("A"),ci.getchannel("A")).getbbox() is not None:
                raise ValueError("withdrawn hand still overlaps capsule after clear release")
            if actual_previous is not None:
                old_step.append({"frame":f,"alpha_delta":alpha_delta(baseline_previous,base)})
                new_step.append({"frame":f,"alpha_delta":alpha_delta(actual_previous,hi)})
            actual_previous=hi;baseline_previous=base
        if max(grips+seated+lighting)>1e-6:raise ValueError("prop/hand contact or seating changed")
        # Distinguish local drawing silhouette changes from screen motion.
        local_old=alpha_delta(*old_images)
        local_new=[{"from":a,"to":b,"alpha_delta":alpha_delta(images[a],images[b])} for a,b in zip(
            [s for _,s in SCHEDULE],[s for _,s in SCHEDULE][1:])]
        for folder,blobs in (("wide",wide_blobs),("insert",insert_blobs)):
            for name,blob in blobs.items():
                if _read(root/folder,name)!=blob:raise ValueError("source changed during release revision")
                if not (folder=="insert" and name=="insert-scene.json") and _read(stage/folder,name)!=blob:
                    raise ValueError("unselected dependency changed")
        if _read(root,"project.json",limit=1024*1024)!=manifest:raise ValueError("source manifest changed")
        transition_window=[r for r in new_step if 55<=r["frame"]<=61]
        report={"frames":120,"cut_frames":[44,72],"insert_frames":28,"schedule":[{"frame":f,"state":s} for f,s in SCHEDULE],
                "artist_model_sha256":sha(raw),"artist_pins":pins,"changed_layer_ids":["hand-art"],"unchanged_source_dependency_count":len(wide_blobs)+len(insert_blobs)-1,
                "unchanged_world_and_opacity_checks":world_checks,"max_locked_grip_gap_px":max(grips),
                "max_seated_drift_px":max(seated),"max_light_opacity_error":max(lighting),
                "old_local_silhouette_delta":local_old,"new_local_silhouette_deltas":local_new,
                "old_snap_frame57_rendered_alpha_delta":next(r["alpha_delta"] for r in old_step if r["frame"]==57),
                "new_frame57_rendered_alpha_delta":next(r["alpha_delta"] for r in new_step if r["frame"]==57),
                "new_release_window_peak_rendered_alpha_delta":max(r["alpha_delta"] for r in transition_window),
                "old_rendered_hand_deltas":old_step,"new_rendered_hand_deltas":new_step,
                "contact":contact,"note":"Authored 2D cel exposures; actual alpha and geometry evidence, not simulated human anatomy."}
        prior.write(stage/"release-report.json",report)
        _rename_noreplace(stage,target)
    return target/"project.json"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("project");p.add_argument("bank_model");p.add_argument("out");a=p.parse_args()
    print(build(a.project,a.bank_model,a.out))
