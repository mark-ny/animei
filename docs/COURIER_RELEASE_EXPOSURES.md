# Native courier release exposures

The original five-second three-shot observatory placement story had
a one-frame snap from the closed pinch to the open hand at frame 57.
This revision schedules independently authored native local drawings
between those endpoints. The source story, camera, original wide
artwork, full weighted sleeve, object track and light remain untouched.
Only the close insert hand-art exposure list changes.

The native hand raster is 640×610, wrist [300,85], source grip
[370,410]. The five separate drawings share the same wrist and
contact registration. At 24 fps:

| Source/global frames | Authored drawing |
|---|---|
| 44–54 | pinch |
| 55–56 | loosen-1, fingers release gradually but contact pin remains covered |
| 57–58 | loosen-2, released handle |
| 59–60 | loosen-3, intermediate spread while withdrawing |
| 61–71 | open, withdrawing |

The wide/insert/wide cuts stay at frames 44 and 72. The compiler
checks exact silent 120-frame project/shot geometry and original
two-cel baseline. It reads only the declared five native PNGs
and registered artist model, validates each drawing size and actual
wrist/held-grip alpha, and rejects identical drawings. The source
project and dependency bytes are preserved; new artwork is copied to
an independently published new folder. The original two endpoint
PNG files are retained for before/after review.

Original scene world transforms and all opacities must be identical
over the insert, including the terminal boundary. The actual rendered
capsule/hand alpha verifies that the declared handle grip point is
covered through frame 56 and uncovered from frame 57. Nominal grip
and capsule seat positions remain exact. By frame 64 the actual
hand and capsule alpha have no overlap. These are visible
registration/contact tests, not a physics engine.

The report includes old/new registered local silhouette differences,
per-frame actual rendered hand-mask differences, and the actual
handle-point alpha. These metrics describe exposure transitions;
do not claim biological realism or a subjective quality score.
The newly inked endpoint drawings also revise visual detail, so
before/after pixel changes are not exclusively timing. Compare
the full consecutive release sequence.

Generate the previous story using the original local source chain,
then the separate artist-authored hand bank and release revision:

```sh
python -m examples.courier_pickup_demo /tmp/release-pickup
python -m examples.courier_refinement_demo /tmp/release-pickup/courier-scene.json /tmp/release-refined
python -m examples.courier_identity_reink /tmp/release-refined/courier-refined-scene.json /tmp/release-identity
python -m examples.courier_balanced_place_demo /tmp/release-identity/courier-refined-scene.json /tmp/release-action
python -m examples.courier_observatory_stage /tmp/release-action/place-scene.json /tmp/release-stage
python -m examples.courier_placement_insert_demo /tmp/release-stage/observatory-place-scene.json /tmp/previous-story
python -m examples.courier_placement_hand_bank generate /tmp/artist-release-bank
python -m examples.courier_release_exposures /tmp/previous-story/project.json /tmp/artist-release-bank/hand-bank-model.json /tmp/release-story
python -m anime_engine render-project /tmp/release-story/project.json --out /tmp/release-story/release-story.mp4 --cache-mib 0
python -m anime_engine verify-project /tmp/release-story/project.json /tmp/release-story/release-story.mp4
```

All output directories must be fresh. No image morph, crossfade,
interpolated raster, protected source or music is used. This remains
an explicitly hand-authored stylized 2D limited-animation shot.
