# Alpha-only extrema in native raster verification

Native checkpoint receipts, PNG sequence verification, lossless master
export and the immutable-source opacity check previously called
`image.getextrema()[3]` on RGBA images. On Pillow 13 this visits and
allocates a temporary single-channel raster for **each of four bands**,
even though these checks consume only the fourth band's two numbers.

Use Pillow's public `image.getchannel("A").getextrema()` instead, on the
same already evaluated/decoded RGBA image. This extracts exactly one
band and scans every alpha pixel. An opaque-only optimization still
requires both extrema equal 255; an RGB lossless master still rejects
any nonopaque authored frame. RGBA PNG receipts still carry their
exact encoded byte hash, SHA-256 of **all** RGBA pixels (including RGB
under zero alpha), and independently measured minimum/maximum alpha.
Export still decodes the same bound bytes, verifies size/mode/format,
ordered frame identity, RGBA digest and alpha extrema, and retains all
source, cache, timing, PCM and final-publication checks. A valid-looking
but falsely claimed alpha range still fails actual export verification.

This is an internal evaluation optimization, not an approximation and
not a new authoring feature or format. Pixel arithmetic, interpolation,
render flags, output codec, cache accounting and existing alpha receipt
schema are unchanged. The existing engine-context binding still means
that earlier checkpoint jobs are recreated under the new source version.
No change to source image identity or memo lifetime; authoring still
uses immutable scene sources only for the opacity memo.

The alpha extraction has one temporary L-mode raster, not four passes
through all channels. It does not replace the source RGBA raster,
decoder, crop/strip hashing buffer, scene caches or encoder. Peak RSS
may not improve: the earlier four scans ordinarily used one temporary
channel at a time and the allocator may reuse that storage.

## Verification and measurement

Focused `test_alpha_scan.py` checks native and odd/single-pixel
PNG receipts with opaque, transparent, mixed and partial alpha, arbitrary
RGB even under alpha zero, against independently computed whole-image
bytes and all-channel extrema; confirms single-channel scanning,
opacity memo identity and exact lossless alpha enforcement. Existing
checkpoint, retained cache, delivery, PNG sequence, lossless master,
opaque affine and render tests continue to exercise real tamper
rejection and encoded source/audio parity.

Profile complete native batch status on the same 320-frame original
geometry fixture and flags in separate old/new engine checkouts, for
example:

```sh
python -m examples.checkpoint_delivery_demo original-fixture
python -m anime_engine.render_batch create original-fixture/project.json native-cache \
    --frames-per-job 160 --cache-mib 64 --total-mib 512
python -m anime_engine.render_batch prepare original-fixture/project.json native-cache --max-new 120
python -m anime_engine.render_batch prepare original-fixture/project.json native-cache --max-new 200
python -m cProfile -o native-status.prof -m anime_engine.render_batch status original-fixture/project.json native-cache
python -m anime_engine.render_batch export original-fixture/project.json native-cache --out native.mp4
```

Use fresh cache directories for old and new source versions. Compare
every native cached PNG, exact per-frame receipt fields other than
context-bound job/checksum identifiers, direct and cached MP4 hashes,
and independently decoded RGB and PCM. Repeat unprofiled native status
and export in alternating order with identical source, flags and
settings; measure process high-water RSS separately from encoder
children. Use the profiler only for attributing the previous discarded
RGB checks, not as the timing benchmark. Real hardware, allocator,
storage performance and other workloads may differ.
