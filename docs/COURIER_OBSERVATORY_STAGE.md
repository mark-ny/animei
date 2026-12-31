# Re-stage the original registered courier action

This native example is a bounded artist-facing **stage replacement**, not a
new motion engine or a claim of automatic environment synthesis. It expands
the earlier original courier place–release scene from a largely flat wall and
rectangular pedestal into a layered observatory ruin with a carved arch,
mountain opening, stone steps and flagstone floor. The character, filmed
camera, motion, sole/hand/prop registration, and original source drawings are
not altered.

## Generate a local original action and restage it

An example from the published original source chain:

    python -m examples.courier_pickup_demo ORIGINAL
    python -m examples.courier_refinement_demo ORIGINAL/courier-scene.json REFINED
    python -m examples.courier_identity_reink REFINED/courier-refined-scene.json IDENTITY
    python -m examples.courier_place_release_demo IDENTITY/courier-refined-scene.json ACTION
    python -m examples.courier_observatory_stage ACTION/place-scene.json OBSERVATORY

The command accepts an explicit native 1080×1920, 24 fps, five-second
local scene of the same original registered place action. It also accepts a
compatible separately compiled motion revision with the original stage layer
identities, the same capsule bind pivot [800,1316], ground shadow pivot
[420,1664], original static plinth and unchanged seat support at
[800,1350]. It does not retarget arbitrary imported projects or assume
the registration of another character. Original source assets are copied
with existing contained-source snapshot checks; the source directory is
never modified. Output must be fresh and is published atomically on Linux
after validation/review. No external services, private images or assets are
required.

The original place-scene.json and all its direct dependency bytes remain
in the fresh output independently of the new observatory-place-scene.json.
project.json points to the revised scene. The source action has no audio;
this example preserves its native silent timing rather than inventing audio.

## Stage composition and artist assets

- **Atmosphere:** original sky gradients, distant cloud curves, layered
  mountain/observatory silhouettes, small reflected moon and window details.
  The lighter aperture behind the original character's head improves
  separation without changing character pigments.
- **Architecture:** the previous original observatory path recipe is
  directly re-inked at native 1080×1920 at scale 1.27, translation
  [-90,-190]. This is not a resized low-resolution PNG. Its prior depth
  faces and stone trim are preserved as original path construction; new
  ambient, shadow, key and rim colors are resolved via the exact-alpha
  cel-light workflow. The source base, ink, masks, local recipe and
  editable layered ORA are in stage-art-source/arch-source and
  stage-art-source/arch-lit.
- **Floor:** authored converging perspective joints and individually colored
  flagstones, small mineral marks, chipped edges, and static plinth cast
  shadow. Actual registered sole plane remains y1666; floor alpha is
  checked across the usable contact line. The existing animated courier
  ground shadow is unchanged.
- **Pedestal:** registered original silhouette is copied exactly as alpha,
  with separately authored stone panels, inlay, brass trim and an
  astronomical emblem. Actual capsule seat is still [800,1350].
  The new cropped layer is translated back to its exact registered origin;
  evaluated camera-transformed alpha matches the original at the selected
  review frames.
- **Seated reaction:** separate editable alpha layer adds a restrained
  local warm reflected glow at the plinth's top and carved glyph. It is
  completely absent at and before the declared seating frame48 and
  gradually appears from frame49. It is an artist-directed lighting
  cue, not automatic physical illumination; the prop and character assets
  remain unchanged.
- **Foreground:** two narrow framing masonry layers provide explicit close
  depth without masking any part of the action. A conservative world-space
  full-action x bound is checked for every original drawable, including
  all actual mesh vertices and selected cel bounds. Actual rendered
  foreground/character intersection is also verified at the review frames.

New scene assets are separate environment layers in declared depth order.
Large transparent layers are deliberately cropped to their alpha bounds
with a seven-pixel margin, then translated into their original 1080×1920
registered coordinate space. Full-size source artwork is retained in
stage-art-source for independent artist editing. This keeps the scene
below the existing 64-million decoded pixel budget without shrinking
or merging the existing character art.

The example's actual before/after sheet evaluates the old and new scenes
at corresponding native frames 0,37,48,64,104,119; selected output frames
and independent isolated character/capsule passes are real scene evaluations,
not composited mock-ups. stage-report.json pins all original dependencies,
checks original unchanged layer rows and every original world matrix/opacity
at 121 timeline samples, and measures crop/seat/foreground geometry.
It reports the evaluated asset pixel budgets, actual exact body/prop pass
hashes, changed scene pixels, crop placement and the first visible reaction
frame. It preserves the original camera and all source timelines/cel banks.

For native final verification use the existing render-project and
verify-project workflows with OBSERVATORY/project.json, then inspect the
actual decoded movie. The stage remains stylized 2D line/cel artwork.
The generator does not make the inherited courier's simplified anatomy
or pose timing automatically studio-grade; it improves spatial staging,
light placement and editable environment art while preserving motion.
