# Resumable local project preview preparation

For a short project preview that is expensive to compose, this optional workflow prepares lossless exact RGBA frames in a persistent, explicit job directory. If the process is interrupted, the next invocation validates the committed prefix and prepares only the missing frames. It does not change the default renderer, automatically retry a failure, resume a partially written H.264 bitstream, or claim faster overall rendering. Lossless checkpointing trades disk space and verification I/O for recoverability.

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

The job holds a checksummed immutable header binding exact original manifest and dependency byte hashes (including audio), semantic source revision, range/size/fps, cache settings and a conservative engine/runtime identity (all engine Python source files, relevant flags, Python, Pillow and installed NumPy distribution versions, platform). Changing any of these requires a new job. For each completed index, a new atomically published frame directory contains one exact lossless RGBA PNG and a checksummed receipt with job identity, absolute frame/source mapping and rational dissolve weights/alpha mode, PNG bytes/hash, decoded RGBA hash and alpha extrema. Each newly prepared PNG is fully decoded and compared with the actual composed raster before commitment. Valid cached frames are hash-checked before reuse and never overwritten.

A Linux file lock prevents simultaneous job use; lock release is automatic on process loss. A frame folder is committed as one atomic rename after its PNG and receipt are synchronized. Missing *tail* frames can be generated; missing middle frames, unknown members, stale header/source/toolchain, changed receipts, wrong PNG dimensions/mode, checksum failure or symlink aliases abort rather than silently repairing or overwriting anything. Existing source files are read from a contained private snapshot and all bytes are rechecked before reporting completion/publication. The job survives a normal interruption or a killed worker at a committed frame boundary. A hard-killed process may leave a separately named private temporary work/export directory beside the job/output; this is not considered committed data. No unrelated folders are removed automatically. Durability depends on the local filesystem.

Verification authenticates **consistency of a trusted local generated cache**, not identity or maliciously rewritten records: anyone who can deliberately replace both a PNG and its corresponding valid-looking receipt can fabricate a self-consistent cache. If in doubt, use the optional `verify --recompute` (which evaluates source pixels independently), or create a new job. Recomposition is not implicit in normal resume, verify or export. Engine/runtime identity is a conservative compatibility check, not a general claim that every different CPU/build yields identical rendering; on another machine recompose or start a fresh job.

Export refuses incomplete jobs. It re-verifies cache members, streams the verified exact PNG pixels through the normal bounded H.264 encoder without recomposing the project source frames, uses the existing exact absolute project PCM window and full independent MP4 video/audio decode verification, then rechecks the source/job before atomically linking a fresh final MP4 outside the job directory. The job is retained and may be reused explicitly; an interrupted encode is restarted from the beginning from the complete cache. No partial final movie is knowingly published. AAC decoder padding remains distinct from the authoritative timeline sample count.

## Bounds and safety

- Linux local ordinary filesystem; trusted existing Python/Pillow/FFmpeg/ffprobe installation. No network, remote services, URL sources or arbitrary commands from input.
- Existing bounded project validator, at most 300 preview frames and 15 seconds, 256 million native evaluated source pixels, 32 MiB per PNG, 2 MiB job header and 32 KiB per-frame receipt.
- The explicit positive `--max-mib` budget is at most 256 MiB logical file bytes for committed job metadata/PNGs/receipts and the new staged frame before its commitment. The capped writer prevents exceeding the remaining PNG allowance and the receipt is only written if it fits. It is not a physical filesystem allocation guarantee and excludes the separately bounded compressed project source snapshot, Python memory, filesystem metadata and temporary encoder output. The final verified MP4 is limited to 128 MiB before publication; temporary encoding may use additional disk. Check free space.
- At most one PNG is decoded at a time. Cached PNG verification and source snapshot hashing do real I/O. No promise of a general total-memory or throughput improvement; the existing render diagnostic can observe memory/time on the executing machine.
- An actual lossless frame cache may be larger than the final compressed movie. Never put confidential assets or rights-restricted recordings into shared cache folders. No protected audio or generated soundtrack is added.

The focused regression includes a real subprocess killed just after a durable frame receipt, lock contention, successful restart from its exact prefix, a disk-budget failure with no partial committed frame, stale toolchain and source rejection, changed/missing/symlink frame refusal, independent recomposition, and a real fractional-FPS master-audio dissolve export byte-identical to normal preview. The native representative test uses the previous 1080×1920 project and its original rights-cleared nonmusical calibration clips, bounds the selected preview around an actual four-frame premultiplied dissolve, and requires independently verified full RGBA and video/audio timing. This is a recoverability workflow, not creative approval.
