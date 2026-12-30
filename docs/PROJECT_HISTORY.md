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

## Portable project bundles: back up the actual referenced assets

A checkpoint is intentionally small and cannot recover missing source bytes.
For an independent, movable backup use a **project bundle**. It stores the
exact selected project manifest, the ordinary validated scene JSON files, and
all referenced local art, mouth cues and optional project master WAV. Multiple
shots referencing the same source include it only once. Unreferenced folders,
credentials, caches, drafts, unrelated documents and renders are not scanned or
copied. You can move the resulting ZIP to a different directory or computer.

```sh
python -m anime_engine.project_bundle pack renders/trail-signal/project.json --out renders/trail-signal-backup.zip
python -m anime_engine.project_bundle restore renders/trail-signal-backup.zip --out renders/trail-signal-recovered
python -m anime_engine.timeline preview renders/trail-signal-recovered/project.json --frame 24 --out renders/recovered-frame.png
python -m anime_engine render-project renders/trail-signal-recovered/project.json --out renders/recovered.mp4
```

The ZIP is a data-only format (`animei-project-bundle-1`), not an executable or
an arbitrary archive import. Pack and restore both validate the independent
project; compare returned `sha256` revision IDs to confirm the same bundle.
Restore checks every indexed byte count and SHA-256, rejects extra/duplicate
members, traversal, symlink entries, unknown compression, ZIP64 and oversized
archives, and rechecks the precise validated dependency set. It never calls a
generic ZIP extractor. The fresh project directory is staged privately and
published atomically **only if the destination does not exist** (Linux atomic
no-replace directory rename; other systems fail closed). The original files
are not modified. A local project containing symlink aliases which cannot be
faithfully reconstructed as ordinary local files is rejected during pack.

Limits: 4,096 dependencies, each at most 64 MiB under the normal validation
limits; 256 MiB total dependency content, plus up to 1 MiB manifest and 2 MiB
index. ZIP entries are uncompressed to avoid decompression expansion and keep
CPU demands low. The central directory is capped at 8 MiB and names at 1,024
UTF-8 bytes. Disk space is needed for the staging copy during validation.
The backup is plaintext, not encrypted; only pack authorized source material
and store/transfer the ZIP securely. Content hashes detect changes, not author
identity. Optional incoming-shot dissolve overlaps remain part of the selected
manifest and checkpoint comparisons report effective timeline frames (source
lengths minus overlap), not the sum of untrimmed shot spans.
