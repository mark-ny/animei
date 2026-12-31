# Registered cel lighting without growing a transparent silhouette

This is a local raster **pigment** workflow. Normal alpha-over colored light
layers can increase the coverage of an antialiased or translucent base, even
if a matte clips those light layers. Animei's existing paint clipping and
runtime composition are useful when that is intended. This tool handles the
different case where a drawing's silhouette and partial alpha must remain
exactly the same while an artist adjusts its shadow, key, reflected light
or hue.

It does not infer a light direction, solve a 3D surface, generate artwork,
or do photorealistic relighting. The artist draws the masks on the registered
canvas. Existing scene and rig assets are not overwritten.

## Artwork and recipe

Use a transparent base PNG and optional separate same-canvas original ink
PNG. Draw explicit grayscale masks (8-bit **L** PNG, black = no influence,
white = full influence) or transparent alpha masks (PNG with actual alpha,
not opaque grayscale). All inputs must be same registered canvas dimensions.
Save a JSON beside the artwork:

```json
{
  "version": 1,
  "base": "stone-base.png",
  "ink": "stone-ink.png",
  "lights": [
    {
      "id": "shadow",
      "mask": "shadow.png",
      "channel": "gray",
      "mode": "multiply",
      "color": [132, 117, 137],
      "strength": 186
    },
    {
      "id": "window-key",
      "mask": "window-key-alpha.png",
      "channel": "alpha",
      "mode": "tint",
      "color": [255, 214, 149],
      "strength": 132
    },
    {
      "id": "rim",
      "mask": "ink-rim.png",
      "channel": "gray",
      "mode": "screen",
      "color": [249, 192, 115],
      "strength": 143
    }
  ]
}
```

```bash
python -m anime_engine.cel_light lighting.json NEW_OUTPUT
```

IDs are distinct lowercase letters, digits, hyphens and underscores
(starting with a letter). RGB and strength are integers 0–255, including
0 strength for an intentionally inactive light. Each operation runs in
declared order on the current straight RGB (8-bit sRGB-style values, not
linear-light color management):

- `tint`: candidate RGB is the artist color.
- `multiply`: candidate RGB is per-channel Pillow multiply of current
  pigment and the artist color (usually shadow).
- `screen`: candidate RGB is per-channel Pillow screen (usually a
  reflected light or highlight).

The blend weight is the artist mask × strength (rounded to 8-bit).
It is zero where the base alpha is zero, so invisible original RGB is
not recolored. It is **not** multiplied by partial base alpha: straight
pigment changes while coverage, including partially transparent pixels,
stays exact. The tool resets the original alpha bytes on the resolved
pigment and composites the original separate ink above it. The final
composite alpha equals the ordinary base-plus-ink baseline at **every**
pixel, even if the ink itself extends beyond the base. Ink pixels are
not re-inked, reshaped or recolored. Overlapping light masks mix in order,
so rearranging them can affect colors. This is explicit cel color math,
not physically based optical energy or shadows.

## Review, re-edit, and re-bake

The fresh output folder includes exact source base/ink files and raw input
mask copies, normalized `mask-ID.png` grayscale coverage, effective
`weight-ID.png` and a report with input fingerprints, mask coverage
fingerprints, bounds, coverage counts, changed visible pigment pixels and
alpha fingerprints. Masks are allowed to extend outside the base, but
their weights there are zero and the report counts the nonzero mask pixels
outside. This is advisory, not auto artistic correction.

- `baseline.png`: original base plus optional ink.
- `lit-pigment.png`: new straight RGB with identical source base alpha.
- `merged.png`: actual visible output with original ink.
- `artwork.ora`: standard alpha-over editable OpenRaster with **visible
  resolved pigment and original ink**, plus **hidden source base and
  individually editable alpha masks**.

The ORA preserves standard layering, and the current visible composite
round-trips through Animei's existing ORA importer. Source masks are
represented in the ORA as white-alpha artwork, not as flattened paint
over the resolved pigment. To revise a mask, turn on just its hidden
layer in an editor, paint its alpha coverage, and export that same-canvas
PNG or use Animei's existing ORA import to recover the separate layer.
Restore the original visible bake before saving if you wish. Select
the exported alpha PNG in a fresh recipe with `channel: "alpha"`; for a
separately extracted grayscale L image use `channel: "gray"`. Re-run
the command to resolve new RGB and update the visible bake. The ORA does
**not** dynamically re-bake arbitrary mask edits in a third-party editor;
hidden mask edits alone do not alter the existing visible resolved
artwork. This explicit re-bake avoids falsely promising live alpha
locking through standard alpha-over layers.

Optional guard fields `expect_base_sha256`, `expect_ink_sha256` and per
light `expect_mask_sha256` pin exact source PNG bytes. Each light can also
pin `expect_coverage_sha256`, the normalized grayscale mask's raw bytes
within the reported canvas; that remains stable across an alpha-mask
ORA round-trip even if PNG encoding or hidden RGB differs. For a pure
color/strength revision pin **all** relevant source and mask fingerprints.
For an intentional mask edit approve the new mask bytes, leaving
unrelated masks pinned. Fingerprints are local consistency checks,
not authenticated signatures.

Output is a fresh, atomically published Linux directory; no source or
previous output is modified. All sources must be regular relative files
beneath the direct recipe directory, no symlink components. Inputs are
re-read immediately before publish. Limits: canvas 16–3840 pixels each
side and ≤4,194,304 pixels total; 1–12 masks, ≤48 million canvas×mask
pixels; ≤32 MiB per PNG and ≤96 MiB aggregate distinct file bytes;
≤256 KiB recipe, ≤64 MiB compressed and unpacked ORA member bytes.
Only explicit same-canvas single-frame PNGs are accepted, not arbitrary
layers, remote file URLs, source scripts, APNG or semantic mask detection.

## Reproducible source-only original architecture example

```bash
python -m examples.cel_light_observatory_demo NEW_DEMO
```

The native 1080×1440 original observatory arch is formed from individually
drawn stone wedges, occluding depth faces, raised stone trim, carved
keystone, weathered chips and authored plant silhouettes. No externally
provided art or resized raster source is used. The separately drawn
shadow, day key, rim and revised key masks demonstrate an intentional
color-light change. The direct native original base and ink are preserved
byte-for-byte across both grades. The arch's aperture is transparent.

The demonstration imports the first ORA via the existing importer and
checks every hidden mask's alpha. In a **new copy** of this generated
ORA, it then replaces only the hidden key mask with the independently
drawn revised right-directed mask (exactly one changed archive member);
the previous visible bake remains unchanged. It imports this edited copy,
selects its returned mask alphas, keeps shadow and rim coverage pinned,
and explicitly re-bakes a cooler moon grade with the new key. Both actual
visible composites round-trip through the existing ORA importer. The actual
`artist-review.png` and `detail-review.png` show the full asset and
registered detail, not a separate mock-up. This is a stylized cel
environment asset and artist lighting step, not a professional studio or
photorealistic material claim.
