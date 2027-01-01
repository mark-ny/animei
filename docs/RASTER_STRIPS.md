# Bounded native raster byte transport

Full-HD and larger renders carry native RGBA images through cache checks and
RGB encoder input. Previously the packed RGBA hash temporarily allocated all
of the source bytes at once, and RGB encoding materialized a whole converted
RGB image and one full packed buffer. Those temporaries could coexist with
the current decoded raster, source assets, rendering cache and the previous
frame's raw bytes.

For actual RGBA rasters, `raster_chunks` now yields full-width sequential
bands, sized against a 512 KiB four-byte-per-pixel target. The final band
may have fewer rows; a one-row minimum handles wide input. This uses
ordinary public Pillow crop/tobytes without private raster APIs. Each
band contains the original pixel bytes, including hidden RGB under
zero alpha. RGBA identity and conversion to packed RGB (dropping alpha,
not flattening or premultiplying) are both pixel-local. Small images remain
a single bounded chunk; non-RGBA conversions retain their established
whole-image path.

RGB24 packing now uses the public `Image.tobytes("raw", "RGB")` packer
directly on each RGBA band, eliminating the intermediate converted RGB
raster. Supported builds that lack the packer fall back to the previous
per-band conversion; other encoder failures are propagated. The 512 KiB
strip budget, raw RGB24 byte order, RGBA digest path, hidden RGB and encoder
deadlines are unchanged. This is an optimization of one transport step,
not of scene composition, PNG decoding or the codec itself.

- Cache receipt, PNG sequence and profiling hashes update one digest
  in the original top-to-bottom, left-to-right order. Exact digests,
  alpha checks, ordered frame counts, encoded PNG hashes, source checks,
  final guarded publication and independent composition are unchanged.
- The existing rawvideo process receives exactly the same packed RGB24
  bytes, one frame at a time. The same writer still retries short writes
  until completion; all strips are sent by a single future with a single
  per-frame stall deadline. A failure terminates FFmpeg and existing
  atomic publication prevents a partial final MP4. The encoder options,
  frame rate, dimensions, audio sample clock and verification are unchanged.
- Source assets, full evaluated native frame, decoder, renderer caches,
  temporary per-band conversion buffers and FFmpeg still consume memory.
  The strip size is not an aggregate memory limit. This bounds temporary
  byte transport within each frame, not the scene raster itself. An entire
  process benchmark also depends on content, renderer settings, allocator
  reuse, and subprocesses; no universal speed or RAM reduction is promised.

## Reproduction

Focused tests: `python -m unittest discover -s tests -p test_raster_bytes.py -v`
compare independent whole-image Pillow and SHA-256 references against
strip output at odd, 1080x1920 and 3840-wide sizes, including transparent
hidden RGB, partial writes, producer failure and non-RGBA compatibility.
The established stall, rendering, checkpoint-job, batch, delivery and
PNG-sequence tests continue to exercise real encoded output.

Use separate original source/caches for the chosen baseline versus this
source (cache engine fingerprints differ). On each checkout, generate
the original nonmusical geometry fixture and run:

```sh
python -m examples.checkpoint_delivery_demo proof-source
python -m anime_engine.render_batch create proof-source/project.json proof-cache \
  --frames-per-job 160 --cache-mib 64 --total-mib 512
python -m anime_engine.render_batch prepare proof-source/project.json proof-cache --max-new 320
python -m anime_engine.render_batch export proof-source/project.json proof-cache --out proof.mp4
python -m anime_engine.render_batch status proof-source/project.json proof-cache --recompute
python -m anime_engine verify-project proof-source/project.json proof.mp4
```

For full-scope measurement, repeat the actual native cached export with
identical input and flags, and compare the complete MP4 and independently
decoded RGB/audio via `anime_engine.render_equivalence`. Measure worker
peak RSS separately from FFmpeg children. For isolated transport
measurement, allocate an original native RGBA fixture in a fresh
Python process, record its initial RSS high-water mark, run the exact
RGBA hash and stream the RGB output into a non-buffering digest sink;
compare its SHA-256 and byte count with a whole-image conversion from
the previous version. The isolated diagnostic is not a real encoder or
complete scene memory benchmark.
