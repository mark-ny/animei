# Resumable local project preview preparation

For a bounded project preview that is expensive to compose, this optional workflow prepares lossless exact RGBA frames in a persistent, explicit job directory. If the process is interrupted, the next invocation validates the committed prefix and prepares only the missing frames. It does not change the default renderer, automatically retry a failure, resume a partially written H.264 bitstream, or claim faster overall rendering. Lossless checkpointing trades disk space and verification I/O for recoverability.

## Start, checkpoint, resume, verify, export

```sh
python -m anime_engine.frame_job start project.json \
  --job local-frame-job --start 50 --end 62 --divisor 1 \
  --cache-mib 0 --max-mib 256 --max-new 4

# First call prepared at most four output frames.
python -m anime_engine.frame_job resume project.json local-frame-job
python -m anime_engine.frame_job verify project.json local-frame-job

# Optional stronger verification: actually recompose every committed frame.
python -m anime_engine.frame_job verify project.json local-frame-job --recompute

# Requires a complete job; same normal encoder + full video/audio decode.
python -m anime_engine.frame_job export project.json local-frame-job \
  --out new-preview.mp4
```

Frame range is half-open, absolute project time. Divisor 1 stores exact native RGBA, 2/4 stores the exact existing downsampled preview RGBA (native scene composition is still performed). Initial or subsequent `--max-new` allows intentional small batches/checkpoints; omitted means prepare all remaining frames within existing bounds. A valid partial job reports its verified count and complete=false. Resume always requires the actual original project or a byte-identical relocated source closure, not just a directory of images.

The job holds a checksummed immutable header binding exact original manifest and dependency byte hashes (including audio), semantic source revision, range/size/fps, cache settings and a conservative engine/runtime identity (all engine Python source files, relevant flags, Python, Pillow and installed NumPy distribution versions, platform). All eight supported optimization flags are explicitly bound, including compact assets, vector dissolves, mesh raster tiles and guarded opaque RGB affine. Changing any of these requires a new job (including checkpoints created by earlier engine releases). For each completed index, a new atomically published frame directory contains one exact lossless RGBA PNG and a checksummed receipt with job identity, absolute frame/source mapping and rational dissolve weights/alpha mode, PNG bytes/hash, decoded RGBA hash and alpha extrema. Each newly prepared PNG is fully decoded and compared with the actual composed raster before commitment. Valid cached frames are hash-checked before reuse and never overwritten.

A Linux file lock prevents simultaneous job use; lock release is automatic on process loss. A frame folder is committed as one atomic rename after its PNG and receipt are synchronized. Missing *tail* frames can be generated; missing middle frames, unknown members, stale header/source/toolchain, changed receipts, wrong PNG dimensions/mode, checksum failure or symlink aliases abort rather than silently repairing or overwriting anything. Existing source files are read from a contained private snapshot and all bytes are rechecked before reporting completion/publication. The job survives a normal interruption or a killed worker at a committed frame boundary. A hard-killed process may leave a separately named private temporary work/export directory beside the job/output; this is not considered committed data. No unrelated folders are removed automatically. Durability depends on the local filesystem.

Verification authenticates **consistency of a trusted local generated cache**, not identity or maliciously rewritten records: anyone who can deliberately replace both a PNG and its corresponding valid-looking receipt can fabricate a self-consistent cache. If in doubt, use the optional `verify --recompute` (which evaluates source pixels independently), or create a new job. Recomposition is not implicit in normal resume, verify or export. Engine/runtime identity is a conservative compatibility check, not a general claim that every different CPU/build yields identical rendering; on another machine recompose or start a fresh job.

Export refuses incomplete jobs. It preflights bounded encoded bytes and receipts, decodes and verifies each exact RGBA image in order (see [single-decode export](EXPORT_DECODE.md)), then streams those pixels through the normal bounded H.264 encoder without recomposing the project source frames, uses the existing exact absolute project PCM window and full independent MP4 video/audio decode verification, then rechecks the source/job before atomically linking a fresh final MP4 outside the job directory. The job is retained and may be reused explicitly; an interrupted encode is restarted from the beginning from the complete cache. No partial final movie is knowingly published. AAC decoder padding remains distinct from the authoritative timeline sample count.

## Longer native story checkpoint

A 1080×1920, 24 fps, 12.5-second sequence is 300 frames and
622,080,000 native evaluated pixels. It was outside the old 256-million
native-pixel bound even when preview-downsampled. The raised 650-million
bound permits this duration but still refuses larger work, including
high-resolution jobs whose output is reduced by a divisor. The normal
project-render limit and ordinary PNG sequence export are unchanged.

For example choose `--start 0 --end 300 --divisor 1 --max-mib 1024
--max-new 32`, inspect the first batch, resume repeatedly to prepare the
remaining prefix, then export. Use a local volume with sufficient free
space. The disk cap is a bound, not a reservation: exhausted disk can
interrupt preparation and there is no guarantee 1024 MiB fits every
possible 300-frame art project. Use smaller ranges if necessary. The
independent per-frame memory bound, cache limits and sample/frame clock
remain unchanged.

## Bounds and safety

- Linux local ordinary filesystem; trusted existing Python/Pillow/FFmpeg/ffprobe installation. No network, remote services, URL sources or arbitrary commands from input.
- Existing bounded project validator, at most 300 preview frames and 15 seconds, 650 million native evaluated source pixels, 32 MiB per PNG, 2 MiB job header and 32 KiB per-frame receipt.
- The default `--max-mib` budget remains 256 MiB. An explicit positive budget of up to 1024 MiB is now accepted logical file bytes for committed job metadata/PNGs/receipts and the new staged frame before its commitment. The capped writer prevents exceeding the remaining PNG allowance and the receipt is only written if it fits. It is not a physical filesystem allocation guarantee and excludes the separately bounded compressed project source snapshot, Python memory, filesystem metadata and temporary encoder output. The final verified MP4 is limited to 128 MiB before publication; temporary encoding may use additional disk. Check free space.
- At most one PNG is decoded at a time. Cached PNG verification and source snapshot hashing do real I/O. No promise of a general total-memory or throughput improvement; the existing render diagnostic can observe memory/time on the executing machine.
- An actual lossless frame cache may be larger than the final compressed movie. Never put confidential assets or rights-restricted recordings into shared cache folders. No protected audio or generated soundtrack is added.

The focused regression includes a real subprocess killed just after a durable frame receipt, lock contention, successful restart from its exact prefix, a disk-budget failure with no partial committed frame, stale toolchain and source rejection, changed/missing/symlink frame refusal, independent recomposition, and a real fractional-FPS master-audio dissolve export byte-identical to normal preview. The native representative test uses the previous 1080×1920 project and its original rights-cleared nonmusical calibration clips, bounds the selected preview around an actual four-frame premultiplied dissolve, and requires independently verified full RGBA and video/audio timing. This is a recoverability workflow, not creative approval.

## Verified long native dialogue checkpoint (v0.48)

A separate actual proof used the original 238-frame four-shot courier story
from [the clean-room source rebuild](ACTING.md#clean-room-reproduction-of-the-complete-original-v036-courier-story),
with its locally synthesized diagnostic speech and pinned Rhubarb cues.
Native size 1080×1920 (493,516,800 evaluated pixels, above the old bound),
24 fps, 119/12 seconds. The source revision was
`ddff39ea9bab1f07fc6a68c3a68d36f4d3f9321ed7bf83cef6842090697903eb`.

From that reconstructed source, with a fresh output directory for each job
and a previously independently rendered `baseline.mp4`:

```sh
export ANIMEI_AFFINE_WINDOW=1 ANIMEI_MESH_TEXTURE_WINDOW=1
export ANIMEI_CACHE_SCAN_RESISTANT=1 ANIMEI_COMPACT_RENDER_ASSETS=1
export ANIMEI_FRAME_REUSE=0 ANIMEI_VECTOR_DISSOLVE=1
export ANIMEI_MESH_RASTER_TILES=1 ANIMEI_OPAQUE_AFFINE_RGB=1
python -m anime_engine.frame_job start story/project.json \
  --job local-long-frame-job --start 0 --end 238 --divisor 1 \
  --cache-mib 64 --max-mib 1024 --max-new 64
# A different flag value is rejected; leave the verified prefix intact.
ANIMEI_OPAQUE_AFFINE_RGB=0 python -m anime_engine.frame_job resume \
  story/project.json local-long-frame-job --max-new 1
# Resume with the original exact environment.
python -m anime_engine.frame_job resume story/project.json local-long-frame-job
python -m anime_engine.frame_job export story/project.json local-long-frame-job \
  --out resumed.mp4
python -m anime_engine.render_equivalence story/project.json \
  --baseline baseline.mp4 --candidate resumed.mp4 --out comparison.json
```

The first separate invocation committed 64 verified frames and exited
normally; the changed opaque-affine flag was rejected on the next attempt.
A subsequent matching invocation prepared precisely the remaining 174
frames, with all 128 existing first-64 PNG/receipt file hashes unchanged.
Completed logical job bytes: 137,207,822, within the chosen 1 GiB cap
(and this particular story would fit the old default disk cap).

The exported and previously independently encoded baseline files matched
exactly, SHA-256
`c19c51dd29c3c172ef5757fb7e3621062ca96365b483243fe6464474419ea17e`.
Independent comparison fully decoded both: all 238 native RGB24 frames
(1,480,550,400 bytes) matched SHA-256
`a23c31b2f03c7be1cc401655821d5dcb2d10babe958750594bc668662427f43e`;
all decoded stereo 48 kHz PCM including 160 AAC padding samples
(476,160 decoded; 476,000 presentation samples) matched SHA-256
`a9a6f1d6ae5afe925211ad807c0f418b75d714cafde8021383c58415d6513d19`.
Exact video and audio presentation clocks also matched. No protected music
or user recording is included.

Observed one-run checkpoint wall times were 36.9 seconds for start, 180.4
for resume including prefix validation, and 103.8 for export including
source validation and encoder/decode checks. Such checkpointing adds disk
and verification work; it is an interruption-safety workflow, not a speed
benchmark. The normal exporter reported its Python process peak RSS at
267.988 MiB; this excludes encoder/decoder descendants and other concurrent
jobs. Actual targeted low-memory user-machine performance is unverified.
A focused separate test starts and verifies one frame of a 300-frame native
job and enforces the new limits; it does not claim a fully encoded 300-frame
checkpoint proof. Existing kill/restart and invalid-member tests remain.
