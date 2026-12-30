# Register an independent character drawing

Artists often draw an alternate expression or hand pose in a different crop,
size, or rotation from the canonical character sheet. Animei's exposure and
rig tools intentionally expect full-canvas registered PNGs. This tool helps
prepare an independent drawing without modifying the original.

`anime_engine.registration` uses **explicit matching landmarks provided by the
artist**. It calculates a positive-determinant similarity transform: uniform
scale, in-plane rotation and translation. It does not mirror, shear, warp,
recognize anatomy, guess missing parts, generate a character or redraw a pose.
Three or more well-spaced, non-collinear matching points are preferable.
Two distinct points determine a fit but cannot independently establish that
all anatomy matches or detect a wrong/reflected drawing across their line.

## Specify correspondence

Save a neutral reference PNG and the independently drawn PNG beside a small
JSON specification. Points are continuous `[x,y]` pixel coordinates on their
respective art (origin top-left, x right, y down). Select actual shared
registration points, such as outer eyelid corners and a mouth center guide,
not landmarks that genuinely move between the two expressions.

```json
{
  "version": 1,
  "reference": "reference.png",
  "drawing": "artist-crop.png",
  "max_error_px": 1.5,
  "anchors": [
    {"id": "left-eye", "source": [42.0, 38.0], "target": [195.0, 330.0]},
    {"id": "right-eye", "source": [166.0, 38.0], "target": [443.0, 330.0]},
    {"id": "mouth-guide", "source": [104.0, 90.0], "target": [319.0, 434.0]}
  ]
}
```

The example values illustrate a 2× scale and translation. Replace with
measurements from your actual artwork. `inspect` checks the input, measured
landmark fit and conservative transformed alpha bounds without writing files:

```sh
python -m anime_engine.registration inspect renders/character/registration.json
```

If a landmark disagrees with the rest, fix its correspondence or redraw the
variant; don't simply raise the tolerance to hide incorrect registration.
For accurate matching, the residual should be small relative to the face size.

## Export and use the registered cel

```sh
python -m anime_engine.registration align renders/character/registration.json --out renders/character/registered
```

Open `registered/review.png`. The reference and overlay show the target
landmarks in mint and fitted locations in gold. The overlay intentionally
shows the old expression and new drawing together to let an artist inspect
alignment. The third panel shows only the registered drawing. The numbered
landmarks correspond to the entries in `registration.json`, which records the
source-to-canvas affine matrix, scale, rotation, translation, elementwise
point errors, RMS and maximum residual, geometric alpha bounds and actual
raster alpha bounds. `registered/aligned.png` is the full-resolution RGBA
artwork, **without review labels or reference art**. The original PNGs and
specification remain untouched.

Use this aligned file as a full-canvas asset in an exposure sheet or a rig's
registered drawing channel. The original fictional explorer example supplies
an independent expression drawing, transformed into a cropped `350×240`
coordinate system to exercise registration onto its detailed `640×800`
portrait. Both pupils look in the same direction and facial outlines, hair,
wardrobe and accessory registration remain unchanged. All artwork is locally
created by the example (no downloads or model dependency).

```sh
python -m examples.registration_portrait_demo renders/explorer
python -m anime_engine.registration align renders/explorer/registration.json --out renders/explorer/registered
python -m anime_engine.exposure_sheet retime renders/explorer/shot-exposure.json --track expression --exposure 1 --hold 14 --out renders/explorer/retime.json
python -m anime_engine.exposure_sheet compile renders/explorer/retime.json --out renders/explorer/scene.json
python -m anime_engine.exposure_sheet preview renders/explorer/retime.json --frame 24 --out renders/explorer-curious.png
python -m anime_engine render renders/explorer/scene.json --out renders/explorer-reaction.mp4
```

This actual animator edit shortens the neutral hold and lengthens the
registered expression hold without changing the overall shot length. The
example includes a pristine canonical expression for objective calibration;
production use does not require such a ground-truth overlay. It does not
require a reference animation, AI-generated art, or source images sent to a
service. Use only authorized artwork.

## Bounds and limitations

- 2–16 unique corresponding landmarks; per-landmark default maximum error
  1.5 px (0–32 explicitly allowed). A degenerate landmark cluster, a fit
  outside scale 0.25–4, or residual exceeding the requested tolerance is
  rejected. The transform never reflects and scales both axes uniformly.
- Ordinary local single-frame PNG files only, each at most 32 MiB,
  16–3,840 pixels per dimension, 16.7 million pixels per asset and 24 million
  combined input pixels. Paths must be normalized, inside the specification
  directory, without symlink aliases. Inputs are decoded, and source identity
  and modification stamps checked during validation/export. Do not edit them
  concurrently. There are no directory scans or remote requests.
- Transformed nontransparent geometric bounds must fit inside the reference
  canvas. This conservative rectangular check may reject some valid rotated
  artwork near an edge, rather than silently crop. Bicubic resampling can
  alter edge pixels and color slightly; this is not a pixel-identical resize
  when scaling/rotation is applied. Integer translation can be exact.
- The aligned PNG, review and report are staged together and atomically
  published into a new folder only, using the local Linux no-replace directory
  operation. Existing files are not deleted or replaced. No private asset
  data is embedded beyond selected artwork and local relative filenames.
- Landmark residual measures consistency of the supplied coordinates, **not**
  aesthetic quality or complete anatomical correctness. The original test is
  a held expression change, not proof of smooth full-body acting. Review
  registration visually, correct any anatomy mismatch in the original drawing,
  and inspect normal decoded motion before a production release.
