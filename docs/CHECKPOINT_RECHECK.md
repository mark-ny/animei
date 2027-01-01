# Exact-byte final checkpoint rechecks

The `frame_job`, `frame_delivery` and `render_batch` commands retain the existing
bounded local cache verification workflow but avoid decoding an already
validated PNG a second time for the final guard of the same operation. This
does **not** change native rendering or video/audio encoding, cache byte caps,
job format, source/toolchain identity, contiguous range rules, or the explicit
`--recompute` option. It needs no new option or dependency. As before, a changed
engine source fingerprint means that batches created with earlier releases need
to be prepared again under the new engine; do not transplant headers.

## What is checked

1. For prepare and verify, with the existing exclusive job locks held, an initial full scan validates
   the shaped, bounded header, contiguous record directories, all receipt
   contents and every PNG: exact format and native dimensions, one RGBA image,
   decoded pixel SHA-256 and alpha extrema, encoded-byte SHA-256 and byte size.
   A new prepared frame is still evaluated, encoded and independently decoded
   before its atomic PNG/receipt directory commit.
2. In v0.52, export preflight validates the exact encoded bytes and captures
   strictly shaped receipt claims; it does not yet decode those PNGs. Every
   actual encoder input independently decodes those same bytes and verifies
   native RGBA hash and alpha. The export requires complete sequential decode
   coverage before the final check, so no unvalidated receipt can be used as
   a final guard target. See [single-decode checkpoint export](EXPORT_DECODE.md).
   Full decoded MP4, frame timing and whole-project PCM verification are
   unchanged. `--recompute` still independently recomposes every cached
   image from the bound source and checks the RGBA hash.
3. Before success is reported or the MP4 is published, a complete final scan
   checks the layout/count, header, parsed receipt values, reconstructed source
   mapping, byte caps, and every encoded PNG's exact length and SHA-256 against
   the **in-memory validated receipts from this one locked operation**.
   It streams bounded byte chunks from contained, no-follow paths and checks
   descriptor identity/size/mtime across the read. It never trusts unchanged
   size/mtime as a substitute for the hash, requires actual decode-confirmed
   receipts before this final guard, and never uses cross-operation memoization.
   Identical encoded bytes from a successfully decoded PNG under the same
   guarded decoder/toolchain imply the same decoded pixels; the final scan
   need not allocate another native RGBA image or rehash another raw array.

Regression tests inject changes between initial validation and final guard,
including a same-length, same-inode modification with restored mtime. Status,
new-frame preparation and export refuse the changed bytes; export does not
publish an MP4 after a failed check. Tests also count the actual decode and
complete encoded-recheck calls, while the export tests count the encoder's
validated frame calls. The previous interruption, stale-source, out-of-order,
symlink, lock, byte-budget, independently recomputed pixel, and exact audio
clock tests remain applicable. This remains a trusted/cooperative local cache,
not a signed artifact format or a defense against a privileged concurrent
writer rewriting both original source and cache before the operation begins.
An independently re-evaluated `--recompute` check is appropriate for a cache
whose original production is uncertain.

## Reproduce the native benchmark

`examples.checkpoint_delivery_demo` generates an original two-palette native
vertical geometry fixture, 320 frames (1080×1920 at 29 fps), with a
premultiplied dissolve across the 160-frame job seam and original nonmusical
PCM diagnostic impulses. Prepare complete caches from the *same* project in
separate output directories using the exact v0.50 and current source trees;
all eight render environment flags and the local Python/Pillow/FFmpeg versions
must be identical. Use two 160-frame jobs with cache 64 MiB and total logical
budget 512 MiB. Compare actual CLI `status` timings after caches are complete,
run `status --recompute`, export to fresh MP4s and compare against a normal
`render-project` output with `render_equivalence`. Never reuse a cache created
under a different engine source fingerprint to measure the results.

The optimization removes one native decode pass per successful status,
prepare or export operation, not all cache verification. Performance depends
on native resolution, PNG content/size, concurrent system load, storage and
codec; it is not a universal speed or memory guarantee.
