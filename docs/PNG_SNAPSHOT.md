# Bind decoded PNG receipts to the exact encoded bytes

The lossless RGBA sequence and native checkpoint prepare/status paths formerly
decoded an open PNG, rewound that file, and hashed its encoded bytes via a
second read. They compared the file descriptor's inode, byte size and mtime.
This catches many ordinary edits, but not all changes to a live file: a writer
can replace bytes in place without changing the file's length and explicitly
restore its mtime. If the write occurs between decode and hashing, the receipt
can describe RGBA pixels (including alpha) from one file revision while
binding a SHA-256 from another revision.

A deterministic native 1080×1920 test reproduced such a mixed receipt using a
different original pixel pattern with the exact same encoded size. Two
end-to-end regression tests also reproduce the former issue in sequence
verification and interrupted checkpoint resume. These tests introduce a
controlled local mutation at the pixel hashing boundary; they do not assert
that accidental concurrent modification is typical.

## Guarded snapshot

The verifier now opens the bounded canonical source through the same
no-symlink, ordinary-file path guard. It reads the declared length in
1 MiB chunks, hashing each chunk and writing those *same* bytes into a private
seekable temporary stream. It verifies complete writes, checks for shrink/grow,
and compares the original file's descriptor metadata including ctime_ns as
well as mtime_ns, size and inode.

Only that private snapshot is decoded. Exact size, PNG format, RGBA mode and
single-frame checks still happen before pixel decoding. The full RGBA digest
(including RGB under zero alpha) and independent alpha extrema are unchanged.
After decoding it checks the original open file's metadata again and re-opens
the guarded relative path to confirm the name still refers to that same file
revision. Thus an in-place write with mtime restored, or a replaced leaf, is
rejected when observed; the decoded raster and encoded digest cannot be sourced
from two separate reads of the original file. This is not a transactional
filesystem snapshot or a claim of immunity to arbitrary concurrent writes
after the checks. Other context/source/cache/final publication guards,
independent source recomputation and ordered frame validation remain in place.

Files at or below 1 MiB use a private BytesIO; longer PNGs use a private
TemporaryFile and one chunk at a time. Larger input is still capped by the
existing remaining encoded-byte budget. That disk-backed snapshot may consume
temporary disk space up to one admissible encoded PNG's length (32 MiB in
native checkpoint jobs; a sequence is bounded by its existing remainder);
it is closed on success or failure, never added as a cache/sequence member.
It does not increase the native pixel cap or output-byte budget. The actual
decoded frame, Pillow buffers and encoder memory remain separate. This change
addresses a receipt consistency problem, not a universal throughput
improvement, a renderer compositing change, or a guarantee of low total RSS.

## Verification

Run:

```sh
python -m unittest discover -s tests -p test_png_snapshot.py -v
python -m unittest discover -s tests -p test_png_sequence.py -v
python -m unittest discover -s tests -p test_frame_job.py -v
python -m unittest discover -s tests -p test_render_batch.py -v
```

The focused regression explicitly checks small and native in-place mutations
at unchanged inode/size/mtime; a path replacement; exact native large
disk-backed and small in-memory receipts including hidden RGB/partial alpha;
format and byte-budget rejection; private disk stream cleanup on success and
injected verification failure; forged mixed sequence receipt; and
interrupted checkpoint rejection before publishing a new frame. The normal
encoded-byte, decoded-pixel, format, resume, source recheck and delivery tests
are retained.

For end-to-end comparison, use separate fresh baseline and candidate
checkpoint directories with matching engine flags and a deterministic
multi-shot HD source/PCM timeline. Prepare interrupted prefixes, resume and
check all PNG bytes and normalized receipt fields, verify repeated status
and independent recomposition, compare direct/cached MP4 bytes, and separately
decode and compare every RGB frame and PCM sample. Measure status/export wall
time and Python worker high-water RSS on alternating runs if useful; the
results depend on encoded size, filesystem, Python/Pillow, allocator,
concurrency and FFmpeg. Disk snapshots deliberately trade some I/O for
byte-binding correctness.
