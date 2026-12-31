# Artist onion-skin handoff and new registered cel insertion

The held-cel interval editor can reuse an existing named drawing. The
registered ORA revision tool can repaint existing drawings while preserving
alpha. This complementary workflow prepares a **new** manually drawn
inbetween on a local cel canvas (including cropped registered drawings) and
inserts that exact new PNG only after a reviewed native comparison.

It does not generate or interpolate drawings automatically. The artist
chooses a pose, draws it, and exports a transparent PNG. Neither an arbitrary
edited ORA nor merged guide imagery is automatically imported.

## 1. Prepare a drawing between distinct neighboring poses

Select an existing ordinary visible held-cel layer with equal-size PNG
drawings, an exact integer-frame interval, and 1–16 solid artist-specified
registration points. For example, in the original native courier's close
release insert, the hand's local canvas is 640×610 and the wrist is [300,85].
A hand-authored inbetween can replace frames 13 and 14, between the drawings
at frame 12 and frame 15:

    {
      "version": 1,
      "layer": "hand-art",
      "start": 13,
      "end": 15,
      "pins": [{"id": "wrist", "point": [300, 85]}]
    }

    python -m anime_engine.cel_inbetween prepare scene.json request.json --out handoff

The half-open interval is [start,end). It must be strictly inside the
existing shot and hold no more than six frames. The drawings exposed at
start−1 and end must be distinct. All existing drawings participating in
the interval and its immediate neighboring frames must support each
declared registration pin with alpha ≥128 across a 3×3 local neighborhood.

The output files are:

- **onion-skin.ora**: standard layered OpenRaster on the exact local
  drawing canvas, separate blue previous/pink next onion guides, removable
  registration marks, a top transparent "DRAW HERE" layer, and both exact
  original full-color local source drawings hidden for individual comparison.
  The guide remains in local artwork coordinates, not camera-transformed
  screen space. The source art is never warped or enlarged.
- **guide.png**: labeled visual handoff with the neighboring drawings and
  overlay. It shows the editing problem rather than fabricating the answer.
- **handoff.json**: source closure, frame mapping, actual pin support,
  exact guide artifacts and digest.

Copy the ORA to your normal local drawing workspace, draw on the transparent
top layer, hide all guides, pins and source references, and export **only**
the new drawing as an ordinary transparent PNG at its exact local dimensions.
Keep the archived handoff unchanged. Do not crop, move the drawing relative
to the local canvas, resize it, flatten against an opaque background, or paint
over the pin merely to satisfy the check. The tool cannot tell whether
guide colors were accidentally included in a drawing, so inspect it visually.

The PNG must be distinct in actual RGBA pixels from all existing drawings in
the selected track; to reuse an existing cel instead, use the held-cel
editor. It must retain a transparent background (at least one zero-alpha
pixel), visible registered solid ink and a solid 3×3 area at each selected
pin. The coordinates are explicit artist-local evidence, not inferred
anatomical landmarks or contact constraints.

## 2. Review the proposed drawing on the actual shot

    python -m anime_engine.cel_inbetween plan scene.json handoff new-cel.png --out proposed

Open proposed/before-after/comparison.png and the native region-detail
images for each changed frame. The output covers every proposed exposure
frame and both surrounding frames at native rendering resolution; the
boards are scaled only for reading. The proposal records exact native
pixel differences, projected rig/camera and opacity checks, and the frame
mapping. Any visible change on the two adjacent unedited frames or changed
control registration is rejected; a candidate that never appears visibly
in the native interval is also rejected.

The plan is source-bound and candidate-bound. No new scene is published
yet; the prospective scene is held only in a temporary local stage.

## 3. Apply the explicitly reviewed drawing

After actual artistic review, take the exact SHA-256 from
proposed/insert-plan.json, and apply:

    python -m anime_engine.cel_inbetween apply scene.json handoff new-cel.png \
      proposed/insert-plan.json --out revised-scene --accept EXACT_PLAN_SHA256

The operation re-creates the handoff, checks its immutable guide and
source hashes, verifies the archived review report and native comparison
images, validates the candidate and recomputes the native review. Changes
to any of these or to the approval prevent publication. The digest binds
a specific proposal; it is not a signature or proof of someone else's
approval. Do not approve external art without the artist/user's approval.
The guide and reviewed plan may need regeneration if local image/toolchain
versions change their exact output bytes.

A separate new validated Scene folder is published atomically on Linux.
Every original referenced dependency other than the one rewritten scene
JSON is copied intact, including original drawings that may become unused.
Exactly one generated content-hash-named PNG is added, and only the selected
layer's existing cel list is modified. Timing, original unedited/terminal
exposure identities, unrelated art, controls, camera, rig, opacity and
audio references remain unchanged. Arbitrary unreferenced source files are
not copied. As with the existing held-cel revision, explicitly integrate
the revised scene in an existing project with the separate guarded shot
replacement tool, then render and verify the full project.

## Native original proof exercise

Generate the original release story and artist hand bank as documented in
COURIER_RELEASE_EXPOSURES.md. To exercise this workflow with original
published-source artwork instead of pretending that auto-generated
interpolation is art, deliberately omit the known middle release drawing
from a fresh copy of the native 28-frame close shot. The earlier
"loosen-1" drawing now holds two frames longer. The existing original
independently authored "loosen-2" is preserved as a separate candidate PNG,
but is not referenced by that incomplete baseline.

    python -m examples.courier_cel_inbetween_demo withhold \
      release-story/insert/insert-scene.json exercise

    python -m anime_engine.cel_inbetween prepare \
      exercise/baseline/insert-scene.json exercise/request.json --out exercise-handoff

    python -m anime_engine.cel_inbetween plan \
      exercise/baseline/insert-scene.json exercise-handoff \
      exercise/artist-loosen-2.png --out exercise-review

View the actual guide and native comparison, then explicitly accept its
exact plan digest. For this original reproducible fixture only, once
reviewed, the commands are:

    python -m anime_engine.cel_inbetween apply \
      exercise/baseline/insert-scene.json exercise-handoff exercise/artist-loosen-2.png \
      exercise-review/insert-plan.json --out exercise-revised --accept EXACT_PLAN_SHA256

    python -m examples.courier_cel_inbetween_demo proof \
      release-story/insert/insert-scene.json exercise/baseline/insert-scene.json \
      exercise-revised/insert-scene.json

The exercise checks actual source/rendered art; the new drawing has been
authored previously and is not newly drawn by the tool. Its useful result
is that a missing inbetween can be added to an existing shot without a
bespoke scene compiler or rebuilding the rig.

## Exercised native handoff

The original fixture's previous/next guide shows two independently
inked release poses on the exact 640×610 local canvas. The six layer
slots and composited guide are separate; its archived ORA measures
398,879 bytes with SHA-256
31e6b8b2abb6cd7599b87baa8e7847836586a3253e0088db93203be87034f752.
The actual native review rendered frames 12–15 at 1080×1920/24 fps.
Visible changed-pixel counts were 0, 58,168, 58,150 and 0 respectively;
all four evaluated control/opacity comparisons had zero changes. The
candidate's 3×3 wrist alpha minimum was 255. The original separate
middle drawing's exact byte SHA-256 is
be50a922f550b5374cf4dc6431b9953b59011caf3b28ca4194e566910a847e03.
At local frame 13 (global 57), actual isolated hand alpha at the
registered handle changed from 255 to 0, restoring the intended release.
At local frame 14, both versions already clear that particular point
because the unchanged wrist moves. This is a specific visible grip
check, not a claim that more ink separation everywhere improves anatomy.
The exact reviewed proposal digest was
ef8e48ba5c83919a9985c2f33d7bfe9557542b0e18040fc363a7d575e66ba8a7,
and the independent apply recreated the same plan bytes. The separate
full actual native frame test matched every RGBA byte of all 28 restored
frames to the original authored clip; only frames 13 and 14 differ from
the deliberately incomplete baseline, and every actual world control and
camera evaluation remains identical. The native proof report SHA-256 was
a12d89d6cbdd9691bc81beb81084c679b118311c9c965d760a895356f38fb363.

## Scope and safeguards

Local ordinary single-frame PNGs only. No mesh, mouth-cue, matte-only or
matte-driving source track, mixed drawing dimensions, subframe exposure
times, network requests or script execution from art. The local drawing
is bounded to four million pixels; a guide ORA to 48 MiB; selection to
one interval of up to six frames, with eight total reviewed frames and
64 million total evaluated before/after native canvas pixels. Existing
scene file, asset, dependency and scene-duration limits also apply.
Source/candidate/guide/review inputs are checked for unexpected changes,
bounded and read through the existing contained-file mechanisms. Fresh
output only; no overwrite.

Tests independently decode the ORA layer structure and exact hidden
source pixels, reconstruct the guide composite, check actual native
before/after and all unedited frames on a moving rig, validate exact
source/candidate preservation, and reject invalid intervals, registration,
PNG sizes, opaque/empty/duplicate drawings, symlinks, stale sources,
altered guides/review images and mismatched approval. No specific
third-party editor GUI/import session was exercised; the ORA uses standard
local layered structure. Actual artistic judgment, animation continuity
and hardware performance remain separate from these checks.
