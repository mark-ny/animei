"""Build a standalone, no-network artist keyframe request editor (HTML)."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from .core import DEFAULT, Scene, fail
from .keyframe_edit import _channel, _keys, MAX_TRACKS, MAX_PLAN_KEYS, MAX_OPERATIONS, FRAME_EPSILON
from .scene_revision import _snapshot, _copy_and_fingerprint, MAX_FRAMES, MAX_WORK_PIXELS
from .keyframe_editor_ui import page

MAX_HTML_BYTES = 1024*1024


def _target(path):
    path=Path(path).absolute()
    parent=path.parent.resolve(strict=True)
    path=parent/path.name
    if not parent.is_dir() or path.suffix.lower()!=".html" or path.exists() or path.is_symlink():
        fail("choose a fresh local HTML output file")
    return path


def build(scene, target, tracks=None):
    """Read a validated immutable snapshot, then publish a fresh local HTML file."""
    target=_target(target)
    with tempfile.TemporaryDirectory(prefix=".keyframe-editor-") as td:
        source,doc,files,staged=_snapshot(scene,Path(td)/"source")
        s=Scene(staged)
        layers={l["id"]:l for l in doc["layers"]}
        if tracks is None:
            pairs=[]
            for name,l in layers.items():
                for channel in DEFAULT:
                    if not any(channel in row for row in l.get("keyframes",[])):continue
                    try:_channel(doc,layers,name,channel)
                    except ValueError:continue
                    pairs.append((name,channel))
        else:
            if not isinstance(tracks,(list,tuple)) or any(not isinstance(x,(list,tuple)) or len(x)!=2 for x in tracks):
                fail("choose layer/channel pairs")
            pairs=[tuple(x) for x in tracks]
        if not 1<=len(pairs)<=MAX_TRACKS:
            fail("choose 1–8 explicit tracks using --track LAYER CHANNEL")
        # Validate before hashing user-supplied pairs (including malformed
        # values from direct API callers).
        for name,channel in pairs:_channel(doc,layers,name,channel)
        if len(set(pairs))!=len(pairs):fail("duplicate selected track")
        entries=[];total=0
        for name,channel in pairs:
            rows=_keys(layers[name],channel,s.fps)
            if not rows:fail(f"{name}.{channel}: no explicit keys")
            total+=len(rows)
            if total>MAX_PLAN_KEYS:fail("selected tracks exceed 4,000 explicit keys")
            entries.append({"layer":name,"channel":channel,"base":s.ids[name]["track"].base[channel],
                            "keys":[{k:v for k,v in row.items() if k!="row"} for row in rows]})
        max_preview=min(MAX_FRAMES,MAX_WORK_PIXELS//(2*s.width*s.height),s.frames)
        data={"version":1,"source":source.name,"source_sha256":files[source.name]["sha256"],
              "size":list(s.size),"fps":s.fps,"frames":s.frames,"tracks":entries,
              "limits":{"operations":MAX_OPERATIONS,"preview_frames":max_preview,
                        "epsilon":FRAME_EPSILON}}
        html=page(data).encode("utf-8")
        if len(html)>MAX_HTML_BYTES:fail("generated editor exceeds 1 MiB")
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix=".keyframe-editor-",suffix=".html",delete=False) as f:
            path=Path(f.name)
            try:
                f.write(html);f.flush();os.fsync(f.fileno())
                if _copy_and_fingerprint(source.parent,files)!=files:fail("source changed during editor generation")
                os.link(path,target) # new-only, atomic publication
            finally:path.unlink(missing_ok=True)
    return {"valid":True,"output":str(target),"source":data["source"],"source_sha256":data["source_sha256"],
            "tracks":len(entries),"explicit_keys":total,"bytes":len(html),"preview_frames_max":max_preview}


def main(argv=None):
    import json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("--out",required=True)
    p.add_argument("--track",nargs=2,action="append",metavar=("LAYER","CHANNEL"))
    a=p.parse_args(argv)
    try:print(json.dumps(build(a.scene,a.out,a.track),indent=2));return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(f"animei keyframe-editor: {exc}",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
