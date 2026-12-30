"""Create a bounded artist review sheet from real project timeline frames."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .core import fail, integer
from .project_bundle import _rename_noreplace
from .timeline import Project

MAX_PAGE_CARDS = 24
# Rendering uses the project's real dimensions, not speculative thumbnails.
# Bound each page's render work separately from the full project duration.
MAX_PAGE_SOURCE_PIXELS = 128_000_000
MAX_SHEET_PIXELS = 6_000_000
GAP = 12
MARGIN = 18
HEADER = 88
FOOTER = 34
LABEL_HEIGHT = 78
COLORS = {"bg": "#111722", "card": "#1c2838", "matte": "#101722", "border": "#33455b",
          "primary": "#f5f8fb", "secondary": "#a4b9cb", "cyan": "#83e0d4", "gold": "#f6c77b"}


def _selected(project, shot_ids):
    all_ids = {shot.id for shot in project.shots}
    if shot_ids is None:
        return all_ids
    if (not isinstance(shot_ids, (tuple, list)) or not shot_ids or len(shot_ids) > len(all_ids) or
            any(not isinstance(i, str) for i in shot_ids) or len(set(shot_ids)) != len(shot_ids) or
            not set(shot_ids) <= all_ids):
        fail("select unique shot IDs from the validated project")
    return set(shot_ids)


def _sources(project, index):
    return [{"shot": shot.id, "scene": shot.scene, "source_frame": local,
             "weight": [weight.numerator, weight.denominator]}
            for shot, local, weight in project.frame_sources(index)]


def plan(project, *, mode="overview", shot_ids=None):
    """Plan representative pure shot frames and one sample per incoming dissolve.

    Frame ranges are half-open, exactly as Project defines them. The pure
    range excludes the shot's incoming overlap and the following overlap.
    Selection preserves the project timeline order, not argument order.
    """
    if mode not in ("overview", "beats"):
        fail("storyboard mode must be overview or beats")
    selected = _selected(project, shot_ids)
    cards, shots = [], []
    for n, shot in enumerate(project.shots):
        if shot.id not in selected:
            continue
        outgoing = project.shots[n+1].dissolve if n+1 < len(project.shots) else 0
        first, stop = shot.timeline_start + shot.dissolve, shot.timeline_end - outgoing
        if stop <= first:
            fail("project shot has no pure representative frame")
        shots.append({"id": shot.id, "scene": shot.scene, "source_range": [shot.start, shot.end],
                      "timeline_range": [shot.timeline_start, shot.timeline_end], "pure_range": [first, stop],
                      "incoming": {"kind": "dissolve" if shot.dissolve else "cut" if n else "opening",
                                   "frames": shot.dissolve}, "outgoing_dissolve_frames": outgoing,
                      "review_notes": "", "proposed_edit": ""})
        if shot.dissolve:
            # Pick the earlier of two middle frames for an even overlap; the
            # exact contributor fractions document that this isn't always 50/50.
            index = shot.timeline_start + (shot.dissolve - 1) // 2
            cards.append({"kind": "dissolve", "label": "DISSOLVE IN", "shot": shot.id,
                          "frame": index, "transition_range": [shot.timeline_start, first],
                          "sources": _sources(project, index), "review_notes": ""})
        picks = [("REPRESENTATIVE", (first + stop - 1)//2)] if mode == "overview" else [
                ("OPEN", first), ("MID", (first + stop - 1)//2), ("PAYOFF", stop-1)]
        # Short shots may have fewer than three distinct pure frames. Keep
        # their combined beat labels rather than drawing duplicate thumbnails.
        by_frame = {}
        for label, index in picks:
            by_frame.setdefault(index, []).append(label)
        for index, labels in by_frame.items():
            contributors = _sources(project, index)
            if len(contributors) != 1 or contributors[0]["shot"] != shot.id:
                fail("pure storyboard sample does not correspond to selected shot")
            cards.append({"kind": "shot", "label": " / ".join(labels), "shot": shot.id,
                          "frame": index, "sources": contributors, "review_notes": ""})
    return {"format": "animei-storyboard-1", "project": project.path.name,
            "mode": mode, "manifest_sha256": hashlib.sha256(json.dumps(
                project.manifest(), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest(),
            "fps": project.fps, "canvas": list(project.size),
            "timeline_frames": project.frames, "selected_shots": [shot["id"] for shot in shots],
            "shots": shots, "cards": cards}


def _font(size):
    return ImageFont.load_default(size=size)


def _fit(draw, value, font, width):
    value = str(value)
    if draw.textlength(value, font=font) <= width:
        return value
    # Preserve legibility, even on unusually narrow cards. The full label
    # remains in the JSON sidecar, including long shot IDs.
    lo, hi = 0, len(value)
    while lo < hi:
        middle = (lo+hi+1)//2
        if draw.textlength(value[:middle]+"...", font=font) <= width:
            lo = middle
        else:
            hi = middle-1
    return value[:lo]+"..."


def _caption(draw, x, y, value, width, font, color):
    draw.text((x, y), _fit(draw, value, font, width), font=font, fill=color)


def _time(index, fps):
    seconds, frames = divmod(index, fps)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}:{frames:02d}"


def _thumbnail(image, size):
    # The project frame is a real composited RGBA (or RGB) full canvas.
    # Preserve the aspect ratio; never crop the scene or fake transparency.
    image = image.convert("RGBA")
    scale = min(size[0]/image.width, size[1]/image.height)
    image = image.resize((max(1, round(image.width*scale)), max(1, round(image.height*scale))),
                         Image.Resampling.LANCZOS)
    matte = Image.new("RGB", size, COLORS["matte"])
    x, y = (size[0]-image.width)//2, (size[1]-image.height)//2
    matte.paste(image, (x, y), image)
    return matte, [x, y, image.width, image.height]


def sheet(project, *, mode="overview", shot_ids=None, page=1, page_size=12,
          columns=3, tile_width=300, tile_height=168):
    """Return the real review PNG image and editable sidecar (no writes)."""
    integer(page_size, "page size", 1, MAX_PAGE_CARDS)
    integer(columns, "columns", 1, 4)
    integer(tile_width, "tile width", 180, 360)
    integer(tile_height, "tile height", 120, 280)
    data = plan(project, mode=mode, shot_ids=shot_ids)
    cards = data.pop("cards")
    page_count = (len(cards)+page_size-1)//page_size
    integer(page, "page", 1, page_count)
    start = (page-1)*page_size
    current = cards[start:start+page_size]
    work = sum(len(card["sources"]) for card in current)*project.width*project.height
    if work > MAX_PAGE_SOURCE_PIXELS:
        fail("page preview work exceeds 128 million source pixels; reduce --page-size")
    columns = min(columns, len(current))
    rows = (len(current)+columns-1)//columns
    card_width = tile_width + 16
    card_height = tile_height + LABEL_HEIGHT + 16
    width = MARGIN*2 + columns*card_width + (columns-1)*GAP
    height = HEADER + rows*card_height + (rows-1)*GAP + FOOTER
    if width*height > MAX_SHEET_PIXELS:
        fail("contact sheet exceeds six million output pixels")
    canvas = Image.new("RGB", (width, height), COLORS["bg"])
    draw = ImageDraw.Draw(canvas)
    big, small, tiny = _font(24), _font(15), _font(12)
    _caption(draw, MARGIN, 12, "STORYBOARD / " + mode.upper(), width-2*MARGIN, big, COLORS["primary"])
    _caption(draw, MARGIN, 41, data["project"], width-2*MARGIN, small, COLORS["secondary"])
    _caption(draw, MARGIN, 62, f"{project.frames} frames  |  {project.fps} fps  |  Page {page}/{page_count}",
             width-2*MARGIN, tiny, COLORS["secondary"])
    for pos, card in enumerate(current):
        x = MARGIN + (pos%columns)*(card_width+GAP)
        y = HEADER + (pos//columns)*(card_height+GAP)
        draw.rounded_rectangle((x, y, x+card_width-1, y+card_height-1), radius=8,
                               fill=COLORS["card"], outline=COLORS["border"])
        image = project.frame(card["frame"])
        thumbnail, rect = _thumbnail(image, (tile_width, tile_height))
        del image
        canvas.paste(thumbnail, (x+8, y+8))
        del thumbnail
        card["image_rect"] = [x+8+rect[0], y+8+rect[1], rect[2], rect[3]]
        card["card_rect"] = [x, y, card_width, card_height]
        color = COLORS["gold"] if card["kind"] == "dissolve" else COLORS["cyan"]
        ly = y+tile_height+14
        _caption(draw, x+8, ly, card["label"]+"  |  "+card["shot"], tile_width, small, color)
        _caption(draw, x+8, ly+23, f"F {card['frame']:05d}  /  {_time(card['frame'], project.fps)}",
                 tile_width, tiny, COLORS["primary"])
        if card["kind"] == "dissolve":
            a,b = card["sources"]
            source_text = f"{a['shot']}:{a['source_frame']} {a['weight'][0]}/{a['weight'][1]} + {b['shot']}:{b['source_frame']} {b['weight'][0]}/{b['weight'][1]}"
        else:
            a = card["sources"][0]
            shot = next(s for s in data["shots"] if s["id"] == card["shot"])
            entry = shot["incoming"]["kind"].upper()
            source_text = f"Source F {a['source_frame']}  |  {entry if entry == 'OPENING' else entry + ' IN'}"
        _caption(draw, x+8, ly+43, source_text, tile_width, tiny, COLORS["secondary"])
    _caption(draw, MARGIN, height-24, f"Cards {start+1}-{start+len(current)} / {len(cards)}  |  Real timeline frames",
             width-2*MARGIN, tiny, COLORS["secondary"])
    data.update({"page": page, "page_count": page_count, "page_size": page_size, "card_count": len(cards),
                 "sheet_size": [width, height], "source_pixel_work": work, "cards": current,
                 "review_notes": ""})
    return canvas, data


def export(project_path, target, **options):
    target = Path(target).absolute()
    parent = target.parent.resolve(strict=True)
    target = parent / target.name
    if target.exists() or target.is_symlink() or not parent.is_dir():
        fail("storyboard requires a fresh output folder in an existing directory")
    project = Project(project_path)
    image, data = sheet(project, **options)
    # One directory publication means no orphan PNG when sidecar writing fails.
    with tempfile.TemporaryDirectory(dir=parent, prefix=".storyboard-") as staging:
        folder = Path(staging) / "review"
        folder.mkdir(mode=0o700)
        image.save(folder / "sheet.png", format="PNG", optimize=False)
        with (folder/"plan.json").open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        _rename_noreplace(folder, target)
    return {"output": str(target), "sheet": str(target/"sheet.png"), "plan": str(target/"plan.json"),
            "page": data["page"], "pages": data["page_count"], "cards": len(data["cards"]),
            "sheet_size": data["sheet_size"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("--out", required=True)
    parser.add_argument("--mode", choices=("overview", "beats"), default="overview")
    parser.add_argument("--shot", action="append", help="review selected shot ID; repeat to select multiple")
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--page-size", type=int, default=12)
    parser.add_argument("--columns", type=int, default=3)
    parser.add_argument("--tile-width", type=int, default=300)
    parser.add_argument("--tile-height", type=int, default=168)
    args = parser.parse_args(argv)
    try:
        result = export(args.project, args.out, mode=args.mode, shot_ids=args.shot,
                        page=args.page, page_size=args.page_size, columns=args.columns,
                        tile_width=args.tile_width, tile_height=args.tile_height)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError) as exc:
        print(f"animei storyboard: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
