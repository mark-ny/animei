# Original registered macro pinch and forearm re-ink

This is an artist-authored revision of the original courier's native
capsule close-up, not an automatic hand generator or anatomy solver.
The prior macro hand had a broad shared palm shape and parallel
finger bumps. The new artwork is independently drawn at native scene
resolution with an opposed thumb/index pinch, three progressively
flexed digits, differentiated distal pads and nail plates, restrained
dorsal tendon/knuckle creases, thinner contour, and newly authored cuff
stitching/crease and brass button details.

## Run the original local workflow

The original fixture can be generated from its source recipe:

    python -m examples.courier_signal_insert SIGNAL
    python -m examples.courier_grip_reink SIGNAL/signal-insert-scene.json REFINED

The example also accepts a separately compiled, compatible original
capsule insert shot (1080 × 1920 at 24 fps, one or two seconds) with
the original layer identities, same wrist/capsule pivots, and original
right-hand parent hierarchy. It is deliberately **not** a retargeting
operation for arbitrary characters. The existing 3× native insert
registration from the original medium model remains:

- original medium wrist [700,1430] → insert wrist [885,932];
- medium handle grip [625,1350] → insert grip [660,692];
- medium capsule center [585,1426] → insert center [540,920];
- similarity transform scale 3, translation [-1215,-3358].

The new hand drawing intentionally revises silhouette geometry. The
report records old and new exact alpha fingerprints, bounding boxes
and threshold-128 silhouette intersection-over-union. This is not
a claim of preserving every old hand alpha pixel or reconstructing an
actual person's hand. The original released hand is copied and untouched,
all relevant grip/wrist pin support remains solid, and the original
capsule art, its glow, control transform, scene registration and original
shot clock remain unchanged. The new palm retains visible overlap at
the true original cuff anchor. The original oversized sleeve alpha is
preserved byte-for-byte; only original newly authored cuff/seam
pigment detail is added.

## Editable hand art

The fresh output contains:

- the exact original scene and dependency files;
- new explicit source hand base and ink PNGs, independently authored
  shadow, key, rim and reflected-light masks, and the pinned local
  cel-light recipe in hand-art-source/native;
- resolved native pigment and original new ink, hidden editable base and
  independent shadow/key/rim alpha mask layers in the standard
  hand-art-source/grade/artwork.ora;
- actual import of the ORA into hand-art-source/grade-import to verify
  that each named hidden mask alpha and the visible resolved composite
  are byte exact;
- independently authored sleeve detail and the refined oversized sleeve
  raster in hand-art-source;
- new scene-ready hand, sleeve and reflected-light PNGs, with the original
  controls and timing in refined-grip-scene.json; project.json points
  to the revised local shot;
- actual hand-before-after.png and hand-detail-review.png built from
  corresponding native old/new evaluated frames, and grip-report.json.

The cel-light source preserves exact alpha between the **new authored
base-plus-ink** and resolved grade. The separate runtime reflected-light
layer reuses the original insert-light opacity track. Its source mask is
clipped to the fully opaque eroded hand interior and avoids explicit ink
coverage; the selected actual frame alpha checks confirm that the
reflected light does not grow the new silhouette. Its color is a
controlled warm illustrated signal reflection rather than physically
simulated light. Editable ORA masks are hidden source layers; use the
existing cel-light re-bake workflow after modifying them, not a promise of
automatic live blending in third-party software.

The operation preserves all original scene controls and their opacity
and matrix evaluation at every source frame plus the end instant, and
confirms the grip/handle coincide in the shared rigid world transform.
Actual selected frame hand/capsule overlap pins and sleeve/hand wrist pins
are checked, including the original overscan exit at the screen edge.
Original unrelated drawables are independently evaluated at the reviewed
times and must be byte-identical. No scene renderer, actor or original
source is modified. Output is a fresh atomically published local folder;
the original direct contained scene dependencies are rechecked before
publication.

The example remains stylized 2D cel linework. The improved independent
digit shapes and material planes are more readable within the original
grip pose, but do not establish realistic anatomical simulation or
professional studio quality. The earlier medium hand artwork remains
unchanged; the intentional close-detail redraw can differ from its
silhouette across a camera cut, even though wrist, grip and capsule
registration still agree.
