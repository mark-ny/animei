# Non-destructive held-cel interval editor

Use the held-cel editor to change **which existing authored drawing is
exposed, on explicit integer frames of an existing articulated scene**.
It is not the flat exposure-sheet builder and does not rebuild a pose,
move numerical keys, alter Rhubarb cues, or replace a source image.
Only one selected layer's held-cel list changes.

The tool deliberately accepts existing PNG drawings from that same
layer's already-declared bank. It does not accept arbitrary paths or
new external artwork; use the separate registered ORA/pose revision
workflow to register and review new artwork first. A supported bank has
equal local image dimensions, ordinary single-frame PNGs and exact
integer-frame exposure boundaries. Mixed dimensions, non-grid events,
mesh layers, mouth cue rigs, hidden matte layers, and a drawing that
serves as another layer's alpha matte are rejected rather than guessed.
A selected drawing can have ordinary articulated parents, camera,
transforms and inherited opacity; those are all retained.

## Inspect, plan, apply

```sh
python -m anime_engine.cel_edit inspect scene.json --layer hand-art
python -m anime_engine.cel_edit plan scene.json request.json --out cel-plan.json
python -m anime_engine.cel_edit apply scene.json cel-plan.json --out revised-scene
```

Choose one existing layer and use the exact asset names returned by
inspect. Each interval is half-open: start inclusive, end exclusive.
It replaces the held drawing within that explicit interval; the
original drawing resumes at the end unless a following interval starts
there. No ripple, frame insertion or timeline rescale occurs. Original
events outside the requested intervals, including redundant holds and
terminal exposure, retain their drawing identity. Intervals cannot
overlap; adjacent intervals are valid. No-op intervals are rejected.

Example request (the original five-state courier insert):

```json
{
  "version": 1,
  "layer": "hand-art",
  "intervals": [
    {"start": 10, "end": 11, "asset": "release-bank-loosen-1.png"},
    {"start": 15, "end": 16, "asset": "release-bank-loosen-2.png"},
    {"start": 17, "end": 18, "asset": "release-bank-loosen-3.png"}
  ],
  "pins": [{"id": "wrist", "point": [300, 85]}],
  "preview_frames": [9, 10, 12, 13, 15, 17, 18]
}
```

Pins are artist-declared **local drawing pixel positions**, not world or
screen coordinates. Each participating original/replacement drawing
must contain alpha at least 128 across a solid 3×3 neighborhood at each
pin. This checks explicit ink registration; it does not infer an
attachment point from a bone, verify anatomical contact, or guarantee
that a PIN is physically the same feature across independently drawn
art. The tool supports up to 16 pins, 128 disjoint intervals and 1000
exposure events. At least one changed preview frame is required.

The plan fingerprints the exact contained source closure, original/new
exposure spans, changed frame ranges, artist pins and their alpha
support. Apply recomputes the plan from the explicitly selected
source and rejects stale/tampered plans, unsafe dependencies, changed
sources and existing output targets. The source is copied to private
staging; only the selected cel field is rewritten. Original referenced
artwork is copied unchanged, including drawings no longer used by the
new exposure. The fresh independent revision is published atomically
after native Scene validation and actual before/after pixel and pose
review. The existing scene-revision reviewer verifies changed structure
and exact pixel equality on unedited review frames. These checks are
technical evidence; inspect actual continuous animation before delivery.

## Use the revised scene in an existing shot

The existing guarded shot replacement tool performs the separate
portable project edit, preserving trim, transition and audio timelines:

```sh
python -m anime_engine.shot_replace plan project.json --shot close-seat-release --scene revised-scene/insert-scene.json --out shot-plan.json
python -m anime_engine.shot_replace apply project.json --shot close-seat-release --scene revised-scene/insert-scene.json --plan shot-plan.json --out revised-project
python -m anime_engine.shot_replace verify revised-project
python -m anime_engine render-project revised-project/project.json --out revised-project/retimed-release.mp4 --cache-mib 0
python -m anime_engine verify-project revised-project/project.json revised-project/retimed-release.mp4
```

The demonstrated edit changes local insert frames 10, 15 and 17 only
(global frames 54, 59 and 61). It starts the free-digit anticipation one
frame earlier and delays two later opening drawings by one frame each.
The original exact grip release at global 57 and both original cuts
at 44/72 stay unchanged; actual hand/capsule pin alpha and whole-hand
withdrawal were reviewed separately, because a generic exposure editor
cannot validate physical grasp. This is an artist timing variation,
not an automatic artistic quality improvement.

For the baseline's source-only reproduction, follow the original
courier release exposure generator chain in COURIER_RELEASE_EXPOSURES.md.
The new tool is general: it does not hard-code the courier, its camera,
or the five hand drawings. No paid service, external art, or music
is used.
