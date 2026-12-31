"""Local, hash-bound speech take preparation and explicit artist review.

A bounded single silent shot, one existing registered mouth bank, and an
explicitly selected frame-aligned PCM WAV. No downloads or synthesized voice.
"""
from __future__ import annotations
import argparse
from collections import Counter
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import wave

from PIL import Image
from .audio_mixer import RATE, sample_at
from .audio_review import export as audio_review, MAX_FRAMES, MAX_SECONDS
from .core import Scene, SHAPES, MAX_FILE, fail, integer, read_json
from .lip_bake import bake_file, quantize
from .lip_review import baseline_hash, review_shapes
from .project_bundle import _target, _rename_noreplace, _path
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .recognizer import lipsync
from .registered_ora import _snapshot, _read, _file, _json
from .timeline import Project

FORMAT="animei-speech-take-1"
RHUBARB_SHA="d9aefa0627f843cd306333cc761368c4750ceddfa43236f0e607fa074249390c"
MAX_WAV=4*1024*1024
MAX_BANK=64*1024
MAX_FILES=1100
MAX_BYTES=192*1024*1024
PLAN="take-plan.json"
CUE_SCENE="speech-cue-scene.json"
BASELINE_SCENE="speech-baseline-scene.json"
REVIEWED_SCENE="speech-reviewed-scene.json"
CUES="speech-cues.json"
RESERVED={CUE_SCENE,BASELINE_SCENE,REVIEWED_SCENE,CUES}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _pcm(raw):
    if not 0<len(raw)<=MAX_WAV:fail("speech take WAV exceeds local byte budget")
    try:
        with wave.open(io.BytesIO(raw),"rb") as w:
            channels,count=w.getnchannels(),w.getnframes()
            if (channels not in (1,2) or w.getsampwidth()!=2 or w.getframerate()!=RATE or
                    w.getcomptype()!="NONE" or not 0<count<=RATE*MAX_SECONDS):
                fail("speech take requires 48 kHz PCM16 mono/stereo WAV, 0–15 seconds")
            data=w.readframes(count)
            if len(data)!=count*channels*2:fail("speech PCM payload is truncated")
    except (wave.Error,EOFError) as error:
        raise ValueError("speech take requires ordinary uncompressed PCM WAV") from error
    return channels,count,data


def _frame_count(samples,fps,start,frames):
    start=integer(start,"speech start frame",0,frames-1)
    length=round(samples*fps/RATE)
    if length<1 or sample_at(length,fps)!=samples:
        fail("take length must equal an integer video-frame sample interval at this FPS")
    if start+length>frames:
        fail("speech take exceeds selected shot; choose a shorter explicit take or earlier start")
    if sample_at(start+length,fps)-sample_at(start,fps)!=samples:
        fail("fractional-FPS sample boundary mismatch; choose an exactly aligned start frame")
    return length


def _bank(row,provided,root,blobs):
    if "mesh" in row:fail("select an ordinary registered mouth drawing layer, not mesh artwork")
    existing=row.get("mouths")
    if existing is not None:
        if provided is not None and provided!=existing:fail("existing mouth rig bank differs; do not relabel its drawings")
        bank=existing
    else:
        if provided is None:fail("static/held mouth layer requires explicitly selected A-H/X bank JSON")
        bank=provided
    if (not isinstance(bank,dict) or set(bank)!=SHAPES or
            any(not isinstance(p,str) for p in bank.values()) or len(set(bank.values()))!=9):
        fail("mouth bank must specify distinct asset paths for A-H and X")
    current={row["asset"]} if "asset" in row else {c["asset"] for c in row.get("cels",[])}
    if existing is None and (not current or not current<=set(bank.values())):
        fail("selected mouth artwork must belong to this one registered bank; mixed pose banks unsupported")
    sizes=set();pixels=set()
    for name in bank.values():
        _path(name)
        value=_read(root,name)
        if name in blobs and blobs[name]!=value:fail("mouth dependency changed during intake")
        blobs[name]=value
        with Image.open(io.BytesIO(value)) as im:
            if (im.format!="PNG" or getattr(im,"n_frames",1)!=1 or
                    not (1<=im.width<=3840 and 1<=im.height<=3840) or im.width*im.height>16_777_216):
                fail("speech bank requires bounded registered single-frame PNG artwork")
            rgba=im.convert("RGBA")
            if rgba.getchannel("A").getbbox() is None:fail("mouth bank drawing must contain visible ink")
            pixel_sha=sha(rgba.tobytes())
            if pixel_sha in pixels:fail("mouth bank requires distinguishable A-H/X drawings")
            pixels.add(pixel_sha);sizes.add(im.size)
    if len(sizes)!=1:fail("all mouth bank drawings must have matching registered dimensions")
    return dict(bank)


def _inventory(stage):
    rows={};total=0
    for file in sorted(stage.rglob("*")):
        if file.is_symlink():fail("speech package cannot contain symlink dependencies")
        if file.is_dir():continue
        rel=file.relative_to(stage).as_posix();_path(rel)
        raw=_read(stage,rel);total+=len(raw)
        if total>MAX_BYTES or len(rows)>=MAX_FILES:fail("speech package exceeds source budget")
        rows[rel]={"bytes":len(raw),"sha256":sha(raw)}
    return rows


def _write(path,value):
    path.write_bytes(_canonical(value))


def _check_pcm_mix(wav,raw,start,length,fps,frames):
    channels,samples,source=_pcm(raw)
    with wave.open(str(wav),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())!=(2,2,RATE,sample_at(frames,fps)):
            fail("review PCM does not match expected stereo timeline")
        mixed=w.readframes(w.getnframes())
    a=sample_at(start,fps)*4;b=sample_at(start+length,fps)*4
    if channels==1:
        exact=bytearray()
        for i in range(0,len(source),2):exact.extend(source[i:i+2]*2)
        exact=bytes(exact)
    else:exact=source
    if len(exact)!=b-a or mixed[a:b]!=exact or any(mixed[:a]) or any(mixed[b:]):
        fail("speech clip source samples or silent timeline gaps changed")
    return {"source_channels":channels,"source_samples":samples,
        "timeline_start_sample":a//4,"timeline_end_sample":b//4,
        "timeline_samples":len(mixed)//4,"exact_pcm":True}


def _silence_intervals(rows,fps):
    spans=[]
    for row in rows:
        if not row["all_zero_pcm"]:continue
        f=row["frame"]
        if spans and spans[-1][1]==f:spans[-1][1]=f+1
        else:spans.append([f,f+1])
    return [{"start":a/fps,"end":b/fps} for a,b in spans]


def _binary(path):
    b=Path(path).resolve(strict=True)
    if not b.is_file() or not 0<b.stat().st_size<=64*1024*1024 or not os.access(b,os.X_OK):fail("choose already installed trusted local Rhubarb 1.14.0")
    h=hashlib.sha256()
    with b.open("rb") as f:
        for data in iter(lambda:f.read(1024*1024),b""):h.update(data)
    if h.hexdigest()!=RHUBARB_SHA:fail("speech intake requires the pinned official Rhubarb 1.14.0 executable")
    return b


def prepare(scene_path,layer_id,take_path,target,*,rhubarb,start=0,bank_path=None,dialog=None,recognizer="pocketSphinx"):
    target=_target(target,folder=True)
    binary=_binary(rhubarb)
    # Reject preexisting scene audio by reading only the declared scene JSON
    # first; do not open an unselected embedded recording.
    preliminary=_json(_file(scene_path,MAX_FILE))
    if not isinstance(preliminary,dict) or "audio" in preliminary:
        fail("speech intake requires a silent source scene; existing audio is never replaced implicitly")
    src,doc,size,blobs=_snapshot(scene_path)
    if "audio" in doc:fail("speech intake requires a silent source scene; existing audio is never replaced implicitly")
    source=Scene(src);fps,frames=source.fps,source.frames
    if frames>min(MAX_FRAMES,MAX_SECONDS*fps):fail("speech take shot exceeds 300 frames or 15 seconds; split the shot")
    rows={r["id"]:r for r in doc["layers"]}
    if not isinstance(layer_id,str) or layer_id not in rows:fail("select an existing mouth layer ID")
    bank_raw=_file(bank_path,MAX_BANK) if bank_path is not None else None
    bank=_bank(rows[layer_id],_json(bank_raw) if bank_raw is not None else None,src.parent,blobs)
    if any(n.split("/")[0].casefold() in {x.casefold() for x in RESERVED} for n in blobs):
        fail("source dependency collides with reserved speech scene/cue filename")
    if len(blobs)>1024 or sum(map(len,blobs.values()))>MAX_BYTES:fail("speech source exceeds dependency budget")
    raw=_file(take_path,MAX_WAV)
    channels,count,_=_pcm(raw)
    length=_frame_count(count,fps,start,frames)
    dialog_raw=_file(dialog,64*1024) if dialog is not None else None
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".speech-take-") as temp:
        stage=Path(temp)/"take";stage.mkdir(mode=0o700);root=stage/"scene";root.mkdir()
        for name,b in sorted(blobs.items()):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b)
        take=stage/"take.wav";take.write_bytes(raw)
        talk=None
        if dialog_raw is not None:
            talk=stage/"dialog.txt";talk.write_bytes(dialog_raw)
        # Recognizer's normalized 16 kHz copy is temporary; the original
        # selected PCM bytes remain the exact project clip.
        lipsync(take,root/CUES,binary,talk,recognizer)
        candidate=copy.deepcopy(doc);row=next(r for r in candidate["layers"] if r["id"]==layer_id)
        for k in ("asset","cels","mouths","cues","cue_offset"):row.pop(k,None)
        row.update(mouths=bank,cues=CUES,cue_offset=start/fps)
        _write(root/CUE_SCENE,candidate);Scene(root/CUE_SCENE)
        shapes,quantized=quantize(read_json(root/CUES),fps,frames,start/fps)
        report=bake_file(root/CUE_SCENE,layer_id,root/BASELINE_SCENE);report["output"]=BASELINE_SCENE
        project_doc={"version":1,"canvas":{"width":size[0],"height":size[1],"fps":fps},
            "shots":[{"id":"speech","scene":"scene/"+BASELINE_SCENE,"start":0,"end":frames}],
            "audio_clips":[{"id":"take","file":"take.wav","start":0,"end":length,"timeline_start":start}]}
        _write(stage/"project.json",project_doc);Project(stage/"project.json")
        audio_review(stage/"project.json",stage/"baseline-review",start=0,end=frames,mouth_layers=[("speech",layer_id)])
        review_data=read_json(stage/"baseline-review"/"review.json")
        pcm_report=_check_pcm_mix(stage/"baseline-review"/"audio.wav",raw,start,length,fps,frames)
        silence=_silence_intervals(review_data["frames"],fps)
        template={"version":1,"fps":fps,"frames":frames,"baseline_sha256":baseline_hash(shapes),
            "silence":silence,"corrections":[]}
        _write(stage/"artist-review-template.json",template)
        _write(stage/"speech-report.json",{"baseline_shapes":shapes,"quantized":quantized,
            "baseline_bake":report,"pcm":pcm_report,"actual_zero_pcm_intervals":silence,
            "note":"Real local recognizer cues, no phonetic accuracy estimate. Copy the review template, review the actual waveform/PCM and choose explicit corrections; no automatic corrections applied."})
        # Source snapshot and explicit caller inputs must remain unchanged
        # throughout preparation, including additional art and take bytes.
        if any(_read(src.parent,name)!=b for name,b in blobs.items()) or _file(take_path,MAX_WAV)!=raw:
            fail("original scene/art or selected WAV changed during recognition")
        if bank_path is not None and _file(bank_path,MAX_BANK)!=bank_raw:fail("mouth bank specification changed")
        if dialog is not None and _file(dialog,64*1024)!=dialog_raw:fail("dialogue text changed")
        record={"format":FORMAT,"source_scene":"scene/"+src.name,"layer":layer_id,
            "source_sha256":{n:sha(v) for n,v in sorted(blobs.items())},
            "bank":bank,"take_sha256":sha(raw),"take_start":start,"take_frames":length,
            "fps":fps,"frames":frames,"baseline_sha256":baseline_hash(shapes),
            "recognizer":recognizer,"recognizer_sha256":RHUBARB_SHA,"files":_inventory(stage)}
        record["record_sha256"]=_digest(record)
        encoded=_canonical(record)
        if len(encoded)>MAX_RECORD_BYTES:fail("speech take plan exceeds record byte budget")
        (stage/PLAN).write_bytes(encoded)
        _rename_noreplace(stage,target)
    return {"output":str(target),"status":"artist_review_required","frames":frames,"take_frames":length,
        "take_start":start,"baseline_sha256":baseline_hash(shapes),"source_cues":quantized["source_cues"]}


def _read_plan(prepared):
    root=Path(prepared).absolute()
    if root.is_symlink() or not root.is_dir():fail("choose a direct prepared speech take folder")
    root=root.resolve(strict=True);raw=_read(root,PLAN,MAX_RECORD_BYTES)
    record=_json(raw)
    fields={"format","source_scene","layer","source_sha256","bank","take_sha256","take_start","take_frames",
        "fps","frames","baseline_sha256","recognizer","recognizer_sha256","files","record_sha256"}
    if not isinstance(record,dict) or set(record)!=fields or record["format"]!=FORMAT:
        fail("invalid prepared speech take plan")
    if record["record_sha256"]!=_digest({k:v for k,v in record.items() if k!="record_sha256"}):
        fail("speech take plan changed")
    files=record["files"]
    if not isinstance(files,dict) or not 1<=len(files)<=MAX_FILES or PLAN in files:
        fail("invalid speech package dependency inventory")
    total=0;blobs={}
    for name,meta in sorted(files.items()):
        _path(name)
        if not isinstance(meta,dict) or set(meta)!={"bytes","sha256"}:fail("invalid speech dependency entry")
        length=integer(meta["bytes"],"speech dependency bytes",0,MAX_FILE)
        total+=length
        if total>MAX_BYTES:fail("prepared speech package exceeds byte budget")
        data=_read(root,name)
        if len(data)!=length or sha(data)!=meta["sha256"]:fail(f"prepared speech file changed: {name}")
        blobs[name]=data
    return root,raw,record,blobs


def apply(prepared,review_path,target):
    target=_target(target,folder=True)
    root,plan_raw,record,blobs=_read_plan(prepared)
    review_raw=_file(review_path,MAX_RECORD_BYTES);review=_json(review_raw)
    template=_json(blobs["artist-review-template.json"])
    if not isinstance(review,dict) or review.get("silence")!=template["silence"]:
        fail("review silence must retain verified zero-PCM intervals from preparation")
    base_report=_json(blobs["speech-report.json"])
    shapes=base_report["baseline_shapes"]
    if baseline_hash(shapes)!=record["baseline_sha256"]:fail("prepared baseline shape hash changed")
    final_shapes,review_stats=review_shapes(shapes,record["fps"],review)
    start=record["take_start"];end=start+record["take_frames"]
    if any(s!="X" and not start<=f<end for f,s in enumerate(final_shapes)):
        fail("reviewed speech mouths must rest outside the explicitly placed take")
    if review_stats["after_silence_nonrest_frames"]:
        fail("review still has nonrest mouths on verified zero PCM; explicitly correct those frames to X")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".speech-review-") as temp:
        stage=Path(temp)/"reviewed";stage.mkdir(mode=0o700)
        for name,data in blobs.items():
            p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        (stage/PLAN).write_bytes(plan_raw);(stage/"artist-review.json").write_bytes(review_raw)
        baked=stage/"scene"/REVIEWED_SCENE
        actual=bake_file(stage/"scene"/CUE_SCENE,record["layer"],baked,review=review)
        actual["output"]=REVIEWED_SCENE
        if actual["artist_review"]["final_sha256"]!=baseline_hash(final_shapes):fail("reviewed frame selection differs")
        # The only changed drawable is the selected mouth schedule.
        baseline=read_json(stage/"scene"/BASELINE_SCENE);result=read_json(baked)
        def without_mouth(doc):
            d=copy.deepcopy(doc)
            row=next(r for r in d["layers"] if r["id"]==record["layer"])
            row.pop("cels",None);return d
        if without_mouth(baseline)!=without_mouth(result):fail("unrelated scene content changed")
        project_doc=_json(blobs["project.json"])
        (stage/"baseline-project.json").write_bytes(blobs["project.json"])
        project_doc["shots"][0]["scene"]="scene/"+REVIEWED_SCENE
        _write(stage/"project.json",project_doc)
        project=Project(stage/"project.json")
        fps,frames=project.fps,project.frames
        audio_review(stage/"project.json",stage/"reviewed-review",start=0,end=frames,mouth_layers=[("speech",record["layer"])])
        pcm=_check_pcm_mix(stage/"reviewed-review"/"audio.wav",blobs["take.wav"],start,record["take_frames"],fps,frames)
        if (stage/"reviewed-review"/"audio.wav").read_bytes()!=blobs["baseline-review/audio.wav"]:
            fail("reviewed visual correction changed PCM")
        # Confirm source and review package didn't change while applying.
        _,again,_,_= _read_plan(root)
        if again!=plan_raw or _file(review_path,MAX_RECORD_BYTES)!=review_raw:
            fail("prepared plan or selected artist review changed during apply")
        _write(stage/"reviewed-report.json",{"review":actual,"final_shapes":final_shapes,
            "reviewed_shape_frames":dict(sorted(Counter(final_shapes).items())),"pcm":pcm,
            "prepared_record_sha256":record["record_sha256"],"artist_review_sha256":sha(review_raw),
            "unrelated_scene_content_unchanged":True,
            "note":"Explicit artist-reviewed frame choices only; not a human phonetic accuracy or lip-sync naturalness claim."})
        _rename_noreplace(stage,target)
    return {"output":str(target),"status":"reviewed_speech_ready","frames":frames,
        "final_shape_sha256":baseline_hash(final_shapes),"changed_frames":review_stats["changed_frames"],"exact_pcm":True}


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("prepare");a.add_argument("scene");a.add_argument("take");a.add_argument("--layer",required=True)
    a.add_argument("--out",required=True);a.add_argument("--rhubarb",required=True);a.add_argument("--start",type=int,default=0)
    a.add_argument("--bank");a.add_argument("--dialog");a.add_argument("--recognizer",choices=("pocketSphinx","phonetic"),default="pocketSphinx")
    b=sub.add_parser("apply");b.add_argument("prepared");b.add_argument("review");b.add_argument("--out",required=True)
    args=p.parse_args()
    try:
        result=(prepare(args.scene,args.layer,args.take,args.out,rhubarb=args.rhubarb,start=args.start,
            bank_path=args.bank,dialog=args.dialog,recognizer=args.recognizer) if args.command=="prepare"
            else apply(args.prepared,args.review,args.out))
        print(json.dumps(result,indent=2))
    except (ValueError,OSError,RuntimeError,KeyError,TypeError) as error:p.exit(1,f"speech_take: {error}\n")


if __name__=="__main__":main()
