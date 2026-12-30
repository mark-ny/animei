# Consecutive-frame motion review

Use this local advisory tool to inspect a beat that pops, drifts, stops unexpectedly, or changes a held drawing. It evaluates **every native frame** in the selected half-open interval and measures the exact differences from the preceding frame. It does not sample at low render resolution, infer visual landmarks, assign an aesthetic score, or certify that motion is appropriate. It does not modify the scene, artwork, or existing render commands.

```sh
python -m anime_engine.motion_review scene.json --range 34 42 \
  --control head --control right-hand --control pelvis \
  --drawing face-art --drawing torso-art \
  --speed-px-s 300 --acceleration-px-s2 5000 \
  --visible-fraction 0.15 --out review-new
```

Replace the IDs with existing rigid controls and drawable layers in the scene. All three thresholds are optional and user-chosen; no thresholds are assumed. A threshold exceedance is an advisory, never a failed quality grade. Cameras, deliberate fast action and editorial holds may legitimately trigger these measurements.

- `motion.json`: source file lengths and SHA-256 fingerprints, native dimensions, fps, exact evaluated frame RGBA hashes, adjacent raw RGBA / alpha / visible matte difference (pixel count, exclusive bounding box, maximum channel delta), projected control position and displacement, speed in pixels/second, acceleration from two successive velocity intervals in pixels/second², selected drawing asset and original cel/mouth slot, inherited opacity and source-slot change. First frame has no prior sample; second has velocity but no acceleration. All measurements include camera transformation. The rigid control pivot is not a deformed mesh vertex or tracked visible landmark. A drawing slot change may reuse the same PNG and may be invisible; the actual composite metric is separate.
- `motion.png`: up to 12 actual evaluated frames, scaled for contact-sheet review, selected by opening/end, largest visible changes, accelerations and drawing-slot events. Amber bounds mark the prior-to-current changed visible region; cyan circles mark projected control pivots. These are *selected* frames, not a substitute for full-rate playback. All consecutive observations remain in JSON.
- `source_revision_sha256` binds the report to the exact local source closure. `review_sha256` binds its canonical JSON fields (excluding itself), and the report records the PNG hash. Re-run after artistic edits; to compare revisions, run both against equal dimensions/fps and the very same frame interval and selection. For exact same-frame before/after color and geometry comparisons, use `scene_revision`; for source exposure editing, use `exposure_sheet`; for cuts, use `shot_match` or actual project preview. This tool takes one scene, not a multi-shot timeline, and does not calculate motion across cuts.

The tool requires a fresh output directory. It uses the existing scene-revision contained local snapshot, no URLs or dependency path traversal, rejects symlink assets and source drift, and atomically publishes only the two review files after success. Review caps: 2–96 frames, 200 million evaluated native pixels (e.g. all 96 at 1080×1920), at most 12 controls and 12 drawing layers, 256 MiB staged compressed source bytes, 1,024 source files, 4 MiB report. Only one loaded scene and two successive native RGBA composites are retained, plus bounded thumbnails and transient difference/flatten buffers. Existing Scene limits apply. These are resource caps rather than measured total process RAM or timing promises. On a low-memory workstation choose a shorter range. No audio or motion estimation is performed.

## Native calibration example

On the original courier source, the range [34,42) (8 native 1080×1920 frames, 24 fps) produced 7 adjacent observations, 0 exact/visible holds, and one advisory using the sample command thresholds: F35 head speed 303.65 px/s versus the declared 300 px/s. The actual face exposure switched F37 and F39; the changed visible composite area ranged from 219,629 to 278,246 pixels on the seven pairs. The contact sheet is actual rendered source, not a drawing proxy. This is a diagnostic observation of an authored movement, not evidence that the motion is defective, professionally attractive, or that performance is generally fast. Continuous motion and human judgment are still necessary.
