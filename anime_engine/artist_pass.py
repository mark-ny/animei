"""One local artist pass: source-bound painting, exact native review, explicit apply.

This orchestrates the existing guarded project-cel workflow. The portable
review contains frozen candidate PNGs, the original plan and its verified
viewer, so approving does not depend on mutable browser downloads.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import tempfile

from . import artist_painter, artist_workspace, cel_batch, project_cels
from .artist_painter_ui import _head
from .cel_inbetween import _folder
from .core import MAX_FILE, fail
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest, MAX_RECORD_BYTES
from .registered_ora import _file, _read, _json
from .shot_replace import _transfer_files

PASS = "animei-artist-pass-1"
REVIEW = "animei-artist-pass-review-1"
PASS_FILE = "artist-pass.json"
REVIEW_FILE = "artist-review.json"


def _identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _record(root, filename, fmt):
    return project_cels._record(root, filename, fmt)


def _save(root, filename, record):
    record["sha256"] = _digest(record)
    project_cels._write_record(root, filename, record)
    return record


def _file_identity(root, name, cap=MAX_FILE):
    return _identity(_read(root, name, cap))


def _validate_inventory(root, records, names, cap):
    """Check only exact known paths, not paths supplied by an untrusted receipt."""
    if not isinstance(records, dict) or set(records) != set(names):
        fail("artist pass artifact inventory differs")
    used = 0
    for name in names:
        found = _file_identity(root, name, min(MAX_FILE, cap-used))
        used += found["bytes"]
        if found != records[name]:
            fail("artist pass artifact changed: " + name)


def _slots(hand):
    count = len(hand["request"]["layers"])
    if not 1 <= count <= 4:
        fail("invalid artist pass track count")
    return [f"{i:02d}.png" for i in range(1, count+1)]


def _source_check(project_path, hand):
    p = Path(project_path).absolute()
    if p.is_symlink() or p.name != hand["source"]["manifest"]:
        fail("project differs from prepared pass")
    _transfer_files(p.parent.resolve(strict=True), hand["source"]["files"],
                    expected=hand["source"]["files"])


def _prepared(root):
    r, raw = _record(root, PASS_FILE, PASS)
    hand, handraw = _record(_folder(root/"handoff"), project_cels.HANDOFF_NAME, project_cels.HANDOFF)
    request = _read(root, "request.json", 64*1024)
    if (r["request"] != _identity(request) or _json(request) != hand["request"]
            or r["source"] != hand["source"]["sha256"] or r["handoff"] != hand["sha256"]
            or r["candidates"] != _slots(hand)):
        fail("prepared pass request or identity changed")
    _validate_inventory(root, r["entrypoints"], ["index.html", "START-HERE.txt"], 65536)
    paint, painterraw = _record(_folder(root/"painter"), "painter.json", artist_painter.FORMAT)
    if (r["painter"] != paint["sha256"] or paint["source_sha256"] != r["source"]
            or paint["handoff_sha256"] != r["handoff"] or
            [x["candidate"] for x in paint["tracks"]] != _slots(hand)):
        fail("prepared painter no longer matches its pass")
    names = ["index.html", *(s.removesuffix(".png")+".html" for s in _slots(hand))]
    _validate_inventory(_folder(root/"painter"), paint["artifacts"], names,
                        artist_painter.MAX_PAGES+65536)
    return r, raw, hand, handraw, painterraw


def prepare(project, workspace_request, target):
    """Publish a source-bound handoff and native painter in one fresh folder."""
    target = _target(target, folder=True)
    envelope = _file(workspace_request, 64*1024)
    with tempfile.TemporaryDirectory(prefix=".artist-pass-", dir=target.parent) as td:
        stage = Path(td)/"pass"
        artist_workspace.prepare(project, workspace_request, stage)
        hand, _ = _record(stage/"handoff", project_cels.HANDOFF_NAME, project_cels.HANDOFF)
        painter = artist_painter.build(project, stage/"request.json", stage/"handoff", stage/"painter")
        title = html.escape(hand["request"]["shot"])
        interval = hand["selection"]["project_interval"]
        body = ('<header><div class="badge">Animei / artist pass</div><h1>Prepare → paint → review</h1>'
                '<p>'+title+' · project frames ['+str(interval[0])+', '+str(interval[1])+')</p></header><main>'
                '<a class="track" href="painter/index.html">Open registered native painter</a>'
                '<p>Paint each selected drawing and download the numbered PNGs. Save drafts as needed. '
                'For existing external art editors, the original registered guides are in handoff/.</p>'
                '<p>Place the final numbered PNGs in a separate drawings folder. Run the review command '
                'described in START-HERE.txt. Review renders native before/after frames and freezes the exact '
                'candidate bytes. Nothing is applied until you run the separate approval command.</p></main></body></html>')
        (stage/"index.html").write_text(_head("Animei artist pass")+body, encoding="utf-8")
        (stage/"START-HERE.txt").write_text(
            "ANIMEI ARTIST PASS\nOpen index.html, paint and download the numbered candidate PNGs.\n"
            "Keep downloads in a separate drawings folder. Do not modify handoff/ or painter/.\n"
            "From your Animei environment:\n"
            "python -m anime_engine.artist_pass review PROJECT_JSON THIS_PASS DRAWINGS --out NEW_REVIEW\n"
            "Open NEW_REVIEW/index.html and inspect every native comparison (including both neighbors).\n"
            "If accepted, copy the exact plan SHA and run:\n"
            "python -m anime_engine.artist_pass apply PROJECT_JSON THIS_PASS NEW_REVIEW --accept EXACT_PLAN_SHA --out NEW_PROJECT\n"
            "The project retains the original source. No browser action applies the edit.\n", encoding="utf-8")
        receipt = _save(stage, PASS_FILE, {"format": PASS, "source": hand["source"]["sha256"],
                        "request": _file_identity(stage, "request.json", 64*1024), "handoff": hand["sha256"],
                        "painter": painter["sha256"], "candidates": _slots(hand),
                        "entrypoints": {n:_file_identity(stage,n) for n in ("index.html", "START-HERE.txt")}})
        _prepared(stage)
        _source_check(project, hand)
        if _file(workspace_request, 64*1024) != envelope:
            fail("workspace request changed while building the artist pass")
        _rename_noreplace(stage, target)
    return receipt


def _freeze_drawings(source, target, slots):
    target.mkdir()
    records = {}; used = 0
    for name in slots:
        blob = _read(source, name, min(MAX_FILE, cel_batch.MAX_CANDIDATE_BYTES-used))
        used += len(blob)
        records[name] = _identity(blob)
        (target/name).write_bytes(blob)
    return records


def _viewer_names(plan):
    return ["index.html", *(f"{side}-{row['frame']:05d}.png" for row in plan["review_frames"] for side in ("before", "after"))]


def _reviewed(root, pass_record, hand):
    rec, raw = _record(root, REVIEW_FILE, REVIEW)
    if rec["pass"] != pass_record["sha256"] or rec["handoff"] != hand["sha256"]:
        fail("review belongs to a different prepared pass")
    _validate_inventory(root, rec["entrypoints"], ["index.html"], 65536)
    plan, plan_raw = _record(_folder(root/"plan"), project_cels.PLAN_NAME, project_cels.PLAN)
    if (plan["sha256"] != rec["plan"] or plan["handoff_sha256"] != hand["sha256"]
            or rec["changed_project_frames"] != plan["changed_project_frames"]):
        fail("review belongs to a different plan")
    vis, vis_raw = _record(_folder(root/"visual"), "workspace.json", artist_workspace.FORMAT)
    if vis["sha256"] != rec["viewer"] or vis["mode"] != "review" or vis["plan_sha256"] != plan["sha256"]:
        fail("review viewer differs from its plan")
    # Check actual viewer files, not just the JSON metadata. Viewer includes
    # full native before/after PNGs, backed by the known plan artifacts.
    _validate_inventory(_folder(root/"visual"), vis["artifacts"], _viewer_names(plan),
                        project_cels.MAX_PNG_BYTES+artist_workspace.MAX_HTML)
    for row in plan["review_frames"]:
        for side in ("before", "after"):
            name = f"{side}-{row['frame']:05d}.png"
            if vis["artifacts"][name] != row[side]["image"]:
                fail("visual review does not match actual plan frame")
    _validate_inventory(_folder(root/"drawings"), rec["candidates"], _slots(hand), cel_batch.MAX_CANDIDATE_BYTES)
    return rec, raw, plan, plan_raw, vis_raw


def review(project, prepared, drawings, target):
    """Freeze candidate bytes and build the actual plan + offline visual review."""
    target = _target(target, folder=True)
    prepared, drawings = _folder(prepared), _folder(drawings)
    prior = _prepared(prepared); p, _, hand, _, _ = prior
    with tempfile.TemporaryDirectory(prefix=".artist-pass-review-", dir=target.parent) as td:
        stage = Path(td)/"review"; stage.mkdir()
        identities = _freeze_drawings(drawings, stage/"drawings", _slots(hand))
        plan = project_cels.plan(project, prepared/"request.json", prepared/"handoff", stage/"drawings", stage/"plan")
        vis = artist_workspace.review(stage/"plan", stage/"visual")
        body = ('<header><div class="badge">Animei / artist pass review</div><h1>Review exact composed frames</h1>'
                '<p>Plan SHA: <code>'+plan["sha256"]+'</code></p></header><main>'
                '<a class="track" href="visual/index.html">Open native before / after comparison</a>'
                '<p>Actual changed project frames: '+html.escape(str(plan["changed_project_frames"]))+'</p>'
                '<p>The numbered candidate PNGs are now frozen in this review. If you make another change, '
                'create a new review directory and approve the new SHA; never edit the archived candidates. '
                'Use the separate approval command in the prepared pass’s START-HERE.txt.</p></main></body></html>')
        (stage/"index.html").write_text(_head("Animei artist pass review")+body, encoding="utf-8")
        rec = _save(stage, REVIEW_FILE, {"format": REVIEW, "pass": p["sha256"], "handoff": hand["sha256"],
                    "plan": plan["sha256"], "viewer": vis["sha256"], "candidates": identities,
                    "changed_project_frames": plan["changed_project_frames"],
                    "entrypoints": {"index.html": _file_identity(stage, "index.html")}})
        _reviewed(stage, p, hand)
        if _prepared(prepared) != prior:
            fail("prepared artist pass changed during review")
        _validate_inventory(drawings, identities, _slots(hand), cel_batch.MAX_CANDIDATE_BYTES)
        _source_check(project, hand)
        _rename_noreplace(stage, target)
    return rec


def apply(project, prepared, reviewed, target, accept):
    """Apply only the reviewed frozen candidate to a new isolated project."""
    target = _target(target, folder=True)
    prepared, reviewed = _folder(prepared), _folder(reviewed)
    p_state = _prepared(prepared); p, _, hand, _, _ = p_state
    r_state = _reviewed(reviewed, p, hand); r, _, plan, _, _ = r_state
    if not isinstance(accept, str) or not re.fullmatch(r"[0-9a-f]{64}", accept) or accept != plan["sha256"]:
        fail("explicit exact reviewed project plan SHA-256 required")
    with tempfile.TemporaryDirectory(prefix=".artist-pass-apply-", dir=target.parent) as td:
        stage = Path(td)/"revised"
        # Regenerate the viewer from the approved plan; a rewritten preview
        # with self-consistent but altered receipts cannot substitute a different UI.
        current_viewer = artist_workspace.review(reviewed/"plan", Path(td)/"regenerated-visual")
        if current_viewer["sha256"] != r["viewer"]:
            fail("visual review differs from the independently regenerated viewer")
        actual = project_cels.apply(project, prepared/"request.json", prepared/"handoff", reviewed/"drawings",
                                    reviewed/"plan", stage, accept)
        if actual != plan or _prepared(prepared) != p_state or _reviewed(reviewed, p, hand) != r_state:
            fail("artist pass or approved review changed during apply")
        _source_check(project, hand)
        _rename_noreplace(stage, target)
    return {"plan": actual["sha256"], "review": r["sha256"], "revision": actual["output_revision"],
            "changed_project_frames": actual["changed_project_frames"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("prepare", "review", "apply"):
        q = commands.add_parser(action); q.add_argument("project"); q.add_argument("--out", required=True)
        if action == "prepare": q.add_argument("request")
        else: q.add_argument("prepared")
        if action == "review": q.add_argument("drawings")
        if action == "apply": q.add_argument("reviewed"); q.add_argument("--accept", required=True)
    a = parser.parse_args(argv)
    try:
        if a.command == "prepare": result = prepare(a.project, a.request, a.out)
        elif a.command == "review": result = review(a.project, a.prepared, a.drawings, a.out)
        else: result = apply(a.project, a.prepared, a.reviewed, a.out, a.accept)
        print(json.dumps(result, indent=2)); return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, AttributeError) as exc:
        parser.exit(2, "animei artist pass: "+str(exc)+"\n")


if __name__ == "__main__":
    raise SystemExit(main())
