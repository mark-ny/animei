# Explicit local artist artwork intake

Use this standalone workflow when an artist has **separately exported cropped PNG drawings or individually named flat OpenRaster layers**, and wants a new coherent Animei asset set rather than manually padding every drawing to the canvas. It complements the existing [registered artwork editor handoff](REGISTERED_ORA.md), full-canvas `authoring` rig compiler, artist landmark registration and pose atlas. It does not infer offsets, generate drawings, infer anatomy, rescale, rotate or deform artwork, or act as a desktop painting app.

## Define the new rig

Place the specification alongside the explicitly selected source files (or in a parent directory with normalized relative paths to them). Example:

```json
{
  "version": 1,
  "canvas": {"width": 1080, "height": 1920, "fps": 24, "duration": 2},
  "drawings": [
    {"id": "jacket", "source": {"path": "jacket-crop.png"}, "offset": [260, 910]},
    {"id": "hand-rest", "source": {"path": "paint.ora", "layer": "Rest hand"}, "offset": [0, 0]},
    {"id": "hand-grip", "source": {"path": "paint.ora", "layer": "Grip hand"}, "offset": [0, 0]}
  ],
  "controls": [
    {"id": "body", "pivot": [540, 1120]},
    {"id": "wrist-control", "parent": "body", "pivot": [825, 1470]}
  ],
  "layers": [
    {"id": "jacket-art", "drawing": "jacket", "control": "body"},
    {"id": "hand-art", "control": "wrist-control", "cels": [
      {"frame": 0, "drawing": "hand-rest"},
      {"frame": 24, "drawing": "hand-grip"}
    ]}
  ],
  "anchors": [
    {"id": "wrist-pin", "layer": "hand-art", "point": [825, 1470]}
  ],
  "review_frames": [0, 23, 24, 47]
}
```

```sh
python -m anime_engine.asset_intake intake intake.json new-registered-set
python -m anime_engine validate new-registered-set/scene.json
```

All coordinates are in **pixel space**, not normalized coordinates. The integer drawing offset places the top-left source pixel in the target canvas for a PNG. For an ORA layer, it is an explicit *additional* translation to the exact layer's original x/y offset, not a replacement. Inspect the source offset and resulting effective offset in the report. The target canvas and draw order are explicit; logical layers in the specification are back-to-front. Visibility/opacity are explicit logical layer decisions (default opacity 1); source ORA visibility and opacity are retained as metadata, not silently inferred into the scene. This permits choosing previously hidden artist variants in held-cel slots. Control pivots are explicit canvas coordinates with optional parent controls; the existing rig authoring compiler supplies identical bind transforms, not automatic joint animations.

Optional anchors are strict **artist-provided acceptance checks**, not guessed anatomy. An anchor point must lie within a 3x3 interior pixel neighborhood with minimum alpha at least `min_alpha` (default 128) in every distinct drawing bound to that logical layer. A failed required pin rejects the candidate before output publication so the artist can adjust the declared coordinate/offset or source art. Pins on attached layers also become real null landmarks parented to the chosen control. Unattached layer pins are checks only. This is separate from the inspector's advisory weak-pin display. Completely transparent art requires explicit `"allow_blank": true` and cannot satisfy an opaque anchor.

Each source image is placed by exact RGBA integer pixel copy onto a new full-canvas PNG; no rotation/resizing/alpha blending or source in-place edit. Nontransparent clipping is refused, while empty transparent margins may extend outside the destination. Raw alpha bounds, registered bounds, SHA-256 fingerprints, the exact source-member selector and offset are retained. Ordinary single-frame PNG inputs support standard Pillow PNG modes converted to RGBA; an ORA is deliberately restricted to a uniquely named **flat normal alpha-over stack**, no nested groups or unsupported compositing. It reads the specifically selected PNG members (never extracts arbitrary ZIP paths). For grouped ORA art, explicitly export/flatten the chosen layers in the source editor or use the separate existing ORA import workflow before intake.

The new local folder contains:

- `assets/*.png`: registered full-canvas drawing bank.
- `layers.json`: existing full-canvas authoring manifest; `rig.json`: corresponding controls, attachments, landmarks, draw order and held-cel track recipe.
- `scene.json`: actual validated scene compiled by the existing authoring tool, with optional explicit scene background (default transparent).
- `asset-intake.json`: exact spec and selected file/member fingerprints, source dimensions/offset/opacity/visibility (where applicable), normalized asset and RGBA hashes, logical bindings/slots, registration checks, scene hash, actual frame RGBA hashes/active drawings, and preview/report fingerprints.
- `intake-preview.png`: actual evaluated scene frames at chosen review samples, not a source mock-up; overlays show the explicit static bind pivots and anchors.

After intake, inspect the resulting scene and select specific editable drawings using the [asset inspector](ASSET_INSPECTOR.md) or export full-canvas selected layers with the existing registered ORA exporter. A revision still must preserve exact alpha or use the separate explicit geometry revision tool. The intake does not perform in-place paint editing or animate controls itself.

## Original lockbox demonstration

Generate the existing locally authored lockbox fixture if needed:

```sh
python -m examples.lockbox_insert_demo lockbox-original
python -m examples.asset_intake_demo lockbox-original lockbox-transfer-inputs lockbox-registered
python -m anime_engine validate lockbox-registered/scene.json
```

The example creates new, deterministic original input paint files: an opaque tabletop and trimmed transparent shadow PNG, plus a flat ORA with four selected trimmed case/bezel/rotor drawings, one hidden case variant, and an unselected swatch. It uses explicit small positive/negative placement corrections to restore the artist's existing native registration. The resulting prop-only tableau (intentionally without the earlier moving arm) has independent case/dial controls, one held case-art cel channel from clean to engraved at frame 24, three explicit anchor landmarks, and exact source pixels. The visible star and mild metal-wear difference is a chosen paint variant, **not** an automatic animation or a new professional artwork generator. The demonstration uses the original existing local art only.

Repeat the standalone intake against the freshly created specification to reconstruct a second independent registered set:

```sh
python -m anime_engine.asset_intake intake lockbox-transfer-inputs/intake.json lockbox-registered-copy
python -m anime_engine.asset_inspector inspect lockbox-registered/scene.json lockbox-art-inspection \
  --frame 24 --layer case-art --layer bezel-art --layer dial-art --handoff
```

No external model, downloaded tool, private/user-canonical art, or desktop editor usage is claimed.

## Bounds and safety

Fresh target directories must not exist. Specification and selected source paths are local normalized relative files, resolved through the existing contained-file reader; symlinks, absolute/escaping paths, unsafe archive members and DTD/entities are rejected. Source spec JSON is bounded to 512 KiB, selected source bytes to 128 MiB, ORA archive/unpacked bounds to existing 64 MiB and 256 entries, and flat layer names to 64 unique entries. XML is limited to UTF-8. Up to 32 selected drawings, 24 logical layers, 48 explicit controls, 32 explicit anchor IDs, and 1,000 held slots per cel channel are allowed, subject to the existing scene authoring total layer/decoded-pixel budgets. Source and destination full-canvas pixel budgets are each bounded by the engine. Up to six review frames are evaluated within a 48M review pixel budget. The report is bounded to 2 MiB.

The tool reads explicit inputs only, renders from newly generated staged assets, rechecks source bytes before publication, validates the actual compiled scene, and atomically publishes the fresh directory via existing Linux exclusive rename. A failed source, registration, binding, validation or preview leaves no new destination. Original artist files remain unchanged. Source fingerprint records help detect accidental revision mismatch; they are not identity signatures or proof of authorship.
