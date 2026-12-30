# Registered medium-to-insert lockbox artwork

This original local example uses the established layered explorer portrait and a *new*, individually editable antique lockbox insert. It demonstrates matching the story prop across a cut, rather than enlarging a flat PNG. The case is drawn from explicit perspective path geometry, with beveled metal borders, screw heads, etched panels, and repeated shape/color motifs. Fixed case, bezel, moving rotor, indicator, seam, supporting hand, key hand, environment and contact shadow are separate artwork/control layers; the two camera perspectives have independently authored hand and environment drawings.

## Generate and inspect

```sh
python -m examples.lockbox_insert_demo new-lockbox-folder --review-folder new-edit-review
python -m anime_engine validate new-lockbox-folder/lockbox-medium-scene.json
python -m anime_engine validate new-lockbox-folder/lockbox-front-scene.json
python -m anime_engine validate new-lockbox-folder/lockbox-insert-scene.json
python -m anime_engine validate new-edit-review/medium/revision/lockbox-medium-scene.json
python -m anime_engine validate new-edit-review/insert/revision/lockbox-insert-scene.json
```

Both native 1080×1920 prop drawings are rasterized directly from original vector/path source at their final scale; the close is **not** resampled from the medium. The native source includes all dependencies and actual rendered bind previews. `--existing-layered` is a shortcut only for a separate, freshly copied existing layered portrait directory; it refuses overwriting existing PNG artwork. Never use an original source or artist's working directory as the destination.

The selected fixed landmarks are defined in `lockbox-model-sheet.json`: medium [530,1360] → insert [620,1060] (dial center); [530,1332] → [620,976] (bezel top); [558,1360] → [704,1060] (bezel right); [365,1450] → [125,1330] (support grip). Exact transformation is close = 3 × medium + [-970,-3020]. A separate rotor top/right uses 19 pixel radius in medium and 57 pixel radius in close; these are distinct from the fixed 28/84-pixel outer bezel. Medium `dial-control` is parented to the existing `map-control` (renamed artwork, existing rig ID retained). Insert `dial-control` and `insert-hand` share the precise pivot [620,1060]. Clock the same rotation on both, e.g. 0→35°, and hold the support hand static. The red index on the rotor turns while the fixed bezel ticks remain stationary. At the end of the turn, animate `lock-indicator` and `lock-seam` opacity to reveal a warm unlock cue. This is an **unlock**, not a physical lid opening. The medium's original right wrist [825,1470] and key-grip pin [842,1564] remain opaque, with new `hand-key.png`; the insert has independently inked grasp silhouette and wrist [902,1009] at neutral. Original hand vector paths are similarity-registered to these two explicit contact/cuff markers at draw time; no rotated PNG. The sleeve has a separate 1800×2200 off-canvas bleed artwork layer (same origin and pivot), so the full rotation does not expose a cropped sprite edge in the viewport. It is intentionally not one of the selected full-canvas ORA paint layers.

The two-dimensional registration is a design constraint for this original prop shot, not solved 3D camera geometry. In a real production, camera changes, actor poses, contact timing, focal length, parallax and lighting still need artist/director approval. No automatic 3D model, automatic hand reconstruction, or production animation quality guarantee is implied.

## Artist revision proof

The example performs the same intentional paint detail revision in both shots: a new small lid engraving, localized metal wear marks and rotor/bezel glints. `review` exports the three registered case/dial artwork identities separately from each actual scene. A local programmatic paint edit applies the detail at the matched source coordinates; no desktop UI usage is claimed. The existing `registered_ora` tool then validates exact per-pixel alpha and original dependency fingerprints, writes an independent source-preserving revision, and renders before/after frames.

The editable ORA, registration sidecar, modified ORA, new revision and actual source/edited previews are available in both `medium/` and `insert/` under review output. In an ORA-capable artist editor, use the same workflow (retain the sidecar unchanged, preserve alpha, make the corresponding detail across all views). This is strictly a color/texture/ink revision. For silhouette changes, use the explicit geometry-revision and registration workflows rather than bypassing the alpha restriction. The demo-generated edit is optional and separate from the actor's base asset fixture; it is not silently substituted in an existing shot.

Native source/regeneration and tests use only original, local path recipes and existing installed Python/Pillow. The actual drawing is stylized 2D cel illustration; no private or protected art or paid model was used.
