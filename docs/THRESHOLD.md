# Threshold — original standing turn and grounded departure

Threshold is a six-second silent 1080×1920, 24fps study. The original
Firstlight technician waits in a dim transit vestibule. A small
indicator lights and the separate gate panel slides aside, revealing
warmer light. She notices it, shifts weight through a turning initiation,
takes three grounded steps and raises a small open palm into the light
before settling. The camera remains in a single wide shot with a restrained
push, so the hips, ankles and shoes are visible throughout.

## Artwork and motion

The stage, pane reflections, iron ribs, gate panel, open aperture and
floor markings are newly authored deterministic native path artwork.
The separate door panel, indicator and floor wash make the motivation
for departure visible. There is no fetched art, music, spoken dialogue,
private character art, proprietary animation or video tracing.

The Firstlight original character head/expression source art, sleeve
and hand contour routines are reused to preserve visual identity, **not**
a flattened prior video. The torso, pockets, seams, collar, scarf, boots
and projected pose paths are newly authored in examples/threshold.py.
Shoulder and hip planes both narrow and offset as the body turns from
front to rightward three-quarter. Each held costume drawing is generated
from the resulting individual joint placements with new asymmetric
projected jacket geometry rather than turning one imported raster.
The far arm has its own occlusion order. The independently exposed head
angles and eyes lead the turn. Whole arm and leg cels are individually
registered, while exact authoring bone lengths and world-space foot pin
positions are measured. The boot pitch changes only during a swing.
The last open palm is a departure acknowledgement, not an exact object
grip.

| Frame range | Staging |
| --- | --- |
| 0–27 | Indicator brightens, eyes lead the head turn; body compresses slightly and shifts weight. |
| 28–50 | Left foot pivots forward into a narrower projected stance; right foot remains planted. |
| 52–74 | Right foot advances into the light; left foot holds contact. |
| 76–98 | Left recovery step; right foot holds contact. |
| 99–143 | Settled new facing, small open palm gesture, expression and blink as the light warms. |

The authored geometry verifies every one of the 144 output-frame poses.
There is always at least one fixed planted foot, 228 planted foot-frame
instances total. Maximum measured limb-length error is
1.14e−13 design pixels; minimum sampled swing clearance is 2.46 design
pixels. The source hand pin and near/far boot coverage, torso-width
change, layer occlusion and editable door/cel structure have focused tests.
The gate opens by translating a separate drawn panel, not by compositing
a simulated video transition.

## Reproduce

    python -m examples.threshold build NEW_THRESHOLD
    python -m anime_engine validate NEW_THRESHOLD/scene.json
    python -m anime_engine rigcheck NEW_THRESHOLD/scene.json
    python -m anime_engine render-project NEW_THRESHOLD/project.json --out THRESHOLD.mp4 --cache-mib 0
    python -m anime_engine verify-project NEW_THRESHOLD/project.json THRESHOLD.mp4
    python -m unittest discover -s tests -p test_threshold.py -v

The build records the source and actual native viewport and wrist seam
checks in threshold-report.json. The --quick option skips native
specimen rendering but still creates actual source files and validates the
scene. Final native frame review and reproduction are separate acceptance
gates. This is a deliberately limited, stylized 2D authored animation:
no physical 3D turn, no continuous full-view head geometry, no automatic
lip-sync or studio-quality guarantee. The perspective motion is a held
cel study with small stance and gaze changes. Source visual plausibility
and contact diagnostics do not certify lifelike anatomy or user aesthetic
acceptance.
