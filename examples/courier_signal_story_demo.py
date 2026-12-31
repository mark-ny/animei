"""Editable four-shot original courier sequence with source-clock dialogue and matched insert."""
import argparse
import array
import json
import math
from pathlib import Path
import shutil
import wave

from anime_engine.audio_mixer import write_mix
from anime_engine.core import Scene, local_file
from anime_engine.rig import point
from anime_engine.shot_match import compare
from anime_engine.timeline import Project
from examples.courier_continuous_turn_demo import BASELINE_WAV_SHA, BASELINE_CUE_SHA
from examples.courier_signal_dialogue_demo import digest, FPS

RETRIEVAL_SHA="15d460d1a05a009f6f6137e5197c963396912cb9deb9e7c58e9bca74497ed948"
DIALOGUE_SHA="9a01a39838946b6a8b84a1ae2ae9e3a625b93adaddb910bc109d98b2e56f4ac3"
RETRIEVAL=(8,104)
DIALOGUE=(0,94)
INSERT_FRAMES=24
WALL_FRAMES=24
MARKERS=(("center","capsule-control",(585.,1426.)),
         ("grip","right-hand",(625.,1350.)),
         ("panel","capsule-control",(614.857142857,1441.714285714)),
         ("wrist","right-hand",(700.,1430.)))


def registered(p):return (3*p[0]-1215,3*p[1]-3358)


def timeline_rows():
    r0,r1=RETRIEVAL; d0,d1=DIALOGUE
    shots=[{"id":"retrieve","scene":"retrieve/courier-scene.json","start":r0,"end":r1},
           {"id":"recognize","scene":"dialogue/turn-scene.json","start":d0,"end":d1},
           {"id":"capsule-insert","scene":"insert/signal-insert-scene.json","start":0,"end":INSERT_FRAMES},
           {"id":"route-revealed","scene":"wall/signal-wall-scene.json","start":0,"end":WALL_FRAMES}]
    clips=[{"id":"original-dialogue","file":"dialogue/dialogue.wav","start":d0,"end":d1,
            "timeline_start":r1-r0,"gain":1.,"fade_in":0,"fade_out":0}]
    return shots,clips


def copy_source(source,target_dir):
    """Copy only validated scene dependencies, preserving exact artwork paths."""
    source=Path(source).resolve();target_dir.mkdir(parents=True,exist_ok=False)
    Scene(source)
    data=json.loads(source.read_text());assets=set()
    if "audio" in data:raise ValueError("copy only silent project source scenes; align WAV explicitly")
    for l in data["layers"]:
        if "asset" in l:assets.add(l["asset"])
        if "cels" in l:assets.update(row["asset"] for row in l["cels"])
        if "mouths" in l:
            assets.update(l["mouths"].values());assets.add(l["cues"])
    for name in sorted(assets):
        p=target_dir/name;p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),p)
    target=target_dir/source.name;shutil.copy2(source,target)
    return target,data


def authored_glow(layer,keys):
    layer["transform"]={**layer.get("transform",{}),"opacity":keys[0][1]}
    layer["keyframes"]=[{"t":f/FPS,"opacity":v,"ease":"smooth"} for f,v in keys]


def verify_mix(project,source,output):
    """Prove exactly offset mono samples duplicated to stereo; gaps true PCM zero."""
    write_mix(project,output)
    clip,=project.audio_clips
    with wave.open(str(source),"rb") as src:
        src.setpos(clip.source_start_sample)
        expected=array.array("h",src.readframes(clip.source_end_sample-clip.source_start_sample))
    with wave.open(str(output),"rb") as wav:
        if (wav.getnchannels(),wav.getframerate(),wav.getsampwidth())!=(2,48000,2):
            raise ValueError("unexpected mixed PCM contract")
        pcm=array.array("h",wav.readframes(wav.getnframes()))
    a,b=2*clip.timeline_start_sample,2*clip.timeline_end_sample
    wanted=array.array("h",(v for sample in expected for v in (sample,sample)))
    if pcm[a:b]!=wanted or any(pcm[:a]) or any(pcm[b:]):
        raise ValueError("audio clip changed source samples or leaked into silent gaps")
    return {"total_samples_per_channel":len(pcm)//2,"timeline_start_sample":a//2,
            "timeline_end_sample":b//2,"matched_source_samples":len(expected),
            "silent_leading_samples":a//2,"silent_trailing_samples":(len(pcm)-b)//2,"exact_pcm":True}


def make(retrieval,dialogue,art,out):
    retrieval=Path(retrieval).resolve();dialogue=Path(dialogue).resolve()
    art=Path(art).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    if digest(retrieval)!=RETRIEVAL_SHA or digest(dialogue)!=DIALOGUE_SHA:
        raise ValueError("expected exact verified retrieval/dialogue source scene revisions")
    if digest(dialogue.parent/"dialogue.wav")!=BASELINE_WAV_SHA or digest(dialogue.parent/"dialogue-cues.json")!=BASELINE_CUE_SHA:
        raise ValueError("dialogue WAV/cues changed; preserve original source clock")
    path_r,_=copy_source(retrieval,out/"retrieve")
    path_d,_=copy_source(dialogue,out/"dialogue")
    for name in ("dialogue.wav","dialogue-cues.json","dialogue-grid.json","audio-diagnostic.json"):
        shutil.copy2(local_file(dialogue.parent,name),out/"dialogue"/name)
    ds=Scene(path_d)
    path_i,insert=copy_source(art/"signal-insert-scene.json",out/"insert")
    layers={l["id"]:l for l in insert["layers"]}
    wrist=registered((700.,1430.))
    if tuple(layers["right-hand"]["pivot"])!=wrist or layers["right-hand"].get("parent") is not None:
        raise ValueError("insert right-hand control registration changed")
    if tuple(layers["capsule-control"]["pivot"])!=registered((585.,1426.)) or layers["capsule-control"].get("parent")!="right-hand":
        raise ValueError("insert capsule control registration changed")
    # The entire closeup follows the exact next 24 samples of the original
    # rigid hand trajectory, in the independently drawn registered coordinates.
    insert["canvas"].update(fps=FPS,duration=INSERT_FRAMES/FPS)
    keys=[]
    for f in range(INSERT_FRAMES+1):
        w,_=ds.world_matrices((DIALOGUE[1]+f)/FPS);m=w["right-hand"]
        x,y=registered(point(m,700,1430))
        angle=math.degrees(math.atan2(m[1],m[0]))
        keys.append({"t":f/FPS,"x":x,"y":y,"rotation":angle,"ease":"linear"})
    layers["right-hand"]["transform"]={k:keys[0][k] for k in ("x","y","rotation")}
    layers["right-hand"]["keyframes"]=keys
    start_glow=ds.ids["capsule-glow"]["track"].evaluate(DIALOGUE[1]/FPS)["opacity"]
    authored_glow(layers["capsule-glow"],[(0,start_glow),(5,.55),(12,1),(19,.98),(24,.92)])
    authored_glow(layers["insert-light"],[(0,.15),(5,.2),(12,.8),(19,.85),(24,.78)])
    path_i.write_text(json.dumps(insert,indent=2))
    path_w,wall=copy_source(art/"signal-wall-scene.json",out/"wall")
    wall["canvas"].update(fps=FPS,duration=WALL_FRAMES/FPS)
    wl={l["id"]:l for l in wall["layers"]}
    authored_glow(wl["wall-signal"],[(0,.1),(5,.25),(10,1),(18,1),(24,.9)])
    authored_glow(wl["wall-rays"],[(0,0),(6,.1),(13,.8),(24,.7)])
    authored_glow(wl["wall-reflected-light"],[(0,0),(6,.25),(12,.85),(24,.8)])
    authored_glow(wl["route-beacon"],[(0,0),(10,0),(17,.9),(24,1)])
    wall["camera"]={"transform":{"scale":1},"keyframes":[{"t":0,"scale":1},
                       {"t":WALL_FRAMES/FPS,"scale":1.04,"ease":"smooth"}]}
    path_w.write_text(json.dumps(wall,indent=2))
    shots,clips=timeline_rows()
    pp=out/"project.json";pp.write_text(json.dumps({"version":1,
        "canvas":{"width":1080,"height":1920,"fps":FPS},"shots":shots,"audio_clips":clips},indent=2))
    proj=Project(pp);ins=Scene(path_i)
    # Similarity registration of the actual visible rigid landmarks, using
    # evaluated scene/camera transforms, not merely declared source coordinates.
    match={"version":1,"outgoing":{"scene":"dialogue/turn-scene.json","frame":DIALOGUE[1]-1},
        "incoming":{"scene":"insert/signal-insert-scene.json","frame":0},
        "anchors":[{"id":name,"outgoing":{"layer":layer,"point":list(p)},
            "incoming":{"layer":layer,"point":list(registered(p))}} for name,layer,p in MARKERS],
        "max_error_px":.01}
    mp=out/"match-insert.json";mp.write_text(json.dumps(match,indent=2))
    match_report,_=compare(mp)
    (out/"match-insert-report.json").write_text(json.dumps(match_report,indent=2))
    gaps=[];mapped=[];velocities=[]
    for f in range(INSERT_FRAMES+1):
        w,_=ins.world_matrices(f/FPS);d,_=ds.world_matrices((DIALOGUE[1]+f)/FPS)
        gaps.append(math.dist(point(w["right-hand"],*registered((625.,1350.))),point(w["capsule-control"],*registered((625.,1350.)))))
        for _,layer,p in MARKERS:
            q=point(w[layer],*registered(p));wanted=registered(point(d[layer],*p))
            mapped.append(math.dist(q,wanted))
            if f==0:
                prev,_=ds.world_matrices((DIALOGUE[1]-1)/FPS)
                following,_=ins.world_matrices(1/FPS)
                next_d,_=ds.world_matrices((DIALOGUE[1]+1)/FPS)
                observed=tuple(a-b for a,b in zip(point(following[layer],*registered(p)),q))
                desired=tuple(a-b for a,b in zip(registered(point(next_d[layer],*p)),wanted))
                velocities.append({"layer":layer,"marker":list(p),"incoming_velocity_error_px_per_frame":math.dist(observed,desired),
                    "cross_cut_step_px":math.dist(q,registered(point(prev[layer],*p)))})
    mix=verify_mix(proj,out/"dialogue"/"dialogue.wav",out/"mixed-timeline.wav")
    grid=json.loads((out/"dialogue"/"dialogue-grid.json").read_text())
    clip,=proj.audio_clips
    phrases=[{"id":p["id"],"timeline_start_sample":clip.timeline_start_sample+p["start_sample"],
       "timeline_end_sample":clip.timeline_start_sample+p["end_sample"]} for p in grid["phrases"]]
    # All of the original dialogue's active samples are preserved and the
    # source drawing clock is unchanged because the prior scene bytes match.
    if any(p["timeline_end_sample"]>clip.timeline_end_sample for p in phrases):
        raise ValueError("dialogue trim removed active phrase samples")
    result={"frames":proj.frames,"fps":FPS,"shots":[s.summary() for s in proj.shots],
       "source_retrieval_sha256":RETRIEVAL_SHA,"source_dialogue_sha256":DIALOGUE_SHA,
       "audio_wav_sha256":BASELINE_WAV_SHA,"cue_sha256":BASELINE_CUE_SHA,
       "audio_mix":mix,"phrase_samples":phrases,
       "insert_match_screen_residual_px":match_report["max_error_px"],
       "insert_landmark_checks":len(mapped),"maximum_registered_landmark_error_px":max(mapped),
       "insert_grip_checks":len(gaps),"maximum_grip_gap_px":max(gaps),"match_velocity":velocities}
    (out/"story-report.json").write_text(json.dumps(result,indent=2))
    return pp


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("retrieval");p.add_argument("dialogue");p.add_argument("art");p.add_argument("out")
    a=p.parse_args();print(make(a.retrieval,a.dialogue,a.art,a.out))
