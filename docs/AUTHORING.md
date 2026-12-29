# Drawing and named-layer rig authoring

Animei is an agent-first raster/sprite workflow, not a desktop painting program.
Keep source artwork in JSON or your drawing editor and use the included tool to
turn an editable layer stack into a scene without re-drawing your character.

## Pressure-sensitive ink (v0.3)

Each layer may use a new shape type `brush` beside the existing shapes:

```json
{
  "type": "brush",
  "stroke": "#252946",
  "width": 18,
  "smoothing": 1,
  "points": [[20, 50, 0.12], [42, 36, 0.8], [75, 48, 1], [100, 58, 0.05]]
}
```

Coordinates are canvas pixels. Pressure in [0,1] multiplies the full brush
diameter. Pressure 0 is a pointed end; a single positive-pressure point is a
round stamp. Give the brush progressively spaced points along a curve for
natural line weight. Pressure and center position interpolate linearly between
samples; it is not a physical pen simulation. Optional integer `smoothing`
(0 = original stroke, 1 = gentle, 2 = rounder) smooths both the centerline and
pressure by corner cutting. The first and last samples remain unchanged, and
convex interpolation avoids radius overshoot. Sharp intentional corners should
use 0 or separate strokes; this is not an automatic anatomical cleanup tool. Color may include alpha (e.g.
`#25294680`): one stroke is composited once, so a joint or revisited point
doesn't become darker by accident. Separate strokes do accumulate ink. Each
stroke rasterizes circles joined by their tangent edges, then the layer is
downsampled using Lanczos. Use 3x or 4x supersampling for high-quality linework
within the paint pixel budget. The editable pressure points remain in the
source JSON; OpenRaster stores separate raster layers, not vector stroke data.

## Paint-time alpha clipping

Use an earlier uniquely named layer as a silhouette for shading, highlights or
textures. This adds editable source layers rather than destructively redrawing
the character outline:

```json
{
  "layers": [
    {
      "name": "Coat",
      "shapes": [{"type": "ellipse", "fill": "#6997B0", "box": [40, 30, 200, 180]}]
    },
    {
      "name": "Coat Shade",
      "clip_to": "Coat",
      "shapes": [{"type": "rect", "fill": "#29496366", "box": [140, 20, 240, 200]}]
    }
  ]
}
```

`clip_to` multiplies the source layer's alpha by the named layer's already
clipped alpha after antialiasing. Transparent areas cannot receive paint; partial
alpha softly attenuates the result. References must be backward, exact and unique
to avoid dependency cycles or ambiguity. Clipping uses the mask's alpha even when
that mask is hidden (useful for invisible matte layers). Visibility controls
whether the layer itself contributes to the final image.

This clip is evaluated during **paint**, then exported as its own standard
alpha-over raster PNG and OpenRaster layer. The JSON remains separately editable.
Repainting after changing the matte regenerates the clipped layers. It is not a
live animated clip in the scene renderer or a portable nonstandard ORA mask.
To keep shading registered during animation, attach both the base and clipped
paint to the same rig control (as the included Coat and Coat Shade do). If the
base is deformed separately, pre-author matching cels or render masks before
export; independent live mask/mesh interaction is not yet supported.

## Build and preview the included original art study

Run from the repository root, with Pillow installed:

```bash
python -m anime_engine paint examples/authoring/art.json --out ./art-study
python -m anime_engine.authoring ./art-study/layers.json --spec examples/authoring/rig.json
python -m anime_engine validate ./art-study/scene.json
python -m anime_engine preview ./art-study/scene.json --out ./art-study/preview.png
```

Open `art-study/artwork.ora` in a compatible editor to edit the separate
backdrop, coat, clipped coat shade, neck, face, hair and forearm. The neutral artwork is a small
functional proof of the new primitives, not a quality benchmark for a full
anime production. To use an artist-authored OpenRaster instead, run
`python -m anime_engine ora-import artwork.ora --out ./imported`, then point
the authoring command to `./imported/layers.json`.

## Explicit named-layer controls

```json
{
  "controls": [
    {"id": "body control", "pivot": [256, 395]},
    {"id": "head control", "pivot": [256, 322], "parent": "body control"}
  ],
  "attachments": {
    "Coat": "body control",
    "Face": "head control",
    "Hair": "head control"
  }
}
```

Every control is an asset-free transform whose pivot is in the original
canvas coordinate space. The generated scene places the control's transform
x/y at its pivot, so the initial world matrix is identity and artwork stays in
place. Nested controls inherit parent movement. Attachments use exact original
layer names (case-sensitive, including imported group prefixes). Unattached
layers remain on the canvas in original draw order. The tool preserves the
original visible/hidden state, alpha, layer order and full-canvas registration
from paint or standard alpha-over ORA import. Use a non-transparent scene
background in JSON when you want one.

Use `--fps 24 --duration 3` to set timing. Add keyframes to the relevant
control in the generated JSON, e.g. on the head control:

```json
"keyframes": [{"t": 0.6,"rotation": -6},{"t": 1.2,"rotation": 5},{"t": 2,"rotation": 0}]
```

Add `--out rig.json` for another name. Output must be a new JSON alongside
the artwork manifest. Omit `--spec` to get a plain scene from the layers.
A duplicate name, unknown attachment, invalid cycle, incompatible asset format
or outside-project asset is rejected before the scene is published. The normal
scene validator is used, and existing artwork and scene files are not
overwritten.

Limitations: you still choose the pivots, layer separations, topology, weights,
mouths and acting; no automated anatomy detection or mesh fitting. Named
artwork must have unique names and full-canvas PNG registration. For small
devices, keep the number of layers and canvas size modest. Brush pressure input
is bounded to 4096 source samples per stroke, up to 16384 generated samples
after smoothing. Each layer has cumulative raster-area and 262144-sample
work budgets. Non-standard ORA blend modes and opacity groups remain unsupported by
the existing importer. For this proof the face and hair move as a whole;
separate mouth cels and speech timings should be supplied through the existing
mouth cue workflow for real dialogue.
