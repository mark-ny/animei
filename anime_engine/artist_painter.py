"""Build an offline, native-resolution brush editor from a verified project cel handoff."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import tempfile

from PIL import Image

from . import cel_batch, cel_inbetween, project_cels, shot_replace
from .artist_painter_ui import page, index_page
from .core import Scene, MAX_FILE, fail
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest
from .registered_ora import _read, _file, _json, _png_bytes

FORMAT = "animei-artist-painter-1"
MAX_PAGE = 24 * 1024 * 1024
MAX_PAGES = 80 * 1024 * 1024


def _uri(image):
    return "data:image/png;base64," + base64.b64encode(_png_bytes(image)).decode("ascii")


def _preview(data):
    import io
    with Image.open(io.BytesIO(data)) as im:
        preview = im.convert("RGBA")
        preview.thumbnail((850, 600), Image.Resampling.LANCZOS)
        return _uri(preview)


def _hash(path):
    b = path.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def build(project_path, request_path, handoff_dir, target):
    """Copy no source assets publicly; export only self-contained offline painter pages.

    The original request and all prepared artifacts are checked against a copied,
    validated source closure. Painting generates candidate PNG files, not an edit
    to the project; project_cels.plan/apply remain the authority.
    """
    target = _target(target, folder=True)
    req_path, raw, req = project_cels._document(request_path)
    handoff_dir = cel_inbetween._folder(handoff_dir)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".artist-painter-") as td:
        work = Path(td)
        src, _, files, project, _, _ = shot_replace._project_snapshot(project_path, work / "source")
        shot, facts = project_cels._selection(project, req)
        hand, hand_raw = project_cels._handoff(project, src, files, req, facts, handoff_dir)
        scene = Scene(shot.scene_path)
        doc = _json(_file(shot.scene_path, MAX_FILE))
        if facts["mode"] == "single":
            single = facts["scene_request"]
            _, events, assets, size, exposure = cel_inbetween._request(doc, scene, single)
            selected = [("01", single, events, assets, size, exposure)]
            scene_hand = _json(_read(handoff_dir, "cel/handoff.json", project_cels.MAX_RECORD_BYTES))
            if scene_hand["exposure"] != exposure:
                fail("prepared single drawing no longer matches exact source exposure")
        else:
            selected = cel_batch._requests(doc, scene, facts["scene_request"])
            scene_hand = _json(_read(handoff_dir, "cel/" + cel_batch.HANDOFF_NAME, project_cels.MAX_RECORD_BYTES))
            expected = [{"slot": slot, "candidate_file": slot + ".png", "exposure": exposure}
                        for slot, _, _, _, _, exposure in selected]
            if scene_hand["tracks"] != expected:
                fail("prepared drawing tracks no longer match exact source exposure")
        context = _preview(_read(handoff_dir, "context/project-context.png", MAX_FILE))
        stage = work / "painter"
        stage.mkdir()
        entries = []
        used = 0
        for slot, subreq, _, assets, size, exposure in selected:
            names = {"previous": exposure["previous"]["asset"],
                     "current": exposure["replaced"][0]["asset"],
                     "following": exposure["following"]["asset"]}
            # Native registered reference raster, not downscaled geometry.
            # De-duplicate images referenced by multiple exposure roles.
            refs = {}
            roles = {}
            for role, name in names.items():
                if name not in refs:
                    refs[name] = _uri(assets[name])
                roles[role] = name
            entry = {"slot": slot, "file": slot + ".html", "candidate": slot + ".png",
                     "layer": exposure["layer"], "size": list(size), "roles": roles}
            data = {"format": FORMAT, "source_sha256": hand["source"]["sha256"],
                    "handoff_sha256": hand["sha256"], "shot": shot.id,
                    "project_interval": facts["project_interval"], "source_interval": facts["source_interval"],
                    "entry": entry, "pins": subreq["pins"], "refs": refs, "context": context}
            payload = page(data).encode("utf-8")
            if len(payload) > min(MAX_PAGE, MAX_PAGES - used):
                fail("native painter pages exceed local HTML byte budget; use the existing ORA handoff")
            (stage / entry["file"]).write_bytes(payload)
            used += len(payload)
            entries.append(entry)
        (stage / "index.html").write_text(index_page(entries, hand["sha256"], shot.id, facts["project_interval"]),
                                         encoding="utf-8")
        # Check archive, source and request again after preparing native art.
        again, again_raw = project_cels._handoff(project, src, files, req, facts, handoff_dir)
        if again != hand or again_raw != hand_raw:
            fail("prepared artist archive changed during painter export")
        project_cels._source_check(src, files, req_path, raw)
        receipt = {"format": FORMAT, "source_sha256": hand["source"]["sha256"], "handoff_sha256": hand["sha256"],
                   "shot": shot.id, "project_interval": facts["project_interval"], "tracks": entries,
                   "artifacts": {p.name: _hash(p) for p in sorted(stage.iterdir())}}
        receipt["sha256"] = _digest(receipt)
        (stage / "painter.json").write_bytes(_canonical(receipt))
        _rename_noreplace(stage, target)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("request")
    parser.add_argument("handoff")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(build(args.project, args.request, args.handoff, args.out), indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
        parser.exit(2, "animei artist painter: " + str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
