# Explicit seeded ink-and-paint regions

Animei's declarative `paint` draws paths, pressure strokes and layer clips. The
native ink workflow re-renders explicit paths at a registered resolution. This
tool solves a different, practical raster-artist job: select enclosed areas in
an existing transparent line drawing, assign reusable palette names, and export
separate color masks without flattening or repainting the original line layer.
It neither generates convincing artwork automatically nor detects semantic
objects. An artist must choose seeds and check the result.

## Make a local coloring recipe

Export a **transparent, single-frame PNG** of the original line drawing,
with opaque or translucent strokes and empty interiors. Do not flatten it
against opaque white paper. Save a small JSON beside that file:

```json
{
  "version": 1,
  "ink": "lineart.png",
  "threshold": 128,
  "gap_close": 0,
  "underpaint": 2,
  "palette": {
    "brass": [219, 184, 113],
    "glass": [24, 71, 84]
  },
  "regions": [
    {"id": "frame", "seed": [290, 600], "color": "brass"},
    {"id": "window", "seed": [430, 740], "color": "glass"}
  ]
}
```

Coordinates are integer source pixels, not normalized points. Each seed must
be inside a distinct region; palette colors are opaque RGB triples. IDs use
lowercase letters, digits, underscores and hyphens, starting with a letter.
The operation uses 4-connected scanline filling. Pixels with line alpha at or
above `threshold` are barriers. A selected component that reaches **any**
canvas edge is rejected (including an accidental gap in the outline); seed
on a line or another selected component is rejected. Unselected components
stay empty, so intentionally transparent holes are possible.

Optional `min_area` and `max_area` on each region constrain the number of
connected interior pixels. If the artist wants to temporarily close tiny
gaps, set `gap_close` explicitly to 1 or 2 pixels. This uses morphological
closing only in the barrier map, never changes the original line drawing, and
reports added virtual pixels as `virtual-gap-repairs.png`. Inspect those
pixels: the artificial gap is not automatically re-inked. A virtual closure
can change intended connectivity, so choose it carefully.

`underpaint` (0–3 pixels, default 1) grows fill a little under the **original**
ink barrier to reduce pale seams at anti-aliased boundaries, never into the
neighboring unselected interior or a virtual-only repaired gap. When two
underpainting masks meet in the original barrier, earlier ordered regions
claim shared ink pixels first. The original ink itself always composites above
all paints.

Optional `"matte": "silhouette.png"` is another same-size PNG with an
explicit **alpha** silhouette approved by the artist. Only its alpha channel
is used; opaque grayscale is not a transparency mask. The final fill
coverage is multiplied by the matte. This preserves partial coverage at the
allowed boundary and does not color areas where the matte is transparent.
It does **not** erase or clip source ink, guarantee the total output alpha
equals the matte, or turn an intentionally open outline into a closed area.

```bash
python -m anime_engine.ink_fill recipe.json NEW_OUTPUT
```

The target must not exist. It is published atomically on Linux only after
the source is re-read and the recipe and artwork are validated. Source and
matte PNGs are local relative paths below the recipe directory, regular files
with no symlink components. The tool has no network actions or arbitrary
external input paths.

## Review and revise the paint

The output folder contains:

- exact original `source-ink.png` and optional `source-matte.png`;
- normalized `recipe.json`, `fill-report.json` with source fingerprints,
  area and coverage bounding boxes, exact mask SHA-256s and output hashes;
- `mask-ID.png` separate grayscale coverage and `fill-ID.png` same-canvas
  editable RGBA color layer for each selected component;
- `virtual-gap-repairs.png`, even when empty;
- `merged.png` transparent composite and standard layered `artwork.ora`
  (original ink above each independent named color layer).

Open the ORA in an editor supporting standard OpenRaster alpha-over layers,
or use Animei's existing ORA importer. Artists can paint on these layers;
they are independent artwork rather than a finalized rig. The fill tool
does not automatically import arbitrary artwork edits or relink a scene.

For a pure non-destructive colorway change, update only palette RGB values
in a fresh recipe. Pin `expect_ink_sha256` and, if used,
`expect_matte_sha256` from the prior report. For each region copy its
`mask_sha256` as `expect_mask_sha256`; also set min/max area to the
recorded `area` if desired. The command rejects drift rather than silently
filling a different component. Region SHA-256 hashes cover raw L-mode
coverage bytes in the reported canvas, not PNG encoding. Source and mask
fingerprints verify exact local data consistency, not a trusted signature.

Limits: 16–3840 pixels per side, max 4,194,304 canvas pixels, up to 32
regions and 48 million canvas×region pixels, 32 MiB per source PNG,
256 KiB recipe, 64 MiB ORA compressed and unpacked member bytes. Existing
Animei ORA layer limits apply. Transparent RGBA ink is the intended input;
neither luminance-dependent line detection nor tolerance-based RGB
flooding of a flattened colored image is performed. Large or intricate
drawings may require artist-directed component grouping and separate cels.
The compositor is standard alpha-over, not material lighting or physically
realistic shading. This is intentionally a flat-color animation pipeline
step, before shading, rigging, and motion.

## Reproducible original native example

```bash
python -m examples.ink_fill_lantern_demo NEW_DEMO
```

The example directly inks an original 1080×1360 stained-glass lantern with
two palette treatments (brass/teal and copper/rose), seeded enclosed frame,
pane, crescent, botanical ornament and rivet regions. It preserves the
same original line PNG, region geometry and image alpha, recolors distinct
areas, and verifies the actual dusk ORA through Animei's existing
OpenRaster importer; imported merged bytes equal the output raster. The
review sheet is made from the actual native output, not a separate mock-up.
The original art is stylized ornamental cel linework; the proof is a
repeatable artist coloring step, not a claim of studio-quality render.
