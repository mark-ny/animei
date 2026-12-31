"""Portable editor cue-sheet package for an independently verified lossless master."""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

from .audio_mixer import RATE, sample_at
from .core import fail, integer
from . import lossless_master as master
from .project_bundle import _open_contained, _fdstamp, _transfer, _target, _rename_noreplace
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .shot_replace import _project_snapshot, _read, _transfer_files

FORMAT = 'animei-editor-handoff-1'
REPORT = 'cue-sheet.json'
FRAMES = 'frame-map.csv'
MARKERS = 'markers.csv'
MASTER = 'master'


def _root(path, expected):
    root = Path(path).absolute()
    if root.is_symlink() or root.resolve(strict=True) != root or not root.is_dir():
        fail('choose a canonical local handoff/master directory')
    if {p.name for p in root.iterdir()} != set(expected):
        fail('unexpected editor handoff/master directory members')
    return root


def _member(root, name, maximum, target=None):
    with _open_contained(root, name) as stream:
        stamp = _fdstamp(stream)
        if not 0 < stamp[2] <= maximum:
            fail('handoff member exceeds byte cap or is empty')
        if target is None:
            digest = _transfer(stream, None, stamp[2])
        else:
            with target.open('xb') as out:
                digest = _transfer(stream, out, stamp[2])
        if _fdstamp(stream) != stamp:
            fail('handoff member changed during read')
    return {'bytes': stamp[2], 'sha256': digest}


def _master_copy(source, target):
    _root(source, (master.MOVIE, master.REPORT))
    target.mkdir(mode=0o700)
    return {
        name: _member(source, name, maximum, target / name)
        for name, maximum in ((master.MOVIE, master.MAX_MOVIE_BYTES),
                              (master.REPORT, MAX_RECORD_BYTES))
    }


def _master_check(root, files):
    _root(root, (master.MOVIE, master.REPORT))
    for name, maximum in ((master.MOVIE, master.MAX_MOVIE_BYTES),
                          (master.REPORT, MAX_RECORD_BYTES)):
        if _member(root, name, maximum) != files[name]:
            fail('selected master changed during handoff')


def _rational(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def _csv(header, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    data = stream.getvalue().encode('utf-8')
    if len(data) > MAX_RECORD_BYTES:
        fail('cue-sheet CSV exceeds byte cap')
    return data


def _interval(a, b, start, end):
    left, right = max(a, start), min(b, end)
    return [left, right] if left < right else None


def _audio_map(project, report, start, end):
    audio = report['audio']
    if audio is None:
        return None
    left, right = audio['source_window']
    material_end = min(right, left + audio['samples'])
    clips = []
    for clip in project.audio_clips:
        span = _interval(clip.timeline_start_sample, clip.timeline_end_sample, left, material_end)
        if span is None:
            continue
        a, b = span
        # Existing mixer reads exact source offset, trimming or zero-padding
        # its tail at independently rounded frame/sample boundaries.
        limit = clip.timeline_start_sample + clip.source_end_sample - clip.source_start_sample
        data_end = max(a, min(b, limit))
        offset = a - clip.timeline_start_sample
        data_span = ([clip.source_start_sample + offset,
                      clip.source_start_sample + data_end - clip.timeline_start_sample]
                     if data_end > a else None)
        clips.append({'id': clip.id, 'file': clip.file,
                      'source_frames': [clip.start, clip.end],
                      'timeline_frames': [clip.timeline_start, clip.timeline_start+clip.end-clip.start],
                      'source_samples': [clip.source_start_sample,clip.source_end_sample],
                      'timeline_samples': [clip.timeline_start_sample,clip.timeline_end_sample],
                      'selected_timeline_samples': span,
                      'selected_movie_samples': [a-left,b-left],
                      'selected_source_samples': data_span,
                      'selected_clip_tail_zero_samples': b-data_end,
                      'gain': clip.gain, 'fade_frames':[clip.fade_in,clip.fade_out],
                      'fade_samples':[clip.fade_in_samples,clip.fade_out_samples],
                      'fade_position_samples':[offset,b-clip.timeline_start_sample],
                      'source_channels': clip.channels})
    # Single master coordinates refer to normalized 48k timeline, not original
    # raw WAV sample positions: resampling/padding may have occurred.
    return {**audio,'material_timeline_samples':[left,material_end],
            'material_movie_samples':[0,material_end-left],
            'range_tail_zero_samples':max(0,audio['samples']-(right-left)),
            'range_tail_removed_samples':max(0,(right-left)-audio['samples']),
            'master_file':project.manifest().get('audio'),
            'clips': clips,
            'note':'Audio already mixed into MOV, no separate playable tracks. Clip sample spans describe scheduled source availability, not detected audible speech or nonzero gain.'}


def _metadata(project, report, files):
    start, end = report['range']; fps=project.fps
    frame_rows=[];frame_csv=[]; markers=[]; shot_rows=[]
    def marker(kind, ident, frame):
        if start <= frame <= end:
            rel=frame-start;pts=Fraction(rel,fps);absolute=Fraction(frame,fps)
            sample=sample_at(frame,fps)-sample_at(start,fps)
            markers.append({'kind':kind,'id':ident,'project_frame':frame,'movie_frame':rel,
                            'project_time':_rational(absolute),'movie_time':_rational(pts),
                            'absolute_sample_boundary_48k':sample_at(frame,fps),
                            'movie_sample_boundary_48k_unadjusted':sample,
                            'movie_frame_clock_sample_48k':sample_at(rel,fps)})
    marker('range_start','range',start);marker('range_end_exclusive','range',end)
    for i, shot in enumerate(project.shots):
        selected=_interval(shot.timeline_start,shot.timeline_end,start,end)
        if selected:
            a,b=selected
            shot_rows.append({'id':shot.id,'scene':shot.scene,
                              'source_frames':[shot.start,shot.end],
                              'timeline_frames':[shot.timeline_start,shot.timeline_end],
                              'selected_timeline_frames':selected,
                              'selected_source_frames':[shot.start+a-shot.timeline_start,shot.start+b-shot.timeline_start],
                              'selected_movie_frames':[a-start,b-start],
                              'incoming_dissolve_frames':shot.dissolve,
                              'dissolve_alpha':shot.dissolve_alpha})
        marker('shot_start',shot.id,shot.timeline_start)
        marker('shot_end_exclusive',shot.id,shot.timeline_end)
        if i:
            if shot.dissolve:
                marker('dissolve_start',shot.id,shot.timeline_start)
                marker('dissolve_end_exclusive',shot.id,shot.timeline_start+shot.dissolve)
            else:marker('hard_cut',shot.id,shot.timeline_start)
    for clip in project.audio_clips:
        marker('audio_clip_start',clip.id,clip.timeline_start)
        marker('audio_clip_end_exclusive',clip.id,clip.timeline_start+clip.end-clip.start)
    markers.sort(key=lambda m:(m['movie_frame'],m['kind'],m['id']))
    for frame, verified in zip(range(start,end),report['frames'],strict=True):
        rel=frame-start; time=Fraction(rel,fps); at=Fraction(frame,fps)
        contributors=project.frame_sources(frame)
        blend=contributors[-1][0].dissolve_alpha if len(contributors)==2 else None
        rows=[]
        for shot, source_frame, weight in contributors:
            rows.append({'shot_id':shot.id,'source_frame':source_frame,'weight':_rational(weight)})
            # CSV contains only validated alphanumeric IDs, fixed enums, integers
            # and hashes. Arbitrary source path/string fields stay JSON-only.
            frame_csv.append([rel,frame,time.numerator,time.denominator,at.numerator,at.denominator,
                              shot.id,source_frame,weight.numerator,weight.denominator,blend or 'none',verified['sha256']])
        frame_rows.append({'movie_frame':rel,'project_frame':frame,'movie_time':_rational(time),
                           'project_time':_rational(at),'contributors':rows,'dissolve_alpha':blend,
                           'pixel_sha256':verified['sha256']})
    frames=_csv(['movie_frame','project_frame','movie_time_numerator','movie_time_denominator',
                 'project_time_numerator','project_time_denominator','shot_id','source_frame',
                 'weight_numerator','weight_denominator','dissolve_alpha','pixel_sha256'],frame_csv)
    marker_csv=_csv(['kind','id','movie_frame','project_frame','movie_time_numerator','movie_time_denominator',
                    'project_time_numerator','project_time_denominator','absolute_sample_boundary_48k',
                    'movie_sample_boundary_48k_unadjusted','movie_frame_clock_sample_48k'],
                   [[m['kind'],m['id'],m['movie_frame'],m['project_frame'],*m['movie_time'],*m['project_time'],
                     m['absolute_sample_boundary_48k'],m['movie_sample_boundary_48k_unadjusted'],
                     m['movie_frame_clock_sample_48k']] for m in markers])
    sheets={FRAMES:frames,MARKERS:marker_csv}
    result={'format':FORMAT,'source':report['source'],'master_report_sha256':report['sha256'],
            'media':{'movie':f'{MASTER}/{master.MOVIE}','report':f'{MASTER}/{master.REPORT}',
                     'files':files,'pixel_format':report['pixel_format'],'alpha_mode':report['alpha_mode'],
                     'verified':report['verified']},
            'range':{'project_frames':[start,end],'movie_frames':[0,end-start],
                     'fps':[fps,1],'first_project_time':_rational(Fraction(start,fps)),
                     'duration':_rational(Fraction(end-start,fps)),'size':list(project.size)},
            'shots':shot_rows,'frames':frame_rows,'markers':markers,'audio':_audio_map(project,report,start,end),
            'sheets':{n:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sheets.items()},
            'semantics':'Half-open frame/sample ranges, times in seconds as exact [numerator, denominator]. MOV contains baked pixels/mixed PCM. Markers are derived timeline boundaries; no editor project, separate source media, SMPTE timecode track or drop-frame convention.'}
    result['sha256']=_digest(result)
    if len(_canonical(result))>MAX_RECORD_BYTES:fail('editor cue sheet exceeds byte cap')
    return result,sheets


def _review(source, master_root, work, cache_mib):
    src,_,files,project,_,_=_project_snapshot(source,work/'source')
    private=work/'checked';master_files=_master_copy(master_root,private)
    # Existing lossless verifier independently re-renders source and decodes
    # actual MOV RGB/RGBA, PCM and exact clocks. Never trust receipt alone.
    verdict=master.verify(project.path,private,cache_mib=cache_mib)
    report,info=_read(private,master.REPORT,MAX_RECORD_BYTES)
    if verdict['report_sha256']!=report['sha256'] or info!=master_files[master.REPORT]:
        fail('verified master receipt changed')
    result,sheets=_metadata(project,report,master_files)
    _transfer_files(src.parent,files,expected=files)
    _master_check(master_root,master_files)
    return result,sheets,private,(src,files)


def export(source, directory, target, *, cache_mib=0):
    integer(cache_mib,'cache MiB',0,128)
    root=_root(directory,(master.MOVIE,master.REPORT))
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.editor-handoff-') as tmp:
        work=Path(tmp)
        result,sheets,private,(src,files)=_review(source,root,work,cache_mib)
        stage=work/'handoff';stage.mkdir(mode=0o700)
        private.rename(stage/MASTER)
        for name,data in sheets.items():(stage/name).write_bytes(data)
        (stage/REPORT).write_bytes(_canonical(result))
        _transfer_files(src.parent,files,expected=files)
        _master_check(root,result['media']['files'])
        _rename_noreplace(stage,target)
    return result


def verify(source, folder, *, cache_mib=0):
    integer(cache_mib,'cache MiB',0,128)
    root=_root(folder,(MASTER,REPORT,FRAMES,MARKERS))
    stored,info=_read(root,REPORT,MAX_RECORD_BYTES)
    if (not isinstance(stored,dict) or stored.get('format')!=FORMAT or
        stored.get('sha256')!=_digest({k:v for k,v in stored.items() if k!='sha256'})):
        fail('invalid editor cue-sheet checksum')
    with tempfile.TemporaryDirectory(prefix='.editor-handoff-verify-') as tmp:
        result,sheets,_,(src,files)=_review(source,root/MASTER,Path(tmp),cache_mib)
        if result!=stored:fail('actual master/source cue-sheet metadata differs')
        for name,data in sheets.items():
            if _member(root,name,MAX_RECORD_BYTES)!=result['sheets'][name]:
                fail('editor handoff CSV changed')
        if _read(root,REPORT,MAX_RECORD_BYTES)[1]!=info:fail('editor cue sheet changed during verification')
        _transfer_files(src.parent,files,expected=files)
        _master_check(root/MASTER,result['media']['files'])
        _root(root,(MASTER,REPORT,FRAMES,MARKERS))
    return {'valid':True,'cue_sheet_sha256':result['sha256'],
            'master_report_sha256':result['master_report_sha256'],
            **result['media']['verified']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('export');a.add_argument('project');a.add_argument('master_directory');a.add_argument('--out',required=True);a.add_argument('--cache-mib',type=int,default=0)
    a=sub.add_parser('verify');a.add_argument('project');a.add_argument('directory');a.add_argument('--cache-mib',type=int,default=0)
    args=p.parse_args(argv)
    try:
        if args.command=='export':
            result=export(args.project,args.master_directory,args.out,cache_mib=args.cache_mib)
            print(json.dumps({'output':args.out,'cue_sheet_sha256':result['sha256'],'master_report_sha256':result['master_report_sha256'],**result['media']['verified']},indent=2))
        else:print(json.dumps(verify(args.project,args.directory,cache_mib=args.cache_mib),indent=2))
        return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError,subprocess.SubprocessError,TimeoutError,wave.Error) as exc:
        print(f'animei editor-handoff: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
