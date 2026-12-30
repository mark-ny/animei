"""Bounded local project PCM, waveform, clip and authored-mouth review."""
from __future__ import annotations

import argparse
from array import array
from bisect import bisect_right
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

from PIL import Image,ImageDraw,ImageFont

from .audio_mixer import RATE, sample_at, write_mix
from .core import MouthCues, fail, integer, local_file, read_json
from .project_bundle import _target, _rename_noreplace
from .project_history import _direct_json, _fingerprint, _digest
from .studio import _guard, _unchanged
from .timeline import Project, _local_path, _stamp, read_manifest

MAX_FRAMES=300
MAX_SECONDS=15
MAX_TRACKS=8
MAX_PHRASES=500
MAX_ANNOTATION=256*1024
MAX_REPORT=16*1024*1024


def _master_window(project, target, start, end):
    # Same absolute 48k timeline normalization and sample boundaries used by
    # PreviewRange; stop at the absolute end instead of starting fades/clock
    # again. This is pre-AAC signed PCM, not decoded lossy AAC content.
    audio=project.audio
    filters=(f"aresample={RATE},asetpts=N/SR/TB,apad=whole_len={end},"
             f"atrim=start_sample={start}:end_sample={end},asetpts=N/SR/TB")
    command=["ffmpeg","-nostdin","-v","error","-xerror","-protocol_whitelist","file",
             "-f","wav","-i",str(audio),"-map","0:a:0","-vn","-sn","-dn",
             "-af",filters,"-c:a","pcm_s16le","-f","wav",str(target)]
    try:
        subprocess.run(command,check=True,timeout=60,stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError("local master PCM normalization failed or timed out") from exc


def _frame_stats(path, start, end, fps):
    start_sample,end_sample=sample_at(start,fps),sample_at(end,fps)
    with wave.open(str(path),"rb") as stream:
        channels=stream.getnchannels()
        if (channels not in (1,2) or stream.getsampwidth()!=2 or
                stream.getframerate()!=RATE or stream.getcomptype()!="NONE" or
                stream.getnframes()!=end_sample-start_sample):
            fail("audio review PCM does not match the selected project sample interval")
        rows=[]
        for frame in range(start,end):
            a,b=sample_at(frame,fps),sample_at(frame+1,fps)
            count=b-a
            data=stream.readframes(count)
            if len(data)!=count*channels*2:
                fail("audio review PCM is truncated")
            values=array("h")
            values.frombytes(data)
            if sys.byteorder=="big":values.byteswap()
            stats=[]
            for channel in range(channels):
                v=values[channel::channels]
                stats.append({"min":min(v),"max":max(v),
                              "rms_floor":math.isqrt(sum(n*n for n in v)//count),
                              "nonzero_samples":sum(n!=0 for n in v)})
            rows.append({"frame":frame,"start_sample":a,"end_sample":b,
                         "channels":stats,"all_zero_pcm":not any(c["nonzero_samples"] for c in stats)})
    return channels,rows


def _phrases(project, name, revision):
    if name is None:return [],None,None
    path=_local_path(project.root,name,suffix=".json",limit=MAX_ANNOTATION,
                     label="audio review phrase annotations")
    if path!=project.root/name:
        fail("phrase annotations must use a canonical project-relative path")
    stamp=_stamp(path)
    data=read_manifest(path)
    if not isinstance(data,dict):fail("phrase annotations must be an object")
    if set(data)=={"sample_rate","samples","audio_sha256","phrases"}:
        # Reuse existing artist dialogue grids when the actual project master
        # is the same 48k source at timeline zero. A mixed or resampled source
        # has a different clock; use the explicit project-revision schema.
        from .dialogue import dialogue_grid, verify_dialogue_audio
        if project.audio_clips or data["sample_rate"]!=RATE:
            fail("dialogue grid requires an unchanged 48 kHz project master")
        dialogue_grid(data,project.fps,project.frames)
        verify_dialogue_audio(project.audio,data)
        binding="master_audio_sha256"
    elif (set(data)=={"version","project_revision","phrases"} and
          integer(data["version"],"phrase annotation version",1,1)==1 and
          data["project_revision"]==revision):
        binding="project_revision"
    else:
        fail("phrase annotations must match this project revision")
    rows=data["phrases"]
    if not isinstance(rows,list) or len(rows)>MAX_PHRASES:
        fail("phrase annotations must contain at most 500 artist-authored intervals")
    result=[];seen=set();previous=0;limit=sample_at(project.frames,project.fps)
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"id","start_sample","end_sample"}:
            fail("phrase requires id, start_sample and end_sample")
        ident=row["id"]
        if not isinstance(ident,str) or not ident or len(ident)>128 or ident in seen:
            fail("phrase ids must be nonempty unique text (at most 128 characters)")
        a=integer(row["start_sample"],"phrase start",0,limit-1)
        b=integer(row["end_sample"],"phrase end",a+1,limit)
        if a<previous:fail("phrase intervals must be ordered and nonoverlapping")
        previous=b;seen.add(ident);result.append(dict(row))
    with path.open("rb") as stream:
        payload=stream.read(MAX_ANNOTATION+1)
    if len(payload)!=stamp[2] or len(payload)>MAX_ANNOTATION or _stamp(path)!=stamp:
        fail("phrase annotations changed during read")
    digest=hashlib.sha256(payload).hexdigest()
    return result,{"file":name,"sha256":digest,"bytes":stamp[2],"binding":binding},(path,stamp)


def _tracks(project, start, end, selected):
    shot_map={shot.id:shot for shot in project.shots
              if shot.timeline_start<end and shot.timeline_end>start}
    requested={}
    if selected is not None:
        if not isinstance(selected,(tuple,list)) or not 1<=len(selected)<=MAX_TRACKS:
            fail("select 1-8 mouth layers by shot and layer id")
        for shot_id,layer_id in selected:
            if shot_id not in shot_map or not isinstance(layer_id,str) or not 1<=len(layer_id)<=128:
                fail("mouth layer must name a shot in this review range and a valid layer id")
            if layer_id in requested.setdefault(shot_id,set()):
                fail("duplicate mouth layer selection")
            requested[shot_id].add(layer_id)
    tracks={}
    for shot_id,shot in shot_map.items():
        if selected is not None and shot_id not in requested:continue
        data=read_json(shot.scene_path)
        if selected is None:
            layers=[row for row in data["layers"] if "mouths" in row]
        else:
            layers=[row for row in data["layers"] if row["id"] in requested[shot_id]]
            if len(layers)!=len(requested[shot_id]):fail("unknown selected mouth layer")
        for row in layers:
            name=row["id"]
            if not 1<=len(name)<=128:fail("mouth layer id exceeds review limit")
            item={"shot":shot_id,"layer":name,"id":shot_id+":"+name}
            if "mouths" in row:
                item.update(kind="authored_mouth_cues",
                            cues=MouthCues(read_json(local_file(shot.scene_path.parent,row["cues"]))),
                            offset=float(row.get("cue_offset",0)),assets=row["mouths"])
            elif "cels" in row:
                # Exact held artwork schedule; do not infer a viseme from
                # the file name or create missing mouth shape labels.
                cels=sorted((float(cel["t"]),cel["asset"]) for cel in row["cels"])
                item.update(kind="held_cel",times=[t for t,_ in cels],assets=[asset for _,asset in cels])
            else:
                fail("explicit mouth selection must use an authored mouth cue or held-cel layer")
            tracks.setdefault(shot_id,[]).append(item)
            if sum(len(t) for t in tracks.values())>MAX_TRACKS:
                fail("review has more than 8 mouth tracks; select the required ones")
    return tracks


def _mouth_at(track, local_frame, fps):
    t=local_frame/fps
    result={"track":track["id"],"kind":track["kind"]}
    if track["kind"]=="authored_mouth_cues":
        cue_time=t-track["offset"]
        shape=track["cues"].at(cue_time)
        result.update(shape=shape,asset=track["assets"][shape],cue_time=cue_time)
    else:
        n=bisect_right(track["times"],t)-1
        result.update(asset=track["assets"][n],cel_start=track["times"][n])
    return result


def _timeline_rows(project, rows, tracks):
    for row in rows:
        sources=[]
        for shot,local,weight in project.frame_sources(row["frame"]):
            sources.append({"shot":shot.id,"scene":shot.scene,"source_frame":local,
                            "weight":[weight.numerator,weight.denominator],
                            "mouths":[_mouth_at(track,local,project.fps)
                                      for track in tracks.get(shot.id,[])]})
        row["sources"]=sources
    return rows


def _label(draw, xy, value, width, font, color):
    # Keep the picture readable and bounded; JSON retains exact Unicode IDs.
    text=str(value).encode("ascii","replace").decode("ascii")
    while text and draw.textlength(text,font=font)>width:
        text=text[:-1]
    if text:draw.text(xy,text,fill=color,font=font)


def _waveform(report, path):
    rows=report["frames"]
    width=1280;left=130;right=1256;plot=right-left
    first=report["start_sample"];stop=report["end_sample"]
    span=stop-first
    x=lambda sample: left+round((sample-first)*plot/span)
    clips=report["clips"]
    phrases=report["phrases"]
    tracks=report["mouth_tracks"]
    channels=report["channels"]
    h=96+25*len(clips)+(26 if phrases else 0)+100*channels+27*len(tracks)+30
    image=Image.new("RGB",(width,h),"#101926")
    draw=ImageDraw.Draw(image)
    font=ImageFont.load_default(size=13)
    title=ImageFont.load_default(size=18)
    draw.text((20,10),"PROJECT AUDIO REVIEW / pre-AAC PCM",fill="#ecf4ff",font=title)
    draw.text((20,37),f"{report['start_frame']}-{report['end_frame']-1}  |  {report['fps']} fps  |  48 kHz  |  samples [{first}, {stop})",
              fill="#a9b9cb",font=font)
    draw.text((915,37),"Mint: min/max  |  Amber: RMS",fill="#a9b9cb",font=font)
    y=64
    draw.text((20,y+5),"SHOTS",fill="#a9b9cb",font=font)
    for n,shot in enumerate(report["shots"]):
        a=max(first,shot["start_sample"]);b=min(stop,shot["end_sample"])
        if a>=b:continue
        draw.rectangle((x(a),y,max(x(a),x(b)-1),y+21),fill=("#294a65","#395c78")[n%2])
        _label(draw,(x(a)+3,y+3),shot["id"],max(0,x(b)-x(a)-6),font,"#e1edf8")
    y+=28
    for clip in clips:
        draw.text((20,y+4),"CLIP",fill="#a9b9cb",font=font)
        a=max(first,clip["timeline_start_sample"]);b=min(stop,clip["timeline_end_sample"])
        if a<b:
            draw.rectangle((x(a),y,max(x(a),x(b)-1),y+19),fill="#406d67")
            _label(draw,(x(a)+3,y+2),clip["id"],max(0,x(b)-x(a)-6),font,"#e6fff9")
        y+=25
    if phrases:
        draw.text((20,y+5),"PHRASES",fill="#a9b9cb",font=font)
        for phrase in phrases:
            a=max(first,phrase["start_sample"]);b=min(stop,phrase["end_sample"])
            if a<b:
                draw.rectangle((x(a),y,max(x(a),x(b)-1),y+21),fill="#765831")
                _label(draw,(x(a)+3,y+3),phrase["id"],max(0,x(b)-x(a)-6),font,"#fff4db")
        y+=26
    graph_top=y
    for channel in range(channels):
        label="MONO" if channels==1 else ("LEFT" if channel==0 else "RIGHT")
        draw.text((20,y+37),label,fill="#a9b9cb",font=font)
        center=y+48;half=40
        draw.rectangle((left,y,right,y+95),fill="#172637")
        draw.line((left,center,right,center),fill="#647e94")
        for row in rows:
            level=row["channels"][channel]
            xpos=(x(row["start_sample"])+x(row["end_sample"]))//2
            ypos=lambda v:center-round(v*half/32768)
            draw.line((xpos,ypos(level["min"]),xpos,ypos(level["max"])),fill="#80e0cb",width=2)
            rms=level["rms_floor"]
            draw.line((xpos,ypos(-rms),xpos,ypos(rms)),fill="#e6be71")
        y+=100
    graph_end=y
    palette={"A":"#c2a25e","B":"#dd9070","C":"#dbb583","D":"#79b8cf",
             "E":"#8dd1a6","F":"#a797d5","G":"#d08cb7","H":"#e1ad88","X":"#50657a"}
    for track in tracks:
        _label(draw,(20,y),track["shot"],105,font,"#d1e1ee")
        _label(draw,(20,y+12),track["layer"],105,font,"#a9b9cb")
        segments=[]
        for row in rows:
            item=next((m for s in row["sources"] for m in s["mouths"] if m["track"]==track["id"]),None)
            if not item:continue
            value=item.get("shape")
            key=(item["kind"],value if value is not None else item["asset"])
            a,b=row["start_sample"],row["end_sample"]
            if segments and segments[-1][0]==key and segments[-1][2]==a:
                segments[-1]=(key,segments[-1][1],b)
            else:segments.append((key,a,b))
        for key,a,b in segments:
            a,b=x(a),x(b)
            kind,value=key
            if kind=="held_cel":
                digest=hashlib.sha256(value.encode()).digest()
                color=tuple(80+d%115 for d in digest[:3])
                label=Path(value).stem  # exact artist filename, not an inferred viseme
            else:color=palette[value];label=value
            draw.rectangle((a,y,max(a,b-1),y+22),fill=color)
            if b-a>=16:_label(draw,(a+2,y+3),label,b-a-3,font,"#f8fafc")
        y+=27
    # A visible hard-cut marker is separate from the amber dissolve
    # frame lines. Audio remains the authored master/mix uninterrupted.
    for shot in report["shots"]:
        sample=shot["start_sample"]
        if first<sample<stop and not shot["dissolve"]:
            pos=x(sample)
            for marker_y in range(graph_top,y,6):
                draw.line((pos,marker_y,pos,min(marker_y+3,y)),fill="#b6c8de")
    for row in rows:
        frame=row["frame"]
        xpos=x(row["start_sample"])
        if len(row["sources"])>1:
            draw.line((xpos,graph_top,xpos,graph_end),fill="#e6be71")
        if frame==report["start_frame"] or frame%report["fps"]==0:
            draw.line((xpos,y,xpos,y+7),fill="#869daf")
            draw.text((xpos,y+9),str(frame),fill="#c2d3e2",font=font)
    draw.text((right-47,y+9),str(report["end_frame"]),fill="#c2d3e2",font=font)
    image.save(path,"PNG")


def export(project_path, target, *, start, end, mouth_layers=None, phrases=None):
    target=_target(target,folder=True)
    path=_direct_json(project_path)
    stamp=_stamp(path);project=Project(path)
    start=integer(start,"review start",0,project.frames-1)
    end=integer(end,"review end",start+1,project.frames)
    if end-start>min(MAX_FRAMES,MAX_SECONDS*project.fps):
        fail("audio review range exceeds 300 frames or 15 seconds")
    if project.audio is None:fail("project has no registered master or clip audio")
    deps=_fingerprint(project)
    revision=_digest({"manifest":project.manifest(),"dependencies":deps})
    _guard(project,stamp)
    first,stop=sample_at(start,project.fps),sample_at(end,project.fps)
    annotations,annotation_identity,annotation_stamp=_phrases(project,phrases,revision)
    annotations=[row for row in annotations if row["start_sample"]<stop and row["end_sample"]>first]
    tracks=_tracks(project,start,end,mouth_layers)
    clips=project.audio_clips
    context=[c.summary() for c in clips if c.timeline_start_sample<stop and c.timeline_end_sample>first] if clips else [
        {"id":"master","file":project.manifest()["audio"],"timeline_start_sample":0,
         "timeline_end_sample":sample_at(project.frames,project.fps),"note":"master padded/trimmed to project clock"}]
    audio_paths=project.audio_dependency_stamps()
    sources={p.relative_to(project.root).as_posix():deps[p.relative_to(project.root).as_posix()]
             for p in audio_paths}
    shots=[{"id":s.id,"scene":s.scene,"start_sample":sample_at(s.timeline_start,project.fps),
            "end_sample":sample_at(s.timeline_end,project.fps),"dissolve":s.dissolve}
           for s in project.shots if s.timeline_start<end and s.timeline_end>start]
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".audio-review-") as temp:
        stage=Path(temp)/"review";stage.mkdir(mode=0o700)
        wav=stage/"audio.wav"
        if clips:write_mix(project,wav,start_sample=first,end_sample=stop)
        else:_master_window(project,wav,first,stop)
        _guard(project,stamp)
        channels,rows=_frame_stats(wav,start,end,project.fps)
        rows=_timeline_rows(project,rows,tracks)
        report={"format":"animei-audio-review-1","revision":revision,
                "audio_mode":"clips" if clips else "master","audio_sources":sources,
                "fps":project.fps,"sample_rate":RATE,"channels":channels,
                "start_frame":start,"end_frame":end,"start_sample":first,"end_sample":stop,
                "pcm_samples":stop-first,"preview_relative_samples":sample_at(end-start,project.fps),
                "preview_tail_adjustment_samples":sample_at(end-start,project.fps)-(stop-first),
                "sample_clock":"Absolute nearest-sample project frame boundaries. Existing encoded preview may pad (+1) or trim (-1) its final sample for the relative frame-duration clock; this PCM review never silently restarts or adjusts the interval.",
                "clips":context,"shots":shots,"phrases":annotations,
                "phrase_annotations":annotation_identity,
                "mouth_tracks":[{k:t[k] for k in ("id","shot","layer","kind")}
                                for group in tracks.values() for t in group],
                "frames":rows,"audio_sha256":hashlib.sha256(wav.read_bytes()).hexdigest(),
                "note":"Pre-AAC signed 16-bit review PCM; authored mouth/cel/phrase intervals only. Zero PCM is not speech detection or phonetic accuracy."}
        _waveform(report,stage/"waveform.png")
        raw=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False).encode()
        if len(raw)>MAX_REPORT:fail("audio review report exceeds 16 MiB")
        (stage/"review.json").write_bytes(raw+b"\n")
        _guard(project,stamp);_unchanged(path,revision)
        if annotation_stamp is not None:
            annotation_path,before=annotation_stamp
            if annotation_path.resolve(strict=True)!=annotation_path or _stamp(annotation_path)!=before:
                fail("phrase annotations changed during review")
        _rename_noreplace(stage,target)
    return {"output":str(target),"revision":revision,"frames":end-start,
            "pcm_samples":stop-first,"preview_relative_samples":report["preview_relative_samples"],
            "preview_tail_adjustment_samples":report["preview_tail_adjustment_samples"],
            "channels":channels,"audio_sha256":report["audio_sha256"],
            "mouth_tracks":len(report["mouth_tracks"]),"phrase_intervals":len(annotations),
            "status":"technical_audio_review_ready","note":"Human timing/phonetic/creative review still required"}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--start",required=True,type=int);p.add_argument("--end",required=True,type=int)
    p.add_argument("--out",required=True)
    p.add_argument("--mouth-layer",action="append",nargs=2,metavar=("SHOT","LAYER"))
    p.add_argument("--phrases",help="project-relative project-revision annotations or matching 48k master dialogue grid")
    a=p.parse_args(argv)
    try:
        result=export(a.project,a.out,start=a.start,end=a.end,mouth_layers=a.mouth_layer,phrases=a.phrases)
        print(json.dumps(result,indent=2))
        return 0
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,IndexError,AttributeError,wave.Error) as exc:
        print(f"animei audio review: {exc}",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
