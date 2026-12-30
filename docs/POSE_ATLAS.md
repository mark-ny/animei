# Registered pose atlas and reusable character drawings

A pose atlas is a reusable library of **artist-authored full-canvas layers**.
Use it for alternate silhouettes and gestures that need redrawn artwork and
explicit depth changes, rather than simply rotating a single rigid sprite.
This is not a pose generator, anatomy solver, automatic rigging system or
interpolator. It retains the artist's logical part names, stable shared art,
landmark measurements, depth order and notes as editable local data.

## Define a character atlas

Each pose is a complete ordered layer stack (back to front). All poses must
have the same logical part IDs; unlocked parts can use a different drawing
and change depth. `locked_layers` must reuse the exact same drawing path in
every pose, useful for stable head/face, costume, feet or background. All
artwork must be ordinary PNGs exported at one full reference canvas size.
The registration tool can prepare cropped variants first.

```json
{
  "version": 1,
  "canvas": {"width": 640, "height": 800, "fps": 24},
  "locked_layers": ["torso"],
  "landmarks": [
    {"id": "chest", "layer": "torso", "fixed": [320, 390], "max_drift_px": 1},
    {"id": "wrist", "layer": "arm"}
  ],
  "poses": [
    {"id": "rest", "layers": [
      {"id": "arm", "drawing": "arm-rest.png"},
      {"id": "torso", "drawing": "torso.png"}
    ], "landmarks": {"chest": [320, 390], "wrist": [435, 450]}},
    {"id": "cross", "layers": [
      {"id": "torso", "drawing": "torso.png"},
      {"id": "arm", "drawing": "arm-cross.png"}
    ], "landmarks": {"chest": [320, 390], "wrist": [327, 357]}}
  ]
}
```

Every pose declares each landmark's artist-measured position. Fixed landmarks
must remain within the configured distance of their target. Moving landmarks
(like wrist, elbow and hand) may change as intended. The tool also samples
alpha at the nearest pixel on the landmark's **own drawing**, not on the
composite: coordinates in fully transparent artwork fail. This is deliberately
a conservative registration check and cannot identify joints or determine
whether artwork is anatomically correct. Place each marker on actual visible
art, rather than an invisible rig pivot. The report records fixed drift and
sampled alpha for every pose. A covered landmark can still be valid because
occlusion by a nearer layer does not change its source drawing's identity.

## Build, inspect and review a real pose library

The included example is an independently drawn original full-figure explorer
with a consistent hairpin, face, travel jacket, trousers and boots. The head,
body, far arm and feet stay registered. The right arm has separately authored
rest, hand-to-chest and wave drawings. The rest arm sits behind the torso; the
chest and wave drawings move to the foreground. The wave hand has five fingers
and a contiguous elbow/forearm silhouette, not a stretched rest-arm bitmap.
No imported or protected characters are used.

```sh
python -m examples.pose_atlas_demo renders/explorer-poses
python -m anime_engine.pose_atlas validate renders/explorer-poses/atlas.json
python -m anime_engine.pose_atlas review renders/explorer-poses/atlas.json --out renders/explorer-review
```

Open the review's `atlas.png` and `atlas.json`. The rendered model sheet uses
real composited static scene frames with numbered mint fixed and gold moving
landmarks. Repeat `--pose ID` to review a selected subset of a longer atlas.
The unmarked actual pose frames are available when rendering a sequence.

## Apply a pose-hold sequence

The example makes an editable `sequence.json` with named poses and integer
hold lengths. For your own library, the format is:

```json
{"version": 1, "poses": [
  {"pose": "rest", "hold": 12, "note": "Establish character"},
  {"pose": "cross", "hold": 16, "note": "Hand to chest"},
  {"pose": "wave", "hold": 16, "note": "Payoff"},
  {"pose": "rest", "hold": 12, "note": "Return"}
]}
```

Create an ordinary editable exposure sheet. Each generated track corresponds
to one physical depth slot; its drawings change with the selected pose's
explicit layer ordering. Logical part identity and pose notes are written
into the exposure notes, while the atlas remains the authoritative editable
logical part library. No art is flattened or rewritten.

```sh
python -m anime_engine.pose_atlas exposures renders/explorer-poses/atlas.json --sequence renders/explorer-poses/sequence.json --out renders/explorer-poses/exposure.json
python -m anime_engine.exposure_sheet compile renders/explorer-poses/exposure.json --out renders/explorer-poses/scene.json
python -m anime_engine.exposure_sheet preview renders/explorer-poses/exposure.json --frame 30 --out renders/explorer-wave.png
python -m anime_engine render renders/explorer-poses/scene.json --out renders/explorer-gesture.mp4
```

To revise your animation, copy `sequence.json` to a new filename, change the
holds or rearrange the pose rows, export a new exposure file and compile a
new scene. For example shorten the first hold from 12 to 10 frames and extend
the chest pose from 16 to 18, preserving total 56-frame duration. Do not retime
only one depth-slot track after export unless you intend to desynchronize the
parts; use the pose sequence as the master edit for coherent pose transitions.
You can edit the atlas itself as a new file beside the original drawings.

## Safety, limits and artistic review

- 2–16 poses, 1–24 logical layers in each, 2–24 unique landmarks with at least
  one fixed, and 1–24 locked layers. Every pose has the same logical parts.
  Fixed coordinate tolerance is 0–32 pixels (default 1). Landmark alpha must
  be at least 16/255 on its own drawing at the nearest pixel.
- Strict bounded JSON (1 MiB), normalized local single-frame PNGs, no paths
  outside the atlas directory or symlink aliases, no scanning or external
  services. Each image is decoded and checked for matching canvas dimensions.
  Normal engine image/file limits and 64 million cumulative unique drawing
  pixels apply. No art resizing, cropping or source overwrites. Checkpoint
  source stamps detect changes during operations; reopen after an edit.
- Review at most eight selected poses and 128 million source-layer pixels per
  review. The PNG and report are published together to a new folder only
  (atomic Linux no-replace rename). Exposure export is a new same-folder JSON
  validated using the existing ExposureSheet validator. Ordinary exposure
  limits apply, including 10,000 total exposures and 300 seconds or 18,000
  frames. Existing manifests and source drawings remain intact.
- Depth slots produce real hard switches between individually drawn poses;
  they do not interpolate limb motion, automatically deform joints or make
  in-betweens. Create intermediate poses or use the normal rig/animation tools
  when smooth continuous motion is required. Stable source identity, measured
  coordinates and layer depth are useful objective checks, not proof of
  anatomical correctness or studio-quality acting. Inspect the review and
  decoded motion before publication.
