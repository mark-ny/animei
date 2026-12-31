# Coordinated new drawing pass: one reviewed face or pose interval

A head turn, facial change or prop interaction often needs multiple
independently inked layers to change together. Inserting a new eye cel
and then an unrelated brow revision in two separate approvals can
temporarily leave a visibly mismatched face. Use this local coordinated
artist workflow to edit **two to four ordinary held-cel tracks** in the
same exact short frame interval, review the complete shot and publish one
atomic revision. It extends the single-track
[onion guide workflow](CEL_INBETWEEN.md) rather than changing its behavior.

This is artist-authored cel assembly, not automatic inbetween generation.
Each selected track has its own actual registered local canvas, even
when different tracks use different cropped sprite dimensions, depth
and parent transforms. No art is stretched or moved to a different
registration. The engine provides actual surrounding shot imagery,
explicit draw/guide slots and a verified final revision.

## Prepare the coordinated artist pass

For example, the original courier's near-front checking pose occupies
frames 12 through 17 between the front view and a distinct quarter
view. His eyes are cropped at 415×185 and brows at 415×160. Their local
solid overlap registration points differ, despite the shared projected
head/camera movement:

    {
      "version": 1,
      "start": 12,
      "end": 18,
      "layers": [
        {"layer": "eyes-art", "pins": [{"id": "original-overlap", "point": [123,75]}]},
        {"layer": "brows-art", "pins": [{"id": "original-overlap", "point": [123,71]}]}
      ]
    }

The interval is half-open, strictly inside one scene, with one to six
frames. Every selected layer must use exact integer-frame held
exposures, equal-size single-frame PNGs within that track, different
neighboring drawings, and 1–16 explicit local pins supported with
alpha ≥128 across a 3×3 neighborhood on all participating original
drawings. A pin is a declared pixel-coverage check, **not** semantic
recognition of a pupil, brow, joint or contact landmark. Select it
with the artist; never paint over a pin merely to satisfy validation.

    python -m anime_engine.cel_batch prepare scene.json request.json --out handoff

The handoff includes:

- **shot-context.png**: actual composited surrounding frames (start−1,
  start and end), with a separate enlarged view of the projected
  selected ink region taken from the same render. The region is based
  on the original selected-layer local alpha bounds and evaluated
  projected affine controls; it is context rather than an automatic
  mask or a registration transform.
- **context-00011.png**, **context-00012.png**, **context-00018.png**
  (frame names vary): complete native source frames, not generated
  approximations or screen captures. Open these for actual composition,
  style and alignment behind the active cel.
- **01/onion-skin.ora**, **02/onion-skin.ora**, and labeled
  **guide.png** files in each numbered folder: exact local drawing
  dimensions, blank transparent "DRAW HERE" layers, separate blue and
  pink guides, removable marks and hidden exact original source
  drawings. Layers are separate because their canvas dimensions and
  transforms need not match.
- **batch-handoff.json**: selected layer ↔ numbered slot map, original
  scene closure, exposures, local pin evidence and all guide/context
  hashes. The entire handoff can be deterministically regenerated.

Keep the archived handoff unchanged. In your drawing program make a
copy of each relevant ORA. Draw new cels on the individual transparent
drawing layers. Hide *all* guide marks, onion layers and reference
drawings before exporting only the new transparent PNG. Keep its local
canvas dimensions and registration. Save each candidate in a separate
direct folder named, for example, `drawings/01.png`, `drawings/02.png`.
The exact numbered mapping is in the archived sidecar. Inspect the
layers together with the full shot reference before continuing.

Each selected candidate must have actual nonempty solid pixels, a
transparent background, retained local registration pins and be
pixel-distinct from every existing drawing in its own bank. The
workflow does not guess how to reuse an existing drawing or accept a
flattened ORA, a resized image, a partially completed batch, a mesh
or a mouth-cue/matte layer. For revising existing art, use the existing
registered pose or held-cel tools where appropriate.

## Review all edited layers as one shot

    python -m anime_engine.cel_batch plan scene.json handoff drawings --out proposed

Inspect **proposed/before-after/comparison.png**, showing every changed
frame and both adjacent frames, and each changed frame's native
region-detail PNG. The latter is at native scale when the region fits
512×512; otherwise it is reduced for review and the report records that
fact. The full native RGBA difference metrics and evaluated camera,
affine rig controls and opacity comparisons are in review.json. No
scene is published by planning alone.

Only the selected cels fields are eligible for edits. All tracks keep
their original exposures and terminal mapping outside the interval,
including redundant other events. The combined composition must show
a real visible change on the requested interval, and adjacent unedited
frames must match exactly. These are technical guards, not an
automatic artistic acceptance decision or guarantee that each changed
layer is individually visible through every occluder.

## Apply the exact reviewed proposal

After actual artist/user review, use the exact SHA-256 from the plan
JSON:

    python -m anime_engine.cel_batch apply scene.json handoff drawings \
      proposed/batch-plan.json --out revised --accept EXACT_PLAN_SHA256

The input digest covers each candidate, the source handoff and the
combined native review. Every layer must have its exact reviewed
drawing; missing, modified or invalid drawings prevent the *entire*
publication. The digest is not a signature or proof of someone
else's approval. The engine independently regenerates the native
context, guide and revision, verifies the saved review imagery, and
refuses stale or amended inputs. If a local image/toolchain update
changes these exact outputs, regenerate and review the proposal.

A fresh independent scene folder is published atomically on Linux.
The original referenced dependencies are copied byte-for-byte, even
original art that becomes unused. Only the scene JSON and new
content-addressed drawing files differ; there is no partial layer
commit, change to the original project, accidental cross-track reuse,
camera/rig recompile or source overwrite. Use the existing separate
guarded shot replacement workflow to integrate an accepted scene in a
multi-shot project and render its delivery sequence.

## Original native proof exercise

Generate the original native reaction portrait first, as documented in
[COURIER_REACTION_PORTRAIT.md](COURIER_REACTION_PORTRAIT.md). This exercise
deliberately removes the original near-angle eye and brow drawings
from frame 12 in a new source copy; the previous front cels then hold
incorrectly while the original head turns. The two independently
authored, original source artwork files are preserved exactly outside
the intentionally incomplete source. This does not invent new
artwork by raster interpolation or claim to improve the original
authored film. It demonstrates recovering coordinated moving shot
art without a custom scene compiler and without changing the other
layers.

    python -m examples.courier_cel_batch_demo withhold \
      reaction/reaction-scene.json exercise
    python -m anime_engine.cel_batch prepare \
      exercise/baseline/reaction-scene.json exercise/request.json --out exercise-handoff
    python -m anime_engine.cel_batch plan \
      exercise/baseline/reaction-scene.json exercise-handoff exercise/drawings --out exercise-review

Inspect the actual context/guide and combined revision images. In this
reproducible local original fixture the previous/following reference
art is distinct on both layers, and the visibly mismatched held eye
and brow cels at frames 12–17 are corrected together. The independently
inked near-angle eyes shift and narrow appropriately for the head turn,
with matching changed brows, rather than moving a single finished face
bitmap. The restored original pin minima in the two new drawings are
255 and 254, respectively. Actual native visible changed-pixel counts
for frames 11–18 were 0, 16,836, 16,898, 16,931, 16,997, 17,010, 17,009,
and 0; all evaluated controls and inherited opacity stayed unchanged.
The actual region detail at frames 12 and 17 preserves the head skin,
hair, background and the original gaze direction while restoring the
two matching cels. Stylized artwork still requires human artistic
review.

    python -m anime_engine.cel_batch apply \
      exercise/baseline/reaction-scene.json exercise-handoff exercise/drawings \
      exercise-review/batch-plan.json --out exercise-revised --accept EXACT_PLAN_SHA256
    python -m examples.courier_cel_batch_demo proof \
      reaction/reaction-scene.json exercise/baseline/reaction-scene.json \
      exercise-revised/reaction-scene.json

The final proof function hashes the complete native shot across all
three versions and compares evaluated controls and camera at every
frame. It also isolates each selected track plus unedited head and
mouth on all edited and immediately surrounding frames, verifying
that both intended tracks changed and unrelated visible art did not.

The combined budget is four million local artwork pixels, a maximum
128 MiB of generated guide/context data, 48 MiB of candidate PNG bytes,
up to eight reviewed scene frames (including both adjacent frames),
and the existing 64 million combined before/after native pixel budget
and scene limits. Tests cover deterministic ORA/actual native context,
coordinated full-motion pixel preservation, separate local sizes,
incomplete/invalid second candidates, duplicate layer selection, stale
source, modified native context and guide, modified reviewed comparison,
candidate symlinks and exact plan approval. No editor-specific GUI or
Krita import/session has been exercised; the ORA is standard layered
local structure. Automatic diagnosis of good artwork, skin coverage,
lip anatomy or continuity is not claimed.
