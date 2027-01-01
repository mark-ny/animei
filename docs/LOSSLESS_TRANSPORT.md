# Bounded native lossless frame transport and decode verification

The lossless editor intermediate previously packed each native frame into one
whole RGB/RGBA byte buffer, and for RGB allocated a converted image as well.
Source recomposition for verification repeated that operation. The independent
raw qtrle verifier and the full-project H.264 comparison also accumulated a
whole decoded RGB/RGBA frame in a bytearray before hashing. These were separate
from the already bounded default MP4 encoder transport.

At 1080×1920, a native packed RGBA frame contains 8,294,400 bytes; RGB contains
6,220,800 bytes. Those arrays could coexist with the native raster, converted
images, caches, and buffers inside Pillow or FFmpeg. The read-side array also
grew as a Python bytearray as the pipe produced partial reads.

## Transport changes

- The lossless master keeps the actual evaluated RGBA image and exact alpha-only
  extrema check; RGB still rejects every nonopaque source. Preserves original
  RGBA including the RGB under alpha zero.
- The existing bounded public-Pillow row-band packer supplies RGB24 or RGBA in
  original row order, with a 512 KiB four-byte-per-pixel strip target (at least
  one complete row, so very wide rows can individually exceed the target).
  Every packed chunk is hashed and, when encoding, fully written via the
  existing short-write retry. The receipt is produced only after the exact
  expected packed byte count and the entire successful frame write. Source
  recomposition hashes identical strips without retaining a packed frame.
- The actual qtrle pixel verifier hashes the decoded pipe in at most 1 MiB
  reads, accumulating a count rather than a full raster. The actual MP4
  comparison also computes each decoded native RGB frame hash and the complete
  ordered RGB stream hash together in bounded reads. Every short/truncated
  frame, extra output and decoder error still rejects. PCM decoding, including
  exact presentation sample and codec-padding accounting for MP4, is unchanged.
- The writer or verifier still submits one entire frame as one future with the
  existing per-frame stall deadline; the MP4 comparator also retains its
  overall decode deadline. Splitting reads/writes does not grant a fresh timeout
  for every strip. Abort, guarded publication, exact stream clocks, source
  closure, output byte limits, and independent decoded checks are unchanged.
  No default encoder flags, pixel arithmetic, report schema or hash formats
  have changed.

The new bound concerns **packed transport**: no whole-frame encoded RGB/RGBA
byte array owned by these production loops and no whole decoded frame array
owned by these verification loops. Native evaluated rasters, any composited
images or rendered caches, Python/Pillow allocator state, FFmpeg encoder/decoder
memory and filesystem buffering are separate. This is not a hard process RAM
limit or a universal latency guarantee.

## Reproduction

```sh
python -m unittest discover -s tests -p test_lossless_transport.py -v
python -m unittest discover -s tests -p test_lossless_master.py -v
python -m unittest discover -s tests -p test_render_equivalence.py -v
```

The focused tests exercise the native packed and odd-size raster transport,
hidden RGB under alpha zero and exact per-strip write/hash agreement through
short-writing streams. An independent short-reading stream checks exact frame
boundaries, per-frame hash, aggregate hash, truncation and preservation of
trailing bytes for the existing EOF guard. Two actual 1080×1920 entry-point
tests reject any attempt to request the previous full-frame decoder array. The
v0.56 control fails both tests at a request for 8,294,400 or 6,220,800 bytes;
the bounded implementation passes while retaining exact decoded reports and
PCM/video verification.

To compare real workload high-water RSS rather than only isolated packing,
generate an original native 1080×1920 29 fps two-shot project and explicit
alpha/opaque variants, with authored motion and original normalized PCM. Export
and reverify a native 28-frame lossless qtrle MOV in RGBA and RGB modes on
baseline and candidate, independently decode all pixels and PCM, compare the
entire MOV and all report bytes, compare decoded full project native H.264/AAC,
and record worker-process elapsed time and high-water RSS from fresh alternating
runs. Measure FFmpeg separately if needed: worker RSS alone excludes children.
The output may vary with concurrent workload, asset complexity, renderer
options, processor, disk and codec versions; actual 4GB Lubuntu/editor
acceptance remains unverified.
