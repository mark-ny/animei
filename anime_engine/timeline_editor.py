"""Generate a standalone offline request builder for guarded timeline edits."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from .audio_edit import _revision
from .core import fail,MAX_FRAMES
from .keyframe_editor import _target
from .shot_replace import _project_snapshot,_transfer_files
from .timeline import MAX_PROJECT_SECONDS
from .timeline_edit import MAX_ANCHORS,MAX_PIXELS
from .timeline_editor_ui import page

MAX_HTML_BYTES=1024*1024


def build(project_path,target):
    """Publish a fresh local HTML with validated shot metadata, no assets."""
    target=_target(target)
    with tempfile.TemporaryDirectory(prefix='.timeline-editor-') as td:
        src,_,files,project,_,_=_project_snapshot(project_path,Path(td)/'project')
        shots=[{'id':s.id,'scene':s.scene,'source_frames':project._source_frames[s.scene_path],
                'start':s.start,'end':s.end,'dissolve':s.dissolve,'dissolve_alpha':s.dissolve_alpha}
               for s in project.shots]
        kind='clips' if project.audio_clips else 'master' if project.audio is not None else 'silent'
        data={'version':1,'source':src.name,'source_sha256':files[src.name]['sha256'],
              'source_revision_sha256':_revision(project,files,src.name),
              'canvas':list(project.size),'fps':project.fps,'frames':project.frames,'shots':shots,
              'audio':{'kind':kind,'clips':[{'id':c.id,'timeline_start':c.timeline_start,
                                            'timeline_end':c.timeline_start+c.end-c.start} for c in project.audio_clips]},
              'limits':{'max_frames':min(MAX_FRAMES,MAX_PROJECT_SECONDS*project.fps),'max_dissolve':min(120,2*project.fps),
                        'review_frames':MAX_ANCHORS,'review_pixels':MAX_PIXELS}}
        html=page(data).encode('utf-8')
        if len(html)>MAX_HTML_BYTES:fail('generated timeline editor exceeds 1 MiB')
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.timeline-editor-',suffix='.html',delete=False) as f:
            temp=Path(f.name)
            try:
                f.write(html);f.flush();os.fsync(f.fileno())
                _transfer_files(src.parent,files,expected=files)
                os.link(temp,target)
            finally:temp.unlink(missing_ok=True)
    return {'valid':True,'output':str(target),'source':data['source'],
            'source_revision_sha256':data['source_revision_sha256'],'shots':len(shots),'bytes':len(html)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project');parser.add_argument('--out',required=True)
    args=parser.parse_args(argv)
    try:print(json.dumps(build(args.project,args.out),indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,AttributeError) as exc:
        print(f'animei timeline-editor: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
