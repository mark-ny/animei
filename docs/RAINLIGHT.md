# Rainlight: an original character-led 5.5-second acting study

Rainlight is a new silent anime-style study, not a replacement for the
Mak'sWebsites presenter or an automatically generated studio film. A lantern
attendant watches the rain; the lantern gutters, a luminous moth approaches,
she lifts and opens her hand, the moth rests briefly on her raised middle
finger, then ascends to relight the lantern. Her expression relaxes into a
smile. The lantern, moth, character, rain and surroundings are all original
path artwork written in `examples/rainlight.py`.

The new direction prioritizes a single readable visual event and character
response rather than a new technical feature. The pavilion, moon, layered
ridge and roof silhouettes, wet stone courses, plants and light are drawn
separately from the character. The art has asymmetrical three-quarter eye
sockets, distinct brows, lids, irises, nose and lip ink, adult neck and
shoulder proportions, hair strands and pin, embroidered wrap and cuffs,
independent five-digit silhouettes, and practical reflected light. There are
separately redrawn arm, hand, hair and scarf exposures; keyframed head
anticipation, delayed earring movement, and a small camera push support the
primary motion.

| Integer-frame interval | Acting and staging |
| --- | --- |
| 0–10 | The hanging lantern visibly gutters; eyes look down. |
| 11–27 | A luminous moth enters from the lower right; gaze shifts, brows lift and lips part as the hand begins to rise. |
| 28–43 | The near arm lifts along a continuous, bent two-bone path while the fingers unfurl. A blink interrupts the concentrated gaze. |
| 44–61 | The moth rests on the registered middle-finger pin. Wing posture changes without losing the contact point. |
| 62–83 | The moth ascends toward the lantern, the attendant follows with her eyes and head, and the arm lowers. |
| 84–131 | The lamp glows, reflecting warm light on hair, face and coat. The attendant softens into an independently inked smile, blinks and settles. |

The source art uses a 540×960 design-coordinate grid but rasterizes the
original curves at **1080×1920 native pixels**, with 2× supersampling for the
final build. The bounded crops are fixed coordinate windows, not scaled
copies of small PNGs. The attached sleeve uses fixed-length upper and lower
links; rounded elbow folds are re-inked in every one of the 30 declared
exposures. Three distinct finger poses share a common wrist registration.
Scarf and loose-hair contours track artist-chosen end positions; their 33
re-inked exposures each keep the attachment stable. These are stylized 2D
authored drawing recipes, not physical hair/cloth/hand dynamics or a claim
of collision-free joints.

Eleven facial drawings explicitly change iris positions, asymmetrical
eyelid opening, brows, lips and cheek response in the same registered
face frame. The head and earring use independent smooth tracks.
The camera is continuously moving, not a cut used to hide contact.
A held moth body pin remains registered to the actual transformed,
visible fingertip through the entire 18-frame contact interval.
The moth's three wing states share the same lower body pin.

## Reproduce at native resolution

From the repository root, use fresh output paths:

```sh
python -m examples.rainlight build NEW_RAINLIGHT
python -m anime_engine validate NEW_RAINLIGHT/scene.json
python -m anime_engine render-project NEW_RAINLIGHT/project.json --out RAINLIGHT.mp4 --cache-mib 0
python -m anime_engine verify-project NEW_RAINLIGHT/project.json RAINLIGHT.mp4
python -m examples.rainlight sheet RAINLIGHT.mp4 RAINLIGHT_BEATS.png
python -m examples.rainlight sheet RAINLIGHT.mp4 RAINLIGHT_ALL.png --all
python -m unittest discover -s tests -p test_rainlight.py -v
```

The build emits ordinary portable `scene.json` and `project.json`,
individual crop-registered PNGs, and `rainlight-report.json`. The report
checks two-bone lengths and wrist registration at all 132 integer frames,
moth/fingertip pin equality and actual projected alpha on both independently
rendered layers throughout contact, and actual source-alpha coverage on
the cuff, shoulder and wrist at every sleeve exposure. It checks bounded
decoded source pixels and distinct actual native frame hashes. A complete
encoded 132-frame decode and frame sheets are necessary for review: geometry
or test passing alone does not constitute animation-quality approval.

No audio, external assets or generative media services are used. This study
shows richer original portraits, visible expression changes, motivated
secondary motion, physical registration and a simple payoff in a real scene.
It remains limited animation: exposure changes are stepped drawings, not
hand-drawn every frame; the camera is a restrained push and the body stays
in a medium-close pose. The character is not claimed to have a full
anatomical or cloth simulation rig, lip sync, or production-grade
feature-film quality. Actual human artist acceptance is still required.
