# Registered multi-pose artwork handoff

This is a transaction coordinating the existing registered asset inspector
and guarded ORA export/import across a related set of explicit existing
Scene files/frames. It is not a new drawing engine, generic asset browser,
or automatic pose generator. Every pose retains its own editable layer
names, cels/mouth slots, transforms, pivots, released source fingerprints
and independent resulting scene revision.

## 1. Select your artist's pose bank

Create a local JSON specification beside the trusted source files. Scene
paths must be relative to that specification and contained with no symlinks.
Select 2–8 named poses with the same native canvas/fps and the same ordered
1–8 logical drawable IDs. Different frames of one scene or several existing
scenes are allowed. Select the specific registered full-canvas artwork
layers you intend to edit. Existing registered ORA only supports full-
canvas PNG assets; for cropped or offset source drawings, use the existing
asset intake/registration workflow first.

Example:

    {
      "version": 1,
      "poses": [
        {
          "id": "attentive",
          "scene": "attentive.json",
          "frame": 0,
          "layers": ["head-art", "face-art"],
          "pins": [
            {"id": "neck", "layer": "head-art", "point": [420,680]},
            {"id": "ear", "layer": "head-art", "point": [365,601], "required": false}
          ]
        },
        {
          "id": "front",
          "scene": "front.json",
          "frame": 0,
          "layers": ["head-art", "face-art"],
          "pins": [
            {"id": "neck", "layer": "head-art", "point": [420,680]}
          ]
        }
      ]
    }

Pins are explicit asset-local coordinates, not guessed from the image.
Required defaults to true: a declared required pin must have alpha >=128
in the actual active source art, and in its actual isolated posed pass for
rigid layers. Mesh points are checked in bind art only; the inspector does
not misrepresent an arbitrary mesh vertex as rigidly transformed. Advisory
pins with required=false are retained as warnings, not a creative gate.
Cross-pose fixed-pin tolerance design belongs in the existing Pose Atlas.

## 2. Export one coherent local handoff

    python -m anime_engine.registered_pose_batch export poses.json fresh-handoff

The fresh output directory is atomic. It contains batch.json (a checked
aggregate source/selection/review digest), batch-review.png (actual evaluated
scene frame thumbnails) and poses/POSE-ID/inspector.json + inspector.png
with the actual artist-local/posed transforms, pivots, active cel slots,
source alpha and visible isolated pin checks. Each pose's handoff subfolder
contains the existing registered ORA artwork.ora and registration.json.
The selected drawing entries in batch.json retain the source-relative
identity and SHA and exact named ORA slots. Each ORA generated in the
private stage has deterministic ZIP timestamps, without modifying its
member content or trying to repair third-party edited archives.

In your local editor, **copy** each artwork.ora you intend to edit into
a separate local edits directory. Preserve its named ungrouped normal
layers and exact silhouette alpha. This first pass only allows paint
corrections, not silhouette deformation. Use the existing geometry revision
workflow for intentional outline changes. Do not paint on the archived
handoff file; its fingerprint is retained to detect accidental replacement.

## 3. Explicitly apply chosen revisions

Create an edits.json beside the edited ORA copies. The pose ID must be a
pose in the batch. An omitted pose performs a verified unchanged roundtrip.

    {
      "version": 1,
      "edits": [
        {"pose": "attentive", "ora": "attentive-edit.ora"},
        {"pose": "front", "ora": "front-edit.ora"}
      ]
    }

    python -m anime_engine.registered_pose_batch revise poses.json fresh-handoff edits/edits.json fresh-revision

The tool re-checks the exact spec bytes, source dependencies, original
inspection/registration/artwork fingerprints, edit inputs and local
containment. It stages each individual revision through the existing
registered ORA validation, verifies that actual source and posed geometry,
slots, opacity, transforms, alpha bounds and pin values are unchanged,
and renders a fresh inspector and aggregate review. All original asset
bytes are copied unchanged; new accepted art goes into the existing
animei-revisions filenames. Each independent output scene manifest may be
canonicalized, and only selected slots point to accepted revision art.

If the exact same local source drawing is selected across multiple poses,
all its selected occurrences must resolve to identical visible RGBA after
editing. Diverging edits fail the *whole* batch rather than silently
propagating or splitting the shared selected identity. Non-selected uses
remain independent and unchanged; the batch never overwrites the source
library or globally updates unselected slots. Output poses live under
poses/POSE-ID/scene/ with a corresponding actual inspection. revision.json
records every explicit edit, changed drawing, shared selected occurrence,
source digest and exact geometry/alpha status. revision-review.png shows
the actual revised frames.

The batch enforces local path containment, explicit bounded pose/layer/pin
counts, total selected pixels, source bytes and archive bytes. Any stale
source, invalid ORA, conflicting shared edit, lost required pin or geometry
mismatch aborts without publishing a partial target. Existing targets
are not overwritten. The checks detect consistency errors, not artistic
quality or legal approval. The batch is a local independent pose revision
set, not an automatic project/timeline rewrite.

## Native original example

The existing original courier wide identity fixture from
examples.courier_identity_reink provides four independent native authored
orientations. A demonstration prepares only the exact dependencies for
these four static scenes, exports their registered head/face/hand layers,
makes a restrained warm hair-highlight paint edit to each original head
drawing, and re-imports all four via the transaction. Face and shared
hand drawings stay unchanged. It also saves a native-scene before/after
pixel review and final source hashes.

    python -m examples.registered_pose_batch_demo /path/to/corrected-wide-courier /path/to/fresh-demo

The original source and the handoff remain unchanged. These are editable
procedural cel-art examples, not automatically generated professional art.
