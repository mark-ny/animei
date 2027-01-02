# Firstlight — a multi-angle original character reaction

Firstlight is a 5.5-second silent original acting study at a seaside
lookout. The fictional adult technician notices a distant signal light,
looks from an initial three-quarter orientation through front to the
opposite three-quarter view, responds with a hand-to-chest gesture and a
grounded weight shift, then turns her gaze back toward the audience,
relaxes and smiles. This is not a lever, retrieval or moth scene.

## Artwork and movement

Everything is generated locally from the original authored path drawings
in `examples/firstlight.py`. No character image, photograph, external
download, pretrained model, generated music or voice is required. The
ochre field-jacket, petrol scarf, twin copper hair clips, facial features,
hand anatomy, boots and night lookout are newly authored original
illustrations. Background layers provide a fixed scene coordinate system
and a separate signal light. The small changing light has a distinct face
reflection, clipped to the current face alpha by the native renderer.
Artwork is stylized limited 2D line/pigment art, not photorealistic
generated imagery.

The head contains four explicitly drawn plan-view angle banks (`L1`,
`F`, `R1`, `R2`) as a starting mild three-quarter, front, departing
three-quarter and stronger opposite three-quarter. Cheek widths, visible
ears, jaw, nose bridge and tip, iris position, visible eye width and hair
outline change in the source drawings. These are not horizontal flips,
flat-sprite yaw rotation or dissolves. Every head is drawn natively into a
528×592 registered image (4 source pixels per design unit), sharing one
neck pivot [264,528]. It displays at half source scale in wide shots to
retain more detail in the native closer shots. The held source drawings
include watch, gaze-lead, surprise, relief, half/closed eye and smile;
the blink and return to front use matched expression/angle drawings.
A separately animated in-plane inclination follows the acting.

The body has 52 independent held poses across the 132-frame timeline.
Each pose draws both legs, both sleeves and hands, torso and scarf;
analytic two-bone authoring solves actual shoulder/elbow/wrist and
hip/knee/ankle lengths. It does **not** use four runtime mesh IK chains.
Each hand is whole, independently registered, with a different open or
relaxed contour and painted thumb/fingers. The two rounded sleeve
segments overlap an elbow cap; the elbow trajectory remains below the
shoulder. The figure shifts weight and recoils, raises a hand toward the
sternum and settles; both feet stay planted. All drawings are ordinary
registered PNG cels in a native editable scene, not video tracing.

## Performance timing (24 frames/s)

| Frames | Staging |
| --- | --- |
| 0–13 | Wide, rooted body, initial leftward attention; eyes lead to the right before the head. |
| 14–23 | Short blink, discrete front and two opposite angle exposures; signal light brightens and brows lift. |
| 24–50 | Body compresses and recoils; right arm rises through a natural bent-elbow trajectory into an open hand-to-chest reaction. Face reflection changes with the light. |
| 51–79 | Native medium cut retains head and hand; relief, then eye-lead and a blink as the head returns to the front. |
| 80–131 | Native close reaction cut; direct gaze, separate smile and closing/reopening lids, arms lower and body settles. |

The project is native 1080×1920, 24 fps, 132 frames (5.5s), 13 layers,
384 unique drawable assets, 29,949,232 decoded source pixels. All source
art is created locally at build time. The two camera cuts at frames 51
and 80 are actual scene camera changes, not crops of a video export.
The closer compositions intentionally crop lower legs and distal arms.

## Reproduce and check

From the repository root (Python, Pillow and FFmpeg):

```sh
python -m examples.firstlight build NEW_FIRSTLIGHT
python -m anime_engine validate NEW_FIRSTLIGHT/scene.json
python -m anime_engine rigcheck NEW_FIRSTLIGHT/scene.json
python -m anime_engine render-project NEW_FIRSTLIGHT/project.json --out FIRSTLIGHT.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_FIRSTLIGHT/project.json FIRSTLIGHT.mp4
python -m unittest discover -s tests -p test_firstlight.py -v
```

The build records source geometry, native actual joint/sole coverage,
source hand connectivity, camera margins and optional native specimen
RGBA hashes in `firstlight-report.json`. Across the 132 displayed frames,
all authored limb length errors are below 1.14e-13 design pixels and
both ankles retain their exact positions for 264 planted foot frames.
All 104 independently drawn source hands have connected solid alpha at
their registered wrist, with no disconnected solid pixels. Eight
native-rendered heel/toe sets and 12 actual visible wrist seam checks
have alpha 255 at every sampled point. There are 1,428 conservative
wide body corner bounds checks (margin ≥225.3 native px) and 72,336
source solid-head boundary samples every second alpha row (margin
≥178.78 native px) through all camera changes. These are registration
and continuity measurements, not a substitute for visually reviewing the
final decoded frames. The verification command checks actual MP4 decode.

The study remains stylized hand-authored path/cel art with restricted
head-angle banks and facial expressions rather than continuous 3D yaw,
full anatomical hand articulation, physical lighting, locomotion,
phoneme recognition or studio-quality production certification.
There is no sound track. Its purpose is independently editable,
recognizable frontal/three-quarter acting with a coherent reaction
rather than a static portrait. User aesthetic acceptance remains
unverified.
