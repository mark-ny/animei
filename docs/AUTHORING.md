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

## Semantic landmarks and foreground ordering

For a hand holding a prop, paint separate transparent layers for the palm,
rear fingers, prop and foreground thumb/fingers. Avoid baking the whole grip
into one sprite; independently rotating the prop will otherwise expose a
cut-out or leave painted shadows on the wrong object. Name the relevant
controls and mark the precise contact in the artwork's canvas coordinates:

```json
{
  "controls": [
    {"id": "wrist", "pivot": [320, 170]},
    {"id": "pen", "pivot": [234, 115], "parent": "wrist"},
    {"id": "thumb", "pivot": [277, 138], "parent": "wrist"}
  ],
  "attachments": {
    "Palm": "wrist",
    "Back Fingers": "wrist",
    "Pen": "pen",
    "Thumb Foreground": "thumb"
  },
  "landmarks": [
    {"id": "pen_tip", "point": [164, 209], "parent": "pen"},
    {"id": "pen_grip", "point": [234, 115], "parent": "pen"},
    {"id": "finger_contact", "point": [234, 115], "parent": "thumb"}
  ],
  "draw_order": ["Desk", "Notebook", "Cuff", "Palm", "Back Fingers", "Pen", "Thumb Foreground"]
}
```

The optional `landmarks` array creates invisible, asset-free v1 scene nodes
with the specified local origin. The parent must be one of the explicitly
declared controls. Each marker ID must be unique across controls, layers and
other landmarks. Their point is in original art canvas coordinates, **not**
a displacement relative to the control's pivot. At rest the full-canvas
control matrices are identity. During animation, each landmark inherits
its parent's world transform, so its world origin represents its moved point.
Unlike art controls, markers use zero pivot. Inspect marker positions in
Python or using the existing scene pose CLI:

```python
from anime_engine.core import Scene

s = Scene("grip-motion.json")
world, _ = s.world_matrices(0.5)
pen_tip = world["pen_tip"][4:6]
grip = world["pen_grip"][4:6]
finger = world["finger_contact"][4:6]
```

Coordinates are scene pixels before the camera. The landmark is not paint or
debug ink. It doesn't mask the image or participate in automatic collision
solving. Use the points for measuring attachment alignment and planning authored
poses or applicable IK constraints. Controls and landmarks count toward the
existing 100-layer scene limit.

Optional `draw_order` is an exact permutation of **all** original artwork
layer names, back to front (even hidden artwork). It changes only the generated
scene's z ordering, never the ORA or individual painted PNGs. Omit it to
preserve the manifest order. The grip example deliberately places the pen
between the rear fingers and the foreground thumb; this creates the
overlap using real separate alpha-over layers, rather than a flattened fake
shadow. A marker does not render or alter the depth order.

### Original hand-and-pen proof

```sh
PYTHONPATH=. python examples/make_hand_demo.py renders/hand-grip
python -m anime_engine validate renders/hand-grip/grip-motion.json
python -m anime_engine preview renders/hand-grip/grip-motion.json --frame 6 --out renders/hand-grip/preview.png
python -m anime_engine render renders/hand-grip/grip-motion.json --out renders/hand-grip/grip-proof.mp4
```

Open the generated `artwork.ora` to edit the seven separate raster layers or
modify `examples/hand_grip/art.json` to edit the original shapes. Re-run into a
new directory to avoid overwriting. The two-second original artwork study
has a wrist gesture and small pen rotation about the grip; the grip and
finger landmarks stay coincident during the gesture. It teaches grip
registration and depth, not handwriting or anatomical simulation. For a hand
opening, rotating edge-on or exchanging a prop, author matching new poses/cels
and shot-specific depth orders. Dynamic z, animated masks and actual finger
collision constraints are not part of this offline authoring feature.

## Named expression and cel tracks

Author a visible default drawing and hidden alternate drawings in the same
full-canvas paint/ORA layer stack. Keep their registration identical. An eye's
half-closed and shut drawings are real artwork, not an opacity fade over an
open eye. A brow, hand pose or other discrete expression uses the same
mechanism. Add a `cel_tracks` map to the existing rig spec:

```json
{
  "controls": [{"id":"head","pivot":[256,322]}],
  "attachments": {"Left eye open":"head"},
  "cel_tracks": {
    "Left eye open": [
      {"frame":0,"layer":"Left eye open"},
      {"frame":14,"layer":"Left eye half"},
      {"frame":15,"layer":"Left eye closed"},
      {"frame":17,"layer":"Left eye half"},
      {"frame":18,"layer":"Left eye open"}
    ]
  }
}
```

The primary named layer must be visible. The first entry must use that
drawing at frame zero. Subsequent entries use exact, strictly increasing
integer frame indices before the final scene frame count; each drawing
holds until the next entry, with no interpolation. At 24 fps this example
shows the half-closed drawing for one frame, the closed drawing for two
frames, the half-closed drawing for one frame, then opens again. Keep
variants hidden, with the same layer opacity as the primary, and do not
attach them independently. A variant belongs to one track only; use a
separate named alternate for each independently moving part. All original
layers remain separately editable in the source stack and OpenRaster.
If `draw_order` is present, it still lists every original name exactly
once; variants inherit the primary's z position rather than changing depth.

The authoring compiler creates one scene layer with held `cels`; consumed
hidden alternatives become relative asset references instead of separate
scene nodes. The primary keeps its parent, transform, opacity and z. A
separate eyebrow channel or mouth expression channel can have its own
schedule, with artwork layers above and below unaffected. There are at most
1,000 entries per track, and the original total layer/asset budgets still
apply. The engine validates the generated scene before publishing it. It
neither modifies imported PNGs nor rewrites the source ORA.

### Face expression proof

```sh
PYTHONPATH=. python examples/make_face_cels_demo.py renders/face-cels
python -m anime_engine validate renders/face-cels/face-motion.json
python -m anime_engine preview renders/face-cels/face-motion.json --frame 16 --out renders/face-cels/blink.png
python -m anime_engine render renders/face-cels/face-motion.json --out renders/face-cels/face-proof.mp4
```

The 3-second, 24 fps original character art study reuses the neutral ink
study identity with separately drawn left/right open, half and closed
eyelids, independently moving eyebrows and rested/smiling mouth cels. It
includes a blink, small head tilt, smile and a wink. These are authored
expression drawings, not an automatically inferred animation, speech
recognition, phoneme lip-sync or studio-quality benchmark. Use the existing
Rhubarb mouth-cue workflow for dialogue. When using a separate blink-specific
compiler, start from static primary artwork instead of overriding an already
authored eye cel schedule.
