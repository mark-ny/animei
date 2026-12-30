# Registered articulated part authoring

A rig part library prepares independently drawn, full-canvas artwork for
Animei's normal articulated scene controls. The artist chooses each pivot,
parent-child connection, logical part, source drawing, and optional manually
drawn expression or hand variants. The tool validates registration before
animation, then compiles a normal Scene with editable control hierarchy, depth
order and optional held-cel in-betweens. It does **not** guess anatomy, perform
automatic rigging, stretch a pose into different artwork, or infer speech.

## Specify control pivots and adjacent drawing anchors

All pivot and anchor coordinates are measured on the same full reference
canvas. Draw parts on transparent full-canvas PNGs without independently
cropping borders. If an artist supplies a separate crop, run registration
first. A small example contains one upper-arm control and its forearm child:

```json
{
  "version": 1,
  "canvas": {"width": 640, "height": 800, "fps": 24, "frames": 96},
  "controls": [
    {"id": "shoulder", "pivot": [390, 282]},
    {"id": "elbow", "pivot": [429, 365], "parent": "shoulder"}
  ],
  "parts": [
    {"id": "upper-art", "drawing": "upper.png", "control": "shoulder", "anchors": [
      {"id": "shoulder-anchor", "point": [390, 282], "control": "shoulder"},
      {"id": "elbow-proximal", "point": [429, 365], "control": "elbow"}
    ]},
    {"id": "lower-art", "drawing": "lower.png", "control": "elbow", "anchors": [
      {"id": "elbow-distal", "point": [429, 365], "control": "elbow"}
    ], "variants": [{"id": "half", "drawing": "lower-half.png"}]}
  ],
  "draw_order": ["upper-art", "lower-art"]
}
```

The controls use a pivoted identity transform in the rest position. The
compiler checks this using the actual engine's `world_matrices`. Adjacent
part drawings can declare the same elbow/wrist pivot from both sides, so an
artist catches registration mismatch before posing. Anchor coordinates tied
to a control must match its pivot within the specified `max_error_px` (default
0.75 pixels); the report lists the numerical error and its control relationship
(own, direct child or reference). An unbound anchor may be an artwork guide.
Each visible anchor is sampled on its own drawing, including every variant;
alpha below 16/255 fails. Set `visible:false` only for a deliberate invisible
pivot guide. Artist-supplied per-variant `anchors` overrides map existing anchor
IDs to measured alternate `[x,y]` points; any bound control tolerances still
apply. No implicit crop, resize or inferred anchor positions are performed.

When rotating a parent and direct child at the registered pivot without
independently translating the child away, their declared joint points move
together. The actual shape must still be drawn with enough local overlap around
the joint; point alignment cannot ensure visually seamless sleeve, skin,
hair, or garment motion across arbitrary rotation ranges. A reference-only
anchor checks a rest coordinate, not a dynamic attachment guarantee.

## Prepare the original separated explorer

The ordinary original explorer illustration now has independent upper-arm,
lower-arm and hand PNGs, with relaxed/half/open hand drawings sharing the
same wrist anchor. The face/hair base, gaze/blink drawings, separate brows,
and authored A–H/X mouth drawings retain the canonical character design. The
mouth variants are **authored drawing assets only**, not recognized speech
cues. Actual dialogue animation requires your authorized recording and a
separate real cue process.

```sh
python -m examples.articulated_explorer_demo renders/articulated-explorer
python -m anime_engine.rig_parts validate renders/articulated-explorer/rig-parts.json
```

The example creates `rig-parts.json`, full registered PNGs, a compiled neutral
`explorer-scene.json` and an optional `variant-plan.json` that demonstrates
manual held drawing in-betweens. In the variant plan, `base` means the part's
main artwork; switch at integer frame indices beginning at zero:

```json
{"version": 1, "cels": {"hand-art": [
  {"frame": 0, "variant": "base"},
  {"frame": 20, "variant": "half"},
  {"frame": 24, "variant": "open"},
  {"frame": 56, "variant": "half"},
  {"frame": 64, "variant": "base"}
]}}
```

A plan can also supply a complete alternate `draw_order` that changes depth
non-destructively for this compiled rig. Each selected variant retains its
own logical part's control, registration and depth. Existing artist notes and
source art can live alongside the specification; no source drawing is changed.

```sh
python -m anime_engine.rig_parts compile renders/articulated-explorer/rig-parts.json --plan renders/articulated-explorer/variant-plan.json --out renders/articulated-explorer/variants-scene.json
python -m anime_engine preview renders/articulated-explorer/variants-scene.json --frame 26 --out renders/explorer-open-hand.png
```

Animate a new copy of the compiled Scene with the normal articulated control,
keyframe and acting tools. The separate arm controls can rotate at shoulder,
elbow and wrist while their shared pivots remain registered. The eye/brow/mouth
and hand changes are authored held cels, not automatic morphing. Review the
full motion, joints and hand silhouettes at intended key poses.

## Bounds and limitations

- 1–32 controls, 1–64 parts and at most 100 total scene nodes; no unknown or
  cyclic parents. Each part supports up to 16 anchors, 32 alternative
  drawings and 1,000 explicit variant frame entries. Draw order includes every
  part exactly once. Integer FPS 1–60 and total 300 seconds/18,000 frames.
- All PNGs are explicit ordinary single-frame local files, no symlinks or
  traversal, full matching canvas registration. Normal engine file/image and
  64-million cumulative unique drawing pixels limits apply. Files are decoded
  one at a time during validation, stamps checked before publication. Reopen
  the specification after making source edits; avoid concurrent edits.
- Strict bounded 1-MiB JSON. Output is a validated normal Scene atomically
  saved as a new JSON beside the source art (never overwrites). No network,
  arbitrary script execution, or external dependencies beyond the engine.
- A matched pivot checks alignment of the artist's declared coordinate, not
  automatic anatomical correspondence. Visible-alpha tests check material is
  present at that coordinate, not interpenetration, garment deformation or
  animation quality. The original explorer is stylized articulated artwork;
  professional production still needs deliberate performance, visual review,
  joint cleanup where necessary, and verified full render.
