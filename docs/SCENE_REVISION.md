# Scene revision review

Compare the actual evaluated frames of two preserved revisions **of the same shot** after an artist edits layers, light, mouth cels or rig tracks. Unlike `geometry_revision` (reviewing a replacement source alpha silhouette) or `registered_ora` (registered artwork round-trip), this review runs the ordinary scene compositor: transformed art, selected cels, mattes, blend modes, camera and rig motion are all reflected in the output. This does not edit either revision, approve changed anatomy, or infer visual identity.

```sh
python -m anime_engine.scene_revision before/shot.json after/shot.json \
  --frames 0 24 48 72 --out revision-review
```

Choose 1–8 distinct scene-local frame indices, common to both revisions. Both must have the same native canvas and fps. The duration can differ, but each selected frame must exist in both. Review the opening, action and payoff; sample additional events separately as needed. Use `shot_match` instead for cross-camera correspondence between different shots, and `preview` or real MP4 export for continuous playback and audio.

The fresh output directory contains:

- `comparison.png`: scaled, matched before/after images over a dark neutral matte and a visible-change map. A bounding outline helps locate a tiny change that may disappear when downscaled. The orange mask denotes changed pixels, not how large the color difference is.
- `region-00000.png`, etc.: the exact native pixel bounding region of visible change with a 16px surrounding margin. Panels retain native scale when they fit 512×512; otherwise they only shrink. No detail file for a frame with no visible change. All region crop coordinates and hashes are recorded in the report.
- `review.json`: exact native dimensions, frame indices, both source manifest/dependency SHA-256 and byte lengths, added/removed/changed source paths, added/removed/changed layer IDs and changed JSON fields, per-frame raw RGBA hashes, exact changed pixel count, half-open bounds `[x0,y0,x1,y1]` and maximum channel difference. Identical channels have zero count and null bounds. Layer field comparisons are declarations, not interpretations of artistic intent. Dependencies compare relative paths, so renamed-but-identical files are reported as added/removed; both hashes allow inspection.

## Distinguish visible edits from stored values

The raw RGBA comparison counts a pixel if any channel differs, including otherwise hidden RGB at alpha zero. Alpha difference counts alpha changes independently. The tool computes exact 8-bit RGB output after compositing each source onto opaque black and opaque white. `visible_either_matte` is the union of changed pixels on these two backgrounds. `raw_only_pixels` counts raw differences that are not visible on either test matte; this includes sub-rounding differences as well as hidden transparent color. Other backgrounds, color transforms or display pipelines are not guaranteed identical. The panels use a separate dark neutral matte for readability, not for metric calculation. Metrics come from native pixels, never the reduced panels.

The pose section reports differences in projected affine rig pivots, affine coefficients, and inherited opacity for common layer IDs, after ordinary keyframe/IK/camera evaluation. It is a registration diagnostic, **not** a tracker of drawn facial landmarks, mesh vertices, or inferred motion quality. A zero pivot shift does not imply identical appearance, and changed controls can be intentional. New/removed layers are listed separately. No threshold is labelled a creative pass.

## Local and bounded

- A scene JSON and all named asset, cel, cue and optional audio dependencies must be ordinary local files at normalized relative paths inside that scene's directory. No dependency symlinks, URLs, traversal, or external reads. Explicit scene directories can be different; each is treated as its own root.
- Each side gets an independent private temporary source snapshot, up to 1,024 files and 256 MiB total, subject to the engine's existing limits (32 MiB/file, 64M decoded artwork pixels). Sources are hashed while copied, and re-hashed immediately before publication; a changed source causes failure. The report records immutable snapshot bytes actually used for rendering, not filenames alone. Concurrent mutation of inputs is not supported.
- Native frame work is capped at 64 million pixels combined across both revisions. Only one scene is loaded at a time; before frames are staged as raw RGBA (up to 128 MiB) and then compared one at a time to the after side. The sheet is bounded to 1,052×2,925 pixels, with up to eight small detail sheets and a 4 MiB report. These are working limits, not measured total-host memory or real-time guarantees. The preview does not use an extra transform cache.
- No arbitrary output overwrites. On Linux the private staged directory is renamed into place exclusively, after checking input integrity. Failed review is cleaned up. The report includes the PNG hashes and a `review_sha256` over the canonical JSON report without that field; these are integrity fingerprints, not digital signatures or approval records. No audio is rendered or compared beyond source dependency hashes.

Use the sheet to make a human decision, revise the source, and compare again. Never use a pixel similarity number as a substitute for inspecting image quality, animation, lip-sync and final delivery playback.
