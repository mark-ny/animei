# Native courier placement insert

A short, original silent three-shot edit of the existing observatory
placement action. The wide opening establishes the object and intention.
An insert reveals the actual approach, handle grip, seating, open-hand
release and plinth response at larger scale. The return shows the
unchanged staggered retreat and settled object. Total length stays exactly
120 frames at 24 fps, 1080×1920, five seconds. No additional footage or
different speech is introduced.

## Reproduce

From a local source checkout with Python, Pillow, NumPy and FFmpeg,
use fresh folders:

```sh
python -m examples.courier_pickup_demo /tmp/insert-pickup
python -m examples.courier_refinement_demo /tmp/insert-pickup/courier-scene.json /tmp/insert-refined
python -m examples.courier_identity_reink /tmp/insert-refined/courier-refined-scene.json /tmp/insert-identity
python -m examples.courier_balanced_place_demo /tmp/insert-identity/courier-refined-scene.json /tmp/insert-action
python -m examples.courier_observatory_stage /tmp/insert-action/place-scene.json /tmp/insert-stage
python -m examples.courier_placement_insert_demo /tmp/insert-stage/observatory-place-scene.json /tmp/insert-story
python -m anime_engine rigcheck /tmp/insert-story/insert/insert-scene.json --step 1
python -m anime_engine render-project /tmp/insert-story/project.json --out /tmp/insert-story/placement-story.mp4 --cache-mib 0
python -m anime_engine verify-project /tmp/insert-story/project.json /tmp/insert-story/placement-story.mp4
```

The input is the registered original balanced observatory scene. The
existing wide scene JSON and all asset bytes are copied unchanged, not
modified. Output appears atomically only after validating the new scene,
timeline, source landmarks and contact. The insert is fully editable:
independent hand exposure tracks, capsule control, pedestal and light,
native artwork and weighted sleeve rig.

## Match on action

Wide source frames 0–43 and 72–119 are retained without retiming.
The insert replaces frames 44–71 one for one. A uniform, declared
5× world-space registration maps the original capsule center (800,1316)
to (540,900), then maps the evaluated world matrices of the actual
hand, sleeve controls and capsule into the close coordinate space.
The cut changes framing intentionally; the same logical instant
matches after undoing the original wide camera. The report also
checks the neighboring finite-difference motion at each match point.
No claim of identical screen framing is made.

The original vector capsule and independent pinch/open hand drawings
are re-inked directly on new native local canvases. All 55 sleeve
vertices, 80 triangles and original skin weights are retained, mapped
into a native local 1200×2400 asset and driven by actual evaluated
world-space source controls. This avoids a cut-off forearm or a rigid
replacement pretending to be the original deforming sleeve. Original
ledge and plinth art are directly re-inked at the same registered
support position. The soft distant architectural background is an
intentional reframed raster of the original environment plate, not
newly generated native path art. The contact light retains the exact
original timing with a more diffuse native penumbra.

Seven source and detail alpha pins include the original capsule and
handle, panel, finger, pinch/open wrist and sleeve cuff. The report
covers 145 transformed landmarks, 1595 mapped mesh vertices and
2320 triangle checks (including terminal boundary); actual rendered
insert is 28 frames and separately rigchecked. Grip remains exact
from source f44–56, capsule seats f48 and stays fixed, hand opens f57,
and the original stage-light opacity is preserved one-for-one.
The output is silent: no protected soundtrack or external media.

This is authored stylized 2D art and deterministic contact tracking.
The detail insert adds visual clarity and intentional editing, not new
physical simulation or automatic hand anatomy. The source pose bank
and framed illustration remain limited animation; not premium anime
or photoreal. The close camera is a similarity reframe, not a 3D
reconstruction or change of physically simulated viewpoint.
