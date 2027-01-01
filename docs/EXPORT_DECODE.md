# Single-decode checkpoint export

Once a native cache is complete, `frame_job export`, `frame_delivery export`
and `render_batch export` can assemble it into a verified MP4 without
decoding every PNG twice. No option, new format, byte-cap change or video
encoder change is necessary. Old cache engine fingerprints remain bound
to their exact source modules; generate fresh caches after an upgrade.

## Integrity and work scheduling

- Before encoding, all existing locks remain held. The operator's
  source closure and current settings reconstruct canonical expected
  headers and source/timeline mappings. The preflight checks contiguous
  complete ranges and directory members, bounded receipt JSON,
  strict PNG metadata shape (integer byte count, lowercase 64-digit
  encoded and RGBA digests, two ordered integer alpha extrema in 0–255),
  source-mapping receipt checksum, and each exact encoded byte count and
  SHA-256 against the snapshot of those claims. This is a preflight,
  **not** proof that the claimed raster is correct.
- During encoding, each bound receipt is reread and compared against
  that same captured claim. One bounded PNG payload is read from a
  contained no-follow ordinary file; size and descriptor stamps must
  stay unchanged across the read and its actual bytes must hash exactly
  to the captured encoded digest. The very bytes that were checked are
  decoded by Pillow. PNG format, one frame, dimensions, RGBA mode,
  decoded pixel bytes and alpha extrema all must match. Only a
  successful decode advances the consecutive frame counter.
  Multi-range delivery additionally enforces the full project's
  absolute sequential order, independently of individual range counters.
- The normal private temporary MP4 encoder validates full video decode,
  frame timing, AAC decode and the project/audio source checks. Before
  accepting the output, every claimed input must have been decoded
  exactly once in sequence, including every selected range. Only
  then can the immutable receipt snapshot be the target for another
  complete exact encoded-byte recheck. The source, toolchain, lock,
  layout, receipts and byte totals remain guarded; final publication
  is a no-overwrite atomic link. If anything fails, no fresh final
  MP4 is published. All committed frame files remain untouched.

`prepare`, `resume`, `status` and `verify` still fully decode cached PNGs
on their first scan. New frame commits independently compare the PNG
decode with the evaluated source raster. `--recompute` still independently
evaluates every selected frame from the project. This is the same
trusted/cooperative local-cache boundary, not cryptographic provenance.
A malicious operator who fabricates coherent PNG pixels and receipts
before the operation begins still needs an independent recomposition
check. No cross-operation validation memoization was added.

## Tests and performance measurement

Focused tests count first-scan and actual encoder decodes. They refuse
ill-typed and oversized receipt claims, syntactically valid but false
RGBA/alpha digests, wrong PNG format/dimensions, same-length and
restored-mtime modifications, transient inode and symlink replacements,
and incomplete or out-of-order decode coverage. The normal final
post-encode rescan still rejects modified PNGs or receipts, even after
successful encoding.

To measure locally, generate the reproducible original geometry fixture:

```sh
python -m examples.checkpoint_delivery_demo proof-source
python -m anime_engine.render_batch create proof-source/project.json proof-cache \
  --frames-per-job 160 --cache-mib 64 --total-mib 512
python -m anime_engine.render_batch prepare proof-source/project.json proof-cache --max-new 320
python -m anime_engine.render_batch status proof-source/project.json proof-cache --recompute
python -m anime_engine.render_batch export proof-source/project.json proof-cache --out proof.mp4
python -m anime_engine verify-project proof-source/project.json proof.mp4
```

Use a separate fresh output/cache directory for the exact v0.51 checkout,
with identical Python/Pillow/FFmpeg versions and all eight render flags.
Measure repeated real CLI exports of the complete caches to fresh
filenames, alternating order; also compare against a direct normal
`render-project` MP4 using `render_equivalence`. A cProfile export can count
`_decoded_png`, `_same_encoded_png` and `PreparedRange.frame` calls (run
separately from timed CLI trials). For 320 frames the prior path should
perform 320 initial PNG decodes plus 320 encoder-input decodes, while the
new path performs 320 encoder-input decodes only, bracketed by two full
bounded encoded hash checks. Encoder and independent output decode are
unchanged. This removes redundant decoding, not rendering or the actual
cache verification. Throughput and peak memory depend on the source,
content, encoding settings, storage and concurrent load; no universal
speed or memory reduction is promised.
