# Bounded exact review-frame transport

The native scene-revision and consecutive motion-review diagnostics previously
allocated full-size raw RGBA differences, split channels, black/white opaque
matte composites, their differences and visible masks. Motion review then
discarded the full visible mask and allocated one more full packed RGBA
array solely to hash the frame. The preset-comparison worker also retained
whole packed RGBA arrays while calculating two digests. These paths matter
on a low-memory workstation even when the video encoder is already streaming.

The review implementation now divides exact pixel-local matte arithmetic into
full-width row bands with a **512 KiB target per four-byte-per-pixel raster**,
at least one complete row. Each band uses the same existing Pillow operations:
raw RGBA difference and alpha, RGB over opaque black and white, max per
channel, and the union of the two visible masks. Counts sum, maxima reduce
by max, and each band's exclusive bounding box is translated then unioned
in original native coordinates. No downsampling influences measurements.
Where the visible mask is needed for scene revision, the caller still gets
the exact complete native L mask; motion review uses just metrics. Native
matte flattening composes bounded RGBA bands into the same full RGB raster
before the existing thumbnail resize. Comparison panels are processed one
at a time. The resulting PNGs and JSON reports preserve their existing
formats and pixel/pose/hash definitions.

Frame hashes use the existing bounded RGBA row packer, including hidden RGB
under alpha zero. The render-comparison worker updates its independent
per-frame and complete ordered RGBA digests in the same strip order, with
an exact native byte-count guard. Scene revision writes each before-frame
raw private spool in hashed strips, then verifies its exact expected size
and SHA-256 under the contained no-symlink reader before reconstructing the
previous raster. A corrupted same-size temporary frame now refuses
publication rather than associating its difference metrics with an unrelated
earlier hash. Existing source closure checks, report caps, temporary cleanup
and guarded publication remain intact.

These are bounds on particular intermediate raster/packed buffers, **not**
hard process RAM caps. Native source composites, an optional complete L
mask, full RGB thumbnail source rasters, reconstruction of one verified
packed previous frame, cached scene assets, allocator state and FFmpeg have
their own storage. The renderer and encoder defaults are unchanged. No
artwork, motion, soundtrack, timeline, or output codec is modified.

## Verification

```sh
python -m unittest discover -s tests -p test_review_transport.py -v
python -m unittest discover -s tests -p test_scene_revision.py -v
python -m unittest discover -s tests -p test_motion_review.py -v
python -m unittest discover -s tests -p test_render_compare.py -v
```

Tests compare strip metrics/visible mask and matte pixels with the original
whole-frame Pillow arithmetic, odd sizes, cross-band changes, hidden
transparent RGB, exact frame and aggregate hashes, source/spool integrity,
and actual native entry points with guards against full-frame intermediate
differences or packed hashes. The previous version fails these guards on
8,294,400-byte native RGBA and accepted a deliberately mutated spooled frame.
Run a fresh native baseline/candidate comparison on the same original
source: all consecutive diagnostic report/PNG bytes and same-frame revision
artifacts must match, exact selected native render comparison hashes must
match, and independently decoded native RGB/RGBA and PCM plus encoded
exports must agree. Compare fresh Python-process peak RSS separately
from FFmpeg and other processes. Shared-host run times and workload
complexity affect results; do not extrapolate to a physical user device
or imply studio-quality creative acceptance.
