# Original three-quarter explorer model sheet and lantern staging

```sh
python -m examples.three_quarter_explorer_demo native-portrait
python -m anime_engine validate native-portrait/three-quarter-scene.json
python -m anime_engine validate native-portrait/three-quarter-payoff.json
```

The same fictional original explorer (navy bob, copper complexion, teal eyes, two gold hairpins, hoop earring, teal travel jacket and strap) is independently redrawn in a three-quarter-right medium-close composition. The two head angles have genuinely different authored silhouettes; nose and chin contours, near/far eyelids, iris direction and hair mass are independently drawn. No image from the frontal rig is enlarged or rotated to make the new head. All source art is directly rasterized from editable coordinates to 1080×1920 with 2× antialiasing. The stage uses native stone doorway/window, moon, depth layers, original bent arm, overlapping hand and brass lantern, and a controllable warm light layer. The visual language is stylized illustration, not photoreal, Disney-quality, or an autonomous art model.

## Pose bank

`model-sheet.json` lists the explicit shared canvas, pivots, grip coordinate and key attentive/wonder drawing identities. The head, eyes, brows and mouth must switch together when changing pose orientation:

- Attentive (down): `head-down.png`, `eyes-down-look-right.png`, `brows-down-curious.png`, `mouth-down-neutral.png`.
- Wonder (up): `head-up.png`, `eyes-up-surprise.png`, `brows-up-raised.png`, `mouth-up-wonder.png`.

Each orientation has distinct neutral/look-right/half/closed/surprise eyelid drawings, neutral/raised/curious eyebrows and neutral/wonder mouth cels. Names without the pose prefix denote the down versions only. Up facial registration is not interchangeable with down artwork. Preserve the artist's original variants, do not substitute an arbitrary frontal one. The down and up head silhouettes share the same neck region and attachment pivot. Review pose switches visually at shot boundaries or explicit hold cels; the fixture does not automatically draw new in-between anatomy.

The bent arm is a specific authored bind pose and follows the upper-arm control. Keep elbow and wrist rotations fixed unless authoring a new bent-sleeve drawing/mesh; otherwise the hand may disconnect. The lantern is attached to the hand-control hierarchy. Exact shared grip point [815,1035] has solid alpha on both grip and lantern. Use modest shoulder/torso motion or a camera move to create motivated action while retaining hand contact. Glow is a separate opacity track. This is not a replacement for separately articulated full-body meshes from the previous example.

The example emits inspectable actual neutral and reaction rendered PNGs and a source-only model sheet. Tests check independent alpha silhouettes, common attachment region, actual grip overlap and pose-specific eye/brow/mouth artwork remaining inside the head alpha. The render/acting team owns multi-shot timing and motion review.
