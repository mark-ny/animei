# Authoring and scene specification v1

All files are local to the scene directory, with relative paths. Each frame is rendered at timestamp `frame / fps`. Duration is quantized to the nearest integer number of frames.

```json
{
  "version": 1,
  "canvas": {"width": 720, "height": 1280, "fps": 30, "duration": 3, "background": "#10131c"},
  "audio": "voice.wav",
  "camera": {"keyframes": [{"t": 3, "scale": 1.07, "ease": "smooth"}]},
  "layers": [
    {"id": "actor", "pivot": [0, 0], "transform": {"x": 360, "y": 700}},
    {"id": "body", "parent": "actor", "asset": "body.png", "pivot": [250, 500], "z": 0},
    {"id": "eyes", "parent": "actor", "z": 1, "transform": {"x": -250, "y": -500},
      "cels": [{"t": 0, "asset": "eyes-open.png"}, {"t": 1.1, "asset": "eyes-closed.png"}, {"t": 1.25, "asset": "eyes-open.png"}]},
    {"id": "mouth", "parent": "actor", "z": 2, "transform": {"x": -250, "y": -500},
      "mouths": {"A": "mouth-A.png", "B": "mouth-B.png", "C": "mouth-C.png", "D": "mouth-D.png", "E": "mouth-E.png", "F": "mouth-F.png", "G": "mouth-G.png", "H": "mouth-H.png", "X": "mouth-X.png"},
      "cues": "cues.json", "cue_offset": 0}
  ]
}
```

- Coordinate origin is upper-left, x right, y down. A pivot is the point in the source sprite that maps to transform x/y in its parent. Rotation is degrees clockwise on screen. Parent layers may have no image and serve as joint transforms; parent cycles are rejected.
- Numeric channels are x, y, scale (uniform positive), rotation, opacity. Base transform defaults to identity. Keyframes specify time t in seconds and any subset of channels; duplicate times per channel are rejected. The destination key's easing governs interpolation to that key. Available: linear, smooth (smoothstep), ease-in, ease-out, hold.
- Draw order is ascending z (default list position), then list order. Parent and child opacities multiply. Group compositing is per-layer alpha, not Photoshop group effects.
- A layer may contain one raster asset, a held-cel array starting at zero, a complete mouth-variant map or no image (pivot). All mouth cels must have the same image dimensions and origin. Use transparent PNGs for separate sprite/body/eyes/mouth layers.
- Camera is a transform around the canvas center, plus translation in screen pixels. Keep it small for smooth staging.
- Mouth cues follow the Rhubarb JSON convention: `{"mouthCues":[{"start":0,"end":0.2,"value":"X"},{"start":0.2,"end":0.36,"value":"B"}]}`. Intervals are half-open, non-overlapping, sorted. Gaps select X; offset delays the entire track.
- For mouth artwork, use references to create A-H and X with consistent lip position, dimensions and lighting; use real phoneme timing for actual audio rather than volume-only opening. At 24 or 30 fps visually inspect short closures and gestures. The video proof must reflect actual audio; an arbitrary cue sequence is only a silent rig test.

## Independently animated alpha mattes

Clip a moving lighting sweep, shadow, color accent or texture to another
layer's current silhouette without baking the two artworks together.
The optional `alpha_matte` field names a drawable source layer in the same
scene. A matte may appear anywhere in the layer list; it is evaluated at
the current frame using its own sprite/cel/mesh, parent transforms, camera
and opacity. Only its **alpha** is used, not the color of its artwork.

For a hidden independent mask:

```json
[
  {"id":"rig","transform":{"x":360,"y":700}},
  {"id":"body","asset":"body.png","parent":"rig","z":1},
  {"id":"silhouette","asset":"body.png","parent":"rig","matte_only":true},
  {"id":"highlight","asset":"light-sweep.png","alpha_matte":"silhouette","z":2,
   "transform":{"x":80,"y":180,"opacity":0.8},
   "keyframes":[{"t":0,"x":80},{"t":1,"x":520}]}
]
```

The silhouette is independently editable and can use different artwork from
the visible character. It remains invisible in the final image, even during
a selective layer render, but is still available to mask the highlight.
Alternatively, reference the visible `body` layer directly (omit the separate
silhouette): the body keeps its ordinary draw order and remains visible.
Multiple target layers may reference the same source.

At each screen pixel the target's already transformed alpha is multiplied
by the matte's already transformed alpha, with integer
`floor(target_alpha * matte_alpha / 255)`. Target straight RGB is not
changed. Outside the matte's visible coverage (or when its opacity is zero)
the target contributes nothing. Overlapping layer colors otherwise composite
in the original z/list order. Both target and matte use their ordinary
parent/camera transforms and inherited opacity; shared parent opacity is
not special group opacity. A selective target render still evaluates its
matte even if the matte itself was excluded from visible layer IDs. This
is normal alpha clipping, not additive/screen lighting, a luma key,
blur, color grading, inverted or recursively stacked masks.

The target and source must both contain drawable artwork (asset, held cels,
mouth cels or an asset with mesh). The source must be a different existing
layer and may not have its own alpha matte. Nested/cyclic masks, pivot-only
sources, duplicate/missing references, nonboolean `matte_only`, unused
matte-only layers and matte-only targets of another mask are rejected.
At most eight different matte sources per scene; combined retained
screen-space matte patch area is capped at 16,777,216 pixels per frame.
A source is rasterized at most once per frame for matte/visible use;
clipping crops and modifies a separate patch, not the image or patch
cache. Default scenes without these fields retain their original
compositing behavior.

The optional fields are stored in scene JSON alongside the existing assets
and work through normal project, MP4, range preview, PNG sequence and
portable project bundle workflows. The compositor uses actual source
alpha, never estimates a silhouette from a photograph. Source assets
remain independent and editable.

Generate and render the original neutral HD moving-light diagnostic:

```sh
python examples/runtime_matte_demo.py renders/runtime-matte
python -m anime_engine render renders/runtime-matte/scene.json --out renders/runtime-matte/proof.mp4 --cache-mib 16
```

`unmasked.json` intentionally omits the alpha matte for a baseline comparison.

## Artist lighting and shadow blend modes

A drawable scene layer may optionally declare `"blend_mode"`:
`normal` (default), `multiply`, `screen` or `add` (saturating additive
color). Each acts on the already composed lower layers at that layer's
ordinary z/list-order position. It does not modify the source sprite,
change layer order, or alter a transform/rig.

```json
[
  {"id":"body","asset":"body.png"},
  {"id":"shadow","asset":"soft-shadow.png","alpha_matte":"body",
   "blend_mode":"multiply","transform":{"x":0,"y":0,"opacity":0.7}},
  {"id":"light","asset":"light-sweep.png","alpha_matte":"body",
   "blend_mode":"screen","keyframes":[{"t":0,"x":-100},{"t":1,"x":300}]},
  {"id":"glint","asset":"glint.png","alpha_matte":"body","blend_mode":"add",
   "transform":{"x":200,"y":100,"opacity":0.5}}
]
```

Multiply darkens by multiplying the source and backdrop color channels;
screen brightens by multiplying their complements and inverting the
result; add sums channels with saturation at 255. A source's actual
opacity and matte alpha control coverage. These are artist-style blend
functions in stored RGB channel space, **not** linear-light HDR or a
physically based lighting system. The layer blend mode never changes
its source or matte colors/alpha data.

For nonnormal modes, with unassociated colors Cb/Cs and normalized alpha
ab/as, the blended source-over result is defined by:

- ao = as + ab(1-as)
- co = (1-as)abCb + (1-ab)asCs + as ab B(Cb,Cs)
- output straight color = co/ao (when ao is nonzero)

Here B is the selected channel blend function. Integer arithmetic retains
the exact weighted premultiplied numerator until one half-up 8-bit
quantization for output alpha/color. This handles semitransparent
backdrops correctly, not just opaque canvases: where the backdrop alpha
is zero, a visible source is preserved unchanged; source alpha zero
leaves the backdrop untouched. Legacy `normal` still uses the original
Pillow source-over operation byte-for-byte. Choosing nonnormal blending
is explicit; it can differ from normal even on translucent layers.

Mattes apply **before** source-over blending, so the effect can be clipped
to an independently moving silhouette. A visible layer used as a
matte source contributes its own transformed alpha to the matte, not
the composite of layers beneath it; blend mode does not affect mask
evaluation. A matte-only layer may not have a nonnormal blend mode
because it is not composited. A pivot-only layer also cannot use a
nonnormal mode. Unknown modes, more than sixteen nonnormal layers and
more than 64 million cumulative nonnormal patch pixels per frame are
rejected. The compositor operates in bounded row blocks and keeps
the same independently authored RGBA source/cache patches immutable.

Normal/canvas-transparent rendering, scene/project MP4 and review ranges,
PNG sequence interchange and portable project bundles retain the scene
field. PNG output remains straight RGBA; ordinary MP4 has no alpha.
Selective layer previews compose only the selected visible source layers;
a blend layer on an empty transparent backdrop therefore appears in its
original color. This is not group isolation, a separate lighting pass or
a Photoshop document import.

Original neutral HD lighting diagnostic (three independent modes, live
alpha matte and moving camera):

```sh
python examples/layer_lighting_demo.py renders/lighting
python -m anime_engine render renders/lighting/scene.json --out renders/lighting/proof.mp4 --cache-mib 16
```

`normal.json` keeps the same artwork, motion and matte but uses only normal
alpha compositing so an artist can compare the actual blend-mode effect.

## Ink documents

```json
{
  "name": "Original character",
  "width": 540,
  "height": 960,
  "supersampling": 2,
  "layers": [
    {"name": "head", "shapes": [
      {"type": "ellipse", "box": [100,100,440,500], "fill": "#efbfa4", "stroke": "#182237", "width": 3}
    ]},
    {"name": "alternate-expression", "visible": false, "shapes": [
      {"type": "path", "commands": [["M",220,350],["C",240,370,280,370,300,350]], "stroke": "#182237", "width": 3}
    ]}
  ]
}
```

Shapes: ellipse, rect (optional radius), polygon/line (points), path (one subpath with M, L, C, Z); fill/stroke HTML color, width in pixels. Layers are bottom-to-top; visible false retains the sprite and ORA layer but removes it from the merged preview. PNGs include full transparent coordinates to keep alternatives aligned. Draw commands are limited to a single shape list, not yet brushes or general SVG semantics.

`macro-anime paint art.json --out ink` produces individual PNGs, `layers.json`, merged PNG and standard OpenRaster in a directory. Use a new output directory for a new artwork version. Render/preview output won't overwrite existing files.

## Version 0.2

See [RIG.md](RIG.md) for IK, bind pose, skin weights, morph targets, diagnostic commands, and OpenRaster import. Existing version-1 scenes remain supported.

## Quality checks

Inspect at actual screen aspect and mobile size. Work with three key poses and a real-speed 2–3 second motion proof. Correct contact, silhouettes, expression changes and hand/eye direction first. Have someone assess acting and timing, not just decode success. Ensure legal artwork/audio rights and verify the final audio/video with the human viewer. Never claim a demo is a full scene generation model.
