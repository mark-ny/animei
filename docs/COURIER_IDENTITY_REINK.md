# Courier identity correction across wide and close shots

The original wide retrieval and close dialogue portrait had visibly
different facial proportions, even though the costume and prop motifs
matched. This source-only correction re-inks the wide character's four
head/face pose banks directly from the established original portrait
vector paths, and adds a neckline overlap tailored to the existing
wide scarf. No finished PNG is scaled to create the revised art.

Generate into a fresh directory using the previously authored native
refined courier source, not a private or external character:

    python -m examples.courier_identity_reink /path/to/courier-refined-scene.json /path/to/new-reink
    python -m anime_engine validate /path/to/new-reink/courier-refined-scene.json

The output is an atomic, non-destructive revision. Only ten explicit
head/face PNGs are replaced, with two dependent previews regenerated.
The scene manifests, pose-state bindings, body, torso, hands, boots,
capsule, stage, all meshes and contact metadata are byte-identical.
The older courier-refinement-report.json is retained as prior revision
provenance; the new courier-head-match.json records exactly what changed.

## Shared character model

Wide local point = .315 × portrait local point + [249.9,380.75].
The original head pivot [540,950] maps exactly to the existing wide
pivot [420,680]. The upright, anticipate, bend and inspect pose banks
use the independently authored front, turn-2, turn-1 and attentive
portrait orientations respectively. The eye/brow/rest-mouth lines are
re-inked in the same coordinate map, combined as the existing full
canvas face-art layer so the old rig and animation recipes stay valid.
Both existing face-bend-blink and face-inspect-blink are preserved as
distinct compatible artist cels. Late inspect uses attentive-down eyes
with concern brows and X rest; do not substitute a frontal face.

The lower neck has a specifically drawn overlap behind the unchanged
jaw, with a small lower alpha fade where it joins the old torso skin.
This removes the internal doubled neck-outline seam of simply using
the portrait neckline at wide scale. It preserves the solid existing
neck pivot and does not modify the torso or scarf pixels.

## Review and shot match

The new head-match JSON records visible path-defined hair highlight,
ear stud, nose rim, chin and stubble marks. Their actual source alpha
is verified on both drawings, and their wide/portrait landmark ratio
is exact under the declared coordinate map. A source contour diagnostic
reprojects the reference alpha solely to measure comparison IoU in a
fixed head crop: this resampling is **not** used to generate artwork.
The actual new native images are rendered directly from path geometry.

The four actual evaluated pose scenes and source match/neck review
sheets demonstrate the corrected registration. The normalized diagnostic
review explicitly crops/resamples source previews for comparison, which
does not imply that wide artwork has the same raster detail as a close-up.
Use actual preceding shot frame transforms and the explicit visible
landmarks to review the intended cut. The actor still controls timing,
head tilt, blink, grip and camera. Different independently drawn costume
and hand shapes may remain noticeable at a dramatic change in framing,
and the procedural illustration remains stylized 2D, not anatomically
guaranteed facial reconstruction or production-grade anime.
