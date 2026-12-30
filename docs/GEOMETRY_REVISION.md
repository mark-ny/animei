# Reviewed silhouette revision

Use registered ORA to change interior ink, texture and color without changing alpha. For a deliberately redrawn silhouette, use this local review operation on one static artwork layer. It does not assume that changed pixels preserve the rig.

```sh
python -m anime_engine.geometry_revision inspect scene.json hand-art revised-hand.png anchors.json review
# Open review/geometry-review.png; inspect original, proposed, red/green alpha difference,
# and the attachment landmarks. Read approval.json including its source/art SHA256 hashes.
python -m anime_engine.geometry_revision apply scene.json hand-art revised-hand.png anchors.json revision --accept EXACT_APPROVAL_SHA256
python -m anime_engine validate revision/scene.json
```

Example explicit registration:

```json
{
  "version": 1,
  "anchors": [
    {"id":"wrist","point":[650,1090]},
    {"id":"palm","point":[650,1135]}
  ]
}
```

Choose 2–32 distinct registered points on the actual drawing, not guessed scene-space coordinates. Both source and replacement must contain solid alpha across a 3×3 neighborhood at each landmark. A covered parent control pivot and covered weighted-mesh bone pivots must be explicitly listed, within 0.75px. Both art files must be full-canvas PNGs and any alpha bounds shift is bounded to 128 pixels. The review report contains changed alpha pixel count and bounds, source dependency hashes, exact replacement PNG digest and approval digest. The output review shows additions green, removals red and landmark crosses. Opacity/shape changes that move a covered attachment fail rather than silently applying.

If the layer has a mesh, actual engine rasterization verifies complete alpha coverage at bind pose before review and again before publishing. Existing mesh topology, weights, transforms, camera, timing and all other layer references remain unchanged; this is **not** mesh retopology, rig re-registration or motion quality assurance. Re-review the animated shot for foldovers, visible contact and depth order. For timed cels, edit the selected variant explicitly using the other registered drawing workflows; the operation here accepts one static drawable layer only. No in-place overwrites: the source and all original referenced files remain byte-identical; revision writes a distinct replacement file into a new validated directory and publishes atomically on Linux. Reopening with changed source, art or anchors invalidates prior approval. The digest is an exact review token, not a signature or proof of human approval. Do not approve external art without the artist/user's actual approval.

## Native full-body demo

```sh
python -m examples.full_body_explorer_demo native-full-body
python -m examples.geometry_revision_demo native-full-body/full-body-scene.json geometry-proof
```

The native 1080×1920 original explorer stage is drawn from author-defined paths with two weighted sleeves, two weighted trouser strips, separately articulated boots and lantern. It preserves the same fictional explorer identity, now with explicit pelvis, torso, thigh, shin, foot, arm and hand anchors. The fixture has editable `landmarks.json` and per-part mesh verification report. Both knees support a tested ±65° relative bend across ±35° hip rotations; these are sampled checks, not universal guarantees. The artist example provides a separately positioned soft ground shadow layer so the acting workflow can follow planted-foot midpoint rather than leaving a static shadow in the background. The lantern handle, hand grip and foot soles carry explicit coordinates to support the independent contact solver.

The demonstration creates a new original relaxed hand with individual finger contour, thumb and interior linework, reviews the silhouette change and explicitly approves only its own original test drawing. The actual revised native rendered frame is saved, with wrist/palm registration preserved. The style remains deliberately illustrated; no claim of Disney-quality or automatic anatomy generation.
