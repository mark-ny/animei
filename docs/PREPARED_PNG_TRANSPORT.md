# Bounded verified PNG snapshots during cached video delivery

The frame-job exporter used to read each complete admissible PNG into a
Python bytes object, load it again through a BytesIO, verify its decoded
RGBA and alpha extrema, and copy the entire decoded image before returning
it to the encoder. The ordered encoder path is shared by single and
multi-job delivery. A native 1080×1920 RGBA copy contains 8,294,400
bytes, even if the encoded PNG is small. A very detailed admissible PNG
can add many more megabytes of transient encoded memory.

Cached delivery now uses the same guarded encoded snapshot helper as
sequence verification and checkpoint prepare/status:

- Read regular-file data through the existing contained no-symlink
  reader, capped by the preflight receipt and its existing byte budget.
  At most 1 MiB is requested per read. Small encoded PNGs (≤1 MiB) use an
  in-memory seekable snapshot; larger inputs use a private temporary
  file. The original full encoded object is no longer retained in Python
  memory through native decoding.
- Compute the encoded SHA-256 from the exact chunk bytes written to that
  snapshot. Compare the preflight byte count and hash **before** Pillow
  sees the snapshot. Validate PNG format, one frame, RGBA mode and exact
  native dimensions, then hash all decoded RGBA including hidden RGB
  below alpha zero, and measure exact alpha extrema. Both must match the
  preflight receipt.
- Return the newly loaded raster itself (the file descriptors and private
  snapshot are already closed). No extra full native RGBA copy is
  needed. A returned image is owned by this call, not a shared cached
  mutable image; next frame decoding creates a new image. Verification
  callers that need only the metadata release the loaded image
  immediately.
- Recheck open-file identity, size, mtime **and ctime**, and re-open the
  guarded relative filename after decoding. An in-place change followed
  by a restored size and mtime, or a replaced leaf, is rejected when
  observed even if the original verified pixels were already loaded.
  The ordered decoded-frame count advances only after every check.
  Final encoded rechecks and source/engine/receipt guards still apply.

This does not authenticate arbitrary rewritten coherent local receipts
against source content; explicit status with recomputation remains the
source-pixel check. The post-decode guard is supplemental, not a
transactional filesystem snapshot or immunity to arbitrary races after
the checks.

There is no changed default frame, compositor, timing, audio,
pixel/alpha hash definition, file format, storage budget, complete
decode requirement or export quality. Existing engine-module identity
binding still requires a new checkpoint after an engine source update.
The private snapshot is temporary, at most one admissible encoded frame
(32 MiB under the checkpoint's existing cap), and is closed on failure
as well as success. Temporary filesystem characteristics, decoded
raster memory, alpha channel, Pillow work buffers, project assets and
FFmpeg remain separate. This is a bound on a particular encoded read
and removal of a full RGBA copy, not a hard system RAM ceiling.

## Verification

```sh
python -m unittest discover -s tests -p test_prepared_png_transport.py -v
python -m unittest discover -s tests -p test_png_snapshot.py -v
python -m unittest discover -s tests -p test_frame_job.py -v
python -m unittest discover -s tests -p test_png_sequence.py -v
python -m unittest discover -s tests -p test_frame_delivery.py -v
python -m unittest discover -s tests -p test_render_batch.py -v
```

The focused tests instrument actual native 1080×1920 prepared PNG reads
(size over 8 MB), refuse reads exceeding 1 MiB or a second full RGBA
copy, independently hash the returned RGBA with hidden RGB and partial
alpha, verify small in-memory frames, reject pre-decode wrong encoded
digest, reject a restored-mtime mutation and leaf replacement after
the actual decode, check private stream cleanup and validate actual
guarded FFmpeg export rejection followed by a clean retry. The previous
implementation fails four of these controlled regressions.

A repeatable resource stress test uses an original seed-generated
1080×1920 RGB texture (random byte generator seed 78013), one moving
partially transparent original geometric foreground, two eight-frame
shots with a two-frame premultiplied dissolve, 24fps, and an original
48 kHz mono PCM track containing sparse impulses (no soundtrack).
Prepare source range [1,13) at divisor 1, cache 0, and budget 192 MiB
in a fresh base and candidate job: prepare three frames, resume, then
verify with independent source recomputation. Compare every native PNG
byte and normalized receipt field, six real cached exports in alternating
fresh worker processes (baseline/candidate/candidate/baseline/baseline/
candidate), and direct native preview. Independently decode every RGB
frame and PCM sample and compare hashes. Report Python process peak RSS,
elapsed wall time and CPU time separately from encoder child processes.
This is deliberately a high-entropy transport stress case, not an
animated film or an artistic quality benchmark.


## Native measured result

On the original stress fixture above, all 12 cached native PNGs and
their source/range/pixel receipt fields were identical after excluding
only the changed engine-context job checksum and derived receipt
checksum. The two overlapping transition frames were included. All 12
PNGs exceeded the 1 MiB spill threshold (7,260,302–7,267,862 encoded bytes).

Three baseline and three candidate cached exports, plus the independent
direct preview, were byte-identical (2,009,241 bytes each; SHA-256
`c5d86059ee3f7a806a575716d568de704cd32225d41d6b212a06b733c38c8f12`).
Each was independently decoded to all 12 native RGB24 frames
(74,649,600 bytes, SHA-256
`4dfc09ea34fdb265d34da91b618aff16fbaaa2ddedd659f965f759029f5640df`)
and the complete AAC-decoded mono PCM16LE output (49,152 bytes, SHA-256
`21fa978f89b6fdfcd6b230b5c5ef876905e67826f19833a53c491a1c23448045`).
The authoritative audio timeline was 24,000 samples with the expected
AAC packet-end padding (24,576 decoded samples); the encoded duration
and frame timestamps were also independently verified by the existing
native exporter. Original source hashes remained unchanged.

Fresh Python-process peak RSS (MiB, FFmpeg excluded) was
47.859/47.734/47.734 baseline, 37.121/37.125/37.121 candidate
(medians 47.734 → 37.121, about 22.2% lower). Median elapsed wall time
was 6.460 → 8.258 seconds, and Python CPU time 3.391 → 3.980 seconds:
this particular benchmark trades slower delivery for bounded encoded
memory and stronger integrity checks. Shared engineering load was not
identical across samples. The measured case is not a universal speed
or memory claim; small/compressible frames and filesystem behavior
can give different results.
