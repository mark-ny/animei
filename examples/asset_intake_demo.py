"""Original lockbox artist intake: trimmed PNG, explicit flat ORA and held variant."""
from __future__ import annotations
import argparse, io, json, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from anime_engine.asset_intake import intake
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.registered_ora import _read
from examples.lockbox_insert_demo import _edit_layer


def _art(source, name):
    with Image.open(io.BytesIO(_read(source, name))) as im:
        if im.format != "PNG" or im.size != (1080, 1920) or getattr(im, "n_frames", 1) != 1:
            raise ValueError("choose the original native lockbox example folder")
        return im.convert("RGBA")


def _bytes(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _write_inputs(src, out):
    """Produce public-safe original paint transfer inputs, not external art."""
    stage, shadow, case, bezel, rotor = [_art(src, n) for n in (
        "insert-stage.png", "box-shadow.png", "lockbox-body-insert.png", "dial-bezel-insert.png", "dial-rotor-insert.png")]
    # Static tabletop composition, without the previous shot's separate
    # oversized moving arm. Intake does not silently crop that arm bleed.
    stage.save(out / "stage.png")
    shadow_box = shadow.getbbox(alpha_only=True)
    shadow.crop(shadow_box).save(out / "shadow-crop.png")
    etched = _edit_layer(case, "box-body", False)
    # Exact artist-selected layers. The case registrations deliberately need
    # a small, explicitly declared correction to their ORA layer placements.
    selected = [
        ("Rotor", rotor, (0, 0), True),
        ("Bezel", bezel, (0, 0), True),
        ("Case engraved", etched, (8, -4), False),
        ("Case clean", case, (-12, 0), True),
    ]
    image = ET.Element("image", {"w": "1080", "h": "1920", "name": "Original lockbox paint handoff"})
    stack = ET.SubElement(image, "stack")
    merged = Image.new("RGBA", (1080, 1920))
    members = []
    for i, (name, art, shift, visible) in enumerate(selected):
        bbox = art.getbbox(alpha_only=True)
        x, y = bbox[0] + shift[0], bbox[1] + shift[1]
        member = f"data/drawing-{i:02d}.png"
        ET.SubElement(stack, "layer", {"name": name, "src": member, "x": str(x), "y": str(y),
                      "opacity": "1", "visibility": "visible" if visible else "hidden", "composite-op": "svg:src-over"})
        members.append((member, art.crop(bbox), (x, y), visible))
    # Extra unselected artist swatch: nothing in the intake spec binds it.
    ET.SubElement(stack, "layer", {"name": "Unused swatch", "src": "data/swatch.png", "x": "30", "y": "30",
                  "opacity": "1", "visibility": "hidden", "composite-op": "svg:src-over"})
    with zipfile.ZipFile(out / "lockbox-paint.ora", "x", compression=zipfile.ZIP_STORED) as archive:
        def member(name, data):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, data)
        member("mimetype", b"image/openraster")
        for name, art, _, _ in members:
            member(name, _bytes(art))
        member("data/swatch.png", _bytes(Image.new("RGBA", (24, 24), "#d9b37d")))
        for _, art, offset, visible in reversed(members):
            if visible:
                merged.alpha_composite(art, dest=offset)
        member("mergedimage.png", _bytes(merged))
        merged.thumbnail((256, 256), Image.Resampling.LANCZOS)
        member("Thumbnails/thumbnail.png", _bytes(merged))
        member("stack.xml", ET.tostring(image, encoding="utf-8", xml_declaration=True))

    def png(ident, path, offset):
        return {"id": ident, "source": {"path": path}, "offset": list(offset)}

    def ora(ident, name, offset):
        return {"id": ident, "source": {"path": "lockbox-paint.ora", "layer": name}, "offset": list(offset)}

    spec = {
        "version": 1, "canvas": {"width": 1080, "height": 1920, "fps": 24, "duration": 2, "background": "#172a40"},
        "drawings": [png("table", "stage.png", (0, 0)), png("shadow", "shadow-crop.png", shadow_box[:2]),
                     ora("case-clean", "Case clean", (12, 0)), ora("case-etched", "Case engraved", (-8, 4)),
                     ora("bezel", "Bezel", (0, 0)), ora("rotor", "Rotor", (0, 0))],
        "controls": [{"id": "case-control", "pivot": [620, 1060]},
                     {"id": "dial-control", "parent": "case-control", "pivot": [620, 1060]}],
        "layers": [{"id": "table-art", "drawing": "table"}, {"id": "shadow-art", "drawing": "shadow"},
                   {"id": "case-art", "control": "case-control", "cels": [
                       {"frame": 0, "drawing": "case-clean"}, {"frame": 24, "drawing": "case-etched"}]},
                   {"id": "bezel-art", "drawing": "bezel", "control": "case-control"},
                   {"id": "dial-art", "drawing": "rotor", "control": "dial-control"}],
        "anchors": [{"id": "case-support", "layer": "case-art", "point": [125, 1330]},
                    {"id": "bezel-center", "layer": "bezel-art", "point": [620, 1060]},
                    {"id": "dial-center", "layer": "dial-art", "point": [620, 1060]}],
        "review_frames": [0, 23, 24, 47],
    }
    p = out / "intake.json"
    p.write_text(json.dumps(spec, indent=2) + "\n")
    return p



def make_inputs(source_folder, input_folder):
    """Atomically create deterministic original transfer inputs."""
    src = Path(source_folder).resolve(strict=True)
    target = _target(input_folder, folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".lockbox-input-") as td:
        out = Path(td) / "inputs"
        out.mkdir()
        _write_inputs(src, out)
        _rename_noreplace(out, target)
    return target / "intake.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_folder", help="existing original lockbox example fixture")
    parser.add_argument("input_folder", help="new artist inputs")
    parser.add_argument("output_folder", help="new registered rig asset set")
    args = parser.parse_args()
    p = make_inputs(args.source_folder, args.input_folder)
    print(json.dumps(intake(p, args.output_folder), indent=2))
