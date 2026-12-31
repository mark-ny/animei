# One-command local studio range delivery

Use the studio delivery wrapper when an artist or editor needs a single portable review folder rather than separate preview, native master, cue sheet and backup commands. It does not replace the existing full-project studio review/export, workbench or standalone render/editor tools.

```sh
python -m anime_engine.studio_delivery export project.json \
  --range 52 60 --divisor 4 --pixel-format rgb --out delivery

python -m anime_engine.studio_delivery verify delivery --project project.json
```

The wrapper snapshots one exact, validated project source closure, then uses the existing preview, lossless master and editor handoff tools on that same revision. The selected interval is half-open `[start,end)`, in absolute project frames. A divisor of 4 (default) gives a quarter-width and quarter-height review (rounded down to positive even dimensions); 2 gives half-width/height; 1 is full size when dimensions are even. The native master always retains native dimensions. Explicit `--pixel-format rgba` preserves actual authored alpha; default RGB refuses nonopaque native pixels rather than discard alpha.

The generated fresh folder has:

- `preview.mp4`: actual range H.264/AAC review, rendered from the original source at the selected divisor, with complete decoded frame and audio timing checks. Use it to watch motion and listen to the soundtrack. It is lossy, with no alpha channel: the ordinary preview renderer drops alpha rather than providing an explicit composited backdrop, so do not judge transparent edges from this playback.
- `editor/`: existing independently verified editor handoff, exact native lossless QuickTime MOV and PCM, JSON cue sheet, per-frame contributor CSV, derived markers CSV. This is baked media with precise timing, not independent editable shot/audio tracks or a vendor-specific editor project.
- `delivery.json`: checksummed exact source closure and revision, selected native interval and dimensions, preview output size/FPS/frame/audio presentation counts, decoded preview RGB24 and PCM16 byte counts and digests, editor receipt, exact file inventory, optional source archive receipt, human review requirement.

## Optional source backup

Only include the editable project source when explicitly chosen and permitted to share its referenced artwork, audio and other assets:

```sh
python -m anime_engine.studio_delivery export project.json \
  --range 52 60 --divisor 4 --include-source --out delivery-with-source

python -m anime_engine.studio_delivery verify delivery-with-source
python -m anime_engine.project_bundle restore delivery-with-source/source.zip \
  --out restored-project
```

The `--include-source` flag adds `source.zip`, a separately validated byte-exact project bundle of the **complete** referenced project closure, not just selected shot frames. This is intentionally off by default. A package containing it can be verified against the independently restored backup even when the original source directory is unavailable. Pass `--project project.json` to verify against an additional explicit original source as well; this requires its revision to be identical. Without the backup, verification requires the explicit project. Nothing uploads or shares the bundle automatically.

## What verification establishes

Export builds original source bytes once into a private snapshot. The native MOV is independently checked against actual rendered RGBA/RGB pixels and normalized PCM, exact stream counts and rational PTS; the editor receipt records exact weights, sample trims and ranges. Preview is rendered from the same project and is independently decoded with exact frame/sample timing, and the verifier checks its presentation frame count and audio duration agree with native. AAC decoded padding may be up to 1023 trailing samples; the effective presentation duration must match. Lossless native PCM has no codec padding. The preview digest differs from the native digest by design.

Later verification reads contained bounded copies of the exact package files, reconstructs the optional source archive and validates its actual dependency closure, then independently rebuilds the native pixel/PCM proof and **also renders a new preview from the source**. All decoded RGB24 and decoded PCM16 preview bytes must match the selected preview's separately decoded digests. This detects even a valid same-duration substitute MP4 whose package hashes were coherently recomputed. Codec/Pillow versions, platform behavior or encode flags can affect lossy preview results: if the fresh decoded preview differs using a different installation, fail closed and regenerate from authorized source; no cross-version bit-exact guarantee. The native output checks remain independent. Verification does not prove cryptographic authorship or artistic quality.

No arbitrary paths from the package are executed, no untrusted HTML/project code is launched, and no editor-specific import or GUI playback has been tested. A human still needs to inspect actual motion, alpha compositing, narration, timing, and finished editor output. Qtrle RGB/ARGB MOV compatibility and color interpretation depend on editor support; use the existing PNG sequence workflow where needed.

## Local bounds

This wrapper inherits the tighter native lossless limit of 120 frames, 15 seconds and 64 million source pixels. Preview output is additionally capped at 64 MiB; the native MOV is capped at 256 MiB, each receipt/CSV at 2 MiB, and optional ZIP uses the existing bounded project archive and dependency limits. These are output caps; encoding and verification need extra temporary space for source snapshots, private videos and optional restore copies. On low-memory hardware choose a short range and divisor 4, but note that the original source is still evaluated at native resolution before downsampling. Full source and lossless verification are deliberately slower than an ordinary preview. No speed or RAM guarantee; use the existing single-preview tool if only motion review is needed. Package publication is atomic into a fresh directory after all checks, with no source edit or overwrite.
