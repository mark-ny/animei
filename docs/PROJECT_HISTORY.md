# Recoverable project revisions

Save an immutable **timeline checkpoint** before a risky edit. A checkpoint
records the validated shot order, source-frame trims, canvas, optional project
fields, and SHA-256/byte counts of every uniquely referenced scene and its
validated local assets (including mouth cue files and, when supported, the
project master audio). It stores **no copied artwork, video, or audio**.

## Example: approve a cut, then experiment

Run from the repo root:

```sh
python examples/timeline_demo.py renders/trail-signal
python -m anime_engine.project_history snapshot renders/trail-signal/project.json --out renders/trail-signal/v1.checkpoint.json
python -m anime_engine.timeline trim renders/trail-signal/project.json --shot lantern-detail --start 8 --end 28 --out renders/trail-signal/trimmed.json
python -m anime_engine.timeline reorder renders/trail-signal/trimmed.json --order lantern-detail establish return --out renders/trail-signal/experimental.json
python -m anime_engine.project_history snapshot renders/trail-signal/experimental.json --out renders/trail-signal/v2.checkpoint.json
python -m anime_engine.project_history compare renders/trail-signal/v1.checkpoint.json renders/trail-signal/v2.checkpoint.json
python -m anime_engine.project_history restore renders/trail-signal/v1.checkpoint.json --out renders/trail-signal/recovered.json
python -m anime_engine.timeline validate renders/trail-signal/recovered.json
```

The comparison reports the before/after shot order, frame counts, changed
source ranges and scene references, added/removed shots, changed project
fields, and added/removed/changed dependency paths. `inspect` shows the
checkpoint's manifest, dependency digests and stable revision fingerprint:

```sh
python -m anime_engine.project_history inspect renders/trail-signal/v1.checkpoint.json
```

Reopening `recovered.json` gets the old cut, leaving the experimental and
original files intact. The same validated content produces the same checkpoint
hash irrespective of output filename. Keep checkpoints beside the manifest so
relative paths still work. Checkpoints are not renderable project manifests.

## What restore does (and does not do)

- Restore first validates a private temporary manifest using normal `Project`
  validation, then matches its actual scene and asset SHA-256 digests against
  the checkpoint. It publishes the new manifest atomically with no overwrite.
- If a drawing, scene, cue file or audio dependency has changed or disappeared,
  restore fails instead of pretending the old cut is reproducible. Recover the
  original source revision yourself from a separate backup or version control,
  then retry. This is not a file backup, a global editor undo stack or a Git
  replacement. It does not preserve unreferenced source files.
- No arbitrary asset paths are opened from checkpoint hash metadata. Only
  dependencies discovered by validated local scenes/project audio are hashed.
  Imported checkpoints are data only; their checksum detects accidental damage,
  not signature-based authenticity. Restore still validates paths and content.
- Explicit filenames only; no recursive filesystem scans, network, or private
  file duplication. Source/target symlink and cross-directory outputs are
  rejected. Avoid editing or moving assets concurrently while taking or restoring
  a checkpoint. The feature is designed for the local Linux/Unix workflow.
- Each record is limited to 2 MiB, at most 4,096 dependencies and a combined
  256 MiB streaming hash budget. Ordinary project and scene validation limits
  still apply. Hashes may reveal equality of files, and records include local
  relative asset names; keep checkpoints private when the project's paths or
  source content are private.
