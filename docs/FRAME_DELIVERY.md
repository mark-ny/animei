# Deliver a full timeline from separate native checkpoint jobs

A long timeline can be too large for a single recoverable frame job.
Build its lossless native RGBA cache in smaller contiguous intervals.
This optional workflow validates all completed jobs, then streams the
cached native frames in timeline order into **one** ordinary H.264/AAC
render. The existing project audio mixer or master recording is evaluated
on the **complete project clock** exactly once. There is no concatenation
of individually compressed clips, insertion of extra frames at a join, or
per-chunk audio trim/padding. This is useful when a cut or dissolve crosses
a checkpoint boundary or an audio clip continues through that boundary.

Ordinary `render-project` and all individual `frame_job` bounds are unchanged.
A prepared range is an explicit lossless cache of a previously composed
project interval, not a new artist-approved render.

## Create a plan, prepare, resume, and export

```sh
python -m anime_engine.frame_delivery plan project.json --frames-per-job 160

# For an example 320-frame full project, the plan returns [[0,160],[160,320]].
# Use actual plan intervals for your project. Its equal budget suggestion
# is an upper bound, not a promise of available disk or required PNG bytes.
python -m anime_engine.frame_job start project.json --job job-a \
  --start 0 --end 160 --divisor 1 --cache-mib 64 --max-mib 256 --max-new 64
python -m anime_engine.frame_job resume project.json job-a
python -m anime_engine.frame_job start project.json --job job-b \
  --start 160 --end 320 --divisor 1 --cache-mib 64 --max-mib 256

python -m anime_engine.frame_delivery verify project.json job-a job-b
# Optional stronger independent source-pixel verification:
python -m anime_engine.frame_delivery verify project.json job-a job-b --recompute

python -m anime_engine.frame_delivery export project.json job-a job-b --out final.mp4
python -m anime_engine verify-project project.json final.mp4
```

Explicitly list jobs in chronological order. Ranges must cover every native
project frame exactly once from zero through the end. Partial jobs,
duplicate/nested directories, symlink aliases, mix of resolutions, stale
source or engine flags, missing/gapped/overlapping ranges, malformed
receipt/PNG data and existing or internal output paths are rejected rather
than skipped/reordered or implicitly repaired. Different explicit individual
patch cache MiB settings are permitted; the same source and exact engine
context are required. A source edit or engine upgrade invalidates these
jobs. Rebuild the affected jobs against the complete new project revision;
partial cache migration across revisions is not supported. If the plan
returns one job, use the existing single-range `frame_job export`.

The delivery tool takes one private snapshot of the contained source
closure, holding every selected job's lock throughout the operation.
It reconstructs each exact expected header from the validated supplied
project rather than trusting source paths in cache headers. It checks
all committed receipt and RGBA PNG records, refusing missing/extra
members. Export preflight confirms encoded bytes and strictly shaped receipts;
the `PreparedRange` reader then decodes the exact same bytes and independently
validates every claimed RGBA raster, once in order. See
[single-decode checkpoint export](EXPORT_DECODE.md). The final one-pass encoder is the existing project renderer,
including independent full video decode, rational PTS and audio timing
checks. Before linking the new output, every source and job is rechecked.
The result reports each range, immutable job checksum, canonical digest
of the ordered receipt list and aggregate verified frame/byte counts.
The export also reports the SHA-256 and bytes of the actual final MP4.

An encode interruption can be retried from the complete original jobs,
without recomposing source frames or trying to salvage a partial compressed
bitstream. The configured local temporary directory may require additional
space; a hard-killed process can leave a private uncommitted stage beside
the destination. No unrelated directory is deleted automatically.

## Bounds and trust

- Linux local ordinary filesystem and existing local dependencies, no
  remote inputs or services. Supply 2–6 complete native jobs ordered
  chronologically, at most 900 frames, 45 seconds and two billion native
  evaluated pixels for the complete project. Each job still has its
  own 300-frame, 15-second and 650M evaluated-pixel cap.
- The sum of **declared** individual job byte budgets may not exceed
  3,072 MiB (even if actual committed sizes happen to fit). The plan
  proposes up to 1,024 MiB per job under that aggregate cap, or less for
  many chunks. Choose realistic caps and verify local free space.
  This is logical job file bytes, not filesystem allocated storage,
  not a reservation, and excludes source snapshots and encoder output.
  The final MP4 retains the 128 MiB file cap.
- At most one cached frame image is served to one encoder at a time;
  bounded per-frame records and source validation still require RAM.
  Actual whole-machine memory or runtime depends on the source, FFmpeg
  and concurrent workload. Preparing PNG caches and repeatedly verifying
  them adds disk I/O; there is no claimed speed or total-RAM reduction.
- Normal verification authenticates consistency of a trusted local cache,
  not maliciously forged PNG+receipt pairs. Optional `verify --recompute`
  independently composes all source pixels and compares them with cached
  records. Export does not do that expensive optional recomposition;
  integrity and local-source security checks are not artistic approval.
- No downloaded media, music or voice generation is part of this workflow.

The focused tests use actual native RGBA jobs at a fractional 29 fps sample
clock, with a premultiplied dissolve crossing the checkpoint seam. Whole
project master-audio and clip-mixer variants produce complete MP4 bytes
identical to independent ordinary full-project renders; a source-frame
trap confirms the cached export does not call the source compositor.
Tests cover interrupted/incomplete jobs, out-of-order, gaps, overlaps,
duplicate paths, stale manifests/flags, mixed resolution, declared caps,
job-lock contention, symlink inputs/outputs, corrupted members, concurrent
receipt changes during an actual export, and preservation of the old jobs.

## Actual independent longer-than-single-job native proof

Generate the deterministic original geometric calibration, not a
production-quality scene or a copyrighted source:

```sh
python -m examples.checkpoint_delivery_demo fixture
export ANIMEI_AFFINE_WINDOW=1 ANIMEI_CACHE_SCAN_RESISTANT=1
export ANIMEI_MESH_TEXTURE_WINDOW=1 ANIMEI_FRAME_REUSE=0
export ANIMEI_COMPACT_RENDER_ASSETS=0 ANIMEI_VECTOR_DISSOLVE=1
export ANIMEI_MESH_RASTER_TILES=1 ANIMEI_OPAQUE_AFFINE_RGB=1
python -m anime_engine render-project fixture/project.json --cache-mib 64 --out baseline.mp4
python -m anime_engine.frame_job start fixture/project.json --job job-a \
  --start 0 --end 160 --divisor 1 --max-mib 256 --cache-mib 64 --max-new 70
python -m anime_engine.frame_job resume fixture/project.json job-a
python -m anime_engine.frame_job start fixture/project.json --job job-b \
  --start 160 --end 320 --divisor 1 --max-mib 256 --cache-mib 64
python -m anime_engine.frame_delivery export fixture/project.json job-a job-b --out delivered.mp4
python -m anime_engine.render_equivalence fixture/project.json \
  --baseline baseline.mp4 --candidate delivered.mp4 --out comparison.json
```

The 320-frame project at native 1080×1920 and 29 fps has 663,552,000
evaluated pixels; it exceeds both old single-job frame and pixel caps.
The two separately generated geometric scenes overlap by ten frames,
with the job boundary between absolute frames 159 and 160 (inside the
actual premultiplied dissolve, not a pure shot cut). The local original
nonmusical calibration impulses are present around that boundary and
elsewhere. First start committed 70 frames; resume prepared 90, preserving
all 140 first-70 PNG/receipt file hashes. The second interval prepared
160. Total actual job data 33,680,624 bytes, within the chosen aggregate
536,870,912-byte cap.

Both separately produced, structurally verified movies matched
byte-for-byte (1,876,117 bytes; SHA-256
`9636c8e49c3357503dc5a1e8eece75c10ef6faabe0cfa1bf75d1095c54516790`).
Independent full decoded comparator verified:

| Evidence | Both whole movies |
| --- | --- |
| RGB24 | All 320 frames equal, zero differing; 1,990,656,000 bytes; SHA-256 `73c396720136e86c50c2b89fcbd60b4c3cd8e6ccd5c9b1bfa865744f3e060132` |
| Complete stereo PCM16 48 kHz | 530,432 decoded samples/channel; 2,121,728 bytes; SHA-256 `745158ee6bae07e8ef9f49d7ca555d7c8637f8f38814a02f1a73cb5fa29556a0` |
| Presentation PCM only | 529,655 samples/channel; SHA-256 `f0a4fa2ff9d7a5a04ef520fdf3e50528c7f2a872ae07e7bff9fc8203304cceed` |
| Clock | Both zero-origin video duration 320/29 seconds (time base 1/14848), audio duration 105931/9600 seconds (time base 1/48000), exact equality; 777 decoded AAC pad samples |

Each separate 160-frame duration rounded in isolation would be 264,828
PCM samples, for 529,656 samples across two pieces (one more than the
authoritative whole timeline). The one-pass full-project mix avoids
that seam discrepancy. The independently decoded report receipt hash
is `288d89aa5fa22b86db5b1ea941281fa2e56907a66894fa905b22d455caaae786`.

Observed separate shared-cloud wall times: ordinary full native render
44.710s; start 21.969s; resume 35.564s; second job 46.531s; cached
delivery 80.824s, including verification and I/O. These are actual
one-run observations, decidedly not a faster overall workflow.
The cached encoder reported Python-process peak RSS 62.363 MiB; that
number excludes FFmpeg children and unrelated processes, is specific to
this small source fixture, and is not a Lubuntu or production performance
guarantee. Actual decoded baseline sheet was visually inspected; the
geometric calibration is deliberately simple and tests render integrity,
not studio-grade character artistry.
